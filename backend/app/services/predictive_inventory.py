from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models import DemandHistory, Inventory, Organization, Part, SupplierPerformance


def get_predictive_inventory_insights(db: Session, org_id: int | None = None) -> Dict[str, Any]:
    """
    Moving-average & statistical baseline demand analysis across demand_history.
    Clearly labels synthetic forecasts when computed from synthetic history.
    """
    query = db.query(DemandHistory)
    if org_id:
        query = query.filter(DemandHistory.organization_id == org_id)
    rows = query.all()

    by_part: Dict[int, List[DemandHistory]] = {}
    for r in rows:
        by_part.setdefault(r.part_id, []).append(r)

    predictions: List[Dict[str, Any]] = []
    for part_id, items in by_part.items():
        part = db.query(Part).filter(Part.id == part_id).first()
        if not part:
            continue
        avg_monthly = round(sum(i.quantity_consumed for i in items) / max(1, len(items)), 2)
        total_emergencies = sum(i.emergency_requests_count for i in items)
        inv_items = db.query(Inventory).filter(Inventory.part_id == part_id, Inventory.is_archived.is_(False))
        if org_id:
            inv_items = inv_items.filter(Inventory.organization_id == org_id)
        inv_list = inv_items.all()
        total_stock = sum(i.physical_qty for i in inv_list)
        suggested_safety = max(2, round(avg_monthly * 0.75))
        reorder_qty = max(0, round(avg_monthly * 1.5 - total_stock))
        shortage_warning = total_stock <= suggested_safety

        predictions.append({
            "part_id": part_id,
            "part_number": part.part_number,
            "part_name": part.name,
            "category": part.category,
            "months_observed": len(items),
            "avg_monthly_consumption": avg_monthly,
            "emergency_request_frequency": total_emergencies,
            "current_network_physical_stock": total_stock,
            "suggested_safety_stock": suggested_safety,
            "recommended_reorder_qty": reorder_qty,
            "shortage_warning": shortage_warning,
            "method": "moving_average_baseline",
            "is_synthetic_forecast": any(i.is_synthetic for i in items),
        })

    predictions.sort(key=lambda x: (not x["shortage_warning"], -x["emergency_request_frequency"]))
    return {
        "predictions": predictions,
        "disclosure": "Forecasts marked is_synthetic_forecast=True derive from synthetic demonstration demand baselines, not live ERP history.",
    }


def record_supplier_feedback(
    db: Session,
    supplier_org_id: int,
    estimated_minutes: int,
    actual_minutes: int,
    cancelled: bool = False,
    compatible_ok: bool = True,
) -> SupplierPerformance:
    perf = db.query(SupplierPerformance).filter(SupplierPerformance.organization_id == supplier_org_id).first()
    if not perf:
        perf = SupplierPerformance(organization_id=supplier_org_id, is_synthetic=False)
        db.add(perf)
        db.flush()

    perf.total_orders += 1
    if cancelled:
        perf.cancelled_orders += 1
    else:
        perf.fulfilled_orders += 1
        if actual_minutes <= estimated_minutes + 5:
            perf.on_time_deliveries += 1
        err = abs(actual_minutes - estimated_minutes)
        perf.avg_eta_error_minutes = round(((perf.avg_eta_error_minutes * max(0, perf.fulfilled_orders - 1)) + err) / max(1, perf.fulfilled_orders), 2)

    fulfill_rate = perf.fulfilled_orders / max(1, perf.total_orders)
    on_time_rate = perf.on_time_deliveries / max(1, max(1, perf.fulfilled_orders))
    perf.reliability_score = round(max(0.1, min(1.0, 0.55 * fulfill_rate + 0.30 * on_time_rate + 0.15 * perf.stock_confirmation_accuracy)), 3)
    db.flush()
    return perf
