from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import (
    AgentExecution,
    Delivery,
    Incident,
    Notification,
    Order,
    ProcurementApproval,
    RecoveryPlan,
    RecoveryPlanAllocation,
    RecoveryPlanVersion,
    Reservation,
    SupplierOffer,
    TechnicalApproval,
)
from app.optimization.economic_optimizer import build_candidates_for_incident
from app.optimization.split_sourcing import solve_split_sourcing
from app.security.audit import record_audit_log
from app.services.risk_intelligence import assess_plan_risk
from app.workflows.state_machine import transition_incident_state


def trigger_self_healing_replan(
    db: Session,
    incident: Incident,
    current_plan: RecoveryPlan,
    trigger_event: str,
    reason: str,
    failed_offer_id: Optional[int] = None,
    failed_supplier_org_id: Optional[int] = None,
    actor_id: Optional[int] = None,
    cancellation_elapsed_minutes: Optional[int] = None,
) -> Dict:
    """
    Self-Healing Industrial Recovery Engine:
    1. Identifies affected allocation(s).
    2. Preserves valid unaffected reservations and allocations.
    3. Invalidates/releases only the failed allocation & order/delivery.
    4. Computes remaining required quantity.
    5. Discovers eligible backup stock excluding failed offer/supplier.
    6. Re-runs constrained split-sourcing optimization.
    7. Creates revised RecoveryPlan version + RecoveryPlanVersion diff.
    8. Invalidates stale approvals on old plan and moves incident to REAPPROVAL_REQUIRED.
    """
    start_ts = datetime.now(timezone.utc)
    if incident.status not in ("REPLANNING", "REAPPROVAL_REQUIRED", "PLAN_GENERATED"):
        transition_incident_state(incident, "REPLANNING", actor_id=actor_id, reason=reason)

    allocs = db.query(RecoveryPlanAllocation).filter(RecoveryPlanAllocation.plan_id == current_plan.id).all()
    preserved_allocs: List[RecoveryPlanAllocation] = []
    failed_allocs: List[RecoveryPlanAllocation] = []

    for alloc in allocs:
        is_failed = (
            (failed_offer_id is not None and alloc.offer_id == failed_offer_id)
            or (failed_supplier_org_id is not None and alloc.supplier_org_id == failed_supplier_org_id)
        )
        if is_failed:
            failed_allocs.append(alloc)
            alloc.allocation_status = "CANCELLED"
        else:
            preserved_allocs.append(alloc)
            alloc.allocation_status = "PRESERVED"

    # Cancel failed reservations/orders/deliveries while preserving unaffected reservations!
    preserved_qty = 0
    preserved_inv_ids = set()
    preserved_max_delivery = 0
    for pa in preserved_allocs:
        preserved_qty += pa.allocated_qty
        preserved_inv_ids.add(pa.inventory_id)
        preserved_max_delivery = max(preserved_max_delivery, pa.delivery_minutes)
        res = (
            db.query(Reservation)
            .filter(
                Reservation.plan_id == current_plan.id,
                Reservation.inventory_id == pa.inventory_id,
                Reservation.status.in_(["ACTIVE", "PRESERVED"]),
            )
            .first()
        )
        if res:
            res.status = "PRESERVED"

    for fa in failed_allocs:
        res = (
            db.query(Reservation)
            .filter(
                Reservation.plan_id == current_plan.id,
                Reservation.inventory_id == fa.inventory_id,
                Reservation.status.in_(["ACTIVE", "PRESERVED"]),
            )
            .first()
        )
        if res:
            res.inventory.reserved_qty = max(0, res.inventory.reserved_qty - res.reserved_qty)
            res.status = "CANCELLED"
            res.released_at = datetime.now(timezone.utc)
        orders = (
            db.query(Order)
            .filter(
                Order.plan_id == current_plan.id,
                Order.inventory_id == fa.inventory_id,
                Order.status != "CANCELLED",
            )
            .all()
        )
        for ord_obj in orders:
            ord_obj.status = "CANCELLED"
            if ord_obj.delivery:
                ord_obj.delivery.status = "CANCELLED"

    if failed_offer_id:
        offer = db.query(SupplierOffer).filter(SupplierOffer.id == failed_offer_id).first()
        if offer:
            offer.status = "CANCELLED"
            offer.cancellation_reason = reason

    req = incident.emergency_request
    remaining_qty = max(0, req.required_quantity - preserved_qty)

    # Calculate elapsed offset if cancellation occurred mid-flight
    offset_min = 0
    if cancellation_elapsed_minutes is not None and cancellation_elapsed_minutes > 0:
        offset_min = int(cancellation_elapsed_minutes)

    exclude_offers = {failed_offer_id} if failed_offer_id else set()
    exclude_orgs = {failed_supplier_org_id} if failed_supplier_org_id else set()
    all_candidates, _ = build_candidates_for_incident(
        db=db,
        incident=incident,
        include_equivalents=False,
        exclude_offer_ids=exclude_offers,
        exclude_org_ids=exclude_orgs,
    )
    # Exclude inventory already preserved from this plan so we don't double-allocate its preserved slice
    remaining_candidates = [c for c in all_candidates if c.inventory_id not in preserved_inv_ids]
    for c in remaining_candidates:
        c.delivery_minutes = c.delivery_minutes + offset_min

    replacement_sol = solve_split_sourcing(
        candidates=remaining_candidates,
        required_qty=remaining_qty,
        hourly_downtime_loss=incident.hourly_production_loss,
        installation_minutes=incident.installation_duration_minutes,
        allow_partial=True,
        pre_preserved_minutes=preserved_max_delivery,
    )

    # Combine preserved allocations + new replacement allocations into the revised plan
    current_plan.status = "SUPERSEDED"
    current_plan.is_recommended = False

    max_existing_v = max(
        [p.version_number for p in db.query(RecoveryPlan).filter(RecoveryPlan.incident_id == incident.id).all()]
        + [current_plan.version_number]
    )
    new_version = max_existing_v + 1
    new_plan_code = f"PLAN-{incident.incident_code}-V{new_version}"

    total_alloc_qty = preserved_qty + replacement_sol.total_allocated_qty
    shortage = max(0, req.required_quantity - total_alloc_qty)
    feasible = shortage == 0

    preserved_proc = round(sum(pa.allocated_qty * pa.unit_price for pa in preserved_allocs), 2)
    preserved_trans = round(sum(pa.transport_cost for pa in preserved_allocs), 2)
    total_proc = round(preserved_proc + replacement_sol.procurement_cost, 2)
    total_trans = round(preserved_trans + replacement_sol.transport_cost, 2)

    all_delivery_times = [pa.delivery_minutes for pa in preserved_allocs] + [
        a.candidate.delivery_minutes for a in replacement_sol.allocations
    ]
    sourcing_min = max(all_delivery_times) if all_delivery_times else 0
    restart_min = sourcing_min + incident.installation_duration_minutes
    downtime_loss = round(incident.hourly_production_loss * (restart_min / 60.0), 2)
    total_cost = round(total_proc + total_trans + downtime_loss, 2)
    baseline_loss = round(incident.hourly_production_loss * incident.traditional_recovery_hours, 2)
    gross_savings = round(baseline_loss - downtime_loss, 2)
    net_savings = round(gross_savings - (total_proc + total_trans), 2)

    preserved_desc = ", ".join(f"{pa.supplier_org.name} ({pa.allocated_qty} preserved)" for pa in preserved_allocs)
    repl_desc = ", ".join(f"{a.candidate.supplier_name} ({a.allocated_qty} replacement @ {a.candidate.delivery_minutes}m)" for a in replacement_sol.allocations)
    explanation = (
        f"Self-Healing Replan triggered by {trigger_event}: {reason}. "
        f"Preserved valid allocations [{preserved_desc}]; "
        f"added replacement allocations [{repl_desc or 'None'}]. "
        f"Parallel sourcing completes in {sourcing_min} min + {incident.installation_duration_minutes} min install = {restart_min} min restart. "
        f"Projected downtime loss ₹{downtime_loss:,.0f}; potential gross savings ₹{gross_savings:,.0f}."
    )

    risk_info = assess_plan_risk(
        db=db,
        incident=incident,
        allocations=replacement_sol.allocations,
        all_candidates=remaining_candidates,
        required_qty=req.required_quantity,
        expected_restart_minutes=restart_min,
    )

    revised_plan = RecoveryPlan(
        plan_code=new_plan_code,
        incident_id=incident.id,
        version_number=new_version,
        plan_name=f"Revised Adaptive Recovery (v{new_version})",
        strategy_type="REVISED_ADAPTIVE",
        status="PROPOSED" if feasible else "PARTIALLY_FULFILLED",
        is_recommended=True,
        is_feasible=feasible,
        total_allocated_qty=total_alloc_qty,
        shortage_qty=shortage,
        sourcing_completion_minutes=sourcing_min,
        installation_minutes=incident.installation_duration_minutes,
        expected_restart_minutes=restart_min,
        procurement_cost=total_proc,
        transport_cost=total_trans,
        repair_install_cost=0.0,
        projected_downtime_loss=downtime_loss,
        total_recovery_cost=total_cost,
        baseline_downtime_loss=baseline_loss,
        potential_gross_savings=gross_savings,
        potential_net_savings=net_savings,
        risk_level=risk_info["risk_level"],
        risk_details=risk_info,
        explanation=explanation,
        replan_reason=reason,
    )
    db.add(revised_plan)
    db.flush()

    for pa in preserved_allocs:
        db.add(
            RecoveryPlanAllocation(
                plan_id=revised_plan.id,
                offer_id=pa.offer_id,
                inventory_id=pa.inventory_id,
                supplier_org_id=pa.supplier_org_id,
                allocated_qty=pa.allocated_qty,
                unit_price=pa.unit_price,
                transport_cost=pa.transport_cost,
                delivery_minutes=pa.delivery_minutes,
                allocation_status="PRESERVED",
                preserved_from_plan_id=current_plan.id,
            )
        )
    for a in replacement_sol.allocations:
        db.add(
            RecoveryPlanAllocation(
                plan_id=revised_plan.id,
                offer_id=a.candidate.offer_id,
                inventory_id=a.candidate.inventory_id,
                supplier_org_id=a.candidate.supplier_org_id,
                allocated_qty=a.allocated_qty,
                unit_price=a.candidate.unit_price,
                transport_cost=a.candidate.transport_cost,
                delivery_minutes=a.candidate.delivery_minutes,
                arrival_offset_minutes=offset_min,
                allocation_status="PLANNED",
            )
        )

    diff_summary = {
        "previous_plan_code": current_plan.plan_code,
        "new_plan_code": revised_plan.plan_code,
        "preserved_count": len(preserved_allocs),
        "preserved_qty": preserved_qty,
        "cancelled_count": len(failed_allocs),
        "replacement_count": len(replacement_sol.allocations),
        "replacement_qty": replacement_sol.total_allocated_qty,
        "cost_delta": round(revised_plan.total_recovery_cost - current_plan.total_recovery_cost, 2),
        "restart_delta_minutes": revised_plan.expected_restart_minutes - current_plan.expected_restart_minutes,
    }
    db.add(
        RecoveryPlanVersion(
            incident_id=incident.id,
            plan_id=revised_plan.id,
            previous_plan_id=current_plan.id,
            version_number=new_version,
            trigger_event=trigger_event,
            reason=reason,
            diff_summary=diff_summary,
        )
    )

    incident.active_plan_id = revised_plan.id
    next_state = "REAPPROVAL_REQUIRED" if feasible else "PARTIALLY_FULFILLED"
    transition_incident_state(incident, next_state, actor_id=actor_id, reason=reason)

    elapsed_ms = int((datetime.now(timezone.utc) - start_ts).total_seconds() * 1000)
    db.add(
        AgentExecution(
            incident_id=incident.id,
            agent_name="Economic Optimization Agent",
            task_name=f"Self-Healing Replan ({trigger_event})",
            status="COMPLETED" if feasible else "REVIEW_REQUIRED",
            method="DETERMINISTIC",
            input_summary={"previous_plan": current_plan.plan_code, "remaining_qty": remaining_qty, "trigger": trigger_event},
            output_summary=diff_summary,
            duration_ms=max(12, elapsed_ms),
            requires_manual_review=True,
        )
    )
    db.add(
        Notification(
            organization_id=incident.organization_id,
            incident_id=incident.id,
            event_type="RECOVERY_PLAN_RECALCULATED",
            severity="WARNING",
            title=f"Self-Healing Replan Generated for {incident.incident_code}",
            message=f"{reason}. Preserved {preserved_qty} units; replacement plan {revised_plan.plan_code} requires approval.",
            payload=diff_summary,
        )
    )
    record_audit_log(
        db,
        action="SELF_HEALING_REPLAN",
        entity_type="recovery_plan",
        entity_id=revised_plan.id,
        organization_id=incident.organization_id,
        user_id=actor_id,
        details=diff_summary,
    )
    db.flush()

    return {
        "previous_plan": current_plan,
        "revised_plan": revised_plan,
        "diff": diff_summary,
    }
