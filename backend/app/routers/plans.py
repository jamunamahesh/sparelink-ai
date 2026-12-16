from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.graph.domino_analysis import analyze_domino_effect
from app.graph.recovery_graph import build_incident_recovery_graph
from app.models import (
    ProcurementApproval,
    RecoveryPlan,
    RecoveryPlanAllocation,
    RecoveryPlanVersion,
    Reservation,
    TechnicalApproval,
)
from app.orchestrator.recovery_orchestrator import CentralRecoveryOrchestrator
from app.routers.requests import resolve_incident
from app.schemas import SimulationRequest
from app.security.auth import CurrentUserContext, get_current_user
from app.security.authz import ensure_any_role
from app.services.self_healing import trigger_self_healing_replan
from app.services.simulator import run_what_if_simulation

router = APIRouter(tags=["Recovery Planning & Graph"])


def serialize_plan(db: Session, plan: RecoveryPlan) -> dict:
    allocs = db.query(RecoveryPlanAllocation).filter(RecoveryPlanAllocation.plan_id == plan.id).all()
    tech_app = (
        db.query(TechnicalApproval)
        .filter(TechnicalApproval.plan_id == plan.id, TechnicalApproval.is_valid.is_(True))
        .order_by(TechnicalApproval.id.desc())
        .first()
    )
    proc_app = (
        db.query(ProcurementApproval)
        .filter(ProcurementApproval.plan_id == plan.id, ProcurementApproval.is_valid.is_(True))
        .order_by(ProcurementApproval.id.desc())
        .first()
    )
    reservations = db.query(Reservation).filter(Reservation.plan_id == plan.id).all()
    return {
        "id": plan.id,
        "plan_code": plan.plan_code,
        "incident_id": plan.incident_id,
        "version_number": plan.version_number,
        "plan_name": plan.plan_name,
        "strategy_type": plan.strategy_type,
        "status": plan.status,
        "is_recommended": plan.is_recommended,
        "is_feasible": plan.is_feasible,
        "total_allocated_qty": plan.total_allocated_qty,
        "shortage_qty": plan.shortage_qty,
        "sourcing_completion_minutes": plan.sourcing_completion_minutes,
        "installation_minutes": plan.installation_minutes,
        "expected_restart_minutes": plan.expected_restart_minutes,
        "procurement_cost": plan.procurement_cost,
        "transport_cost": plan.transport_cost,
        "repair_install_cost": plan.repair_install_cost,
        "projected_downtime_loss": plan.projected_downtime_loss,
        "total_recovery_cost": plan.total_recovery_cost,
        "baseline_downtime_loss": plan.baseline_downtime_loss,
        "potential_gross_savings": plan.potential_gross_savings,
        "potential_net_savings": plan.potential_net_savings,
        "risk_level": plan.risk_level,
        "risk_details": plan.risk_details,
        "explanation": plan.explanation,
        "selection_reason": plan.selection_reason,
        "replan_reason": plan.replan_reason,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "approvals": {
            "technical_approved": bool(tech_app and tech_app.decision == "APPROVED"),
            "technical_decision": tech_app.decision if tech_app else "PENDING",
            "procurement_approved": bool(proc_app and proc_app.decision == "APPROVED"),
            "procurement_decision": proc_app.decision if proc_app else "PENDING",
        },
        "allocations": [
            {
                "id": a.id,
                "offer_id": a.offer_id,
                "inventory_id": a.inventory_id,
                "supplier_org_id": a.supplier_org_id,
                "supplier_name": a.supplier_org.name if a.supplier_org else None,
                "org_type": a.supplier_org.org_type if a.supplier_org else None,
                "part_number": a.inventory.part.part_number if a.inventory and a.inventory.part else None,
                "allocated_qty": a.allocated_qty,
                "unit_price": a.unit_price,
                "transport_cost": a.transport_cost,
                "delivery_minutes": a.delivery_minutes,
                "allocation_status": a.allocation_status,
                "preserved_from_plan_id": a.preserved_from_plan_id,
            }
            for a in allocs
        ],
        "reservations": [
            {
                "id": r.id,
                "reservation_code": r.reservation_code,
                "supplier_org_id": r.supplier_org_id,
                "supplier_name": r.supplier_org.name if r.supplier_org else None,
                "reserved_qty": r.reserved_qty,
                "status": r.status,
            }
            for r in reservations
        ],
    }


@router.post("/api/requests/{incident_ref}/optimize")
def optimize_incident(
    incident_ref: str,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inc = resolve_incident(db, incident_ref)
    result = CentralRecoveryOrchestrator.run_discovery_and_planning_pipeline(db, inc, actor_id=ctx.id)
    db.commit()
    return {
        "incident_code": inc.incident_code,
        "status": inc.status,
        "plans": [serialize_plan(db, p) for p in result["plans"]],
    }


@router.get("/api/requests/{incident_ref}/plans")
def list_plans(incident_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = resolve_incident(db, incident_ref)
    plans = db.query(RecoveryPlan).filter(RecoveryPlan.incident_id == inc.id).order_by(RecoveryPlan.version_number.desc(), RecoveryPlan.id.desc()).all()
    versions = db.query(RecoveryPlanVersion).filter(RecoveryPlanVersion.incident_id == inc.id).order_by(RecoveryPlanVersion.version_number.desc()).all()
    return {
        "incident_code": inc.incident_code,
        "active_plan_id": inc.active_plan_id,
        "plans": [serialize_plan(db, p) for p in plans],
        "replanning_history": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "trigger_event": v.trigger_event,
                "reason": v.reason,
                "diff_summary": v.diff_summary,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }


@router.get("/api/plans/{plan_id}")
def get_plan(plan_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Recovery plan not found")
    return serialize_plan(db, plan)


@router.post("/api/plans/{plan_id}/select")
def select_plan(
    plan_id: int,
    payload: dict,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["maintenance_engineer", "procurement_manager", "admin"])
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    if not plan.is_feasible:
        raise HTTPException(status_code=400, detail="Cannot select an infeasible or incompatible recovery plan")
    reason = str(payload.get("reason") or "Selected by authorized operator").strip()
    siblings = db.query(RecoveryPlan).filter(RecoveryPlan.incident_id == plan.incident_id).all()
    for s in siblings:
        s.is_recommended = (s.id == plan.id)
    plan.selection_reason = reason
    inc = resolve_incident(db, str(plan.incident_id))
    inc.active_plan_id = plan.id
    db.commit()
    return serialize_plan(db, plan)


@router.post("/api/plans/{plan_id}/replan")
def manual_replan(
    plan_id: int,
    payload: dict,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["maintenance_engineer", "procurement_manager", "supplier", "admin"])
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Recovery plan not found")
    inc = resolve_incident(db, str(plan.incident_id))
    res = trigger_self_healing_replan(
        db=db,
        incident=inc,
        current_plan=plan,
        trigger_event=str(payload.get("trigger_event") or "MANUAL_REPLAN"),
        reason=str(payload.get("reason") or "Operator requested adaptive replanning"),
        failed_offer_id=payload.get("failed_offer_id"),
        failed_supplier_org_id=payload.get("failed_supplier_org_id"),
        actor_id=ctx.id,
        cancellation_elapsed_minutes=payload.get("cancellation_elapsed_minutes"),
    )
    db.commit()
    return {
        "previous_plan_code": res["previous_plan"].plan_code,
        "revised_plan": serialize_plan(db, res["revised_plan"]),
        "diff": res["diff"],
    }


@router.post("/api/plans/{plan_id}/simulate")
def simulate_plan(
    plan_id: int,
    payload: SimulationRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(RecoveryPlan).filter(RecoveryPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Recovery plan not found")
    inc = resolve_incident(db, str(plan.incident_id))
    return run_what_if_simulation(db, inc, plan, payload.model_dump(exclude_none=True))


@router.get("/api/requests/{incident_ref}/graph")
def get_recovery_graph(incident_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = resolve_incident(db, incident_ref)
    graph = build_incident_recovery_graph(db, inc, persist=True)
    domino = analyze_domino_effect(db, inc.machine_id) if inc.machine_id else None
    db.commit()
    return {**graph, "domino_effect": domino}
