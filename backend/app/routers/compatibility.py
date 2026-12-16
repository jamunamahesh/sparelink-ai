from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DigitalDNA, Part, PartSpecification
from app.schemas import CompatibilityCompareRequest
from app.security.auth import CurrentUserContext, get_current_user
from app.services.digital_dna import evaluate_compatibility, upsert_part_dna_and_embedding

router = APIRouter(tags=["Compatibility & Digital DNA"])


@router.get("/api/parts")
def list_parts(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    parts = db.query(Part).order_by(Part.id.asc()).all()
    return {
        "items": [
            {
                "id": p.id,
                "part_number": p.part_number,
                "name": p.name,
                "category": p.category,
                "manufacturer": p.manufacturer,
                "model_number": p.model_number,
                "fingerprint_hash": p.digital_dna.fingerprint_hash if p.digital_dna else None,
                "completeness_score": p.digital_dna.completeness_score if p.digital_dna else 0.0,
                "verification_status": p.digital_dna.verification_status if p.digital_dna else "UNVERIFIED",
            }
            for p in parts
        ]
    }


@router.post("/api/parts/{part_id}/dna")
def generate_dna(part_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    part = db.query(Part).filter(Part.id == part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    dna = upsert_part_dna_and_embedding(db, part)
    db.commit()
    return {
        "part_id": part.id,
        "part_number": part.part_number,
        "canonical_json": dna.canonical_json,
        "fingerprint_hash": dna.fingerprint_hash,
        "completeness_score": dna.completeness_score,
        "verification_status": dna.verification_status,
    }


@router.get("/api/parts/{part_id}/dna")
def get_dna(part_id: int, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    part = db.query(Part).filter(Part.id == part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    dna = db.query(DigitalDNA).filter(DigitalDNA.part_id == part.id).first()
    if not dna:
        dna = upsert_part_dna_and_embedding(db, part)
        db.commit()
    return {
        "part_id": part.id,
        "part_number": part.part_number,
        "name": part.name,
        "canonical_json": dna.canonical_json,
        "fingerprint_hash": dna.fingerprint_hash,
        "completeness_score": dna.completeness_score,
        "verification_status": dna.verification_status,
    }


@router.post("/api/compatibility/compare")
def compare_compatibility(
    payload: CompatibilityCompareRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    part = db.query(Part).filter(Part.id == payload.candidate_part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Candidate part not found")
    spec = db.query(PartSpecification).filter(PartSpecification.part_id == part.id).first()
    result = evaluate_compatibility(
        requested_category=payload.requested_category,
        requested_part_number=payload.requested_part_number,
        requested_specs=payload.requested_specs,
        candidate_part=part,
        candidate_spec=spec,
        candidate_dna=part.digital_dna,
    )
    return {"candidate_part_number": part.part_number, **result}
