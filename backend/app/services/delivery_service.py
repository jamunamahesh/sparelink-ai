from datetime import datetime, timezone
import hashlib
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Delivery, DeliveryEvent, Incident, Notification, Order, Reservation
from app.security.audit import record_audit_log
from app.workflows.state_machine import transition_incident_state

ALLOWED_DELIVERY_STATUSES = {
    "CONFIRMED",
    "PREPARING",
    "READY_FOR_PICKUP",
    "PICKED_UP",
    "IN_TRANSIT",
    "DELAYED",
    "DELIVERED",
    "INSTALLATION_PENDING",
    "INSTALLED",
    "PRODUCTION_RESTARTED",
}


def update_delivery_status(
    db: Session,
    delivery: Delivery,
    new_status: str,
    actor_id: int,
    notes: Optional[str] = None,
    delay_reason: Optional[str] = None,
    revised_eta_minutes: Optional[int] = None,
) -> Delivery:
    if new_status not in ALLOWED_DELIVERY_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid delivery status '{new_status}'")

    delivery.status = new_status
    if delay_reason:
        delivery.delay_reason = delay_reason
    if revised_eta_minutes is not None:
        delivery.estimated_arrival_minutes = revised_eta_minutes
    if new_status == "DELIVERED":
        delivery.actual_arrival_at = datetime.now(timezone.utc)

    db.add(
        DeliveryEvent(
            delivery_id=delivery.id,
            status=new_status,
            notes=notes or delay_reason or f"Status updated to {new_status}",
            recorded_by=actor_id,
        )
    )

    incident = db.query(Incident).filter(Incident.id == delivery.incident_id).first()
    if incident:
        if new_status in ("PICKED_UP", "READY_FOR_PICKUP", "PREPARING") and incident.status == "RESERVED":
            transition_incident_state(incident, "DISPATCHED", actor_id=actor_id, reason=f"Delivery {delivery.delivery_code} {new_status}")
        elif new_status == "IN_TRANSIT" and incident.status in ("RESERVED", "DISPATCHED"):
            if incident.status == "RESERVED":
                transition_incident_state(incident, "DISPATCHED", actor_id=actor_id, reason="Dispatched")
            transition_incident_state(incident, "IN_TRANSIT", actor_id=actor_id, reason=f"Delivery {delivery.delivery_code} in transit")
        elif new_status == "DELAYED":
            db.add(
                Notification(
                    organization_id=incident.organization_id,
                    incident_id=incident.id,
                    event_type="DELIVERY_DELAYED",
                    severity="WARNING",
                    title=f"Delivery Delayed: {delivery.delivery_code}",
                    message=delay_reason or "Shipment reported delayed.",
                )
            )
        elif new_status == "DELIVERED":
            # Check if all active deliveries for this incident are delivered
            active_deliveries = (
                db.query(Delivery)
                .filter(Delivery.incident_id == incident.id, Delivery.status != "CANCELLED")
                .all()
            )
            if active_deliveries and all(d.status in ("DELIVERED", "INSTALLATION_PENDING", "INSTALLED", "PRODUCTION_RESTARTED") for d in active_deliveries):
                if incident.status == "RESERVED":
                    transition_incident_state(incident, "DISPATCHED", actor_id=actor_id, reason="Parallel deliveries dispatched")
                if incident.status == "DISPATCHED":
                    transition_incident_state(incident, "IN_TRANSIT", actor_id=actor_id, reason="Parallel deliveries in transit")
                if incident.status == "IN_TRANSIT":
                    transition_incident_state(incident, "DELIVERED", actor_id=actor_id, reason="All active deliveries arrived")
            db.add(
                Notification(
                    organization_id=incident.organization_id,
                    incident_id=incident.id,
                    event_type="DELIVERY_COMPLETED",
                    severity="INFO",
                    title=f"Delivery Completed: {delivery.delivery_code}",
                    message="Component delivered. Delivery completion does not restart production until verified installation.",
                )
            )

    record_audit_log(
        db,
        action="DELIVERY_STATUS_UPDATED",
        entity_type="delivery",
        entity_id=delivery.id,
        organization_id=incident.organization_id if incident else None,
        user_id=actor_id,
        details={"status": new_status, "delay_reason": delay_reason},
    )
    db.commit()
    db.refresh(delivery)
    return delivery


def verify_delivery_otp(db: Session, delivery: Delivery, otp_code: str, actor_id: int) -> Delivery:
    now = datetime.now(timezone.utc)
    if delivery.otp_verified:
        return delivery
    if delivery.otp_attempts >= 5:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Maximum OTP verification attempts exceeded")
    exp = delivery.otp_expires_at
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp and exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Handover OTP has expired")

    delivery.otp_attempts += 1
    candidate_hash = hashlib.sha256(otp_code.strip().encode("utf-8")).hexdigest()
    if candidate_hash != delivery.otp_hash:
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid OTP code (attempt {delivery.otp_attempts}/5)")

    delivery.otp_verified = True
    delivery.status = "DELIVERED"
    delivery.actual_arrival_at = now
    db.add(DeliveryEvent(delivery_id=delivery.id, status="DELIVERED", notes="Handover verified via OTP", recorded_by=actor_id))

    incident = db.query(Incident).filter(Incident.id == delivery.incident_id).first()
    if incident:
        active_deliveries = (
            db.query(Delivery)
            .filter(Delivery.incident_id == incident.id, Delivery.status != "CANCELLED")
            .all()
        )
        if active_deliveries and all(d.status in ("DELIVERED", "INSTALLATION_PENDING", "INSTALLED", "PRODUCTION_RESTARTED") for d in active_deliveries):
            if incident.status == "RESERVED":
                transition_incident_state(incident, "DISPATCHED", actor_id=actor_id, reason="Dispatched")
            if incident.status == "DISPATCHED":
                transition_incident_state(incident, "IN_TRANSIT", actor_id=actor_id, reason="In transit")
            if incident.status == "IN_TRANSIT":
                transition_incident_state(incident, "DELIVERED", actor_id=actor_id, reason="OTP handover verified")
        db.add(
            Notification(
                organization_id=incident.organization_id,
                incident_id=incident.id,
                event_type="OTP_VERIFICATION",
                severity="SUCCESS",
                title=f"OTP Verified for {delivery.delivery_code}",
                message="Delivery handover confirmed with secure OTP.",
            )
        )
    db.commit()
    db.refresh(delivery)
    return delivery


def confirm_production_restart(db: Session, incident: Incident, actor_id: int, notes: str = "") -> Incident:
    """Stops the persisted downtime timer ONLY upon authorized installation & restart confirmation."""
    if incident.status == "RESOLVED":
        return incident
    if incident.status in ("RESERVED", "DISPATCHED", "IN_TRANSIT"):
        # Advance cleanly if engineer confirms physical handover & installation in one step
        for step in ("DISPATCHED", "IN_TRANSIT", "DELIVERED"):
            if incident.status in ("RESERVED", "DISPATCHED", "IN_TRANSIT"):
                try:
                    transition_incident_state(incident, step, actor_id=actor_id, reason="Confirmed receipt during installation")
                except HTTPException:
                    pass

    if incident.status == "DELIVERED":
        transition_incident_state(incident, "INSTALLED", actor_id=actor_id, reason=notes or "Component installed")
    if incident.status == "INSTALLED":
        transition_incident_state(incident, "RESOLVED", actor_id=actor_id, reason=notes or "Production restarted and verified")

    incident.restarted_at = datetime.now(timezone.utc)
    deliveries = db.query(Delivery).filter(Delivery.incident_id == incident.id, Delivery.status != "CANCELLED").all()
    for d in deliveries:
        d.status = "PRODUCTION_RESTARTED"
        db.add(DeliveryEvent(delivery_id=d.id, status="PRODUCTION_RESTARTED", notes=notes or "Production restarted", recorded_by=actor_id))

    orders = db.query(Order).filter(Order.incident_id == incident.id, Order.status != "CANCELLED").all()
    for o in orders:
        o.status = "COMPLETED"

    reservations = db.query(Reservation).filter(Reservation.incident_id == incident.id, Reservation.status.in_(["ACTIVE", "PRESERVED"])).all()
    for r in reservations:
        r.status = "FULFILLED"

    db.add(
        Notification(
            organization_id=incident.organization_id,
            incident_id=incident.id,
            event_type="PRODUCTION_RESTARTED",
            severity="SUCCESS",
            title=f"Production Restarted — {incident.incident_code} Resolved",
            message="Authorized engineer confirmed installation and machinery restart. Downtime clock stopped.",
        )
    )
    record_audit_log(
        db,
        action="PRODUCTION_RESTART_CONFIRMED",
        entity_type="incident",
        entity_id=incident.id,
        organization_id=incident.organization_id,
        user_id=actor_id,
        details={"restarted_at": incident.restarted_at.isoformat(), "notes": notes},
    )
    db.commit()
    db.refresh(incident)
    return incident
