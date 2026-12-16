from datetime import datetime, timezone
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models import Incident, Organization, Reservation


URGENCY_WEIGHTS = {"CRITICAL": 40.0, "HIGH": 28.0, "MEDIUM": 16.0, "LOW": 8.0}


def compute_network_priority_queue(db: Session) -> List[Dict[str, Any]]:
    """
    Network-Wide Emergency Prioritization:
    Ranks competing active incidents transparently using safety-critical urgency,
    operational impact, waiting time, and existing reservations (without prioritizing by company size).
    """
    active_incidents = (
        db.query(Incident)
        .filter(Incident.status.notin_(["RESOLVED", "CANCELLED"]))
        .all()
    )
    now = datetime.now(timezone.utc)
    queue: List[Dict[str, Any]] = []

    for inc in active_incidents:
        started = inc.breakdown_started_at
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        wait_minutes = max(0, int((now - started).total_seconds() // 60))
        urgency_pts = URGENCY_WEIGHTS.get(inc.urgency, 15.0)
        # Capped operational impact points so large companies cannot monopolize every small MSME request
        impact_pts = min(30.0, round(inc.hourly_production_loss / 2500.0, 1))
        wait_pts = min(20.0, round(wait_minutes / 15.0, 1))
        existing_res_count = (
            db.query(Reservation)
            .filter(Reservation.incident_id == inc.id, Reservation.status.in_(["ACTIVE", "PRESERVED"]))
            .count()
        )
        score = round(urgency_pts + impact_pts + wait_pts, 1)
        org = db.query(Organization).filter(Organization.id == inc.organization_id).first()

        queue.append({
            "incident_id": inc.id,
            "incident_code": inc.incident_code,
            "title": inc.title,
            "organization_name": org.name if org else "Factory",
            "status": inc.status,
            "urgency": inc.urgency,
            "required_part": inc.emergency_request.part_number if inc.emergency_request else None,
            "required_qty": inc.emergency_request.required_quantity if inc.emergency_request else 0,
            "waiting_minutes": wait_minutes,
            "hourly_production_loss": inc.hourly_production_loss,
            "protected_reservations_count": existing_res_count,
            "priority_score": score,
            "score_breakdown": {
                "urgency_points": urgency_pts,
                "capped_operational_impact_points": impact_pts,
                "waiting_time_points": wait_pts,
            },
            "requires_admin_review_if_contested": True,
            "is_synthetic": inc.is_synthetic,
        })

    queue.sort(key=lambda x: -x["priority_score"])
    return queue
