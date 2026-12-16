# API Documentation

Interactive OpenAPI / Swagger UI is served locally at `http://localhost:8000/docs` when the FastAPI backend is running.

## Endpoint Groups
- **Auth:** `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me`, `GET /api/auth/demo-accounts`
- **Inventory:** `GET /api/inventory`, `POST /api/inventory`, `PATCH /api/inventory/{id}`, `DELETE /api/inventory/{id}`, `POST /api/inventory/import`, `POST /api/inventory/import/confirm`, `GET /api/inventory/{id}/shareable`
- **Requests:** `POST /api/requests`, `GET /api/requests`, `GET /api/requests/{id}`, `POST /api/requests/{id}/identify`, `GET /api/requests/{id}/matches`, `POST /api/requests/{id}/broadcast`
- **Digital DNA:** `GET /api/parts`, `POST /api/parts/{id}/dna`, `GET /api/parts/{id}/dna`, `POST /api/compatibility/compare`
- **Planning & Graph:** `POST /api/requests/{id}/optimize`, `GET /api/requests/{id}/plans`, `GET /api/plans/{id}`, `POST /api/plans/{id}/select`, `POST /api/plans/{id}/replan`, `POST /api/plans/{id}/simulate`, `GET /api/requests/{id}/graph`
- **Suppliers:** `GET /api/supplier/requests`, `POST /api/requests/{id}/offers`, `PATCH /api/offers/{id}`, `POST /api/offers/{id}/cancel`, `POST /api/requests/{id}/simulate-supplier-cancellation`
- **Execution:** `POST /api/plans/{id}/technical-approval`, `POST /api/plans/{id}/procurement-approval`, `POST /api/plans/{id}/reserve`, `POST /api/reservations/{id}/release`, `GET /api/orders`, `GET /api/orders/{id}`, `PATCH /api/deliveries/{id}`, `POST /api/deliveries/{id}/verify-otp`, `POST /api/requests/{id}/restart-confirmation`, `GET/POST/PATCH /api/borrowing`
- **Intelligence & Admin:** `GET /api/analytics*`, `GET /api/requests/{id}/agents`, `POST /api/agents/{id}/retry`, `GET/POST /api/passports*`, `GET/PATCH /api/notifications*`, `POST /api/copilot/query`, `POST /api/benchmark/run`, `GET /api/benchmark/results`, `GET /api/admin/overview`, `PATCH /api/admin/organizations/{id}/verify`, `POST /api/demo/reset`, `WS /ws/{org_id}`
