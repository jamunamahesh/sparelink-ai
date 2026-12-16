from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass
class SourcingCandidate:
    inventory_id: int
    supplier_org_id: int
    supplier_name: str
    org_type: str
    offer_id: Optional[int]
    part_id: int
    part_number: str
    compatibility_status: str
    available_qty: int
    unit_price: float
    transport_cost: float
    delivery_minutes: int
    reliability_score: float
    offer_type: str = "PURCHASE"
    confirmation_valid: bool = True
    borrowing_eligible: bool = True
    distance_km: float = 0.0


@dataclass
class AllocationResult:
    candidate: SourcingCandidate
    allocated_qty: int


@dataclass
class SplitSourcingSolution:
    feasible: bool
    allocations: List[AllocationResult]
    total_allocated_qty: int
    shortage_qty: int
    sourcing_completion_minutes: int
    installation_minutes: int
    expected_restart_minutes: int
    procurement_cost: float
    transport_cost: float
    repair_install_cost: float
    projected_downtime_loss: float
    total_recovery_cost: float
    solver_used: str
    explanation: str


def solve_split_sourcing(
    candidates: List[SourcingCandidate],
    required_qty: int,
    hourly_downtime_loss: float,
    installation_minutes: int,
    repair_install_cost: float = 0.0,
    allow_partial: bool = True,
    pre_preserved_minutes: int = 0,
) -> SplitSourcingSolution:
    """
    Solves multi-factory split sourcing using Google OR-Tools CP-SAT integer programming
    (with deterministic exhaustive-search fallback).
    Parallel delivery completion equals max(delivery_minutes of selected suppliers).
    """
    eligible = [
        c for c in candidates
        if c.available_qty > 0
        and c.confirmation_valid
        and c.compatibility_status in ("EXACT_VERIFIED_MATCH", "POTENTIAL_EQUIVALENT")
    ]
    if required_qty <= 0:
        return SplitSourcingSolution(
            feasible=True,
            allocations=[],
            total_allocated_qty=0,
            shortage_qty=0,
            sourcing_completion_minutes=pre_preserved_minutes,
            installation_minutes=installation_minutes,
            expected_restart_minutes=pre_preserved_minutes + installation_minutes,
            procurement_cost=0.0,
            transport_cost=0.0,
            repair_install_cost=repair_install_cost,
            projected_downtime_loss=round(hourly_downtime_loss * ((pre_preserved_minutes + installation_minutes) / 60.0), 2),
            total_recovery_cost=round(repair_install_cost + hourly_downtime_loss * ((pre_preserved_minutes + installation_minutes) / 60.0), 2),
            solver_used="trivial_zero_qty",
            explanation="Zero additional quantity required.",
        )

    total_available = sum(c.available_qty for c in eligible)
    target_qty = min(required_qty, total_available) if allow_partial else required_qty

    if not eligible or (not allow_partial and total_available < required_qty):
        return SplitSourcingSolution(
            feasible=False,
            allocations=[],
            total_allocated_qty=0,
            shortage_qty=required_qty,
            sourcing_completion_minutes=0,
            installation_minutes=installation_minutes,
            expected_restart_minutes=0,
            procurement_cost=0.0,
            transport_cost=0.0,
            repair_install_cost=repair_install_cost,
            projected_downtime_loss=0.0,
            total_recovery_cost=0.0,
            solver_used="infeasible",
            explanation=f"Insufficient compatible confirmed shareable stock: need {required_qty}, available {total_available}.",
        )

    if target_qty == 0:
        return SplitSourcingSolution(
            feasible=False,
            allocations=[],
            total_allocated_qty=0,
            shortage_qty=required_qty,
            sourcing_completion_minutes=0,
            installation_minutes=installation_minutes,
            expected_restart_minutes=0,
            procurement_cost=0.0,
            transport_cost=0.0,
            repair_install_cost=repair_install_cost,
            projected_downtime_loss=0.0,
            total_recovery_cost=0.0,
            solver_used="infeasible",
            explanation="No eligible compatible confirmed stock found.",
        )

    try:
        from ortools.sat.python import cp_model

        model = cp_model.CpModel()
        n = len(eligible)
        q_vars = [model.NewIntVar(0, eligible[i].available_qty, f"q_{i}") for i in range(n)]
        y_vars = [model.NewBoolVar(f"y_{i}") for i in range(n)]

        for i in range(n):
            model.Add(q_vars[i] <= eligible[i].available_qty * y_vars[i])
            model.Add(q_vars[i] >= y_vars[i])

        model.Add(sum(q_vars) == target_qty)

        max_cand_t = max([c.delivery_minutes for c in eligible] + [pre_preserved_minutes, 0])
        t_max = model.NewIntVar(pre_preserved_minutes, max_cand_t, "t_max")
        for i in range(n):
            model.Add(t_max >= eligible[i].delivery_minutes * y_vars[i])

        # Scale monetary objective to integer paise/cents (x100) for exact CP-SAT minimization
        SCALE = 100
        part_cost_terms = [int(round(eligible[i].unit_price * SCALE)) * q_vars[i] for i in range(n)]
        transport_terms = [int(round(eligible[i].transport_cost * SCALE)) * y_vars[i] for i in range(n)]
        # Downtime cost per minute = hourly_downtime_loss / 60
        loss_per_min_scaled = int(round((hourly_downtime_loss / 60.0) * SCALE))
        downtime_term = loss_per_min_scaled * (t_max + installation_minutes)
        # Small tie-breaker favoring fewer suppliers and higher reliability
        tie_terms = [int(round((1.0 - eligible[i].reliability_score) * 100)) * y_vars[i] for i in range(n)]

        model.Minimize(sum(part_cost_terms) + sum(transport_terms) + downtime_term + sum(tie_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 3.0
        status = solver.Solve(model)
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            allocs = [
                AllocationResult(candidate=eligible[i], allocated_qty=int(solver.Value(q_vars[i])))
                for i in range(n)
                if solver.Value(q_vars[i]) > 0
            ]
            return _build_solution(
                allocs=allocs,
                required_qty=required_qty,
                hourly_downtime_loss=hourly_downtime_loss,
                installation_minutes=installation_minutes,
                repair_install_cost=repair_install_cost,
                pre_preserved_minutes=pre_preserved_minutes,
                solver_used="ortools_cp_sat",
            )
    except Exception:
        pass

    # Deterministic fallback solver (sorts by effective arrival & cost)
    return _solve_deterministic_fallback(
        eligible=eligible,
        target_qty=target_qty,
        required_qty=required_qty,
        hourly_downtime_loss=hourly_downtime_loss,
        installation_minutes=installation_minutes,
        repair_install_cost=repair_install_cost,
        pre_preserved_minutes=pre_preserved_minutes,
    )


def _solve_deterministic_fallback(
    eligible: List[SourcingCandidate],
    target_qty: int,
    required_qty: int,
    hourly_downtime_loss: float,
    installation_minutes: int,
    repair_install_cost: float,
    pre_preserved_minutes: int,
) -> SplitSourcingSolution:
    # Try subset-threshold search over distinct delivery times so parallel completion time is minimized cleanly
    distinct_times = sorted(set(c.delivery_minutes for c in eligible))
    best_solution: Optional[SplitSourcingSolution] = None

    for cutoff_t in distinct_times:
        pool = [c for c in eligible if c.delivery_minutes <= cutoff_t]
        if sum(c.available_qty for c in pool) < target_qty:
            continue
        # Sort pool by unit_price + amortized transport
        pool_sorted = sorted(pool, key=lambda c: (c.unit_price + c.transport_cost / max(1, c.available_qty), c.delivery_minutes))
        remaining = target_qty
        allocs: List[AllocationResult] = []
        for cand in pool_sorted:
            if remaining <= 0:
                break
            take = min(remaining, cand.available_qty)
            if take > 0:
                allocs.append(AllocationResult(candidate=cand, allocated_qty=take))
                remaining -= take
        if remaining == 0:
            sol = _build_solution(
                allocs=allocs,
                required_qty=required_qty,
                hourly_downtime_loss=hourly_downtime_loss,
                installation_minutes=installation_minutes,
                repair_install_cost=repair_install_cost,
                pre_preserved_minutes=pre_preserved_minutes,
                solver_used="deterministic_cutoff_search",
            )
            if best_solution is None or sol.total_recovery_cost < best_solution.total_recovery_cost:
                best_solution = sol

    if best_solution:
        return best_solution

    return SplitSourcingSolution(
        feasible=False,
        allocations=[],
        total_allocated_qty=0,
        shortage_qty=required_qty,
        sourcing_completion_minutes=0,
        installation_minutes=installation_minutes,
        expected_restart_minutes=0,
        procurement_cost=0.0,
        transport_cost=0.0,
        repair_install_cost=repair_install_cost,
        projected_downtime_loss=0.0,
        total_recovery_cost=0.0,
        solver_used="deterministic_infeasible",
        explanation="No feasible allocation found.",
    )


def _build_solution(
    allocs: List[AllocationResult],
    required_qty: int,
    hourly_downtime_loss: float,
    installation_minutes: int,
    repair_install_cost: float,
    pre_preserved_minutes: int,
    solver_used: str,
) -> SplitSourcingSolution:
    total_qty = sum(a.allocated_qty for a in allocs)
    shortage = max(0, required_qty - total_qty)
    sourcing_min = max([a.candidate.delivery_minutes for a in allocs] + [pre_preserved_minutes])
    restart_min = sourcing_min + installation_minutes
    proc_cost = round(sum(a.allocated_qty * a.candidate.unit_price for a in allocs), 2)
    trans_cost = round(sum(a.candidate.transport_cost for a in allocs), 2)
    downtime_loss = round(hourly_downtime_loss * (restart_min / 60.0), 2)
    total_cost = round(proc_cost + trans_cost + repair_install_cost + downtime_loss, 2)
    feasible = shortage == 0

    parts_desc = ", ".join(f"{a.candidate.supplier_name} ({a.allocated_qty} units @ {a.candidate.delivery_minutes}m)" for a in allocs)
    explanation = (
        f"Solved via {solver_used}: {parts_desc}. "
        f"Parallel sourcing completes in {sourcing_min} min (max arrival), plus {installation_minutes} min install = {restart_min} min restart. "
        f"Downtime loss ₹{downtime_loss:,.0f} + direct cost ₹{proc_cost + trans_cost + repair_install_cost:,.0f} = ₹{total_cost:,.0f} total recovery cost."
    )
    if shortage > 0:
        explanation += f" Partial fulfillment: {shortage} units short."

    return SplitSourcingSolution(
        feasible=feasible,
        allocations=allocs,
        total_allocated_qty=total_qty,
        shortage_qty=shortage,
        sourcing_completion_minutes=sourcing_min,
        installation_minutes=installation_minutes,
        expected_restart_minutes=restart_min,
        procurement_cost=proc_cost,
        transport_cost=trans_cost,
        repair_install_cost=repair_install_cost,
        projected_downtime_loss=downtime_loss,
        total_recovery_cost=total_cost,
        solver_used=solver_used,
        explanation=explanation,
    )
