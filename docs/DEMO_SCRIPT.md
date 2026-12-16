# Guided Live Demonstration Script (3–5 Minutes)

1. **Reset & Sign In:** Open `/login` and click `engineer@factorya.demo` (or click **Reset Demo** in the top bar).
2. **Scene 1 — Live Downtime Timer:** Open `/dashboard` and show `SL-001` (CNC Milling Center #1, 10× `6205-2RS`, ₹50,000/hr loss) with the live persisted stopwatch.
3. **Scene 2 — OCR Label Extraction:** Open `/identification`, upload `data/sample_labels/bearing_6205_2rs_label.txt`, and inspect extracted JSON + evidence + confidence.
4. **Scene 3 & 4 — Digital DNA & Incompatible Rejection:** Open `/digital-dna` and `/matches` to show `6205-2RS` SHA-256 Digital DNA, `6205-ZZ` seal mismatch rejection, `6206-2RS` bore mismatch rejection, and expired stock filtering.
5. **Scene 5 — Safe-to-Share Protection:** Open `/safe-to-share` (switch briefly to `storekeeper@factoryb.demo`) to show 8 physical − 4 protected = 4 shareable.
6. **Scene 6 — Multi-Factory Split Sourcing:** Open `/plans` to show `PLAN-SL-001-V1`: Factory B (4, 15m) + Factory C (3, 20m) + Supplier D (3, 30m) = 10 units, 30m parallel sourcing + 15m install = 45m restart, ₹37,500 projected downtime loss, ₹11,62,500 gross savings.
7. **Scene 7 & 8 — Dual Approvals & Atomic Reservation:** On `/approvals`, approve Technical (`engineer@factorya.demo`), switch to `procurement@factorya.demo`, approve Procurement, and click **Reserve Inventory Atomically**.
8. **Scene 9, 10, 11 — Supplier D Cancellation & Self-Healing:** Open `/recovery-control` and click **Demo: Simulate Supplier D Cancellation**. Show Factory B (4) and Factory C (3) reservations preserved, Supplier D invalidated, Factory E (3, 40m) selected -> 55m restart, ~₹45,833 downtime loss.
9. **Scene 12 — Re-Approval & Replacement Reservation:** Return to `/approvals` to approve the revised plan and reserve Factory E replacement units.
10. **Scene 13 & 14 — Simulated Delivery, OTP & Restart:** Open `/deliveries`, update shipment status, verify OTP using the demo hint, and click **Confirm Installation & Restart Production** to stop the timer.
11. **Scene 15 — Analytics, Graph, Copilot & Benchmark:** Tour `/graph`, `/copilot`, `/analytics`, and `/benchmark`.
