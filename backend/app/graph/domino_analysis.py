from typing import Any, Dict, List, Set
import networkx as nx
from sqlalchemy.orm import Session

from app.models import Machine, MachineDependency, ProductionLine


def analyze_domino_effect(db: Session, machine_id: int) -> Dict[str, Any]:
    """
    Traverses machine dependency DAG using BFS to identify downstream machines,
    affected production lines, potential customer order delays, and avoids double-counting
    hourly production losses across dependent operations.
    """
    root_machine = db.query(Machine).filter(Machine.id == machine_id).first()
    if not root_machine:
        return {"error": "Machine not found", "affected_machines": [], "affected_lines": []}

    deps = db.query(MachineDependency).all()
    G = nx.DiGraph()
    for d in deps:
        src = f"M:{d.upstream_machine_id}"
        if d.downstream_machine_id:
            G.add_edge(src, f"M:{d.downstream_machine_id}", dep_type=d.dependency_type, orders=d.affected_customer_orders)
        if d.downstream_line_id:
            G.add_edge(src, f"L:{d.downstream_line_id}", dep_type=d.dependency_type, orders=d.affected_customer_orders)

    root_key = f"M:{machine_id}"
    visited_machines: Set[int] = set()
    visited_lines: Set[int] = set()
    affected_orders = 0

    if G.has_node(root_key):
        for edge_u, edge_v in nx.bfs_edges(G, root_key):
            data = G.get_edge_data(edge_u, edge_v) or {}
            affected_orders += int(data.get("orders", 0))
            if edge_v.startswith("M:"):
                visited_machines.add(int(edge_v.split(":")[1]))
            elif edge_v.startswith("L:"):
                visited_lines.add(int(edge_v.split(":")[1]))

    downstream_machines = db.query(Machine).filter(Machine.id.in_(visited_machines)).all() if visited_machines else []
    downstream_lines = db.query(ProductionLine).filter(ProductionLine.id.in_(visited_lines)).all() if visited_lines else []

    # Avoid double-counting: aggregate distinct line hourly values if lines are affected,
    # or fall back to root machine hourly cost when no separate lines are impacted.
    unique_line_loss = sum(l.hourly_output_value for l in downstream_lines)
    estimated_hourly_impact = max(root_machine.hourly_downtime_cost, unique_line_loss) if downstream_lines else root_machine.hourly_downtime_cost

    priority_rec = "CRITICAL" if (len(downstream_lines) >= 2 or affected_orders >= 3) else "HIGH" if downstream_machines else "MEDIUM"

    return {
        "failed_machine": {"id": root_machine.id, "code": root_machine.machine_code, "name": root_machine.name},
        "directly_affected_machines": [{"id": m.id, "code": m.machine_code, "name": m.name} for m in downstream_machines],
        "downstream_production_lines": [
            {"id": l.id, "code": l.code, "name": l.name, "hourly_output_value": l.hourly_output_value}
            for l in downstream_lines
        ],
        "potential_delayed_customer_orders": affected_orders,
        "estimated_non_double_counted_hourly_impact": round(estimated_hourly_impact, 2),
        "recommended_priority": priority_rec,
        "is_synthetic_dependency_data": True,
    }
