# Judge Questions & Answers

**Q: Does SpareLink AI hardcode the SL-001 replacement plan?**  
No. Triggering Supplier D cancellation invokes `trigger_self_healing_replan()`, which preserves valid reservations, excludes the failed offer, queries remaining verified shareable inventory, and solves the split-sourcing optimization problem mathematically.

**Q: How do you prevent a lending factory from running out of its own parts?**  
The Safe-to-Share Engine computes `max(0, physical - reserved - protected_safety_stock - additional_committed_demand)` and revalidates it inside an atomic write transaction (`BEGIN IMMEDIATE` / `FOR UPDATE` + conditional `UPDATE`).

**Q: Can AI agents approve a substitution or purchase automatically?**  
No. Technical Engineering Approval (`maintenance_engineer`) and Procurement Approval (`procurement_manager`) are enforced in backend endpoints and inside `reserve_plan_atomically()`.

**Q: What happens if a supplier has matching dimensions (25×52×15) but the wrong seal (`6205-ZZ` vs `6205-2RS`)?**  
The Compatibility Engine rejects it as `INCOMPATIBLE` with an explicit seal-type mismatch reason and excludes it from executable plans.
