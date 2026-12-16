from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.algorithms.geo import haversine_km
from app.models import (
    Factory,
    Incident,
    Inventory,
    MatchResult,
    Organization,
    Part,
    PartSpecification,
    RecoveryPlan,
    RecoveryPlanAllocation,
    SupplierOffer,
    SupplierPerformance,
)
from app.optimization.split_sourcing import SourcingCandidate, SplitSourcingSolution, solve_split_sourcing
from app.services.digital_dna import evaluate_compatibility
from app.services.risk_intelligence import assess_plan_risk
from app.services.safe_to_share import calculate_safe_to_share


def build_candidates_for_incident(
    db: Session,
    incident: Incident,
    include_equivalents: bool = False,
    exclude_offer_ids: Optional[set] = None,
    exclude_org_ids: Optional[set] = None,
) -> Tuple[List[SourcingCandidate], List[MatchResult]]:
    """
    Collects confirmed/valid candidates from inventory + supplier_offers, enforcing
    safe-to-share inventory constraints, compatibility rules, and confirmation expiry.
    """
    req = incident.emergency_request
    factory = db.query(Factory).filter(Factory.id == incident.factory_id).first()
    now = datetime.now(timezone.utc)
    exclude_offer_ids = exclude_offer_ids or set()
    exclude_org_ids = exclude_org_ids or set()

    offers = (
        db.query(SupplierOffer)
        .filter(SupplierOffer.incident_id == incident.id, SupplierOffer.status == "CONFIRMED")
        .all()
    )
    offer_by_inv = {o.inventory_id: o for o in offers if o.id not in exclude_offer_ids}

    inventories = (
        db.query(Inventory)
        .filter(
            Inventory.is_archived.is_(False),
            Inventory.organization_id != incident.organization_id,
            Inventory.visibility_scope != "PRIVATE",
        )
        .all()
    )

    candidates: List[SourcingCandidate] = []
    match_records: List[MatchResult] = []

    for inv in inventories:
        if inv.organization_id in exclude_org_ids:
            continue
        org = db.query(Organization).filter(Organization.id == inv.organization_id).first()
        part = db.query(Part).filter(Part.id == inv.part_id).first()
        if not org or not part:
            continue
        if req.part_category and part.category.lower() != req.part_category.lower():
            continue

        spec = db.query(PartSpecification).filter(PartSpecification.part_id == part.id).first()
        comp = evaluate_compatibility(
            requested_category=req.part_category,
            requested_part_number=req.part_number,
            requested_specs=req.technical_specs or {},
            candidate_part=part,
            candidate_spec=spec,
            candidate_dna=part.digital_dna,
        )

        safe_qty = calculate_safe_to_share(
            inv.physical_qty,
            inv.reserved_qty,
            inv.protected_safety_stock,
            inv.additional_committed_demand,
        )
        offer = offer_by_inv.get(inv.id)
        exp = offer.confirmation_expires_at if offer else inv.confirmation_expires_at
        if exp and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        confirmation_valid = (
            inv.confirmation_status == "CONFIRMED"
            and (exp is None or exp > now)
        )
        if offer and offer.status != "CONFIRMED":
            confirmation_valid = False

        effective_qty = min(safe_qty, offer.confirmed_qty) if offer else safe_qty
        dist_km = haversine_km(factory.latitude, factory.longitude, org.latitude, org.longitude) if factory else 15.0
        delivery_min = offer.delivery_minutes if offer else inv.estimated_delivery_minutes

        perf = db.query(SupplierPerformance).filter(SupplierPerformance.organization_id == org.id).first()
        reliability = perf.reliability_score if perf else org.trust_score

        rescue_cat = None
        if comp["status"] == "EXACT_VERIFIED_MATCH":
            rescue_cat = "VERIFIED_FEASIBLE"
        elif comp["status"] == "POTENTIAL_EQUIVALENT":
            rescue_cat = "REQUIRES_ENGINEERING_REVIEW"
        elif comp["status"] == "INSUFFICIENT_INFO":
            rescue_cat = "INSUFFICIENT_INFORMATION"
        else:
            rescue_cat = "INCOMPATIBLE"

        mr = MatchResult(
            incident_id=incident.id,
            inventory_id=inv.id,
            supplier_org_id=org.id,
            part_id=part.id,
            compatibility_status=comp["status"],
            semantic_score=1.0 if comp["status"] == "EXACT_VERIFIED_MATCH" else 0.78 if comp["status"] == "POTENTIAL_EQUIVALENT" else 0.4,
            spec_comparison=comp["comparison_matrix"],
            rejection_reasons=comp["rejection_reasons"],
            missing_specs=comp["missing_specs"],
            distance_km=dist_km,
            estimated_delivery_minutes=delivery_min,
            safe_to_share_qty=safe_qty,
            confirmation_valid=confirmation_valid,
            rescue_category=rescue_cat,
            requires_engineering_approval=comp["requires_engineering_approval"],
        )
        match_records.append(mr)

        allowed_statuses = {"EXACT_VERIFIED_MATCH", "POTENTIAL_EQUIVALENT"} if include_equivalents else {"EXACT_VERIFIED_MATCH"}
        if comp["status"] in allowed_statuses and confirmation_valid and effective_qty > 0:
            candidates.append(
                SourcingCandidate(
                    inventory_id=inv.id,
                    supplier_org_id=org.id,
                    supplier_name=org.name,
                    org_type=org.org_type,
                    offer_id=offer.id if offer else None,
                    part_id=part.id,
                    part_number=part.part_number,
                    compatibility_status=comp["status"],
                    available_qty=effective_qty,
                    unit_price=offer.unit_price if offer else inv.unit_price,
                    transport_cost=offer.transport_cost if offer else inv.transport_base_cost,
                    delivery_minutes=delivery_min,
                    reliability_score=reliability,
                    offer_type=offer.offer_type if offer else ("LENDING" if org.org_type == "factory" and inv.borrowing_eligible else "PURCHASE"),
                    confirmation_valid=confirmation_valid,
                    borrowing_eligible=inv.borrowing_eligible,
                    distance_km=dist_km,
                )
            )

    return candidates, match_records


def generate_recovery_plans(
    db: Session,
    incident: Incident,
    persist: bool = True,
) -> List[RecoveryPlan]:
    """
    Runs the Downtime-Aware Economic Optimizer across multiple strategies
    (Split Sourcing, Single Supplier, Factory Borrowing, Engineer-Approved Equivalent)
    and persists ranked feasible plans.
    """
    req = incident.emergency_request
    exact_candidates, match_records = build_candidates_for_incident(db, incident, include_equivalents=False)
    all_candidates, _ = build_candidates_for_incident(db, incident, include_equivalents=True)

    if persist:
        # Refresh match snapshots for this incident
        db.query(MatchResult).filter(MatchResult.incident_id == incident.id).delete()
        for mr in match_records:
            db.add(mr)
        # Supersede unreserved previous proposed plans
        prev_plans = (
            db.query(RecoveryPlan)
            .filter(RecoveryPlan.incident_id == incident.id, RecoveryPlan.status == "PROPOSED")
            .all()
        )
        for p in prev_plans:
            p.status = "SUPERSEDED"
            p.is_recommended = False
        db.flush()

    baseline_loss = round(incident.hourly_production_loss * incident.traditional_recovery_hours, 2)
    existing_version = (
        db.query(RecoveryPlan)
        .filter(RecoveryPlan.incident_id == incident.id)
        .count()
    )

    strategies: List[Tuple[str, str, List[SourcingCandidate], bool]] = [
        ("Adaptive Split-Sourcing Recovery", "SPLIT_SOURCING", exact_candidates, True),
        (
            "Factory-to-Factory Mutual Aid Priority",
            "FACTORY_BORROWING",
            [c for c in exact_candidates if c.org_type == "factory" and c.borrowing_eligible],
            True,
        ),
        (
            "Single-Supplier Fulfillment",
            "SINGLE_SUPPLIER",
            [c for c in exact_candidates if c.available_qty >= req.required_quantity],
            False,
        ),
        (
            "Engineer-Approved Equivalent Fallback",
            "ENGINEER_EQUIVALENT",
            all_candidates,
            True,
        ),
    ]

    generated: List[RecoveryPlan] = []
    seen_signatures = set()

    for idx, (plan_name, strat_type, pool, allow_partial) in enumerate(strategies, start=1):
        sol = solve_split_sourcing(
            candidates=pool,
            required_qty=req.required_quantity,
            hourly_downtime_loss=incident.hourly_production_loss,
            installation_minutes=incident.installation_duration_minutes,
            allow_partial=allow_partial,
        )
        if not sol.allocations:
            continue

        sig = (strat_type, tuple((a.candidate.inventory_id, a.allocated_qty) for a in sol.allocations))
        # Keep distinct allocation plans; allow same allocation only if primary SPLIT_SOURCING
        alloc_sig = tuple((a.candidate.inventory_id, a.allocated_qty) for a in sol.allocations)
        if alloc_sig in seen_signatures and strat_type != "SPLIT_SOURCING":
            continue
        seen_signatures.add(alloc_sig)

        direct_cost = sol.procurement_cost + sol.transport_cost + sol.repair_install_cost
        gross_savings = round(baseline_loss - sol.projected_downtime_loss, 2)
        net_savings = round(gross_savings - direct_cost, 2)

        risk_info = assess_plan_risk(
            db=db,
            incident=incident,
            allocations=sol.allocations,
            all_candidates=exact_candidates,
            required_qty=req.required_quantity,
            expected_restart_minutes=sol.expected_restart_minutes,
        )

        plan_code = f"PLAN-{incident.incident_code}-V{existing_version + len(generated) + 1}"
        plan = RecoveryPlan(
            plan_code=plan_code,
            incident_id=incident.id,
            version_number=existing_version + len(generated) + 1,
            plan_name=plan_name,
            strategy_type=strat_type,
            status="PROPOSED" if sol.feasible else "PARTIALLY_FULFILLED",
            is_recommended=False,
            is_feasible=sol.feasible,
            total_allocated_qty=sol.total_allocated_qty,
            shortage_qty=sol.shortage_qty,
            sourcing_completion_minutes=sol.sourcing_completion_minutes,
            installation_minutes=sol.installation_minutes,
            expected_restart_minutes=sol.expected_restart_minutes,
            procurement_cost=sol.procurement_cost,
            transport_cost=sol.transport_cost,
            repair_install_cost=sol.repair_install_cost,
            projected_downtime_loss=sol.projected_downtime_loss,
            total_recovery_cost=sol.total_recovery_cost,
            baseline_downtime_loss=baseline_loss,
            potential_gross_savings=gross_savings,
            potential_net_savings=net_savings,
            risk_level=risk_info["risk_level"],
            risk_details=risk_info,
            explanation=sol.explanation,
        )
        if persist:
            db.add(plan)
            db.flush()
            for a in sol.allocations:
                db.add(
                    RecoveryPlanAllocation(
                        plan_id=plan.id,
                        offer_id=a.candidate.offer_id,
                        inventory_id=a.candidate.inventory_id,
                        supplier_org_id=a.candidate.supplier_org_id,
                        allocated_qty=a.allocated_qty,
                        unit_price=a.candidate.unit_price,
                        transport_cost=a.candidate.transport_cost,
                        delivery_minutes=a.candidate.delivery_minutes,
                        allocation_status="PLANNED",
                    )
                )
            db.flush()
        generated.append(plan)

    feasible_plans = [p for p in generated if p.is_feasible and p.strategy_type != "ENGINEER_EQUIVALENT"]
    if not feasible_plans:
        feasible_plans = [p for p in generated if p.is_feasible]
    if feasible_plans:
        best = min(feasible_plans, key=lambda p: (p.total_recovery_cost, p.expected_restart_minutes))
        best.is_recommended = True
        if persist:
            incident.active_plan_id = best.id
    elif generated:
        best = max(generated, key=lambda p: (p.total_allocated_qty, -p.total_recovery_cost))
        best.is_recommended = True
        if persist:
            incident.active_plan_id = best.id

    if persist:
        db.flush()
    return generated
