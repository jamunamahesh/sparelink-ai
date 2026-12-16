from datetime import datetime, timezone
import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    BorrowingAgreement,
    Delivery,
    Incident,
    Notification,
    Order,
    ProcurementApproval,
    RecoveryPlan,
    Reservation,
    TechnicalApproval,
)
from app.routers.requests import resolve_incident
from app.schemas import (
    ApprovalRequest,
    BorrowingCreateRequest,
    BorrowingUpdateRequest,
    DeliveryUpdateRequest,
    OTPVerifyRequest,
    ReservePlanRequest,
    RestartConfirmRequest,
)
from app.security.audit import record_audit_log
from app.security.auth import CurrentUserContext, get_current_user
from app.security.authz import ensure_any_role
from app.services.delivery_service import confirm_production_restart, update_delivery_status, verify_delivery_otp
from app.services.reservation_service import release_reservation, reserve_plan_atomically
from app.workflows.state_machine import transition_incident_state

router = APIRouter(tags=["Approvals, Reservations, Deliveries & Mutual Aid"])


@router.post("/api/plans/{plan_id}/technical-approval")
def submit_technical_approval(
    plan_id: int,
    payload: ApprovalRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["maintenance_engineer", "admin"])
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    inc = resolve_incident(db, str(plan.incident_id))

    approval = TechnicalApproval(
        plan_id=plan.id,
        incident_id=inc.id,
        approved_by=ctx.id,
        decision=payload.decision,
        compatibility_verified=(payload.decision == "APPROVED"),
        notes=payload.notes,
        is_valid=True,
    )
    db.add(approval)
    if payload.decision == "APPROVED":
        if inc.status in ("PLAN_GENERATED", "REAPPROVAL_REQUIRED"):
            transition_incident_state(inc, "TECHNICAL_APPROVAL", actor_id=ctx.id, reason="Technical approval submitted")
        if inc.status == "TECHNICAL_APPROVAL":
            transition_incident_state(inc, "PROCUREMENT_APPROVAL", actor_id=ctx.id, reason="Technical compatibility approved; awaiting procurement approval")
        db.add(Notification(
            organization_id=inc.organization_id,
            incident_id=inc.id,
            event_type="PROCUREMENT_APPROVAL_REQUIRED",
            severity="WARNING",
            title=f"Procurement Approval Required for {plan.plan_code}",
            message=f"Maintenance Engineer approved {plan.plan_code}. Ready for financial sign-off.",
        ))
    else:
        transition_incident_state(inc, "REJECTED", actor_id=ctx.id, reason=payload.notes or "Technical approval rejected")

    record_audit_log(db, action=f"TECHNICAL_{payload.decision}", entity_type="recovery_plan", entity_id=plan.id, organization_id=inc.organization_id, user_id=ctx.id)
    db.commit()
    return {"plan_id": plan.id, "decision": payload.decision, "incident_status": inc.status}


@router.post("/api/plans/{plan_id}/procurement-approval")
def submit_procurement_approval(
    plan_id: int,
    payload: ApprovalRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["procurement_manager", "admin"])
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    inc = resolve_incident(db, str(plan.incident_id))

    direct_amount = round(plan.procurement_cost + plan.transport_cost + plan.repair_install_cost, 2)
    approval = ProcurementApproval(
        plan_id=plan.id,
        incident_id=inc.id,
        approved_by=ctx.id,
        decision=payload.decision,
        approved_amount=direct_amount,
        notes=payload.notes,
        is_valid=True,
    )
    db.add(approval)
    if payload.decision == "APPROVED":
        plan.status = "APPROVED"
        if inc.status in ("PLAN_GENERATED", "TECHNICAL_APPROVAL", "REAPPROVAL_REQUIRED"):
            if inc.status in ("PLAN_GENERATED", "REAPPROVAL_REQUIRED"):
                transition_incident_state(inc, "TECHNICAL_APPROVAL", actor_id=ctx.id, reason="Advancing to procurement check")
            if inc.status == "TECHNICAL_APPROVAL":
                transition_incident_state(inc, "PROCUREMENT_APPROVAL", actor_id=ctx.id, reason="Procurement approved financial commitment")
    else:
        transition_incident_state(inc, "REJECTED", actor_id=ctx.id, reason=payload.notes or "Procurement approval rejected")

    record_audit_log(db, action=f"PROCUREMENT_{payload.decision}", entity_type="recovery_plan", entity_id=plan.id, organization_id=inc.organization_id, user_id=ctx.id, details={"approved_amount": direct_amount})
    db.commit()
    return {"plan_id": plan.id, "decision": payload.decision, "approved_amount": direct_amount, "incident_status": inc.status}


@router.post("/api/plans/{plan_id}/reserve")
def reserve_plan(
    plan_id: int,
    payload: ReservePlanRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["procurement_manager", "maintenance_engineer", "storekeeper", "admin"])
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    inc = resolve_incident(db, str(plan.incident_id))
    reservations = reserve_plan_atomically(db, plan, inc, payload.idempotency_key, ctx.id)
    return {
        "plan_code": plan.plan_code,
        "incident_status": inc.status,
        "reservations": [
            {
                "id": r.id,
                "reservation_code": r.reservation_code,
                "inventory_id": r.inventory_id,
                "supplier_org_id": r.supplier_org_id,
                "reserved_qty": r.reserved_qty,
                "status": r.status,
            }
            for r in reservations
        ],
    }


@router.post("/api/reservations/{reservation_id}/release")
def release_res(reservation_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_any_role(ctx, ["procurement_manager", "storekeeper", "admin"])
    res = db.query(Reservation).filter(Reservation.id == reservation_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Reservation not found")
    released = release_reservation(db, res, ctx.id, reason="Manual release")
    return {"id": released.id, "status": released.status}


def _serialize_order(db: Session, o: Order) -> dict:
    d = o.delivery
    return {
        "id": o.id,
        "order_code": o.order_code,
        "incident_id": o.incident_id,
        "incident_code": o.incident_id,
        "plan_id": o.plan_id,
        "reservation_id": o.reservation_id,
        "buyer_org_name": o.buyer_org.name if o.buyer_org else None,
        "supplier_org_id": o.supplier_org_id,
        "supplier_org_name": o.supplier_org.name if o.supplier_org else None,
        "quantity": o.quantity,
        "total_amount": o.total_amount,
        "order_type": o.order_type,
        "status": o.status,
        "created_at": o.created_at.isoformat() if o.created_at else None,
        "delivery": {
            "id": d.id,
            "delivery_code": d.delivery_code,
            "pickup_location": d.pickup_location,
            "destination_location": d.destination_location,
            "status": d.status,
            "estimated_arrival_minutes": d.estimated_arrival_minutes,
            "otp_verified": d.otp_verified,
            "otp_demo_hint": d.otp_demo_hint,
            "is_simulated": d.is_simulated,
            "delay_reason": d.delay_reason,
            "events": [
                {"status": ev.status, "notes": ev.notes, "created_at": ev.created_at.isoformat()}
                for ev in (d.events or [])
            ],
        } if d else None,
    }


@router.get("/api/orders")
def list_orders(
    incident_id: int | None = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Order).order_by(Order.id.desc())
    if incident_id:
        query = query.filter(Order.incident_id == incident_id)
    if ctx.role == "supplier":
        query = query.filter(Order.supplier_org_id == ctx.organization_id)
    orders = query.all()
    return {"items": [_serialize_order(db, o) for o in orders]}


@router.get("/api/orders/{order_id}")
def get_order(order_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    return _serialize_order(db, o)


@router.patch("/api/deliveries/{delivery_id}")
def patch_delivery(
    delivery_id: int,
    payload: DeliveryUpdateRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["dispatcher", "supplier", "maintenance_engineer", "storekeeper", "admin"])
    d = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Delivery not found")
    updated = update_delivery_status(
        db=db,
        delivery=d,
        new_status=payload.status,
        actor_id=ctx.id,
        notes=payload.notes,
        delay_reason=payload.delay_reason,
        revised_eta_minutes=payload.revised_eta_minutes,
    )
    return {"id": updated.id, "delivery_code": updated.delivery_code, "status": updated.status, "otp_verified": updated.otp_verified}


@router.post("/api/deliveries/{delivery_id}/verify-otp")
def verify_otp_endpoint(
    delivery_id: int,
    payload: OTPVerifyRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["dispatcher", "maintenance_engineer", "storekeeper", "admin"])
    d = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Delivery not found")
    verified = verify_delivery_otp(db, d, payload.otp_code, ctx.id)
    return {"id": verified.id, "delivery_code": verified.delivery_code, "otp_verified": verified.otp_verified, "status": verified.status}


@router.post("/api/requests/{incident_ref}/restart-confirmation")
def restart_confirmation(
    incident_ref: str,
    payload: RestartConfirmRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["maintenance_engineer", "admin"])
    inc = resolve_incident(db, incident_ref)
    updated = confirm_production_restart(db, inc, ctx.id, notes=payload.notes or "")
    return {
        "incident_code": updated.incident_code,
        "status": updated.status,
        "restarted_at": updated.restarted_at.isoformat() if updated.restarted_at else None,
    }


@router.get("/api/borrowing")
def list_borrowing(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(BorrowingAgreement).order_by(BorrowingAgreement.id.desc()).all()
    return {
        "items": [
            {
                "id": b.id,
                "agreement_code": b.agreement_code,
                "incident_id": b.incident_id,
                "lending_org_id": b.lending_org_id,
                "lending_org_name": b.lending_org.name if b.lending_org else None,
                "receiving_org_id": b.receiving_org_id,
                "receiving_org_name": b.receiving_org.name if b.receiving_org else None,
                "part_number": b.part.part_number if b.part else None,
                "agreement_type": b.agreement_type,
                "quantity": b.quantity,
                "return_terms": b.return_terms,
                "expected_return_date": b.expected_return_date.isoformat() if b.expected_return_date else None,
                "deposit_or_replacement_cost": b.deposit_or_replacement_cost,
                "lender_approved": b.lender_approved,
                "receiver_approved": b.receiver_approved,
                "status": b.status,
                "delivery_status": b.delivery_status,
            }
            for b in rows
        ]
    }


@router.post("/api/borrowing", status_code=status.HTTP_201_CREATED)
def create_borrowing(
    payload: BorrowingCreateRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["maintenance_engineer", "procurement_manager", "storekeeper", "admin"])
    b = BorrowingAgreement(
        agreement_code=f"MA-2026-{secrets.token_hex(2).upper()}",
        incident_id=payload.incident_id,
        lending_org_id=payload.lending_org_id,
        receiving_org_id=ctx.organization_id or 1,
        part_id=payload.part_id,
        inventory_id=payload.inventory_id,
        agreement_type=payload.agreement_type,
        quantity=payload.quantity,
        return_terms=payload.return_terms,
        deposit_or_replacement_cost=payload.deposit_or_replacement_cost,
        lender_approved=False,
        receiver_approved=True,
        status="PENDING_APPROVAL",
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id, "agreement_code": b.agreement_code, "status": b.status}


@router.patch("/api/borrowing/{agreement_id}")
def update_borrowing(
    agreement_id: int,
    payload: BorrowingUpdateRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    b = db.query(BorrowingAgreement).filter(BorrowingAgreement.id == agreement_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Borrowing agreement not found")
    act = payload.action
    if act == "approve_lender":
        b.lender_approved = True
    elif act == "approve_receiver":
        b.receiver_approved = True
    elif act == "mark_delivered":
        if not (b.lender_approved and b.receiver_approved):
            raise HTTPException(status_code=409, detail="Both lending and receiving organization approvals are required")
        b.delivery_status = "DELIVERED"
    elif act == "confirm_return":
        b.status = "RETURN_CONFIRMED"
        b.return_confirmed_at = datetime.now(timezone.utc)
    elif act == "reject":
        b.status = "REJECTED"
    if b.lender_approved and b.receiver_approved and b.status == "PENDING_APPROVAL":
        b.status = "ACTIVE"
    db.commit()
    return {"id": b.id, "status": b.status, "lender_approved": b.lender_approved, "receiver_approved": b.receiver_approved}
