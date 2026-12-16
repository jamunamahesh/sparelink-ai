import csv
import io
from pathlib import Path
from typing import Any, Dict, List
import openpyxl
from sqlalchemy.orm import Session

from app.models import Inventory, InventoryImport, Part, PartSpecification
from app.providers.ocr_provider import run_ocr_on_file
from app.security.audit import record_audit_log
from app.services.digital_dna import normalize_part_number, upsert_part_dna_and_embedding


COLUMN_ALIASES = {
    "part_number": ["part_number", "part no", "part_no", "pn", "sku", "component_code"],
    "name": ["name", "part_name", "description", "component", "item"],
    "category": ["category", "part_category", "type"],
    "manufacturer": ["manufacturer", "mfg", "brand", "make"],
    "physical_qty": ["physical_qty", "qty", "quantity", "stock", "on_hand"],
    "protected_safety_stock": ["protected_safety_stock", "safety_stock", "protected_qty", "min_stock"],
    "unit_price": ["unit_price", "price", "cost", "rate"],
    "warehouse_location": ["warehouse_location", "location", "bin", "rack", "warehouse"],
    "bore_diameter_mm": ["bore_diameter_mm", "bore", "bore_mm"],
    "outer_diameter_mm": ["outer_diameter_mm", "od", "od_mm"],
    "width_mm": ["width_mm", "width"],
    "seal_type": ["seal_type", "seal"],
}


def _map_row(raw: Dict[str, Any]) -> Dict[str, Any]:
    lowered = {str(k).strip().lower(): v for k, v in raw.items() if k is not None}
    mapped: Dict[str, Any] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for a in aliases:
            if a in lowered and lowered[a] not in (None, ""):
                mapped[canonical] = lowered[a]
                break
    return mapped


def parse_inventory_upload(
    db: Session,
    organization_id: int,
    user_id: int,
    filename: str,
    file_bytes: bytes,
    upload_path: Path,
) -> InventoryImport:
    suffix = Path(filename).suffix.lower()
    parsed_rows: List[Dict[str, Any]] = []
    error_rows: List[Dict[str, Any]] = []
    duplicate_warnings: List[Dict[str, Any]] = []
    source_type = "csv"
    requires_review = False

    if suffix == ".csv":
        source_type = "csv"
        text = file_bytes.decode("utf-8", errors="ignore")
        reader = csv.DictReader(io.StringIO(text))
        for idx, raw in enumerate(reader, start=1):
            m = _map_row(raw)
            if not m.get("part_number"):
                error_rows.append({"row": idx, "error": "Missing part_number", "raw": raw})
                continue
            try:
                qty = int(float(m.get("physical_qty", 0)))
                safety = int(float(m.get("protected_safety_stock", 0)))
                price = float(m.get("unit_price", 0))
            except ValueError as exc:
                error_rows.append({"row": idx, "error": f"Numeric parse error: {exc}", "raw": raw})
                continue
            parsed_rows.append({
                "row": idx,
                "part_number": str(m["part_number"]).strip(),
                "name": str(m.get("name") or m["part_number"]).strip(),
                "category": str(m.get("category") or "bearing").strip().lower(),
                "manufacturer": str(m.get("manufacturer") or "UNKNOWN").strip(),
                "physical_qty": max(0, qty),
                "protected_safety_stock": max(0, safety),
                "unit_price": max(0.0, price),
                "warehouse_location": str(m.get("warehouse_location") or "Main Store").strip(),
                "bore_diameter_mm": float(m["bore_diameter_mm"]) if m.get("bore_diameter_mm") else None,
                "outer_diameter_mm": float(m["outer_diameter_mm"]) if m.get("outer_diameter_mm") else None,
                "width_mm": float(m["width_mm"]) if m.get("width_mm") else None,
                "seal_type": str(m["seal_type"]).strip() if m.get("seal_type") else None,
                "confidence": 1.0,
                "confirmed_physical": True,
            })
    elif suffix in (".xlsx", ".xlsm"):
        source_type = "excel"
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        ws = wb.active
        rows_iter = list(ws.iter_rows(values_only=True))
        if rows_iter:
            headers = [str(h or "").strip() for h in rows_iter[0]]
            for idx, vals in enumerate(rows_iter[1:], start=2):
                raw = dict(zip(headers, vals))
                m = _map_row(raw)
                if not m.get("part_number"):
                    error_rows.append({"row": idx, "error": "Missing part_number", "raw": raw})
                    continue
                parsed_rows.append({
                    "row": idx,
                    "part_number": str(m["part_number"]).strip(),
                    "name": str(m.get("name") or m["part_number"]).strip(),
                    "category": str(m.get("category") or "bearing").strip().lower(),
                    "manufacturer": str(m.get("manufacturer") or "UNKNOWN").strip(),
                    "physical_qty": max(0, int(float(m.get("physical_qty", 0)))),
                    "protected_safety_stock": max(0, int(float(m.get("protected_safety_stock", 0)))),
                    "unit_price": max(0.0, float(m.get("unit_price", 0))),
                    "warehouse_location": str(m.get("warehouse_location") or "Main Store").strip(),
                    "confidence": 1.0,
                    "confirmed_physical": True,
                })
    else:
        source_type = "ocr_register"
        requires_review = True
        saved_file = upload_path / f"imp_{organization_id}_{filename}"
        saved_file.write_bytes(file_bytes)
        ocr = run_ocr_on_file(saved_file)
        fields = ocr.get("extracted_fields", {})
        specs = fields.get("technical_specs", {})
        parsed_rows.append({
            "row": 1,
            "part_number": fields.get("part_number", "UNIDENTIFIED"),
            "name": f"OCR Extracted {fields.get('part_number', 'Component')}",
            "category": fields.get("part_category", "bearing"),
            "manufacturer": fields.get("manufacturer", "UNKNOWN"),
            "physical_qty": fields.get("required_quantity", 1),
            "protected_safety_stock": 0,
            "unit_price": 0.0,
            "warehouse_location": "Pending Verification",
            "bore_diameter_mm": specs.get("bore_diameter_mm"),
            "outer_diameter_mm": specs.get("outer_diameter_mm"),
            "width_mm": specs.get("width_mm"),
            "seal_type": specs.get("seal_type"),
            "confidence": ocr.get("confidence", 0.4),
            "uncertainty_flags": ocr.get("uncertainty_flags", []),
            # Critical rule: never treat uncertain OCR results as confirmed physical stock!
            "confirmed_physical": False,
        })

    # Duplicate detection against existing org inventory
    existing_inv = db.query(Inventory).filter(Inventory.organization_id == organization_id, Inventory.is_archived.is_(False)).all()
    existing_pns = {normalize_part_number(i.part.part_number): i.inventory_code for i in existing_inv if i.part}
    for row in parsed_rows:
        norm = normalize_part_number(row["part_number"])
        if norm in existing_pns:
            duplicate_warnings.append({
                "row": row["row"],
                "part_number": row["part_number"],
                "existing_inventory_code": existing_pns[norm],
                "message": "Part already exists in organization inventory; confirm whether to merge or update.",
            })

    imp = InventoryImport(
        organization_id=organization_id,
        uploaded_by=user_id,
        source_type=source_type,
        filename=filename,
        status="PREVIEW",
        parsed_rows=parsed_rows,
        duplicate_warnings=duplicate_warnings,
        error_rows=error_rows,
        requires_human_review=requires_review or bool(duplicate_warnings) or bool(error_rows),
    )
    db.add(imp)
    db.commit()
    db.refresh(imp)
    return imp


def confirm_inventory_import(
    db: Session,
    imp: InventoryImport,
    corrected_rows: List[Dict[str, Any]],
    actor_id: int,
) -> List[Inventory]:
    created_or_updated: List[Inventory] = []
    for idx, row in enumerate(corrected_rows, start=1):
        pn = str(row.get("part_number", "")).strip()
        if not pn or pn == "UNIDENTIFIED":
            continue
        norm = normalize_part_number(pn)
        part = db.query(Part).filter(Part.normalized_part_number == norm).first()
        if not part:
            part = Part(
                part_number=pn.upper(),
                normalized_part_number=norm,
                name=str(row.get("name") or pn).strip(),
                category=str(row.get("category") or "bearing").lower(),
                manufacturer=str(row.get("manufacturer") or "Generic").strip(),
            )
            db.add(part)
            db.flush()
            spec = PartSpecification(
                part_id=part.id,
                bore_diameter_mm=row.get("bore_diameter_mm"),
                outer_diameter_mm=row.get("outer_diameter_mm"),
                width_mm=row.get("width_mm"),
                seal_type=row.get("seal_type"),
                verification_status="VERIFIED" if row.get("confirmed_physical", True) else "UNVERIFIED",
            )
            db.add(spec)
            db.flush()
            upsert_part_dna_and_embedding(db, part)

        is_confirmed = bool(row.get("confirmed_physical", True))
        inv = (
            db.query(Inventory)
            .filter(Inventory.organization_id == imp.organization_id, Inventory.part_id == part.id, Inventory.is_archived.is_(False))
            .first()
        )
        if inv:
            inv.physical_qty += int(row.get("physical_qty", 0))
            inv.protected_safety_stock = max(inv.protected_safety_stock, int(row.get("protected_safety_stock", 0)))
            if row.get("unit_price"):
                inv.unit_price = float(row["unit_price"])
            inv.confirmation_status = "CONFIRMED" if is_confirmed else "UNVERIFIED_OCR"
        else:
            inv = Inventory(
                inventory_code=f"INV-IMP-{imp.id}-{idx}",
                organization_id=imp.organization_id,
                part_id=part.id,
                warehouse_location=str(row.get("warehouse_location") or "Main Store"),
                physical_qty=max(0, int(row.get("physical_qty", 0))),
                reserved_qty=0,
                protected_safety_stock=max(0, int(row.get("protected_safety_stock", 0))),
                additional_committed_demand=0,
                unit_price=float(row.get("unit_price") or 400.0),
                confirmation_status="CONFIRMED" if is_confirmed else "UNVERIFIED_OCR",
                is_dormant=bool(row.get("is_dormant", False)),
            )
            db.add(inv)
        created_or_updated.append(inv)

    imp.status = "PUBLISHED"
    imp.parsed_rows = corrected_rows
    record_audit_log(
        db,
        action="INVENTORY_IMPORT_PUBLISHED",
        entity_type="inventory_import",
        entity_id=imp.id,
        organization_id=imp.organization_id,
        user_id=actor_id,
        details={"rows_published": len(created_or_updated)},
    )
    db.commit()
    return created_or_updated
