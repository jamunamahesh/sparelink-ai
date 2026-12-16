# Security & Privacy Controls

1. **Authentication & Passwords:** `bcrypt` password hashing and `PyJWT` HS256 bearer tokens.
2. **Role-Based Authorization:** Enforced via `require_roles` / `ensure_any_role` across `maintenance_engineer`, `procurement_manager`, `supplier`, `storekeeper`, `dispatcher`, and `admin`.
3. **Organization Isolation:** Cross-organization modifications to private inventory or offers return `403 Forbidden`; external discovery endpoints omit private stock quantities, safety-stock policies, and internal demand commitments.
4. **Concurrency & Double-Booking Prevention:** `atomic_write_session` uses SQLite `BEGIN IMMEDIATE` (and PostgreSQL `FOR UPDATE`) with conditional SQL `UPDATE` and unique `idempotency_key` constraints.
5. **Untrusted Data & Prompt Injection:** Uploaded files are size-bounded (`10 MB`), OCR text is serialized as inert JSON data in Copilot prompts, and AI agents cannot certify safety or commit funds.
6. **Handover OTP Security:** Time-limited 6-digit OTPs are SHA-256 hashed and capped at 5 verification attempts.
