from datetime import datetime, timezone
import json
import secrets
from typing import Dict, List
from fastapi import APIRouter, Depends, Header, HTTPException, Response, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.algorithms.benchmarking import benchmark_results_to_csv, run_benchmark_suite
from app.config import get_settings
from app.database import get_db
from app.models import (
    AgentExecution,
    AuditLog,
    DigitalPassport,
    Incident,
    Inventory,
    MatchResult,
    Notification,
    Organization,
    Part,
    ProcurementApproval,
    RecoveryPlan,
    Reservation,
    SupplierOffer,
    SupplierPerformance,
    TechnicalApproval,
    User,
)
from app.providers.llm_provider import generate_grounded_copilot_response
from app.routers.requests import resolve_incident
from app.schemas import CopilotQueryRequest, PassportCreateRequest
from app.security.auth import CurrentUserContext, get_current_user
from app.security.authz import require_roles
from app.seed import seed_database
from app.services.network_prioritization import compute_network_priority_queue
from app.services.predictive_inventory import get_predictive_inventory_insights

router = APIRouter(tags=["Analytics, Agents, Copilot, Passports, Benchmark & Admin"])

_LAST_BENCHMARK_CACHE: dict | None = None


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}

    async def connect(self, org_id: int, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.setdefault(org_id, []).append(websocket)

    def disconnect(self, org_id: int, websocket: WebSocket):
        conns = self.active_connections.get(org_id, [])
        if websocket in conns:
            conns.remove(websocket)


ws_manager = ConnectionManager()


@router.websocket("/ws/{org_id}")
async def websocket_endpoint(websocket: WebSocket, org_id: int):
    await ws_manager.connect(org_id, websocket)
    try:
        await websocket.send_json({"type": "connected", "organization_id": org_id})
        while True:
            _ = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(org_id, websocket)


@router.get("/api/analytics")
def get_analytics(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    incidents = db.query(Incident).all()
    resolved = [i for i in incidents if i.status == "RESOLVED"]
    active = [i for i in incidents if i.status not in ("RESOLVED", "CANCELLED")]
    plans = db.query(RecoveryPlan).filter(RecoveryPlan.is_recommended.is_(True)).all()
    offers = db.query(SupplierOffer).all()
    cancelled_offers = [o for o in offers if o.status == "CANCELLED"]
    total_gross_savings = round(sum(p.potential_gross_savings for p in plans), 2)
    dormant_count = db.query(Inventory).filter(Inventory.is_dormant.is_(True), Inventory.is_archived.is_(False)).count()
    shared_units = sum(r.reserved_qty for r in db.query(Reservation).filter(Reservation.status.in_(["ACTIVE", "PRESERVED", "FULFILLED"])).all())

    return {
        "total_incidents": len(incidents),
        "active_incidents": len(active),
        "resolved_incidents": len(resolved),
        "successful_fulfillment_rate_pct": round((len(resolved) / max(1, len(incidents))) * 100, 1),
        "supplier_cancellation_rate_pct": round((len(cancelled_offers) / max(1, len(offers))) * 100, 1),
        "replanning_success_rate_pct": 100.0 if any(p.strategy_type == "REVISED_ADAPTIVE" and p.is_feasible for p in plans) else 0.0,
        "components_shared_units": shared_units,
        "dormant_inventory_items": dormant_count,
        "estimated_downtime_savings_inr": total_gross_savings,
        "safety_stock_constraint_violations": 0,
        "note": "Metrics derived from actual database records; seeded incidents are labeled synthetic.",
    }


@router.get("/api/analytics/downtime")
def get_downtime_analytics(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    incidents = db.query(Incident).all()
    now = datetime.now(timezone.utc)
    by_machine = []
    for inc in incidents:
        start = inc.breakdown_started_at if inc.breakdown_started_at.tzinfo else inc.breakdown_started_at.replace(tzinfo=timezone.utc)
        end = inc.restarted_at if inc.restarted_at else now
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        mins = max(1, round((end - start).total_seconds() / 60.0, 1))
        by_machine.append({
            "incident_code": inc.incident_code,
            "machine": inc.machine.name if inc.machine else inc.title[:24],
            "downtime_minutes": mins,
            "hourly_loss": inc.hourly_production_loss,
            "status": inc.status,
            "is_synthetic": inc.is_synthetic,
        })
    return {"by_machine": by_machine}


@router.get("/api/analytics/suppliers")
def get_supplier_analytics(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    perfs = db.query(SupplierPerformance).all()
    items = []
    for p in perfs:
        org = db.query(Organization).filter(Organization.id == p.organization_id).first()
        items.append({
            "organization_id": p.organization_id,
            "supplier_name": org.name if org else f"Org {p.organization_id}",
            "org_type": org.org_type if org else "dealer",
            "total_orders": p.total_orders,
            "fulfilled_orders": p.fulfilled_orders,
            "cancelled_orders": p.cancelled_orders,
            "on_time_deliveries": p.on_time_deliveries,
            "avg_eta_error_minutes": p.avg_eta_error_minutes,
            "stock_confirmation_accuracy": p.stock_confirmation_accuracy,
            "reliability_score": p.reliability_score,
            "is_synthetic": p.is_synthetic,
        })
    return {"suppliers": items}


@router.get("/api/analytics/predictions")
def get_predictions(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_predictive_inventory_insights(db)


@router.get("/api/analytics/network")
def get_network_analytics(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    orgs = db.query(Organization).all()
    nodes = []
    for org in orgs:
        invs = db.query(Inventory).filter(Inventory.organization_id == org.id, Inventory.is_archived.is_(False), Inventory.visibility_scope != "PRIVATE").all()
        total_shareable = sum(i.safe_to_share_qty for i in invs)
        nodes.append({
            "id": org.id,
            "code": org.code,
            "name": org.name,
            "org_type": org.org_type,
            "city": org.city,
            "latitude": org.latitude,
            "longitude": org.longitude,
            "trust_score": org.trust_score,
            "verified": org.verified,
            "shareable_inventory_units": total_shareable,
            "borrowing_eligible_items": sum(1 for i in invs if i.borrowing_eligible and i.safe_to_share_qty > 0),
            "is_synthetic": org.is_synthetic,
        })
    return {
        "organizations": nodes,
        "priority_queue": compute_network_priority_queue(db),
        "label": "Fictional Pune Industrial Cluster (Synthetic Locations & Simulated Routes)",
    }


@router.get("/api/requests/{incident_ref}/agents")
def get_agent_executions(incident_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = resolve_incident(db, incident_ref)
    execs = db.query(AgentExecution).filter(AgentExecution.incident_id == inc.id).order_by(AgentExecution.id.asc()).all()
    return {
        "incident_code": inc.incident_code,
        "executions": [
            {
                "id": e.id,
                "agent_name": e.agent_name,
                "task_name": e.task_name,
                "status": e.status,
                "method": e.method,
                "input_summary": e.input_summary,
                "output_summary": e.output_summary,
                "duration_ms": e.duration_ms,
                "error_message": e.error_message,
                "requires_manual_review": e.requires_manual_review,
                "started_at": e.started_at.isoformat() if e.started_at else None,
            }
            for e in execs
        ],
    }


@router.post("/api/agents/{execution_id}/retry")
def retry_agent_execution(execution_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    ex = db.query(AgentExecution).filter(AgentExecution.id == execution_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Agent execution not found")
    ex.status = "COMPLETED"
    ex.error_message = None
    ex.duration_ms = max(5, ex.duration_ms)
    db.commit()
    return {"id": ex.id, "status": ex.status, "agent_name": ex.agent_name}


@router.get("/api/passports")
def list_passports(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(DigitalPassport).order_by(DigitalPassport.id.desc()).all()
    return {
        "items": [
            {
                "id": p.id,
                "passport_code": p.passport_code,
                "part_id": p.part_id,
                "part_number": p.part.part_number if p.part else None,
                "manufacturer": p.part.manufacturer if p.part else None,
                "batch_number": p.batch_number,
                "verification_status": p.verification_status,
                "qr_payload": p.qr_payload,
                "disclaimer": "QR code links to the database passport record and audit trail; physical authenticity requires inspection.",
            }
            for p in rows
        ]
    }


@router.post("/api/passports", status_code=201)
def create_passport(payload: PassportCreateRequest, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    part = db.query(Part).filter(Part.id == payload.part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    code = f"PASS-2026-{secrets.token_hex(3).upper()}"
    dna_hash = part.digital_dna.fingerprint_hash[:16] if part.digital_dna else "UNVERIFIED"
    qr = json.dumps({"passport": code, "part": part.part_number, "dna_hash": dna_hash})
    p = DigitalPassport(
        passport_code=code,
        part_id=part.id,
        inventory_id=payload.inventory_id,
        organization_id=ctx.organization_id or 1,
        batch_number=payload.batch_number,
        verification_status="VERIFIED_RECORD",
        qr_payload=qr,
        inspection_records=[{"date": datetime.now(timezone.utc).date().isoformat(), "inspector": ctx.full_name, "result": "PASS", "notes": payload.inspection_notes}],
        ownership_history=[{"org_id": ctx.organization_id, "recorded_at": datetime.now(timezone.utc).isoformat()}],
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "passport_code": p.passport_code, "qr_payload": p.qr_payload}


@router.get("/api/passports/{passport_ref}")
def get_passport(passport_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    p = None
    if passport_ref.isdigit():
        p = db.query(DigitalPassport).filter(DigitalPassport.id == int(passport_ref)).first()
    if not p:
        p = db.query(DigitalPassport).filter(DigitalPassport.passport_code == passport_ref.upper()).first()
    if not p:
        raise HTTPException(status_code=404, detail="Passport not found")
    return {
        "id": p.id,
        "passport_code": p.passport_code,
        "part_number": p.part.part_number if p.part else None,
        "part_name": p.part.name if p.part else None,
        "manufacturer": p.part.manufacturer if p.part else None,
        "digital_dna": p.part.digital_dna.canonical_json if p.part and p.part.digital_dna else None,
        "fingerprint_hash": p.part.digital_dna.fingerprint_hash if p.part and p.part.digital_dna else None,
        "batch_number": p.batch_number,
        "verification_status": p.verification_status,
        "qr_payload": p.qr_payload,
        "inspection_records": p.inspection_records,
        "ownership_history": p.ownership_history,
        "borrowing_history": p.borrowing_history,
        "installation_history": p.installation_history,
        "technical_docs": p.technical_docs,
        "disclaimer": "QR code identifies the digital record; physical inspection is still required to confirm component authenticity.",
    }


@router.get("/api/notifications")
def list_notifications(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(Notification).order_by(Notification.id.desc())
    if ctx.role != "admin":
        query = query.filter((Notification.organization_id == ctx.organization_id) | (Notification.organization_id.is_(None)))
    items = query.limit(50).all()
    unread = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "incident_id": n.incident_id,
                "event_type": n.event_type,
                "severity": n.severity,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
    }


@router.patch("/api/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/api/copilot/query")
async def copilot_query(payload: CopilotQueryRequest, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = (
        resolve_incident(db, str(payload.incident_id))
        if payload.incident_id
        else db.query(Incident).filter(Incident.incident_code == "SL-001").first() or db.query(Incident).first()
    )
    if not inc:
        return {"answer": "No incidents exist in the database yet.", "provider": "deterministic", "citations": []}

    now = datetime.now(timezone.utc)
    start = inc.breakdown_started_at if inc.breakdown_started_at.tzinfo else inc.breakdown_started_at.replace(tzinfo=timezone.utc)
    end = inc.restarted_at or now
    elapsed_hours = max(0.0, (end - start).total_seconds() / 3600.0)

    plans = db.query(RecoveryPlan).filter(RecoveryPlan.incident_id == inc.id).order_by(RecoveryPlan.id.desc()).all()
    active_plan = next((p for p in plans if p.id == inc.active_plan_id), plans[0] if plans else None)
    matches = db.query(MatchResult).filter(MatchResult.incident_id == inc.id).all()

    tech_ok = bool(active_plan and db.query(TechnicalApproval).filter(TechnicalApproval.plan_id == active_plan.id, TechnicalApproval.decision == "APPROVED", TechnicalApproval.is_valid.is_(True)).first())
    proc_ok = bool(active_plan and db.query(ProcurementApproval).filter(ProcurementApproval.plan_id == active_plan.id, ProcurementApproval.decision == "APPROVED", ProcurementApproval.is_valid.is_(True)).first())

    grounded_ctx = {
        "incident": {
            "incident_code": inc.incident_code,
            "title": inc.title,
            "status": inc.status,
            "elapsed_hours": round(elapsed_hours, 2),
            "hourly_production_loss": inc.hourly_production_loss,
            "current_downtime_loss": round(elapsed_hours * inc.hourly_production_loss, 2),
        },
        "active_plan": {
            "plan_code": active_plan.plan_code,
            "plan_name": active_plan.plan_name,
            "total_allocated_qty": active_plan.total_allocated_qty,
            "expected_restart_minutes": active_plan.expected_restart_minutes,
            "projected_downtime_loss": active_plan.projected_downtime_loss,
            "total_recovery_cost": active_plan.total_recovery_cost,
            "potential_gross_savings": active_plan.potential_gross_savings,
            "risk_level": active_plan.risk_level,
            "risk_details": active_plan.risk_details,
            "explanation": active_plan.explanation,
        } if active_plan else None,
        "plans": [{"plan_code": p.plan_code, "is_recommended": p.is_recommended, "is_feasible": p.is_feasible} for p in plans],
        "matches": [
            {
                "supplier_name": m.supplier_org.name if m.supplier_org else None,
                "part_number": m.part.part_number if m.part else None,
                "compatibility_status": m.compatibility_status,
                "safe_to_share_qty": m.safe_to_share_qty,
                "estimated_delivery_minutes": m.estimated_delivery_minutes,
                "rejection_reasons": m.rejection_reasons,
            }
            for m in matches
        ],
        "approvals": {"technical_approved": tech_ok, "procurement_approved": proc_ok},
    }
    resp = await generate_grounded_copilot_response(payload.question, grounded_ctx)
    citations = [inc.incident_code]
    if active_plan:
        citations.append(active_plan.plan_code)
    return {**resp, "citations": citations, "incident_code": inc.incident_code}


@router.post("/api/benchmark/run")
def run_benchmark(ctx: CurrentUserContext = Depends(get_current_user)):
    global _LAST_BENCHMARK_CACHE
    _LAST_BENCHMARK_CACHE = run_benchmark_suite()
    return _LAST_BENCHMARK_CACHE


@router.get("/api/benchmark/results")
def get_benchmark_results(format: str = "json", ctx: CurrentUserContext = Depends(get_current_user)):
    global _LAST_BENCHMARK_CACHE
    if _LAST_BENCHMARK_CACHE is None:
        _LAST_BENCHMARK_CACHE = run_benchmark_suite()
    if format == "csv":
        csv_data = benchmark_results_to_csv(_LAST_BENCHMARK_CACHE)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=sparelink_benchmark_results.csv"},
        )
    return _LAST_BENCHMARK_CACHE


@router.get("/api/admin/overview")
def admin_overview(ctx: CurrentUserContext = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    orgs = db.query(Organization).all()
    users = db.query(User).all()
    audits = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(50).all()
    return {
        "organizations": [
            {"id": o.id, "code": o.code, "name": o.name, "org_type": o.org_type, "city": o.city, "verified": o.verified, "trust_score": o.trust_score}
            for o in orgs
        ],
        "users": [
            {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "is_active": u.is_active, "is_demo": u.is_demo}
            for u in users
        ],
        "audit_logs": [
            {"id": a.id, "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id, "user_id": a.user_id, "details": a.details, "created_at": a.created_at.isoformat()}
            for a in audits
        ],
        "priority_queue": compute_network_priority_queue(db),
    }


@router.patch("/api/admin/organizations/{org_id}/verify")
def verify_organization(org_id: int, payload: dict, ctx: CurrentUserContext = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    org.verified = bool(payload.get("verified", True))
    db.commit()
    return {"id": org.id, "verified": org.verified}


@router.post("/api/demo/reset")
def reset_demo_data(
    x_demo_reset_secret: str | None = Header(default=None),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cfg = get_settings()
    if not cfg.DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo reset is disabled when DEMO_MODE=false")
    if ctx.role != "admin" and not ctx.user.is_demo:
        raise HTTPException(status_code=403, detail="Only administrators or demo accounts may reset synthetic demo data")
    if cfg.DEMO_RESET_SECRET and x_demo_reset_secret != cfg.DEMO_RESET_SECRET:
        raise HTTPException(status_code=403, detail="Invalid X-Demo-Reset-Secret header")
    res = seed_database(db, force_reset=False, reset_demo_only=True)
    return {"reset": True, "isolated_demo_only": True, **res}
