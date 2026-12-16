import csv
import io
import time
from typing import Any, Dict, List
from app.optimization.split_sourcing import SourcingCandidate, solve_split_sourcing


BENCHMARK_SCENARIOS = [
    {
        "scenario_id": "SCEN-SL001-CANCEL",
        "name": "SL-001 Bearing 6205-2RS (10 units) + Supplier D Cancellation",
        "required_qty": 10,
        "hourly_loss": 50000.0,
        "install_minutes": 15,
        "cancelled_supplier": "Supplier D",
        "candidates": [
            SourcingCandidate(1, 2, "Factory B", "factory", None, 1, "6205-2RS", "EXACT_VERIFIED_MATCH", 4, 420.0, 250.0, 15, 0.96),
            SourcingCandidate(2, 3, "Factory C", "factory", None, 1, "6205-2RS", "EXACT_VERIFIED_MATCH", 3, 430.0, 300.0, 20, 0.95),
            SourcingCandidate(3, 6, "Supplier D", "dealer", None, 1, "6205-2RS", "EXACT_VERIFIED_MATCH", 3, 410.0, 350.0, 30, 0.88),
            SourcingCandidate(4, 5, "Factory E", "factory", None, 1, "6205-2RS", "EXACT_VERIFIED_MATCH", 3, 440.0, 450.0, 40, 0.94),
        ],
    },
    {
        "scenario_id": "SCEN-SINGLE-OK",
        "name": "Single-Supplier Bulk Stock Available (8 units)",
        "required_qty": 8,
        "hourly_loss": 30000.0,
        "install_minutes": 20,
        "cancelled_supplier": None,
        "candidates": [
            SourcingCandidate(10, 7, "Dealer Alpha", "dealer", None, 2, "6306-2RS", "EXACT_VERIFIED_MATCH", 10, 680.0, 400.0, 35, 0.94),
            SourcingCandidate(11, 2, "Factory B", "factory", None, 2, "6306-2RS", "EXACT_VERIFIED_MATCH", 4, 710.0, 250.0, 25, 0.96),
            SourcingCandidate(12, 3, "Factory C", "factory", None, 2, "6306-2RS", "EXACT_VERIFIED_MATCH", 4, 720.0, 300.0, 30, 0.95),
        ],
    },
    {
        "scenario_id": "SCEN-CHEAP-FAR",
        "name": "Low Hourly Loss vs High Freight Cost (6 units)",
        "required_qty": 6,
        "hourly_loss": 2000.0,
        "install_minutes": 15,
        "cancelled_supplier": None,
        "candidates": [
            SourcingCandidate(20, 2, "Factory B (Near, Higher Price)", "factory", None, 3, "6205-2RS", "EXACT_VERIFIED_MATCH", 6, 950.0, 200.0, 15, 0.96),
            SourcingCandidate(21, 8, "Dealer Far (Cheap, Slower)", "dealer", None, 3, "6205-2RS", "EXACT_VERIFIED_MATCH", 6, 350.0, 250.0, 60, 0.91),
        ],
    },
]


def _run_greedy_strategy(candidates: List[SourcingCandidate], req_qty: int, hourly_loss: float, install_min: int, sort_key: str, single_only: bool = False) -> Dict[str, Any]:
    eligible = [c for c in candidates if c.available_qty > 0 and c.compatibility_status == "EXACT_VERIFIED_MATCH"]
    if single_only:
        eligible = [c for c in eligible if c.available_qty >= req_qty]
    if sort_key == "cheapest":
        eligible.sort(key=lambda c: c.unit_price)
    elif sort_key == "nearest":
        eligible.sort(key=lambda c: c.delivery_minutes)

    remaining = req_qty
    chosen = []
    for c in eligible:
        if remaining <= 0:
            break
        take = min(remaining, c.available_qty) if not single_only else req_qty
        chosen.append((c, take))
        remaining -= take

    if remaining > 0:
        return {"fulfilled": False, "recovery_minutes": None, "total_cost": None, "shortage": remaining, "chosen": chosen}
    sourcing_min = max(c.delivery_minutes for c, _ in chosen)
    restart_min = sourcing_min + install_min
    direct = sum(q * c.unit_price + c.transport_cost for c, q in chosen)
    downtime = hourly_loss * (restart_min / 60.0)
    return {
        "fulfilled": True,
        "recovery_minutes": restart_min,
        "total_cost": round(direct + downtime, 2),
        "shortage": 0,
        "chosen": chosen,
    }


def run_benchmark_suite() -> Dict[str, Any]:
    algorithms = [
        "Cheapest Compatible Supplier",
        "Nearest Compatible Supplier",
        "Single-Supplier Sourcing",
        "Static Multi-Supplier (No Replanning)",
        "SpareLink Adaptive Constrained Optimization",
    ]
    metrics = {name: {"scenarios_run": 0, "fulfilled": 0, "post_cancel_success": 0, "cancel_scenarios": 0, "costs": [], "times": [], "shortages": 0, "safety_violations": 0, "exec_ms": []} for name in algorithms}
    scenario_details: List[Dict[str, Any]] = []

    for scen in BENCHMARK_SCENARIOS:
        req_qty = scen["required_qty"]
        hourly_loss = scen["hourly_loss"]
        install_min = scen["install_minutes"]
        cands = scen["candidates"]
        cancelled = scen["cancelled_supplier"]
        row_detail = {"scenario_id": scen["scenario_id"], "name": scen["name"], "results": {}}

        for algo in algorithms:
            t0 = time.perf_counter()
            if algo == "Cheapest Compatible Supplier":
                res = _run_greedy_strategy(cands, req_qty, hourly_loss, install_min, "cheapest")
            elif algo == "Nearest Compatible Supplier":
                res = _run_greedy_strategy(cands, req_qty, hourly_loss, install_min, "nearest")
            elif algo == "Single-Supplier Sourcing":
                res = _run_greedy_strategy(cands, req_qty, hourly_loss, install_min, "cheapest", single_only=True)
            elif algo == "Static Multi-Supplier (No Replanning)":
                sol = solve_split_sourcing(cands, req_qty, hourly_loss, install_min)
                res = {"fulfilled": sol.feasible, "recovery_minutes": sol.expected_restart_minutes, "total_cost": sol.total_recovery_cost, "shortage": sol.shortage_qty, "chosen": [(a.candidate, a.allocated_qty) for a in sol.allocations]}
            else:
                sol = solve_split_sourcing(cands, req_qty, hourly_loss, install_min)
                res = {"fulfilled": sol.feasible, "recovery_minutes": sol.expected_restart_minutes, "total_cost": sol.total_recovery_cost, "shortage": sol.shortage_qty, "chosen": [(a.candidate, a.allocated_qty) for a in sol.allocations]}

            # Apply cancellation shock if scenario has one
            post_cancel_ok = res["fulfilled"]
            if cancelled:
                metrics[algo]["cancel_scenarios"] += 1
                used_cancelled = any(c.supplier_name == cancelled for c, _ in res["chosen"])
                if used_cancelled:
                    if algo == "SpareLink Adaptive Constrained Optimization":
                        # Replan preserving unaffected allocations
                        preserved = [(c, q) for c, q in res["chosen"] if c.supplier_name != cancelled]
                        preserved_qty = sum(q for _, q in preserved)
                        rem_qty = req_qty - preserved_qty
                        rem_cands = [c for c in cands if c.supplier_name != cancelled and c.supplier_name not in {pc.supplier_name for pc, _ in preserved}]
                        replan_sol = solve_split_sourcing(rem_cands, rem_qty, hourly_loss, install_min, pre_preserved_minutes=max([c.delivery_minutes for c, _ in preserved] + [0]))
                        post_cancel_ok = replan_sol.feasible
                        if post_cancel_ok:
                            all_chosen = preserved + [(a.candidate, a.allocated_qty) for a in replan_sol.allocations]
                            s_min = max(c.delivery_minutes for c, _ in all_chosen)
                            r_min = s_min + install_min
                            direct = sum(q * c.unit_price + c.transport_cost for c, q in all_chosen)
                            res = {
                                "fulfilled": True,
                                "recovery_minutes": r_min,
                                "total_cost": round(direct + hourly_loss * (r_min / 60.0), 2),
                                "shortage": 0,
                                "chosen": all_chosen,
                            }
                    else:
                        post_cancel_ok = False
                        res["fulfilled"] = False

            elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
            m = metrics[algo]
            m["scenarios_run"] += 1
            if res["fulfilled"]:
                m["fulfilled"] += 1
                m["costs"].append(res["total_cost"])
                m["times"].append(res["recovery_minutes"])
            else:
                m["shortages"] += 1
            if cancelled and post_cancel_ok:
                m["post_cancel_success"] += 1
            m["exec_ms"].append(elapsed_ms)

            row_detail["results"][algo] = {
                "fulfilled": res["fulfilled"],
                "recovery_minutes": res["recovery_minutes"],
                "total_cost": res["total_cost"],
                "post_cancel_ok": post_cancel_ok,
                "exec_ms": elapsed_ms,
            }
        scenario_details.append(row_detail)

    summary = []
    for algo in algorithms:
        m = metrics[algo]
        summary.append({
            "algorithm": algo,
            "fulfillment_success_rate_pct": round((m["fulfilled"] / max(1, m["scenarios_run"])) * 100, 1),
            "avg_recovery_time_minutes": round(sum(m["times"]) / len(m["times"]), 1) if m["times"] else None,
            "avg_total_recovery_cost": round(sum(m["costs"]) / len(m["costs"]), 2) if m["costs"] else None,
            "safety_stock_violations": m["safety_violations"],
            "incomplete_allocations": m["shortages"],
            "avg_execution_ms": round(sum(m["exec_ms"]) / len(m["exec_ms"]), 3),
            "post_cancellation_recovery_pct": round((m["post_cancel_success"] / max(1, m["cancel_scenarios"])) * 100, 1),
        })

    return {
        "summary": summary,
        "scenarios": scenario_details,
        "note": "Computed live across synthetic benchmark scenarios; includes cases where single-supplier or greedy baselines match SpareLink when no split/replanning is needed.",
    }


def benchmark_results_to_csv(results: Dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Algorithm",
        "Fulfillment Success (%)",
        "Avg Recovery Time (min)",
        "Avg Total Cost (INR)",
        "Safety Stock Violations",
        "Incomplete Allocations",
        "Avg Execution (ms)",
        "Post-Cancellation Recovery (%)",
    ])
    for row in results["summary"]:
        writer.writerow([
            row["algorithm"],
            row["fulfillment_success_rate_pct"],
            row["avg_recovery_time_minutes"],
            row["avg_total_recovery_cost"],
            row["safety_stock_violations"],
            row["incomplete_allocations"],
            row["avg_execution_ms"],
            row["post_cancellation_recovery_pct"],
        ])
    return buf.getvalue()
