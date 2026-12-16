from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Incident,
    Inventory,
    Notification,
    Organization,
    RecoveryPlan,
    RecoveryPlanAllocation,
    SupplierOffer,
)
from app.routers.plans import serialize_plan
from app.routers.requests import resolve_incident
from app.schemas import CancelOfferRequest, SupplierOfferCreate, SupplierOfferUpdate
from app.security.audit import record_audit_log
from app.security.auth import CurrentUserContext, get_current_user
from app.security.authz import enforce_org_access, ensure_any_role
from app.services.self_healing import trigger_self_healing_replan

router = APIRouter(tags=["Supplier Operations"])


@router.get("/api/supplier/requests")
def list_supplier_requests(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_any_role(ctx, ["supplier", "storekeeper", "admin"])
    incidents = (
        db.query(Incident)
        .filter(Incident.status.notin_(["RESOLVED", "CANCELLED"]))
        .order_by(Incident.id.desc())
        .all()
    )
    items = []
    for inc in incidents:
        req = inc.emergency_request
        my_offers = (
            db.query(SupplierOffer)
            .filter(SupplierOffer.incident_id == inc.id, SupplierOffer.supplier_org_id == ctx.organization_id)
            .all()
        )
        matching_inv = (
            db.query(Inventory)
            .filter(
                Inventory.organization_id == ctx.organization_id,
                Inventory.is_archived.is_(False),
            )
            .all()
        )
        items.append({
            "incident_id": inc.id,
            "incident_code": inc.incident_code,
            "title": inc.title,
            "status": inc.status,
            "urgency": inc.urgency,
            "requesting_org": inc.organization.name if inc.organization else None,
            "part_category": req.part_category if req else None,
            "part_number": req.part_number if req else None,
            "required_quantity": req.required_quantity if req else 0,
            "my_offers": [
                {
                    "id": o.id,
                    "inventory_id": o.inventory_id,
                    "confirmed_qty": o.confirmed_qty,
                    "unit_price": o.unit_price,
                    "delivery_minutes": o.delivery_minutes,
                    "offer_type": o.offer_type,
                    "status": o.status,
                    "confirmation_expires_at": o.confirmation_expires_at.isoformat(),
                }
                for o in my_offers
            ],
            "matching_own_inventory": [
                {
                    "id": inv.id,
                    "inventory_code": inv.inventory_code,
                    "part_number": inv.part.part_number if inv.part else None,
                    "physical_qty": inv.physical_qty,
                    "safe_to_share_qty": inv.safe_to_share_qty,
                    "unit_price": inv.unit_price,
                }
                for inv in matching_inv
                if not req or not req.part_category or (inv.part and inv.part.category == req.part_category)
            ],
        })
    return {"items": items}


@router.post("/api/requests/{incident_ref}/offers", status_code=status.HTTP_201_CREATED)
def submit_supplier_offer(
    incident_ref: str,
    payload: SupplierOfferCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["supplier", "storekeeper", "admin"])
    inc = resolve_incident(db, incident_ref)
    inv = db.query(Inventory).filter(Inventory.id == payload.inventory_id, Inventory.is_archived.is_(False)).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    enforce_org_access(ctx, inv.organization_id)

    if payload.confirmed_qty > inv.safe_to_share_qty:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot confirm {payload.confirmed_qty} units; safe-to-share limit is {inv.safe_to_share_qty} (protected stock: {inv.protected_safety_stock})",
        )

    now = datetime.now(timezone.utc)
    offer = SupplierOffer(
        incident_id=inc.id,
        inventory_id=inv.id,
        supplier_org_id=inv.organization_id,
        confirmed_qty=payload.confirmed_qty,
        unit_price=payload.unit_price,
        transport_cost=payload.transport_cost,
        prep_minutes=payload.prep_minutes,
        delivery_minutes=payload.delivery_minutes,
        offer_type=payload.offer_type,
        status="CONFIRMED",
        confirmation_expires_at=now + timedelta(minutes=payload.valid_for_minutes),
        comments=payload.comments,
    )
    db.add(offer)
    db.add(Notification(
        organization_id=inc.organization_id,
        incident_id=inc.id,
        event_type="SUPPLIER_CONFIRMATION",
        severity="INFO",
        title=f"Supplier Confirmation for {inc.incident_code}",
        message=f"Confirmed {payload.confirmed_qty} units @ ₹{payload.unit_price} (ETA {payload.delivery_minutes}m).",
    ))
    record_audit_log(db, action="SUPPLIER_OFFER_SUBMITTED", entity_type="supplier_offer", entity_id=inc.id, organization_id=inv.organization_id, user_id=ctx.id)
    db.commit()
    db.refresh(offer)
    return {
        "id": offer.id,
        "incident_code": inc.incident_code,
        "status": offer.status,
        "confirmed_qty": offer.confirmed_qty,
        "unit_price": offer.unit_price,
        "delivery_minutes": offer.delivery_minutes,
    }


@router.patch("/api/offers/{offer_id}")
def update_supplier_offer(
    offer_id: int,
    payload: SupplierOfferUpdate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["supplier", "storekeeper", "admin"])
    offer = db.query(SupplierOffer).filter(SupplierOffer.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    enforce_org_access(ctx, offer.supplier_org_id)
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(offer, k, v)
    db.commit()
    return {"id": offer.id, "status": offer.status, "confirmed_qty": offer.confirmed_qty}


@router.post("/api/offers/{offer_id}/cancel")
def cancel_supplier_offer(
    offer_id: int,
    payload: CancelOfferRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancels a supplier offer and triggers the Self-Healing Industrial Recovery Engine."""
    ensure_any_role(ctx, ["supplier", "storekeeper", "maintenance_engineer", "procurement_manager", "admin"])
    offer = db.query(SupplierOffer).filter(SupplierOffer.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    if ctx.role in ("supplier", "storekeeper"):
        enforce_org_access(ctx, offer.supplier_org_id)

    inc = resolve_incident(db, str(offer.incident_id))
    active_plan = (
        db.query(RecoveryPlan).filter(RecoveryPlan.id == inc.active_plan_id).first()
        if inc.active_plan_id
        else db.query(RecoveryPlan).filter(RecoveryPlan.incident_id == inc.id, RecoveryPlan.is_recommended.is_(True)).first()
    )
    if not active_plan:
        offer.status = "CANCELLED"
        offer.cancellation_reason = payload.reason
        db.commit()
        return {"cancelled": True, "replan": None}

    res = trigger_self_healing_replan(
        db=db,
        incident=inc,
        current_plan=active_plan,
        trigger_event="SUPPLIER_CANCELLATION",
        reason=payload.reason,
        failed_offer_id=offer.id,
        failed_supplier_org_id=offer.supplier_org_id,
        actor_id=ctx.id,
        cancellation_elapsed_minutes=payload.cancellation_elapsed_minutes,
    )
    db.commit()
    return {
        "cancelled_offer_id": offer.id,
        "previous_plan_code": res["previous_plan"].plan_code,
        "revised_plan": serialize_plan(db, res["revised_plan"]),
        "diff": res["diff"],
    }


@router.post("/api/requests/{incident_ref}/simulate-supplier-cancellation")
def demo_simulate_supplier_cancellation(
    incident_ref: str,
    payload: CancelOfferRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Demo-mode trigger for Supplier D cancellation before dispatch.
    Executes the REAL backend Self-Healing Replanning & OR-Tools optimization engine.
    """
    inc = resolve_incident(db, incident_ref)
    active_plan = (
        db.query(RecoveryPlan).filter(RecoveryPlan.id == inc.active_plan_id).first()
        if inc.active_plan_id
        else db.query(RecoveryPlan).filter(RecoveryPlan.incident_id == inc.id).order_by(RecoveryPlan.id.desc()).first()
    )
    if not active_plan:
        raise HTTPException(status_code=404, detail="No active recovery plan found for incident")

    allocs = db.query(RecoveryPlanAllocation).filter(RecoveryPlanAllocation.plan_id == active_plan.id).all()
    # Prefer Supplier D (ORG-SD) if in active allocations, otherwise the last active allocation
    target_alloc = next(
        (a for a in allocs if a.supplier_org and a.supplier_org.code == "ORG-SD" and a.allocation_status != "CANCELLED"),
        next((a for a in reversed(allocs) if a.allocation_status != "CANCELLED"), None),
    )
    if not target_alloc:
        raise HTTPException(status_code=400, detail="No active allocation available to simulate cancellation")

    supplier_name = target_alloc.supplier_org.name if target_alloc.supplier_org else f"Org {target_alloc.supplier_org_id}"
    res = trigger_self_healing_replan(
        db=db,
        incident=inc,
        current_plan=active_plan,
        trigger_event="SIMULATED_SUPPLIER_CANCELLATION",
        reason=f"{supplier_name} cancelled {target_alloc.allocated_qty} units before dispatch ({payload.reason})",
        failed_offer_id=target_alloc.offer_id,
        failed_supplier_org_id=target_alloc.supplier_org_id,
        actor_id=ctx.id,
        cancellation_elapsed_minutes=payload.cancellation_elapsed_minutes,
    )
    db.commit()
    return {
        "demo_event": True,
        "cancelled_supplier": supplier_name,
        "previous_plan_code": res["previous_plan"].plan_code,
        "revised_plan": serialize_plan(db, res["revised_plan"]),
        "diff": res["diff"],
    }
