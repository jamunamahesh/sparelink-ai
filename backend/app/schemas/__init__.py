from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4)


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: str
    organization_name: str = Field(min_length=2, max_length=160)
    org_type: str = "factory"
    city: str = "Pune"
    state: str = "Maharashtra"


class InventoryCreate(BaseModel):
    part_number: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=255)
    category: str = Field(min_length=2, max_length=64)
    manufacturer: str = Field(min_length=1, max_length=120)
    model_number: Optional[str] = None
    warehouse_location: str = "Main Store"
    physical_qty: int = Field(ge=0)
    protected_safety_stock: int = Field(ge=0, default=0)
    additional_committed_demand: int = Field(ge=0, default=0)
    unit_price: float = Field(ge=0)
    transport_base_cost: float = Field(ge=0, default=250.0)
    estimated_delivery_minutes: int = Field(ge=5, default=30)
    borrowing_eligible: bool = True
    visibility_scope: str = "NETWORK_SHAREABLE"
    is_dormant: bool = False
    specifications: Dict[str, Any] = Field(default_factory=dict)


class InventoryUpdate(BaseModel):
    warehouse_location: Optional[str] = None
    physical_qty: Optional[int] = Field(default=None, ge=0)
    protected_safety_stock: Optional[int] = Field(default=None, ge=0)
    additional_committed_demand: Optional[int] = Field(default=None, ge=0)
    unit_price: Optional[float] = Field(default=None, ge=0)
    borrowing_eligible: Optional[bool] = None
    visibility_scope: Optional[str] = None
    confirmation_status: Optional[str] = None
    is_dormant: Optional[bool] = None


class EmergencyRequestCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    factory_id: Optional[int] = None
    machine_id: Optional[int] = None
    production_line_id: Optional[int] = None
    urgency: str = "CRITICAL"
    hourly_production_loss: float = Field(gt=0, default=50000.0)
    traditional_recovery_hours: float = Field(gt=0, default=24.0)
    installation_duration_minutes: int = Field(ge=1, default=15)
    part_category: str = "bearing"
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    part_number: Optional[str] = None
    required_quantity: int = Field(ge=1, default=1)
    technical_specs: Dict[str, Any] = Field(default_factory=dict)
    operating_requirements: Dict[str, Any] = Field(default_factory=dict)
    input_notes: Optional[str] = None
    voice_transcript: Optional[str] = None
    barcode_value: Optional[str] = None
    search_radius_km: float = Field(gt=0, default=100.0)


class CompatibilityCompareRequest(BaseModel):
    requested_category: str
    requested_part_number: Optional[str] = None
    requested_specs: Dict[str, Any] = Field(default_factory=dict)
    candidate_part_id: int


class SupplierOfferCreate(BaseModel):
    inventory_id: int
    confirmed_qty: int = Field(ge=1)
    unit_price: float = Field(ge=0)
    transport_cost: float = Field(ge=0, default=250.0)
    prep_minutes: int = Field(ge=1, default=5)
    delivery_minutes: int = Field(ge=5, default=30)
    offer_type: str = "PURCHASE"
    valid_for_minutes: int = Field(ge=5, default=180)
    comments: Optional[str] = None


class SupplierOfferUpdate(BaseModel):
    status: Optional[str] = None
    confirmed_qty: Optional[int] = Field(default=None, ge=0)
    unit_price: Optional[float] = Field(default=None, ge=0)
    delivery_minutes: Optional[int] = Field(default=None, ge=5)
    comments: Optional[str] = None


class CancelOfferRequest(BaseModel):
    reason: str = "Unexpected supplier stock unavailability"
    cancellation_elapsed_minutes: int = Field(ge=0, default=0)


class ApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")
    notes: Optional[str] = None


class ReservePlanRequest(BaseModel):
    idempotency_key: str = Field(min_length=4, max_length=128)


class DeliveryUpdateRequest(BaseModel):
    status: str
    notes: Optional[str] = None
    delay_reason: Optional[str] = None
    revised_eta_minutes: Optional[int] = Field(default=None, ge=1)


class OTPVerifyRequest(BaseModel):
    otp_code: str = Field(min_length=4, max_length=12)


class RestartConfirmRequest(BaseModel):
    notes: Optional[str] = "Installation verified and production restarted"


class SimulationRequest(BaseModel):
    hourly_production_loss: Optional[float] = Field(default=None, gt=0)
    required_quantity: Optional[int] = Field(default=None, ge=1)
    installation_duration_minutes: Optional[int] = Field(default=None, ge=1)
    supplier_price_multiplier: float = Field(default=1.0, gt=0)
    delivery_duration_delta_minutes: int = 0
    transport_cost_delta: float = 0.0
    protected_safety_stock_delta: int = 0
    cancelled_supplier_org_ids: List[int] = Field(default_factory=list)
    include_equivalents: bool = False


class BorrowingCreateRequest(BaseModel):
    incident_id: Optional[int] = None
    lending_org_id: int
    part_id: int
    inventory_id: Optional[int] = None
    agreement_type: str = "LENDING"
    quantity: int = Field(ge=1)
    return_terms: str = "Return equivalent new verified unit within 14 days"
    deposit_or_replacement_cost: float = Field(ge=0, default=0.0)


class BorrowingUpdateRequest(BaseModel):
    action: str  # approve_lender, approve_receiver, mark_delivered, confirm_return, reject


class CopilotQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    incident_id: Optional[int] = None


class PassportCreateRequest(BaseModel):
    part_id: int
    inventory_id: Optional[int] = None
    batch_number: str = "BATCH-2026-01"
    inspection_notes: Optional[str] = "Initial dimensional and seal verification passed"
