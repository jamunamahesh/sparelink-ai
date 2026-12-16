export type UserRole =
  | "maintenance_engineer"
  | "procurement_manager"
  | "supplier"
  | "storekeeper"
  | "dispatcher"
  | "admin";

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  organization_id: number | null;
  organization_name: string | null;
  organization_type: string | null;
  demo_mode?: boolean;
}

export interface IncidentItem {
  id: number;
  incident_code: string;
  title: string;
  status: string;
  urgency: string;
  organization_id: number;
  organization_name: string | null;
  factory_id: number;
  factory_name: string | null;
  machine_id: number | null;
  machine_name: string | null;
  machine_code: string | null;
  breakdown_started_at: string;
  restarted_at: string | null;
  elapsed_seconds: number;
  elapsed_hours: number;
  hourly_production_loss: number;
  current_downtime_loss: number;
  traditional_recovery_hours: number;
  traditional_baseline_loss: number;
  installation_duration_minutes: number;
  active_plan_id: number | null;
  state_history: Array<Record<string, unknown>>;
  is_synthetic: boolean;
  request: {
    part_category: string;
    manufacturer: string | null;
    model_number: string | null;
    part_number: string | null;
    required_quantity: number;
    technical_specs: Record<string, unknown>;
    operating_requirements: Record<string, unknown>;
    input_notes: string | null;
    voice_transcript: string | null;
    barcode_value: string | null;
    search_radius_km: number;
  } | null;
}

export interface PlanAllocation {
  id: number;
  offer_id: number | null;
  inventory_id: number;
  supplier_org_id: number;
  supplier_name: string | null;
  org_type: string | null;
  part_number: string | null;
  allocated_qty: number;
  unit_price: number;
  transport_cost: number;
  delivery_minutes: number;
  allocation_status: string;
  preserved_from_plan_id: number | null;
}

export interface RecoveryPlan {
  id: number;
  plan_code: string;
  incident_id: number;
  version_number: number;
  plan_name: string;
  strategy_type: string;
  status: string;
  is_recommended: boolean;
  is_feasible: boolean;
  total_allocated_qty: number;
  shortage_qty: number;
  sourcing_completion_minutes: number;
  installation_minutes: number;
  expected_restart_minutes: number;
  procurement_cost: number;
  transport_cost: number;
  repair_install_cost: number;
  projected_downtime_loss: number;
  total_recovery_cost: number;
  baseline_downtime_loss: number;
  potential_gross_savings: number;
  potential_net_savings: number;
  risk_level: string;
  risk_details: {
    risk_score?: number;
    risk_level?: string;
    average_supplier_reliability?: number;
    backup_available_qty?: number;
    critical_suppliers?: string[];
    risk_factors?: string[];
  };
  explanation: string;
  replan_reason: string | null;
  created_at: string | null;
  approvals: {
    technical_approved: boolean;
    technical_decision: string;
    procurement_approved: boolean;
    procurement_decision: string;
  };
  allocations: PlanAllocation[];
  reservations: Array<{
    id: number;
    reservation_code: string;
    supplier_org_id: number;
    supplier_name: string | null;
    reserved_qty: number;
    status: string;
  }>;
}

export interface MatchResultItem {
  id: number;
  inventory_id: number;
  supplier_org_id: number;
  supplier_name: string | null;
  org_type: string | null;
  part_id: number;
  part_number: string | null;
  part_name: string | null;
  manufacturer: string | null;
  compatibility_status: string;
  semantic_score: number;
  spec_comparison: Record<string, { requested: unknown; candidate: unknown; status: string; note?: string }>;
  rejection_reasons: string[];
  missing_specs: string[];
  distance_km: number;
  estimated_delivery_minutes: number;
  safe_to_share_qty: number;
  unit_price: number | null;
  confirmation_valid: boolean;
  rescue_category: string | null;
  requires_engineering_approval: boolean;
}

export interface InventoryItem {
  id: number;
  inventory_code: string;
  organization_id: number;
  organization_name: string | null;
  part_id: number;
  part_number: string | null;
  part_name: string | null;
  category: string | null;
  manufacturer: string | null;
  warehouse_location: string;
  physical_qty?: number;
  reserved_qty?: number;
  protected_safety_stock?: number;
  additional_committed_demand?: number;
  safe_to_share_qty: number;
  unit_price: number;
  estimated_delivery_minutes: number;
  borrowing_eligible: boolean;
  confirmation_status: string;
  is_dormant: boolean;
  visibility_scope: string;
  low_stock_warning?: boolean;
}
