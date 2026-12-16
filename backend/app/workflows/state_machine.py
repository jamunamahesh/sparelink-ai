from datetime import datetime, timezone
from typing import Dict, Optional, Set
from fastapi import HTTPException, status

from app.models import Incident

VALID_STATES: Set[str] = {
    "CREATED",
    "IDENTIFICATION_REVIEW",
    "DISCOVERY",
    "SUPPLIER_CONFIRMATION",
    "PLAN_GENERATED",
    "TECHNICAL_APPROVAL",
    "PROCUREMENT_APPROVAL",
    "RESERVED",
    "DISPATCHED",
    "IN_TRANSIT",
    "DELIVERED",
    "INSTALLED",
    "RESOLVED",
    "REPLANNING",
    "REAPPROVAL_REQUIRED",
    "PARTIALLY_FULFILLED",
    "NO_FEASIBLE_PLAN",
    "CANCELLED",
    "EXPIRED",
    "REJECTED",
}

ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    "CREATED": {"IDENTIFICATION_REVIEW", "DISCOVERY", "CANCELLED"},
    "IDENTIFICATION_REVIEW": {"DISCOVERY", "CANCELLED", "REJECTED"},
    "DISCOVERY": {"SUPPLIER_CONFIRMATION", "PLAN_GENERATED", "NO_FEASIBLE_PLAN", "PARTIALLY_FULFILLED", "CANCELLED"},
    "SUPPLIER_CONFIRMATION": {"PLAN_GENERATED", "PARTIALLY_FULFILLED", "NO_FEASIBLE_PLAN", "EXPIRED", "CANCELLED"},
    "PLAN_GENERATED": {"TECHNICAL_APPROVAL", "PROCUREMENT_APPROVAL", "REPLANNING", "NO_FEASIBLE_PLAN", "PARTIALLY_FULFILLED", "CANCELLED"},
    "TECHNICAL_APPROVAL": {"PROCUREMENT_APPROVAL", "REPLANNING", "REJECTED", "CANCELLED"},
    "PROCUREMENT_APPROVAL": {"RESERVED", "REPLANNING", "REJECTED", "CANCELLED"},
    "RESERVED": {"DISPATCHED", "IN_TRANSIT", "REPLANNING", "CANCELLED", "EXPIRED"},
    "DISPATCHED": {"IN_TRANSIT", "DELIVERED", "REPLANNING", "CANCELLED"},
    "IN_TRANSIT": {"DELIVERED", "REPLANNING", "CANCELLED"},
    "DELIVERED": {"INSTALLED", "RESOLVED", "REPLANNING"},
    "INSTALLED": {"RESOLVED"},
    "REPLANNING": {"PLAN_GENERATED", "REAPPROVAL_REQUIRED", "PARTIALLY_FULFILLED", "NO_FEASIBLE_PLAN", "CANCELLED"},
    "REAPPROVAL_REQUIRED": {"TECHNICAL_APPROVAL", "PROCUREMENT_APPROVAL", "RESERVED", "REPLANNING", "REJECTED", "CANCELLED"},
    "PARTIALLY_FULFILLED": {"DISCOVERY", "PLAN_GENERATED", "REPLANNING", "TECHNICAL_APPROVAL", "NO_FEASIBLE_PLAN", "CANCELLED"},
    "NO_FEASIBLE_PLAN": {"DISCOVERY", "REPLANNING", "CANCELLED"},
    "RESOLVED": set(),
    "CANCELLED": set(),
    "EXPIRED": {"DISCOVERY", "REPLANNING"},
    "REJECTED": {"PLAN_GENERATED", "REPLANNING", "CANCELLED"},
}


def transition_incident_state(
    incident: Incident,
    target_state: str,
    actor_id: Optional[int] = None,
    reason: str = "",
) -> None:
    if target_state not in VALID_STATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown incident state '{target_state}'",
        )
    current = incident.status
    if current == target_state:
        return
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if target_state not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid state transition from '{current}' to '{target_state}'",
        )
    history = list(incident.state_history or [])
    history.append(
        {
            "from": current,
            "to": target_state,
            "actor_id": actor_id,
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    incident.status = target_state
    incident.state_history = history
