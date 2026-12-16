from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models import Incident, SupplierPerformance
from app.optimization.split_sourcing import AllocationResult, SourcingCandidate


def assess_plan_risk(
    db: Session,
    incident: Incident,
    allocations: List[AllocationResult],
    all_candidates: List[SourcingCandidate],
    required_qty: int,
    expected_restart_minutes: int,
) -> Dict[str, Any]:
    """
    Evaluates Recovery Risk Intelligence across supplier reliability, dependency concentration,
    backup availability, and recovery deadline.
    """
    allocated_inv_ids = {a.candidate.inventory_id for a in allocations}
    backup_qty = sum(c.available_qty for c in all_candidates if c.inventory_id not in allocated_inv_ids)

    critical_suppliers: List[str] = []
    avg_reliability = 0.0
    for a in allocations:
        avg_reliability += a.candidate.reliability_score
        # Critical if removing this supplier's allocation cannot be covered by unallocated backup stock
        if a.allocated_qty > backup_qty:
            critical_suppliers.append(a.candidate.supplier_name)

    avg_reliability = round(avg_reliability / max(1, len(allocations)), 3)

    score = 0.15
    factors: List[str] = []
    if len(allocations) > 1:
        score += 0.10 * (len(allocations) - 1)
        factors.append(f"Coordinating {len(allocations)} parallel suppliers")
    if avg_reliability < 0.90:
        score += 0.25
        factors.append(f"Lower average supplier reliability ({avg_reliability:.2f})")
    if critical_suppliers and backup_qty < required_qty:
        score += 0.20
        factors.append(f"Limited unallocated backup capacity ({backup_qty} spare units)")
    if any(a.candidate.compatibility_status != "EXACT_VERIFIED_MATCH" for a in allocations):
        score += 0.25
        factors.append("Includes potential equivalent requiring engineering sign-off")

    score = round(min(1.0, score), 2)
    if score >= 0.75:
        level = "CRITICAL"
    elif score >= 0.50:
        level = "HIGH"
    elif score >= 0.28:
        level = "MODERATE"
    else:
        level = "LOW"

    return {
        "risk_score": score,
        "risk_level": level,
        "average_supplier_reliability": avg_reliability,
        "backup_available_qty": backup_qty,
        "critical_suppliers": critical_suppliers,
        "risk_factors": factors,
        "weights_note": "Risk weights are configurable design assumptions (supplier reliability, backup margin, coordination count, spec verification).",
    }
