from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.core import utcnow


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    factory_id: Mapped[int] = mapped_column(ForeignKey("factories.id", ondelete="CASCADE"), nullable=False)
    machine_id: Mapped[Optional[int]] = mapped_column(ForeignKey("machines.id", ondelete="SET NULL"), nullable=True)
    production_line_id: Mapped[Optional[int]] = mapped_column(ForeignKey("production_lines.id", ondelete="SET NULL"), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="CREATED", nullable=False, index=True)
    urgency: Mapped[str] = mapped_column(String(32), default="CRITICAL", nullable=False)
    breakdown_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    recovery_deadline_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    restarted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    hourly_production_loss: Mapped[float] = mapped_column(Float, default=50000.0, nullable=False)
    traditional_recovery_hours: Mapped[float] = mapped_column(Float, default=24.0, nullable=False)
    installation_duration_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    active_plan_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    state_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    emergency_request = relationship("EmergencyRequest", back_populates="incident", uselist=False, cascade="all, delete-orphan")
    organization = relationship("Organization")
    factory = relationship("Factory")
    machine = relationship("Machine")


class EmergencyRequest(Base):
    __tablename__ = "emergency_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), unique=True, nullable=False)
    requested_part_id: Mapped[Optional[int]] = mapped_column(ForeignKey("parts.id", ondelete="SET NULL"), nullable=True)
    part_category: Mapped[str] = mapped_column(String(64), nullable=False)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    part_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    required_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    technical_specs: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    operating_requirements: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    input_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    voice_transcript: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    barcode_value: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    search_radius_km: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident = relationship("Incident", back_populates="emergency_request")
    requested_part = relationship("Part")


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[Optional[int]] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    doc_kind: Mapped[str] = mapped_column(String(64), default="part_label", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIExtraction(Base):
    __tablename__ = "ai_extractions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id: Mapped[Optional[int]] = mapped_column(ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)  # OCR, AI_INFERENCE, DETERMINISTIC
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracted_fields: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    uncertainty_flags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reviewed_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)  # PENDING, RUNNING, COMPLETED, FAILED, REVIEW_REQUIRED
    method: Mapped[str] = mapped_column(String(32), default="DETERMINISTIC", nullable=False)  # OCR, AI_INFERENCE, DETERMINISTIC, SIMULATION
    input_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_manual_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=True)


class GraphNode(Base):
    __tablename__ = "graph_nodes"
    __table_args__ = (UniqueConstraint("incident_id", "node_key", name="uq_graph_node_inc_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    incident_id: Mapped[Optional[int]] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True)
    node_key: Mapped[str] = mapped_column(String(120), nullable=False)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    properties: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class GraphEdge(Base):
    __tablename__ = "graph_edges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    incident_id: Mapped[Optional[int]] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True)
    source_key: Mapped[str] = mapped_column(String(120), nullable=False)
    target_key: Mapped[str] = mapped_column(String(120), nullable=False)
    relation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    properties: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class MatchResult(Base):
    __tablename__ = "match_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), nullable=False)
    compatibility_status: Mapped[str] = mapped_column(String(48), nullable=False)
    # EXACT_VERIFIED_MATCH, POTENTIAL_EQUIVALENT, INSUFFICIENT_INFO, INCOMPATIBLE
    semantic_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    spec_comparison: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    rejection_reasons: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_specs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_delivery_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    safe_to_share_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confirmation_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rescue_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    requires_engineering_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    inventory = relationship("Inventory")
    supplier_org = relationship("Organization")
    part = relationship("Part")


class SupplierOffer(Base):
    __tablename__ = "supplier_offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    confirmed_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    transport_cost: Mapped[float] = mapped_column(Float, default=250.0, nullable=False)
    prep_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    delivery_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    offer_type: Mapped[str] = mapped_column(String(32), default="PURCHASE", nullable=False)  # PURCHASE, LENDING, EXCHANGE, REPAIR
    status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False, index=True)
    # PENDING, CONFIRMED, REJECTED, EXPIRED, CANCELLED
    confirmation_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    inventory = relationship("Inventory")
    supplier_org = relationship("Organization")


class RecoveryPlan(Base):
    __tablename__ = "recovery_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    plan_code: Mapped[str] = mapped_column(String(48), unique=True, index=True, nullable=False)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    plan_name: Mapped[str] = mapped_column(String(255), nullable=False)
    strategy_type: Mapped[str] = mapped_column(String(64), nullable=False)
    # SPLIT_SOURCING, SINGLE_SUPPLIER, FACTORY_BORROWING, ENGINEER_EQUIVALENT, REPAIR_SERVICE, REVISED_ADAPTIVE
    status: Mapped[str] = mapped_column(String(48), default="PROPOSED", nullable=False, index=True)
    # PROPOSED, APPROVED, RESERVED, SUPERSEDED, PARTIALLY_FULFILLED, INFEASIBLE, CANCELLED
    is_recommended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_feasible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    total_allocated_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shortage_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sourcing_completion_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    installation_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    expected_restart_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    procurement_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transport_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    repair_install_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    projected_downtime_loss: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_recovery_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    baseline_downtime_loss: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    potential_gross_savings: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    potential_net_savings: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="LOW", nullable=False)
    risk_details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    selection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    replan_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    allocations = relationship("RecoveryPlanAllocation", back_populates="plan", cascade="all, delete-orphan")


class RecoveryPlanAllocation(Base):
    __tablename__ = "recovery_plan_allocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("recovery_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    offer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("supplier_offers.id", ondelete="SET NULL"), nullable=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False)
    supplier_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    allocated_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    transport_cost: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    arrival_offset_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    allocation_status: Mapped[str] = mapped_column(String(32), default="PLANNED", nullable=False)
    # PLANNED, PRESERVED, RESERVED, CANCELLED, REPLACED
    preserved_from_plan_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    plan = relationship("RecoveryPlan", back_populates="allocations")
    inventory = relationship("Inventory")
    supplier_org = relationship("Organization")


class RecoveryPlanVersion(Base):
    __tablename__ = "recovery_plan_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("recovery_plans.id", ondelete="CASCADE"), nullable=False)
    previous_plan_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    diff_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TechnicalApproval(Base):
    __tablename__ = "technical_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("recovery_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    approved_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)  # APPROVED, REJECTED
    compatibility_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProcurementApproval(Base):
    __tablename__ = "procurement_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("recovery_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    approved_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)  # APPROVED, REJECTED
    approved_amount: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reservation_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("recovery_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    reserved_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False, index=True)
    # ACTIVE, PRESERVED, RELEASED, CANCELLED, EXPIRED, FULFILLED
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    inventory = relationship("Inventory")
    supplier_org = relationship("Organization")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("recovery_plans.id", ondelete="CASCADE"), nullable=False)
    reservation_id: Mapped[int] = mapped_column(ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False)
    buyer_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    supplier_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    order_type: Mapped[str] = mapped_column(String(32), default="PURCHASE", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False)
    # CONFIRMED, CANCELLED, DELIVERED, COMPLETED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    delivery = relationship("Delivery", back_populates="order", uselist=False, cascade="all, delete-orphan")
    supplier_org = relationship("Organization", foreign_keys=[supplier_org_id])
    buyer_org = relationship("Organization", foreign_keys=[buyer_org_id])


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    delivery_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    dispatcher_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    pickup_location: Mapped[str] = mapped_column(String(255), nullable=False)
    destination_location: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="CONFIRMED", nullable=False)
    # CONFIRMED, PREPARING, READY_FOR_PICKUP, PICKED_UP, IN_TRANSIT, DELAYED, DELIVERED, INSTALLATION_PENDING, INSTALLED, PRODUCTION_RESTARTED, CANCELLED
    estimated_arrival_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_arrival_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    otp_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    otp_demo_hint: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # Only populated in DEMO_MODE for handover rehearsal
    otp_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    otp_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    delay_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    order = relationship("Order", back_populates="delivery")
    events = relationship("DeliveryEvent", back_populates="delivery", cascade="all, delete-orphan")


class DeliveryEvent(Base):
    __tablename__ = "delivery_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_id: Mapped[int] = mapped_column(ForeignKey("deliveries.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    delivery = relationship("Delivery", back_populates="events")


class BorrowingAgreement(Base):
    __tablename__ = "borrowing_agreements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agreement_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    incident_id: Mapped[Optional[int]] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True)
    lending_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    receiving_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), nullable=False)
    inventory_id: Mapped[Optional[int]] = mapped_column(ForeignKey("inventory.id", ondelete="SET NULL"), nullable=True)
    agreement_type: Mapped[str] = mapped_column(String(32), default="LENDING", nullable=False)
    # PURCHASE, LENDING, EXCHANGE, REPLACEMENT_BORROWING
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    return_terms: Mapped[str] = mapped_column(Text, nullable=False)
    expected_return_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deposit_or_replacement_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    lender_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    receiver_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING_APPROVAL", nullable=False)
    # PENDING_APPROVAL, ACTIVE, IN_TRANSIT, DELIVERED, RETURN_CONFIRMED, REJECTED
    delivery_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    return_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    lending_org = relationship("Organization", foreign_keys=[lending_org_id])
    receiving_org = relationship("Organization", foreign_keys=[receiving_org_id])
    part = relationship("Part")
