from datetime import datetime, timezone
import secrets
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    AIExtraction,
    AgentExecution,
    EmergencyRequest,
    Factory,
    Incident,
    Machine,
    MatchResult,
    Notification,
    Organization,
    Part,
    ProductionLine,
    UploadedDocument,
)
from app.orchestrator.recovery_orchestrator import CentralRecoveryOrchestrator
from app.providers.ocr_provider import parse_industrial_text, run_ocr_on_file
from app.schemas import EmergencyRequestCreate
from app.security.audit import record_audit_log
from app.security.auth import CurrentUserContext, get_current_user
from app.security.authz import ensure_any_role
from app.services.zero_match_rescue import build_zero_match_rescue_report
from app.workflows.state_machine import transition_incident_state

router = APIRouter(prefix="/api/requests", tags=["Emergency Requests"])
settings = get_settings()


def resolve_incident(db: Session, ref: str) -> Incident:
    inc = None
    if ref.isdigit():
        inc = db.query(Incident).filter(Incident.id == int(ref)).first()
    if not inc:
        inc = db.query(Incident).filter(Incident.incident_code == ref.upper()).first()
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{ref}' not found")
    return inc


def _serialize_incident(db: Session, inc: Incident) -> dict:
    now = datetime.now(timezone.utc)
    start = inc.breakdown_started_at
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    end = inc.restarted_at or now
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    elapsed_seconds = max(0, int((end - start).total_seconds()))
    elapsed_hours = round(elapsed_seconds / 3600.0, 4)
    current_loss = round(elapsed_hours * inc.hourly_production_loss, 2)
    req = inc.emergency_request
    org = db.query(Organization).filter(Organization.id == inc.organization_id).first()
    fac = db.query(Factory).filter(Factory.id == inc.factory_id).first()
    mach = db.query(Machine).filter(Machine.id == inc.machine_id).first() if inc.machine_id else None

    return {
        "id": inc.id,
        "incident_code": inc.incident_code,
        "title": inc.title,
        "status": inc.status,
        "urgency": inc.urgency,
        "organization_id": inc.organization_id,
        "organization_name": org.name if org else None,
        "factory_id": inc.factory_id,
        "factory_name": fac.name if fac else None,
        "machine_id": inc.machine_id,
        "machine_name": mach.name if mach else None,
        "machine_code": mach.machine_code if mach else None,
        "breakdown_started_at": start.isoformat(),
        "restarted_at": inc.restarted_at.isoformat() if inc.restarted_at else None,
        "elapsed_seconds": elapsed_seconds,
        "elapsed_hours": elapsed_hours,
        "hourly_production_loss": inc.hourly_production_loss,
        "current_downtime_loss": current_loss,
        "traditional_recovery_hours": inc.traditional_recovery_hours,
        "traditional_baseline_loss": round(inc.hourly_production_loss * inc.traditional_recovery_hours, 2),
        "installation_duration_minutes": inc.installation_duration_minutes,
        "active_plan_id": inc.active_plan_id,
        "state_history": inc.state_history,
        "is_synthetic": inc.is_synthetic,
        "request": {
            "part_category": req.part_category,
            "manufacturer": req.manufacturer,
            "model_number": req.model_number,
            "part_number": req.part_number,
            "required_quantity": req.required_quantity,
            "technical_specs": req.technical_specs,
            "operating_requirements": req.operating_requirements,
            "input_notes": req.input_notes,
            "voice_transcript": req.voice_transcript,
            "barcode_value": req.barcode_value,
            "search_radius_km": req.search_radius_km,
        } if req else None,
    }


@router.get("/metadata/assets")
def get_factory_assets(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    factories = db.query(Factory).all()
    machines = db.query(Machine).all()
    lines = db.query(ProductionLine).all()
    return {
        "factories": [{"id": f.id, "name": f.name, "city": f.city, "organization_id": f.organization_id} for f in factories],
        "machines": [{"id": m.id, "factory_id": m.factory_id, "code": m.machine_code, "name": m.name, "hourly_downtime_cost": m.hourly_downtime_cost} for m in machines],
        "production_lines": [{"id": l.id, "factory_id": l.factory_id, "code": l.code, "name": l.name} for l in lines],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_emergency_request(
    payload: EmergencyRequestCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["maintenance_engineer", "procurement_manager", "storekeeper", "admin"])
    factory = (
        db.query(Factory).filter(Factory.id == payload.factory_id).first()
        if payload.factory_id
        else db.query(Factory).filter(Factory.organization_id == ctx.organization_id).first()
    )
    if not factory:
        factory = db.query(Factory).first()

    code = f"SL-{db.query(Incident).count() + 101}"
    now = datetime.now(timezone.utc)
    inc = Incident(
        incident_code=code,
        organization_id=ctx.organization_id or factory.organization_id,
        factory_id=factory.id,
        machine_id=payload.machine_id,
        production_line_id=payload.production_line_id,
        created_by=ctx.id,
        title=payload.title,
        status="CREATED",
        urgency=payload.urgency,
        breakdown_started_at=now,
        hourly_production_loss=payload.hourly_production_loss,
        traditional_recovery_hours=payload.traditional_recovery_hours,
        installation_duration_minutes=payload.installation_duration_minutes,
        state_history=[{"from": None, "to": "CREATED", "actor_id": ctx.id, "reason": "Emergency SOS created", "timestamp": now.isoformat()}],
        is_synthetic=False,
    )
    db.add(inc)
    db.flush()

    part = None
    if payload.part_number:
        part = db.query(Part).filter(Part.part_number.ilike(payload.part_number.strip())).first()

    req = EmergencyRequest(
        incident_id=inc.id,
        requested_part_id=part.id if part else None,
        part_category=payload.part_category.lower(),
        manufacturer=payload.manufacturer,
        model_number=payload.model_number,
        part_number=payload.part_number,
        required_quantity=payload.required_quantity,
        technical_specs=payload.technical_specs,
        operating_requirements=payload.operating_requirements,
        input_notes=payload.input_notes,
        voice_transcript=payload.voice_transcript,
        barcode_value=payload.barcode_value,
        search_radius_km=payload.search_radius_km,
    )
    db.add(req)
    db.add(Notification(
        organization_id=inc.organization_id,
        incident_id=inc.id,
        event_type="SOS_CREATED",
        severity="CRITICAL",
        title=f"Emergency SOS Created: {inc.incident_code}",
        message=inc.title,
    ))
    record_audit_log(db, action="EMERGENCY_SOS_CREATED", entity_type="incident", entity_id=inc.id, organization_id=inc.organization_id, user_id=ctx.id)
    db.commit()
    db.refresh(inc)
    return _serialize_incident(db, inc)


@router.get("")
def list_incidents(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(Incident).order_by(Incident.id.desc())
    if ctx.role != "admin":
        if ctx.user.is_demo:
            query = query.filter((Incident.organization_id == ctx.organization_id) | (Incident.is_synthetic.is_(True)))
        else:
            query = query.filter(Incident.organization_id == ctx.organization_id)
    incidents = query.all()
    return {"items": [_serialize_incident(db, i) for i in incidents]}


@router.get("/{incident_ref}")
def get_incident(incident_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = resolve_incident(db, incident_ref)
    extractions = db.query(AIExtraction).filter(AIExtraction.incident_id == inc.id).order_by(AIExtraction.id.desc()).all()
    data = _serialize_incident(db, inc)
    data["extractions"] = [
        {
            "id": e.id,
            "provider": e.provider,
            "method": e.method,
            "raw_text": e.raw_text,
            "extracted_fields": e.extracted_fields,
            "evidence": e.evidence,
            "uncertainty_flags": e.uncertainty_flags,
            "missing_fields": e.missing_fields,
            "confidence": e.confidence,
            "requires_human_review": e.requires_human_review,
        }
        for e in extractions
    ]
    return data


@router.post("/{incident_ref}/identify")
async def identify_incident_part(
    incident_ref: str,
    notes: Optional[str] = Form(default=None),
    barcode: Optional[str] = Form(default=None),
    voice_transcript: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inc = resolve_incident(db, incident_ref)
    req = inc.emergency_request
    doc_id = None
    ocr_res = None

    hint_text = "\n".join(x for x in [notes, barcode, voice_transcript, req.input_notes if req else None] if x)
    if file and file.filename:
        raw_bytes = await file.read()
        if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 10MB")
        safe_name = f"{inc.incident_code}_{secrets.token_hex(4)}_{file.filename.replace(' ', '_')}"
        dest = settings.upload_path / safe_name
        dest.write_bytes(raw_bytes)
        doc = UploadedDocument(
            organization_id=inc.organization_id,
            incident_id=inc.id,
            uploaded_by=ctx.id,
            filename=file.filename,
            stored_path=str(dest),
            content_type=file.content_type or "application/octet-stream",
            size_bytes=len(raw_bytes),
        )
        db.add(doc)
        db.flush()
        doc_id = doc.id
        ocr_res = run_ocr_on_file(dest, hint_text=hint_text)
    else:
        parsed = parse_industrial_text(hint_text, filename=req.part_number or "")
        ocr_res = {
            "provider": "deterministic_text_parser",
            "method": "DETERMINISTIC",
            "raw_text": hint_text,
            **parsed,
        }

    extraction = AIExtraction(
        incident_id=inc.id,
        document_id=doc_id,
        provider=ocr_res["provider"],
        method=ocr_res["method"],
        raw_text=ocr_res["raw_text"],
        extracted_fields=ocr_res["extracted_fields"],
        evidence=ocr_res["evidence"],
        uncertainty_flags=ocr_res["uncertainty_flags"],
        missing_fields=ocr_res["missing_fields"],
        confidence=ocr_res["confidence"],
        requires_human_review=ocr_res["requires_human_review"],
    )
    db.add(extraction)
    db.add(AgentExecution(
        incident_id=inc.id,
        agent_name="Identification Agent",
        task_name="OCR & Multimodal Spare Part Identification",
        status="REVIEW_REQUIRED" if ocr_res["requires_human_review"] else "COMPLETED",
        method=ocr_res["method"],
        input_summary={"filename": file.filename if file else None, "has_notes": bool(hint_text)},
        output_summary=ocr_res["extracted_fields"],
        duration_ms=18,
        requires_manual_review=ocr_res["requires_human_review"],
    ))

    if inc.status == "CREATED":
        transition_incident_state(inc, "IDENTIFICATION_REVIEW", actor_id=ctx.id, reason="Identification completed")

    db.commit()
    return {
        "extraction_id": extraction.id,
        "provider": extraction.provider,
        "method": extraction.method,
        "raw_text": extraction.raw_text,
        "extracted_fields": extraction.extracted_fields,
        "evidence": extraction.evidence,
        "uncertainty_flags": extraction.uncertainty_flags,
        "missing_fields": extraction.missing_fields,
        "confidence": extraction.confidence,
        "requires_human_review": extraction.requires_human_review,
    }


@router.get("/{incident_ref}/matches")
def get_matches(incident_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = resolve_incident(db, incident_ref)
    matches = db.query(MatchResult).filter(MatchResult.incident_id == inc.id).all()
    if not matches:
        CentralRecoveryOrchestrator.run_discovery_and_planning_pipeline(db, inc, actor_id=ctx.id)
        db.commit()
        matches = db.query(MatchResult).filter(MatchResult.incident_id == inc.id).all()

    items = []
    for m in matches:
        items.append({
            "id": m.id,
            "inventory_id": m.inventory_id,
            "supplier_org_id": m.supplier_org_id,
            "supplier_name": m.supplier_org.name if m.supplier_org else None,
            "org_type": m.supplier_org.org_type if m.supplier_org else None,
            "part_id": m.part_id,
            "part_number": m.part.part_number if m.part else None,
            "part_name": m.part.name if m.part else None,
            "manufacturer": m.part.manufacturer if m.part else None,
            "compatibility_status": m.compatibility_status,
            "semantic_score": m.semantic_score,
            "spec_comparison": m.spec_comparison,
            "rejection_reasons": m.rejection_reasons,
            "missing_specs": m.missing_specs,
            "distance_km": m.distance_km,
            "estimated_delivery_minutes": m.estimated_delivery_minutes,
            # Privacy-preserving: expose only safe-to-share quantity, not private internal safety stock
            "safe_to_share_qty": m.safe_to_share_qty,
            "unit_price": m.inventory.unit_price if m.inventory else None,
            "confirmation_valid": m.confirmation_valid,
            "rescue_category": m.rescue_category,
            "requires_engineering_approval": m.requires_engineering_approval,
        })

    rescue = build_zero_match_rescue_report(db, inc)
    return {"incident_code": inc.incident_code, "matches": items, "zero_match_rescue": rescue}


@router.post("/{incident_ref}/broadcast")
def broadcast_sos(incident_ref: str, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    inc = resolve_incident(db, incident_ref)
    orgs = db.query(Organization).filter(Organization.id != inc.organization_id, Organization.verified.is_(True)).all()
    for org in orgs:
        db.add(Notification(
            organization_id=org.id,
            incident_id=inc.id,
            event_type="SOS_BROADCAST",
            severity="CRITICAL",
            title=f"Emergency SOS Broadcast: {inc.incident_code}",
            message=f"Required: {inc.emergency_request.required_quantity}x {inc.emergency_request.part_number or inc.emergency_request.part_category}",
        ))
    record_audit_log(db, action="SOS_BROADCASTED", entity_type="incident", entity_id=inc.id, organization_id=inc.organization_id, user_id=ctx.id)
    db.commit()
    return {"broadcasted_to": len(orgs), "incident_code": inc.incident_code}
