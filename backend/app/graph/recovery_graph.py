from typing import Any, Dict, List
import networkx as nx
from sqlalchemy.orm import Session

from app.algorithms.geo import haversine_km
from app.models import (
    Factory,
    GraphEdge,
    GraphNode,
    Incident,
    Inventory,
    Machine,
    MatchResult,
    Organization,
    Part,
    ProductionLine,
)


def build_incident_recovery_graph(db: Session, incident: Incident, persist: bool = True) -> Dict[str, Any]:
    """
    Models the Industrial Emergency Recovery Graph in NetworkX and exports
    nodes/edges formatted for React Flow visualization.
    """
    G = nx.DiGraph()
    req = incident.emergency_request
    factory = db.query(Factory).filter(Factory.id == incident.factory_id).first()
    machine = db.query(Machine).filter(Machine.id == incident.machine_id).first() if incident.machine_id else None
    line = db.query(ProductionLine).filter(ProductionLine.id == incident.production_line_id).first() if incident.production_line_id else None

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    def add_node(key: str, ntype: str, label: str, props: Dict[str, Any]):
        if not G.has_node(key):
            G.add_node(key, node_type=ntype, label=label, **props)
            nodes.append({"id": key, "node_type": ntype, "label": label, "properties": props})

    def add_edge(src: str, dst: str, rel: str, props: Dict[str, Any]):
        G.add_edge(src, dst, relation_type=rel, **props)
        edges.append({"source": src, "target": dst, "relation_type": rel, "properties": props})

    req_factory_key = f"factory:{factory.id}" if factory else f"org:{incident.organization_id}"
    add_node(req_factory_key, "FACTORY_REQUESTING", factory.name if factory else "Requesting Factory", {
        "city": factory.city if factory else "",
        "role": "requesting",
    })
    if line:
        line_key = f"line:{line.id}"
        add_node(line_key, "PRODUCTION_LINE", line.name, {"hourly_output_value": line.hourly_output_value})
        add_edge(req_factory_key, line_key, "OPERATES", {})

    if machine:
        mach_key = f"machine:{machine.id}"
        add_node(mach_key, "MACHINE_FAILED", machine.name, {
            "status": "FAILED",
            "hourly_downtime_cost": incident.hourly_production_loss,
        })
        if line:
            add_edge(f"line:{line.id}", mach_key, "DEPENDS_ON", {"impact": "CRITICAL"})
        else:
            add_edge(req_factory_key, mach_key, "HAS_MACHINE", {})
        origin_key = mach_key
    else:
        origin_key = req_factory_key

    req_part_key = f"part_req:{req.part_number or req.part_category}"
    add_node(req_part_key, "SPARE_PART_REQUIRED", f"{req.part_number or req.part_category} (Qty: {req.required_quantity})", {
        "category": req.part_category,
        "required_quantity": req.required_quantity,
    })
    add_edge(origin_key, req_part_key, "REQUIRES", {"quantity": req.required_quantity})

    matches = db.query(MatchResult).filter(MatchResult.incident_id == incident.id).all()
    for mr in matches:
        org = db.query(Organization).filter(Organization.id == mr.supplier_org_id).first()
        inv = db.query(Inventory).filter(Inventory.id == mr.inventory_id).first()
        part = db.query(Part).filter(Part.id == mr.part_id).first()
        if not org or not inv or not part:
            continue

        org_key = f"org:{org.id}"
        node_type = "WORKSHOP" if org.org_type == "workshop" else "SUPPLIER" if org.org_type == "dealer" else "FACTORY_PARTNER"
        add_node(org_key, node_type, org.name, {
            "city": org.city,
            "org_type": org.org_type,
            "trust_score": org.trust_score,
            "distance_km": mr.distance_km,
        })

        cand_part_key = f"part:{part.id}"
        add_node(cand_part_key, "SPARE_PART_CANDIDATE", f"{part.part_number} ({part.manufacturer})", {
            "category": part.category,
            "part_number": part.part_number,
        })

        add_edge(org_key, cand_part_key, "HAS_STOCK", {
            "available_qty": mr.safe_to_share_qty,
            "physical_qty": inv.physical_qty,
            "protected_qty": inv.protected_safety_stock,
            "direct_cost": inv.unit_price,
            "confirmation_valid": mr.confirmation_valid,
        })

        if mr.compatibility_status == "EXACT_VERIFIED_MATCH":
            add_edge(cand_part_key, req_part_key, "VERIFIED_COMPATIBLE", {"status": mr.compatibility_status})
            rel = "CAN_LEND" if (org.org_type == "factory" and inv.borrowing_eligible) else "CAN_REPAIR" if org.org_type == "workshop" else "CAN_SUPPLY"
            add_edge(org_key, req_factory_key, rel, {
                "distance_km": mr.distance_km,
                "estimated_delivery_minutes": mr.estimated_delivery_minutes,
                "available_qty": mr.safe_to_share_qty,
                "direct_cost": inv.unit_price,
                "reliability": org.trust_score,
                "weight": mr.estimated_delivery_minutes,
            })
        elif mr.compatibility_status == "POTENTIAL_EQUIVALENT":
            add_edge(cand_part_key, req_part_key, "POTENTIALLY_COMPATIBLE", {"status": mr.compatibility_status})

    # Compute shortest recovery paths by delivery time using NetworkX Dijkstra
    shortest_paths = []
    for n in nodes:
        if n["node_type"] in ("FACTORY_PARTNER", "SUPPLIER", "WORKSHOP"):
            if G.has_edge(n["id"], req_factory_key):
                edge_data = G.get_edge_data(n["id"], req_factory_key)
                shortest_paths.append({
                    "supplier_node": n["id"],
                    "supplier_name": n["label"],
                    "relation": edge_data.get("relation_type"),
                    "delivery_minutes": edge_data.get("estimated_delivery_minutes"),
                    "available_qty": edge_data.get("available_qty"),
                })
    shortest_paths.sort(key=lambda x: x["delivery_minutes"] or 9999)

    if persist:
        db.query(GraphEdge).filter(GraphEdge.incident_id == incident.id).delete()
        db.query(GraphNode).filter(GraphNode.incident_id == incident.id).delete()
        for n in nodes:
            db.add(GraphNode(incident_id=incident.id, node_key=n["id"], node_type=n["node_type"], label=n["label"], properties=n["properties"]))
        for e in edges:
            db.add(GraphEdge(incident_id=incident.id, source_key=e["source"], target_key=e["target"], relation_type=e["relation_type"], properties=e["properties"]))
        db.flush()

    return {
        "incident_code": incident.incident_code,
        "nodes": nodes,
        "edges": edges,
        "shortest_paths": shortest_paths,
        "graph_stats": {"node_count": G.number_of_nodes(), "edge_count": G.number_of_edges()},
    }
