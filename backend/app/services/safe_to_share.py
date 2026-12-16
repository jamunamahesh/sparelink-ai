from typing import Dict
from app.models import Inventory


def calculate_safe_to_share(
    physical_qty: int,
    reserved_qty: int,
    protected_safety_stock: int,
    additional_committed_demand: int,
) -> int:
    """
    Safe-to-share = max(0, physical_stock - existing_reservations - protected_safety_stock - additional_committed_demand).
    Avoids double counting by treating reservations, protected safety stock, and additional committed demand as disjoint buckets.
    """
    raw = physical_qty - reserved_qty - protected_safety_stock - additional_committed_demand
    return max(0, int(raw))


def get_inventory_breakdown(inv: Inventory) -> Dict[str, int]:
    shareable = calculate_safe_to_share(
        inv.physical_qty,
        inv.reserved_qty,
        inv.protected_safety_stock,
        inv.additional_committed_demand,
    )
    return {
        "inventory_id": inv.id,
        "physical_qty": inv.physical_qty,
        "reserved_qty": inv.reserved_qty,
        "protected_safety_stock": inv.protected_safety_stock,
        "additional_committed_demand": inv.additional_committed_demand,
        "safe_to_share_qty": shareable,
    }
