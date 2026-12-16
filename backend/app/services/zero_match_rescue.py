from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models import Incident, MatchResult, Organization


def build_zero_match_rescue_report(db: Session, incident: Incident) -> Dict[str, Any]:
    """
    Zero-Match Rescue Mode:
    Classifies candidates and fallback pathways when exact nearby stock is unavailable:
    - VERIFIED_FEASIBLE
    - ALTERNATIVES_REQUIRING_ENGINEERING_REVIEW
    - INSUFFICIENT_INFORMATION
    - REPAIR_OR_MANUFACTURING_WORKSHOPS
    - ESCALATE_MANUAL_SOURCING
    Never recommends an unverified substitution as safe.
    """
    matches = db.query(MatchResult).filter(MatchResult.incident_id == incident.id).all()
    verified_feasible: List[Dict[str, Any]] = []
    needs_review: List[Dict[str, Any]] = []
    insufficient_info: List[Dict[str, Any]] = []

    for m in matches:
        entry = {
            "match_id": m.id,
            "supplier_name": m.supplier_org.name if m.supplier_org else "Unknown",
            "org_type": m.supplier_org.org_type if m.supplier_org else "unknown",
            "part_number": m.part.part_number if m.part else "",
            "safe_to_share_qty": m.safe_to_share_qty,
            "distance_km": m.distance_km,
            "delivery_minutes": m.estimated_delivery_minutes,
            "confirmation_valid": m.confirmation_valid,
            "reasons": m.rejection_reasons,
            "missing_specs": m.missing_specs,
        }
        if m.compatibility_status == "EXACT_VERIFIED_MATCH" and m.safe_to_share_qty > 0 and m.confirmation_valid:
            verified_feasible.append(entry)
        elif m.compatibility_status == "POTENTIAL_EQUIVALENT" and m.safe_to_share_qty > 0:
            needs_review.append(entry)
        elif m.compatibility_status == "INSUFFICIENT_INFO":
            insufficient_info.append(entry)

    workshops = (
        db.query(Organization)
        .filter(Organization.org_type == "workshop", Organization.verified.is_(True))
        .all()
    )
    workshop_options = [
        {
            "organization_id": w.id,
            "name": w.name,
            "city": w.city,
            "capability": "Authorized component repair / precision machining",
            "requires_engineering_review": True,
        }
        for w in workshops
    ]

    overall_status = (
        "VERIFIED_FEASIBLE_AVAILABLE"
        if verified_feasible
        else "ENGINEERING_REVIEW_OPTIONS"
        if (needs_review or workshop_options)
        else "INSUFFICIENT_INFORMATION"
        if insufficient_info
        else "NO_FEASIBLE_RECOVERY_OPTION"
    )

    return {
        "incident_code": incident.incident_code,
        "overall_status": overall_status,
        "verified_feasible_alternatives": verified_feasible,
        "alternatives_requiring_engineering_review": needs_review,
        "insufficient_information_candidates": insufficient_info,
        "repair_and_manufacturing_workshops": workshop_options,
        "escalation_recommended": not bool(verified_feasible),
        "safety_notice": "Unverified substitutions and workshop repairs require explicit Maintenance Engineer approval before execution.",
    }
