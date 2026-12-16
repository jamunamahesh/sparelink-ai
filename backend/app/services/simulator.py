from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import Incident, RecoveryPlan
from app.optimization.economic_optimizer import build_candidates_for_incident
from app.optimization.split_sourcing import solve_split_sourcing


def run_what_if_simulation(
    db: Session,
    incident: Incident,
    base_plan: Optional[RecoveryPlan],
    overrides: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Runs the actual Split-Sourcing & Economic Optimization engine under user-defined
    What-If parameters WITHOUT modifying any real database records or reservations.
    """
    req = incident.emergency_request
    hourly_loss = float(overrides.get("hourly_production_loss", incident.hourly_production_loss))
    required_qty = int(overrides.get("required_quantity", req.required_quantity))
    install_minutes = int(overrides.get("installation_duration_minutes", incident.installation_duration_minutes))
    price_multiplier = float(overrides.get("supplier_price_multiplier", 1.0))
    delivery_delta_min = int(overrides.get("delivery_duration_delta_minutes", 0))
    transport_delta = float(overrides.get("transport_cost_delta", 0.0))
    safety_stock_delta = int(overrides.get("protected_safety_stock_delta", 0))
    cancelled_org_ids = set(overrides.get("cancelled_supplier_org_ids", []))
    include_equivalents = bool(overrides.get("include_equivalents", False))

    candidates, _ = build_candidates_for_incident(
        db=db,
        incident=incident,
        include_equivalents=include_equivalents,
        exclude_org_ids=cancelled_org_ids,
    )

    sim_candidates = []
    for c in candidates:
        adj_qty = max(0, c.available_qty - safety_stock_delta)
        if adj_qty <= 0:
            continue
        c.available_qty = adj_qty
        c.unit_price = round(c.unit_price * price_multiplier, 2)
        c.transport_cost = max(0.0, round(c.transport_cost + transport_delta, 2))
        c.delivery_minutes = max(5, c.delivery_minutes + delivery_delta_min)
        sim_candidates.append(c)

    sol = solve_split_sourcing(
        candidates=sim_candidates,
        required_qty=required_qty,
        hourly_downtime_loss=hourly_loss,
        installation_minutes=install_minutes,
        allow_partial=True,
    )

    baseline_loss = round(hourly_loss * incident.traditional_recovery_hours, 2)
    direct_cost = round(sol.procurement_cost + sol.transport_cost + sol.repair_install_cost, 2)
    gross_savings = round(baseline_loss - sol.projected_downtime_loss, 2)
    net_savings = round(gross_savings - direct_cost, 2)

    before = None
    if base_plan:
        before = {
            "plan_code": base_plan.plan_code,
            "total_allocated_qty": base_plan.total_allocated_qty,
            "expected_restart_minutes": base_plan.expected_restart_minutes,
            "direct_cost": round(base_plan.procurement_cost + base_plan.transport_cost + base_plan.repair_install_cost, 2),
            "projected_downtime_loss": base_plan.projected_downtime_loss,
            "total_recovery_cost": base_plan.total_recovery_cost,
            "potential_gross_savings": base_plan.potential_gross_savings,
            "potential_net_savings": base_plan.potential_net_savings,
        }

    return {
        "is_simulation": True,
        "mutates_database": False,
        "scenario_parameters": {
            "hourly_production_loss": hourly_loss,
            "required_quantity": required_qty,
            "installation_duration_minutes": install_minutes,
            "supplier_price_multiplier": price_multiplier,
            "delivery_duration_delta_minutes": delivery_delta_min,
            "transport_cost_delta": transport_delta,
            "protected_safety_stock_delta": safety_stock_delta,
            "cancelled_supplier_org_ids": list(cancelled_org_ids),
        },
        "simulated_plan": {
            "feasible": sol.feasible,
            "solver_used": sol.solver_used,
            "total_allocated_qty": sol.total_allocated_qty,
            "shortage_qty": sol.shortage_qty,
            "sourcing_completion_minutes": sol.sourcing_completion_minutes,
            "expected_restart_minutes": sol.expected_restart_minutes,
            "direct_cost": direct_cost,
            "procurement_cost": sol.procurement_cost,
            "transport_cost": sol.transport_cost,
            "projected_downtime_loss": sol.projected_downtime_loss,
            "total_recovery_cost": sol.total_recovery_cost,
            "baseline_downtime_loss": baseline_loss,
            "potential_gross_savings": gross_savings,
            "potential_net_savings": net_savings,
            "explanation": sol.explanation,
            "allocations": [
                {
                    "supplier_org_id": a.candidate.supplier_org_id,
                    "supplier_name": a.candidate.supplier_name,
                    "allocated_qty": a.allocated_qty,
                    "unit_price": a.candidate.unit_price,
                    "transport_cost": a.candidate.transport_cost,
                    "delivery_minutes": a.candidate.delivery_minutes,
                }
                for a in sol.allocations
            ],
        },
        "before_plan": before,
    }
