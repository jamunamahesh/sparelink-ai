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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.core import utcnow


class Part(Base):
    __tablename__ = "parts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    part_number: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    normalized_part_number: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    manufacturer: Mapped[str] = mapped_column(String(120), nullable=False)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    standard_unit: Mapped[str] = mapped_column(String(32), default="pcs", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    specifications = relationship("PartSpecification", back_populates="part", uselist=False, cascade="all, delete-orphan")
    digital_dna = relationship("DigitalDNA", back_populates="part", uselist=False, cascade="all, delete-orphan")
    embedding = relationship("PartEmbedding", back_populates="part", uselist=False, cascade="all, delete-orphan")


class PartSpecification(Base):
    __tablename__ = "part_specifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), unique=True, nullable=False)
    bore_diameter_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    outer_diameter_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    width_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    seal_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    material: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    operating_temp_min_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    operating_temp_max_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dynamic_load_rating_kn: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_rpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    voltage_v: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    power_kw: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pressure_rating_bar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tolerance_class: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    certifications: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    application_constraints: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    extra_specs: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    source_document: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)

    part = relationship("Part", back_populates="specifications")


class DigitalDNA(Base):
    __tablename__ = "digital_dna"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), unique=True, nullable=False)
    canonical_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    fingerprint_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    completeness_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    part = relationship("Part", back_populates="digital_dna")


class PartEmbedding(Base):
    __tablename__ = "part_embeddings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), unique=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="local_tfidf", nullable=False)
    vector_json: Mapped[list] = mapped_column(JSON, nullable=False)
    text_corpus: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    part = relationship("Part", back_populates="embedding")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (Index("ix_inv_org_part", "organization_id", "part_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inventory_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_location: Mapped[str] = mapped_column(String(120), nullable=False)
    physical_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    protected_safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    additional_committed_demand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transport_base_cost: Mapped[float] = mapped_column(Float, nullable=False, default=250.0)
    estimated_prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    estimated_delivery_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    is_dormant: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    borrowing_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    visibility_scope: Mapped[str] = mapped_column(String(32), default="NETWORK_SHAREABLE", nullable=False)
    # NETWORK_SHAREABLE, REQUEST_SCOPED, PRIVATE
    confirmation_status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False)
    # CONFIRMED, PENDING_VERIFICATION, EXPIRED, UNVERIFIED_OCR
    confirmation_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_physical_confirmation_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organization = relationship("Organization")
    part = relationship("Part")

    @property
    def safe_to_share_qty(self) -> int:
        return max(
            0,
            self.physical_qty - self.reserved_qty - self.protected_safety_stock - self.additional_committed_demand,
        )


class SafetyStockPolicy(Base):
    __tablename__ = "safety_stock_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), unique=True, nullable=False)
    min_protected_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    criticality_tier: Mapped[str] = mapped_column(String(32), default="STANDARD", nullable=False)
    auto_lend_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    policy_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class InventoryImport(Base):
    __tablename__ = "inventory_imports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # csv, excel, ocr_register, ocr_label
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PREVIEW", nullable=False)  # PREVIEW, PUBLISHED, REJECTED
    parsed_rows: Mapped[list] = mapped_column(JSON, nullable=False)
    duplicate_warnings: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    error_rows: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DigitalPassport(Base):
    __tablename__ = "digital_passports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    passport_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), nullable=False)
    inventory_id: Mapped[Optional[int]] = mapped_column(ForeignKey("inventory.id", ondelete="SET NULL"), nullable=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="VERIFIED_RECORD", nullable=False)
    qr_payload: Mapped[str] = mapped_column(Text, nullable=False)
    inspection_records: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    ownership_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    borrowing_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    installation_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    technical_docs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    part = relationship("Part")


class SupplierPerformance(Base):
    __tablename__ = "supplier_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False)
    total_orders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fulfilled_orders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancelled_orders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    on_time_deliveries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_eta_error_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    stock_confirmation_accuracy: Mapped[float] = mapped_column(Float, default=0.95, nullable=False)
    compatibility_success_rate: Mapped[float] = mapped_column(Float, default=0.98, nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.94, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class DemandHistory(Base):
    __tablename__ = "demand_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="CASCADE"), nullable=False, index=True)
    month_label: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity_consumed: Mapped[int] = mapped_column(Integer, nullable=False)
    emergency_requests_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
