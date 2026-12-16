from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import List
from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import atomic_write_session
from app.models import (
    Delivery,
    DeliveryEvent,
    Factory,
    Incident,
    Inventory,
    Notification,
    Order,
    Organization,
    ProcurementApproval,
    RecoveryPlan,
    RecoveryPlanAllocation,
    Reservation,
    SupplierOffer,
    TechnicalApproval,
)
from app.security.audit import record_audit_log
from app.services.safe_to_share import calculate_safe_to_share
from app.workflows.state_machine import transition_incident_state

settings = get_settings()


def _hash_otp(otp: str) -> str:
    return hashlib.sha256(otp.encode("utf-8")).hexdigest()


def reserve_plan_atomically(
    db: Session,
    plan: RecoveryPlan,
    incident: Incident,
    idempotency_key: str,
    actor_id: int,
) -> List[Reservation]:
    """
    Atomically reserves all required allocations for a recovery plan:
    - Enforces idempotency_key (returns existing reservations if already committed).
    - Validates active TechnicalApproval and ProcurementApproval.
    - Validates confirmation expiry and Safe-to-Share constraints inside an exclusive write transaction.
    - Uses conditional UPDATE to guarantee zero negative stock / zero double-booking under concurrency.
    """
    existing = db.query(Reservation).filter(Reservation.idempotency_key == idempotency_key).first()
    if existing:
        return (
            db.query(Reservation)
            .filter(Reservation.plan_id == existing.plan_id, Reservation.status.in_(["ACTIVE", "PRESERVED"]))
            .order_by(Reservation.id.asc())
            .all()
        )

    # Validate approvals exist for THIS plan version
    tech_ok = (
        db.query(TechnicalApproval)
        .filter(
            TechnicalApproval.plan_id == plan.id,
            TechnicalApproval.decision == "APPROVED",
            TechnicalApproval.is_valid.is_(True),
        )
        .first()
    )
    proc_ok = (
        db.query(ProcurementApproval)
        .filter(
            ProcurementApproval.plan_id == plan.id,
            ProcurementApproval.decision == "APPROVED",
            ProcurementApproval.is_valid.is_(True),
        )
        .first()
    )
    if not tech_ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Technical engineering approval is required before reservation")
    if not proc_ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Procurement approval is required before reservation")

    allocations = (
        db.query(RecoveryPlanAllocation)
        .filter(
            RecoveryPlanAllocation.plan_id == plan.id,
            RecoveryPlanAllocation.allocation_status.in_(["PLANNED", "PRESERVED"]),
        )
        .all()
    )
    if not allocations:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Plan has no active allocations to reserve")

    now = datetime.now(timezone.utc)
    buyer_factory = db.query(Factory).filter(Factory.id == incident.factory_id).first()
    dest_label = f"{buyer_factory.name}, {buyer_factory.city}" if buyer_factory else "Requesting Factory"

    created_reservations: List[Reservation] = []

    with atomic_write_session(db):
        for idx, alloc in enumerate(allocations):
            # If allocation was preserved from an earlier plan, keep its existing reservation linked
            if alloc.allocation_status == "PRESERVED" and alloc.preserved_from_plan_id:
                existing_res = (
                    db.query(Reservation)
                    .filter(
                        Reservation.incident_id == incident.id,
                        Reservation.inventory_id == alloc.inventory_id,
                        Reservation.status.in_(["ACTIVE", "PRESERVED"]),
                    )
                    .first()
                )
                if existing_res:
                    existing_res.plan_id = plan.id
                    existing_res.status = "ACTIVE"
                    alloc.allocation_status = "RESERVED"
                    created_reservations.append(existing_res)
                    continue

            # Lock / re-read inventory row
            inv_query = db.query(Inventory).filter(Inventory.id == alloc.inventory_id)
            if db.bind and db.bind.dialect.name != "sqlite":
                inv_query = inv_query.with_for_update()
            inv = inv_query.first()
            if not inv or inv.is_archived:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Inventory {alloc.inventory_id} unavailable")

            # Check confirmation validity
            offer = db.query(SupplierOffer).filter(SupplierOffer.id == alloc.offer_id).first() if alloc.offer_id else None
            exp = offer.confirmation_expires_at if offer else inv.confirmation_expires_at
            if exp and exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if inv.confirmation_status != "CONFIRMED" or (exp is not None and exp <= now):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Stock confirmation expired for inventory {inv.inventory_code}")
            if offer and offer.status != "CONFIRMED":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Supplier offer {offer.id} is no longer confirmed")

            shareable = calculate_safe_to_share(
                inv.physical_qty,
                inv.reserved_qty,
                inv.protected_safety_stock,
                inv.additional_committed_demand,
            )
            if shareable < alloc.allocated_qty:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient shareable stock for {inv.inventory_code}: requested {alloc.allocated_qty}, shareable {shareable}",
                )

            # Conditional atomic update preventing negative shareable stock under concurrent races
            stmt = (
                update(Inventory)
                .where(
                    Inventory.id == inv.id,
                    (Inventory.physical_qty - Inventory.reserved_qty - Inventory.protected_safety_stock - Inventory.additional_committed_demand) >= alloc.allocated_qty,
                )
                .values(reserved_qty=Inventory.reserved_qty + alloc.allocated_qty, version=Inventory.version + 1)
            )
            res_exec = db.execute(stmt)
            if res_exec.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Concurrent reservation conflict on {inv.inventory_code}",
                )

            res_code = f"RES-{incident.incident_code}-{plan.version_number}-{idx + 1}-{secrets.token_hex(2).upper()}"
            item_idem = f"{idempotency_key}:{alloc.inventory_id}:{idx}" if idx > 0 else idempotency_key
            res_obj = Reservation(
                reservation_code=res_code,
                idempotency_key=item_idem,
                incident_id=incident.id,
                plan_id=plan.id,
                inventory_id=inv.id,
                supplier_org_id=alloc.supplier_org_id,
                reserved_qty=alloc.allocated_qty,
                status="ACTIVE",
                expires_at=now + timedelta(hours=4),
            )
            db.add(res_obj)
            db.flush()
            alloc.allocation_status = "RESERVED"

            supplier_org = db.query(Organization).filter(Organization.id == alloc.supplier_org_id).first()
            ord_obj = Order(
                order_code=f"ORD-{incident.incident_code}-{plan.version_number}-{idx + 1}-{secrets.token_hex(2).upper()}",
                incident_id=incident.id,
                plan_id=plan.id,
                reservation_id=res_obj.id,
                buyer_org_id=incident.organization_id,
                supplier_org_id=alloc.supplier_org_id,
                inventory_id=inv.id,
                quantity=alloc.allocated_qty,
                total_amount=round(alloc.allocated_qty * alloc.unit_price + alloc.transport_cost, 2),
                order_type="LENDING" if (supplier_org and supplier_org.org_type == "factory") else "PURCHASE",
                status="CONFIRMED",
            )
            db.add(ord_obj)
            db.flush()

            otp_plain = f"{secrets.randbelow(900000) + 100000}"
            delivery = Delivery(
                delivery_code=f"DEL-{incident.incident_code}-{plan.version_number}-{idx + 1}-{secrets.token_hex(2).upper()}",
                order_id=ord_obj.id,
                incident_id=incident.id,
                pickup_location=f"{supplier_org.name if supplier_org else 'Supplier'} ({inv.warehouse_location})",
                destination_location=dest_label,
                status="CONFIRMED",
                estimated_arrival_minutes=alloc.delivery_minutes,
                otp_hash=_hash_otp(otp_plain),
                otp_demo_hint=otp_plain if settings.DEMO_MODE else None,
                otp_expires_at=now + timedelta(hours=6),
                is_simulated=True,
            )
            db.add(delivery)
            db.flush()
            db.add(
                DeliveryEvent(
                    delivery_id=delivery.id,
                    status="CONFIRMED",
                    notes="Atomic reservation confirmed; simulated dispatch queued",
                    recorded_by=actor_id,
                )
            )
            created_reservations.append(res_obj)

        plan.status = "RESERVED"
        if incident.status in ("PROCUREMENT_APPROVAL", "REAPPROVAL_REQUIRED"):
            transition_incident_state(incident, "RESERVED", actor_id=actor_id, reason=f"Atomic reservation committed for {plan.plan_code}")

        db.add(
            Notification(
                organization_id=incident.organization_id,
                incident_id=incident.id,
                event_type="STOCK_RESERVED",
                severity="SUCCESS",
                title=f"Inventory Atomically Reserved for {incident.incident_code}",
                message=f"Reserved {len(created_reservations)} supply allocations under {plan.plan_code}.",
            )
        )
        record_audit_log(
            db,
            action="ATOMIC_RESERVATION_COMMITTED",
            entity_type="recovery_plan",
            entity_id=plan.id,
            organization_id=incident.organization_id,
            user_id=actor_id,
            details={"plan_code": plan.plan_code, "reservation_count": len(created_reservations)},
        )

    return created_reservations


def release_reservation(db: Session, reservation: Reservation, actor_id: int, reason: str = "Released") -> Reservation:
    if reservation.status in ("RELEASED", "CANCELLED"):
        return reservation
    with atomic_write_session(db):
        inv = db.query(Inventory).filter(Inventory.id == reservation.inventory_id).first()
        if inv:
            inv.reserved_qty = max(0, inv.reserved_qty - reservation.reserved_qty)
            inv.version += 1
        reservation.status = "RELEASED"
        reservation.released_at = datetime.now(timezone.utc)
        record_audit_log(
            db,
            action="RESERVATION_RELEASED",
            entity_type="reservation",
            entity_id=reservation.id,
            organization_id=reservation.supplier_org_id,
            user_id=actor_id,
            details={"reason": reason, "qty": reservation.reserved_qty},
        )
    return reservation
