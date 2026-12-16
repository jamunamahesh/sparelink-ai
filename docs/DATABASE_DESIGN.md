# Database Design

SpareLink AI uses SQLAlchemy 2.x models with Alembic migration support, defaulting to SQLite (`sqlite:///./sparelink.db`) and supporting PostgreSQL via `DATABASE_URL`.

## Entity-Relationship Diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : has
    USERS ||--o{ ORGANIZATION_MEMBERS : belongs_to
    ORGANIZATIONS ||--o{ FACTORIES : owns
    FACTORIES ||--o{ PRODUCTION_LINES : contains
    FACTORIES ||--o{ MACHINES : operates
    MACHINES ||--o{ MACHINE_DEPENDENCIES : depends_on
    PARTS ||--|| PART_SPECIFICATIONS : has
    PARTS ||--|| DIGITAL_DNA : fingerprinted_by
    PARTS ||--|| PART_EMBEDDINGS : embedded_by
    ORGANIZATIONS ||--o{ INVENTORY : holds
    PARTS ||--o{ INVENTORY : stocked_as
    INVENTORY ||--o| SAFETY_STOCK_POLICIES : protected_by
    INCIDENTS ||--|| EMERGENCY_REQUESTS : details
    INCIDENTS ||--o{ MATCH_RESULTS : discovers
    INCIDENTS ||--o{ SUPPLIER_OFFERS : receives
    INCIDENTS ||--o{ RECOVERY_PLANS : plans
    RECOVERY_PLANS ||--o{ RECOVERY_PLAN_ALLOCATIONS : allocates
    RECOVERY_PLANS ||--o{ TECHNICAL_APPROVALS : tech_signoff
    RECOVERY_PLANS ||--o{ PROCUREMENT_APPROVALS : proc_signoff
    RECOVERY_PLANS ||--o{ RESERVATIONS : locks
    RESERVATIONS ||--|| ORDERS : creates
    ORDERS ||--|| DELIVERIES : ships_via
    DELIVERIES ||--o{ DELIVERY_EVENTS : logs
```
