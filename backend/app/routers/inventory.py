from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Inventory, InventoryImport, Organization, Part, PartSpecification, SafetyStockPolicy
from app.schemas import InventoryCreate, InventoryUpdate
from app.security.audit import record_audit_log
from app.security.auth import CurrentUserContext, get_current_user
from app.security.authz import enforce_org_access, ensure_any_role
from app.services.digital_dna import normalize_part_number, upsert_part_dna_and_embedding
from app.services.inventory_import import confirm_inventory_import, parse_inventory_upload
from app.services.safe_to_share import get_inventory_breakdown

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])
settings = get_settings()


def _serialize_inventory(inv: Inventory, include_private: bool = True) -> dict:
    part = inv.part
    org = inv.organization
    data = {
        "id": inv.id,
        "inventory_code": inv.inventory_code,
        "organization_id": inv.organization_id,
        "organization_name": org.name if org else None,
        "part_id": inv.part_id,
        "part_number": part.part_number if part else None,
        "part_name": part.name if part else None,
        "category": part.category if part else None,
        "manufacturer": part.manufacturer if part else None,
        "model_number": part.model_number if part else None,
        "warehouse_location": inv.warehouse_location if include_private else org.city if org else "Restricted",
        "safe_to_share_qty": inv.safe_to_share_qty,
        "unit_price": inv.unit_price,
        "transport_base_cost": inv.transport_base_cost,
        "estimated_delivery_minutes": inv.estimated_delivery_minutes,
        "borrowing_eligible": inv.borrowing_eligible,
        "confirmation_status": inv.confirmation_status,
        "confirmation_expires_at": inv.confirmation_expires_at.isoformat() if inv.confirmation_expires_at else None,
        "is_dormant": inv.is_dormant,
        "visibility_scope": inv.visibility_scope,
        "updated_at": inv.updated_at.isoformat() if inv.updated_at else None,
    }
    if include_private:
        data.update({
            "physical_qty": inv.physical_qty,
            "reserved_qty": inv.reserved_qty,
            "protected_safety_stock": inv.protected_safety_stock,
            "additional_committed_demand": inv.additional_committed_demand,
            "low_stock_warning": inv.safe_to_share_qty <= 1,
        })
    return data


@router.get("")
def list_inventory(
    search: Optional[str] = None,
    category: Optional[str] = None,
    dormant_only: bool = False,
    scope: str = Query(default="own", pattern="^(own|shareable)$"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Inventory).filter(Inventory.is_archived.is_(False))
    if scope == "own" and ctx.role != "admin":
        query = query.filter(Inventory.organization_id == ctx.organization_id)
    elif scope == "shareable":
        query = query.filter(Inventory.visibility_scope != "PRIVATE")

    items = query.all()
    results = []
    for inv in items:
        if category and inv.part and inv.part.category.lower() != category.lower():
            continue
        if dormant_only and not inv.is_dormant:
            continue
        if search:
            s = search.lower()
            hay = f"{inv.inventory_code} {inv.part.part_number if inv.part else ''} {inv.part.name if inv.part else ''} {inv.part.manufacturer if inv.part else ''}".lower()
            if s not in hay:
                continue
        is_owner = (ctx.role == "admin") or (inv.organization_id == ctx.organization_id)
        results.append(_serialize_inventory(inv, include_private=is_owner))
    return {"items": results, "total": len(results)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_inventory(
    payload: InventoryCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["storekeeper", "supplier", "maintenance_engineer", "admin"])
    if not ctx.organization_id:
        raise HTTPException(status_code=400, detail="User is not linked to an organization")

    norm = normalize_part_number(payload.part_number)
    part = db.query(Part).filter(Part.normalized_part_number == norm).first()
    if not part:
        part = Part(
            part_number=payload.part_number.upper(),
            normalized_part_number=norm,
            name=payload.name,
            category=payload.category.lower(),
            manufacturer=payload.manufacturer,
            model_number=payload.model_number,
        )
        db.add(part)
        db.flush()
        db.add(PartSpecification(part_id=part.id, **payload.specifications))
        db.flush()
        upsert_part_dna_and_embedding(db, part)

    inv = Inventory(
        inventory_code=f"INV-{ctx.organization_id}-{db.query(Inventory).count() + 1}",
        organization_id=ctx.organization_id,
        part_id=part.id,
        warehouse_location=payload.warehouse_location,
        physical_qty=payload.physical_qty,
        reserved_qty=0,
        protected_safety_stock=payload.protected_safety_stock,
        additional_committed_demand=payload.additional_committed_demand,
        unit_price=payload.unit_price,
        transport_base_cost=payload.transport_base_cost,
        estimated_delivery_minutes=payload.estimated_delivery_minutes,
        borrowing_eligible=payload.borrowing_eligible,
        visibility_scope=payload.visibility_scope,
        is_dormant=payload.is_dormant,
        confirmation_status="CONFIRMED",
        confirmation_expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        last_physical_confirmation_at=datetime.now(timezone.utc),
    )
    db.add(inv)
    db.flush()
    db.add(SafetyStockPolicy(
        organization_id=ctx.organization_id,
        inventory_id=inv.id,
        min_protected_qty=payload.protected_safety_stock,
        auto_lend_enabled=payload.borrowing_eligible,
        updated_by=ctx.id,
    ))
    record_audit_log(db, action="INVENTORY_CREATED", entity_type="inventory", entity_id=inv.id, organization_id=ctx.organization_id, user_id=ctx.id)
    db.commit()
    db.refresh(inv)
    return _serialize_inventory(inv, include_private=True)


@router.patch("/{inventory_id}")
def update_inventory(
    inventory_id: int,
    payload: InventoryUpdate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["storekeeper", "supplier", "admin"])
    inv = db.query(Inventory).filter(Inventory.id == inventory_id, Inventory.is_archived.is_(False)).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    enforce_org_access(ctx, inv.organization_id)

    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(inv, field, val)
    if inv.physical_qty < inv.reserved_qty:
        raise HTTPException(status_code=400, detail="Physical stock cannot be reduced below active reserved quantity")

    policy = db.query(SafetyStockPolicy).filter(SafetyStockPolicy.inventory_id == inv.id).first()
    if policy and payload.protected_safety_stock is not None:
        policy.min_protected_qty = payload.protected_safety_stock
        policy.updated_by = ctx.id

    record_audit_log(db, action="INVENTORY_UPDATED", entity_type="inventory", entity_id=inv.id, organization_id=inv.organization_id, user_id=ctx.id, details=payload.model_dump(exclude_none=True))
    db.commit()
    db.refresh(inv)
    return _serialize_inventory(inv, include_private=True)


@router.delete("/{inventory_id}")
def archive_inventory(
    inventory_id: int,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["storekeeper", "supplier", "admin"])
    inv = db.query(Inventory).filter(Inventory.id == inventory_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    enforce_org_access(ctx, inv.organization_id)
    if inv.reserved_qty > 0:
        raise HTTPException(status_code=409, detail="Cannot archive inventory with active reservations")
    inv.is_archived = True
    record_audit_log(db, action="INVENTORY_ARCHIVED", entity_type="inventory", entity_id=inv.id, organization_id=inv.organization_id, user_id=ctx.id)
    db.commit()
    return {"archived": True, "id": inventory_id}


@router.get("/{inventory_id}/shareable")
def get_shareable_breakdown(
    inventory_id: int,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = db.query(Inventory).filter(Inventory.id == inventory_id, Inventory.is_archived.is_(False)).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    if inv.visibility_scope == "PRIVATE":
        enforce_org_access(ctx, inv.organization_id)
    is_owner = (ctx.role == "admin") or (ctx.organization_id == inv.organization_id)
    if is_owner:
        return get_inventory_breakdown(inv)
    # Privacy-preserving discovery: expose only safe-to-share quantity to external organizations
    return {"inventory_id": inv.id, "safe_to_share_qty": inv.safe_to_share_qty}


@router.post("/import")
async def import_inventory(
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["storekeeper", "supplier", "maintenance_engineer", "admin"])
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds 10MB limit")
    imp = parse_inventory_upload(
        db=db,
        organization_id=ctx.organization_id,
        user_id=ctx.id,
        filename=file.filename or "upload.csv",
        file_bytes=data,
        upload_path=settings.upload_path,
    )
    return {
        "import_id": imp.id,
        "source_type": imp.source_type,
        "status": imp.status,
        "requires_human_review": imp.requires_human_review,
        "parsed_rows": imp.parsed_rows,
        "duplicate_warnings": imp.duplicate_warnings,
        "error_rows": imp.error_rows,
    }


@router.post("/import/confirm")
def confirm_import(
    payload: dict,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_any_role(ctx, ["storekeeper", "supplier", "admin"])
    import_id = int(payload.get("import_id", 0))
    imp = db.query(InventoryImport).filter(InventoryImport.id == import_id).first()
    if not imp:
        raise HTTPException(status_code=404, detail="Import record not found")
    enforce_org_access(ctx, imp.organization_id)
    rows = payload.get("rows", imp.parsed_rows)
    published = confirm_inventory_import(db, imp, rows, ctx.id)
    return {"status": "PUBLISHED", "published_count": len(published), "inventory_ids": [i.id for i in published]}
