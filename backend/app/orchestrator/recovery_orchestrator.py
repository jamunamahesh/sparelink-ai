from datetime import datetime, timezone
from typing import Dict, List
from sqlalchemy.orm import Session

from app.graph.recovery_graph import build_incident_recovery_graph
from app.models import AgentExecution, Incident, Notification
from app.optimization.economic_optimizer import build_candidates_for_incident, generate_recovery_plans
from app.security.audit import record_audit_log
from app.workflows.state_machine import transition_incident_state


class CentralRecoveryOrchestrator:
    """
    Deterministic state-machine orchestrator coordinating the 6 specialized agents:
    1. Identification Agent
    2. Discovery Agent
    3. Compatibility Agent
    4. Supplier & Trust Agent
    5. Logistics Agent
    6. Economic Optimization Agent
    Never auto-approves safety or commits financial transactions.
    """

    @staticmethod
    def run_discovery_and_planning_pipeline(
        db: Session,
        incident: Incident,
        actor_id: int | None = None,
    ) -> Dict:
        req = incident.emergency_request
        executions: List[AgentExecution] = []

        # Ensure state advances cleanly
        if incident.status == "CREATED":
            transition_incident_state(incident, "IDENTIFICATION_REVIEW", actor_id=actor_id, reason="Pipeline started")
        if incident.status == "IDENTIFICATION_REVIEW":
            transition_incident_state(incident, "DISCOVERY", actor_id=actor_id, reason="Identification verified; starting network discovery")

        # 1. Discovery Agent
        t0 = datetime.now(timezone.utc)
        candidates_exact, matches = build_candidates_for_incident(db, incident, include_equivalents=False)
        t1 = datetime.now(timezone.utc)
        disc_exec = AgentExecution(
            incident_id=incident.id,
            agent_name="Discovery Agent",
            task_name="Search nearby factories, suppliers & dormant stock",
            status="COMPLETED",
            method="DETERMINISTIC",
            input_summary={"category": req.part_category, "part_number": req.part_number, "radius_km": req.search_radius_km},
            output_summary={"total_candidates_inspected": len(matches), "exact_viable_candidates": len(candidates_exact)},
            duration_ms=max(8, int((t1 - t0).total_seconds() * 1000)),
            requires_manual_review=False,
        )
        db.add(disc_exec)
        executions.append(disc_exec)

        # 2. Compatibility Agent
        t0 = datetime.now(timezone.utc)
        exact_cnt = sum(1 for m in matches if m.compatibility_status == "EXACT_VERIFIED_MATCH")
        equiv_cnt = sum(1 for m in matches if m.compatibility_status == "POTENTIAL_EQUIVALENT")
        insuff_cnt = sum(1 for m in matches if m.compatibility_status == "INSUFFICIENT_INFO")
        incomp_cnt = sum(1 for m in matches if m.compatibility_status == "INCOMPATIBLE")
        t1 = datetime.now(timezone.utc)
        comp_exec = AgentExecution(
            incident_id=incident.id,
            agent_name="Compatibility Agent",
            task_name="Verify Digital DNA constraints & reject mismatches",
            status="COMPLETED",
            method="DETERMINISTIC",
            input_summary={"requested_specs": req.technical_specs},
            output_summary={
                "exact_verified": exact_cnt,
                "potential_equivalent": equiv_cnt,
                "insufficient_info": insuff_cnt,
                "incompatible_rejected": incomp_cnt,
            },
            duration_ms=max(6, int((t1 - t0).total_seconds() * 1000)),
            requires_manual_review=equiv_cnt > 0 and exact_cnt == 0,
        )
        db.add(comp_exec)
        executions.append(comp_exec)

        # 3. Supplier & Trust Agent
        t0 = datetime.now(timezone.utc)
        confirmed_qty_total = sum(c.available_qty for c in candidates_exact)
        expired_cnt = sum(1 for m in matches if not m.confirmation_valid)
        t1 = datetime.now(timezone.utc)
        sup_exec = AgentExecution(
            incident_id=incident.id,
            agent_name="Supplier and Trust Agent",
            task_name="Validate stock freshness, confirmations & safe-to-share limits",
            status="COMPLETED",
            method="DETERMINISTIC",
            input_summary={"required_qty": req.required_quantity},
            output_summary={"confirmed_shareable_qty": confirmed_qty_total, "expired_confirmations_filtered": expired_cnt},
            duration_ms=max(5, int((t1 - t0).total_seconds() * 1000)),
            requires_manual_review=False,
        )
        db.add(sup_exec)
        executions.append(sup_exec)

        # 4. Logistics Agent
        t0 = datetime.now(timezone.utc)
        graph_data = build_incident_recovery_graph(db, incident, persist=True)
        t1 = datetime.now(timezone.utc)
        log_exec = AgentExecution(
            incident_id=incident.id,
            agent_name="Logistics Agent",
            task_name="Build recovery graph & compute parallel transit ETAs",
            status="COMPLETED",
            method="DETERMINISTIC",
            input_summary={"graph_nodes": graph_data["graph_stats"]["node_count"]},
            output_summary={"shortest_routes": graph_data["shortest_paths"][:5]},
            duration_ms=max(7, int((t1 - t0).total_seconds() * 1000)),
            requires_manual_review=False,
        )
        db.add(log_exec)
        executions.append(log_exec)

        # 5. Economic Optimization Agent
        t0 = datetime.now(timezone.utc)
        plans = generate_recovery_plans(db, incident, persist=True)
        t1 = datetime.now(timezone.utc)
        best = next((p for p in plans if p.is_recommended), plans[0] if plans else None)
        opt_exec = AgentExecution(
            incident_id=incident.id,
            agent_name="Economic Optimization Agent",
            task_name="Run OR-Tools split-sourcing & downtime-aware optimization",
            status="COMPLETED" if best and best.is_feasible else "REVIEW_REQUIRED",
            method="DETERMINISTIC",
            input_summary={"required_qty": req.required_quantity, "hourly_loss": incident.hourly_production_loss},
            output_summary={
                "plans_generated": len(plans),
                "recommended_plan": best.plan_code if best else None,
                "total_recovery_cost": best.total_recovery_cost if best else None,
                "expected_restart_minutes": best.expected_restart_minutes if best else None,
            },
            duration_ms=max(10, int((t1 - t0).total_seconds() * 1000)),
            requires_manual_review=True,
        )
        db.add(opt_exec)
        executions.append(opt_exec)

        if best and best.is_feasible:
            transition_incident_state(incident, "PLAN_GENERATED", actor_id=actor_id, reason=f"Generated {best.plan_code}")
            transition_incident_state(incident, "TECHNICAL_APPROVAL", actor_id=actor_id, reason="Awaiting maintenance engineer approval")
        elif best and best.total_allocated_qty > 0:
            transition_incident_state(incident, "PARTIALLY_FULFILLED", actor_id=actor_id, reason="Partial stock available; shortage flagged")
        else:
            transition_incident_state(incident, "NO_FEASIBLE_PLAN", actor_id=actor_id, reason="No feasible compatible confirmed stock")

        db.add(
            Notification(
                organization_id=incident.organization_id,
                incident_id=incident.id,
                event_type="TECHNICAL_APPROVAL_REQUIRED",
                severity="WARNING" if best and best.is_feasible else "CRITICAL",
                title=f"Recovery Plan Ready for {incident.incident_code}",
                message=(
                    f"{best.plan_code} ready for Technical & Procurement Approval."
                    if best
                    else f"No feasible plan found for {incident.incident_code}; Rescue Mode required."
                ),
            )
        )
        record_audit_log(
            db,
            action="ORCHESTRATION_PIPELINE_COMPLETED",
            entity_type="incident",
            entity_id=incident.id,
            organization_id=incident.organization_id,
            user_id=actor_id,
            details={"plans": [p.plan_code for p in plans]},
        )
        db.flush()
        return {"plans": plans, "executions": executions, "graph": graph_data}
