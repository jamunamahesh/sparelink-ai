# System Architecture

## Overall Architecture

```mermaid
flowchart LR
    UI["Next.js 15 Command Center (React / TypeScript / Tailwind)"] --> API["FastAPI REST & WebSocket API"]
    API --> AUTH["JWT + bcrypt RBAC & Org Isolation"]
    API --> ORCH["Central Recovery Orchestrator (State Machine)"]
    ORCH --> DNA["Digital DNA & Compatibility Engine"]
    ORCH --> STS["Safe-to-Share Inventory Engine"]
    ORCH --> OPT["Split-Sourcing & Economic Optimizer"]
    ORCH --> HEAL["Self-Healing Replanning Engine"]
    ORCH --> GRAPH["NetworkX Recovery & Domino Graph"]
    API --> DB[("SQLite / PostgreSQL + Alembic")]
    API --> FS["Local File Uploads & OCR Parser"]
```

## Emergency Request & Reservation Workflow

```mermaid
flowchart TD
    A["CREATED (SOS Raised)"] --> B["IDENTIFICATION_REVIEW (OCR / Text / Barcode)"]
    B --> C["DISCOVERY & Digital DNA Matching"]
    C --> D["PLAN_GENERATED (Split Sourcing + Economic Optimizer)"]
    D --> E["TECHNICAL_APPROVAL (Maintenance Engineer)"]
    E --> F["PROCUREMENT_APPROVAL (Procurement Manager)"]
    F --> G["RESERVED (Atomic Conditional DB Lock)"]
    G --> H["DISPATCHED / IN_TRANSIT / DELIVERED (OTP Handover)"]
    H --> I["INSTALLED -> RESOLVED (Authorized Restart Stops Clock)"]
    G -. "Supplier Cancellation / Delay" .-> J["REPLANNING (Preserve Unaffected Reservations)"]
    J --> K["REAPPROVAL_REQUIRED -> Revised Plan Reservation"]
```

## Atomic Inventory Reservation Sequence

```mermaid
sequenceDiagram
    participant P as Procurement Manager
    participant API as FastAPI /reserve
    participant DB as SQLite/PostgreSQL Transaction
    P->>API: POST /api/plans/{id}/reserve (idempotency_key)
    API->>DB: Verify TechnicalApproval & ProcurementApproval
    API->>DB: BEGIN IMMEDIATE / FOR UPDATE
    API->>DB: Conditional UPDATE inventory SET reserved_qty += qty WHERE shareable >= qty
    DB-->>API: Rowcount == 1 (Lock Acquired)
    API->>DB: Create Reservation + Order + Delivery + OTP Hash
    API-->>P: 200 OK Committed Reservations
```
