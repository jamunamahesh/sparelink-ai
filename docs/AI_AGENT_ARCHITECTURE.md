# Six-Agent AI Orchestration Architecture

```mermaid
flowchart TD
    CO["Central Recovery Orchestrator (Deterministic State Machine)"]
    CO --> ID["1. Identification Agent (OCR / Text / Barcode)"]
    CO --> DISC["2. Discovery Agent (Nearby Stock & Borrowing)"]
    CO --> COMP["3. Compatibility Agent (Digital DNA Constraints)"]
    CO --> TRUST["4. Supplier & Trust Agent (Confirmations & Safe-to-Share)"]
    CO --> LOG["5. Logistics Agent (Recovery Graph & Parallel ETAs)"]
    CO --> ECON["6. Economic Optimization Agent (OR-Tools Split Sourcing)"]
    ECON --> GATE{"Human Approval Gate"}
    GATE -->|"Tech + Procurement Approved"| EXEC["Atomic Reservation & Dispatch"]
```

## Safety Boundaries
- Every `AgentExecution` record is persisted in SQLite/PostgreSQL with its real `method` (`OCR`, `AI_INFERENCE`, `DETERMINISTIC`, `SIMULATION`), duration, input/output summary, and `requires_manual_review` flag.
- Agents never independently certify engineering safety or commit financial transactions.
