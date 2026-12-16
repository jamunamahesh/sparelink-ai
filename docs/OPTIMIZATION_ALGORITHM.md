# Optimization & Self-Healing Algorithms

## 1. Downtime-Aware Split-Sourcing Objective
Minimize:
`sum(q_i * unit_price_i + y_i * transport_cost_i) + repair_install_cost + hourly_downtime_loss * ((T_max + install_minutes) / 60)`

Subject to:
- `sum(q_i) == required_quantity` (or maximal feasible coverage when partial)
- `0 <= q_i <= safe_to_share_qty_i * y_i`
- `T_max >= delivery_minutes_i * y_i` (parallel deliveries complete at the maximum selected arrival time)
- Mandatory compatibility status (`EXACT_VERIFIED_MATCH`, or `POTENTIAL_EQUIVALENT` only when explicitly enabled for engineering review)

## 2. Self-Healing Replanning Flow

```mermaid
flowchart LR
    FAIL["Supplier D Cancels (3 units)"] --> PRESERVE["Preserve Valid Reservations (Factory B: 4, Factory C: 3)"]
    PRESERVE --> RELEASE["Release Failed Allocation & Order"]
    RELEASE --> REM["Remaining Requirement = 3 units"]
    REM --> REOPT["Re-Run Split-Sourcing Excluding Failed Supplier"]
    REOPT --> REV["Generate PLAN-SL-001-V3 (B:4 + C:3 + E:3, 55m Restart)"]
    REV --> REAPP["Transition to REAPPROVAL_REQUIRED -> Reserve Replacement"]
```
