# Benchmark Results Methodology

Benchmarking (`backend/app/algorithms/benchmarking.py`) evaluates 5 algorithms against identical synthetic test cases:
1. Cheapest Compatible Supplier
2. Nearest Compatible Supplier
3. Single-Supplier Sourcing
4. Static Multi-Supplier (No Replanning)
5. SpareLink Adaptive Constrained Optimization

Results are computed live when calling `POST /api/benchmark/run` or viewing `/benchmark`, and can be exported as CSV via `GET /api/benchmark/results?format=csv`. In single-supplier scenarios without cancellations, baseline algorithms can match SpareLink; SpareLink's advantage appears in fragmented multi-factory stock and post-cancellation self-healing recovery.
