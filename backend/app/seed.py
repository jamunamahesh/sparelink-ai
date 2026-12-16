from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
from sqlalchemy.orm import Session

from app.models import (
    AIExtraction,
    AgentExecution,
    AuditLog,
    BorrowingAgreement,
    Delivery,
    DeliveryEvent,
    DemandHistory,
    DigitalPassport,
    EmergencyRequest,
    Factory,
    GraphEdge,
    GraphNode,
    Incident,
    Inventory,
    InventoryImport,
    Machine,
    MachineDependency,
    MatchResult,
    Notification,
    Order,
    Organization,
    OrganizationMember,
    Part,
    PartSpecification,
    ProcurementApproval,
    ProductionLine,
    RecoveryPlan,
    RecoveryPlanAllocation,
    RecoveryPlanVersion,
    Reservation,
    SafetyStockPolicy,
    SupplierOffer,
    SupplierPerformance,
    TechnicalApproval,
    UploadedDocument,
    User,
)
from app.orchestrator.recovery_orchestrator import CentralRecoveryOrchestrator
from app.security.auth import hash_password
from app.services.digital_dna import normalize_part_number, upsert_part_dna_and_embedding


def _clear_synthetic_demo_data(db: Session) -> None:
    """Deletes ONLY synthetic/demo rows while preserving real users, organizations, and incidents."""
    syn_org_ids = [o.id for o in db.query(Organization.id).filter(Organization.is_synthetic.is_(True)).all()]
    syn_inc_ids = [i.id for i in db.query(Incident.id).filter(Incident.is_synthetic.is_(True)).all()]

    if syn_inc_ids:
        db.query(DeliveryEvent).filter(
            DeliveryEvent.delivery_id.in_(db.query(Delivery.id).filter(Delivery.incident_id.in_(syn_inc_ids)))
        ).delete(synchronize_session=False)
        db.query(Delivery).filter(Delivery.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(Order).filter(Order.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(Reservation).filter(Reservation.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(TechnicalApproval).filter(TechnicalApproval.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(ProcurementApproval).filter(ProcurementApproval.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(RecoveryPlanVersion).filter(RecoveryPlanVersion.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(RecoveryPlanAllocation).filter(
            RecoveryPlanAllocation.plan_id.in_(db.query(RecoveryPlan.id).filter(RecoveryPlan.incident_id.in_(syn_inc_ids)))
        ).delete(synchronize_session=False)
        db.query(RecoveryPlan).filter(RecoveryPlan.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(SupplierOffer).filter(SupplierOffer.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(MatchResult).filter(MatchResult.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(GraphEdge).filter(GraphEdge.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(GraphNode).filter(GraphNode.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(AgentExecution).filter(AgentExecution.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(AIExtraction).filter(AIExtraction.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(UploadedDocument).filter(UploadedDocument.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(BorrowingAgreement).filter(BorrowingAgreement.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(EmergencyRequest).filter(EmergencyRequest.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(Notification).filter(Notification.incident_id.in_(syn_inc_ids)).delete(synchronize_session=False)
        db.query(Incident).filter(Incident.id.in_(syn_inc_ids)).delete(synchronize_session=False)

    if syn_org_ids:
        syn_fac_ids = [f.id for f in db.query(Factory.id).filter(Factory.organization_id.in_(syn_org_ids)).all()]
        if syn_fac_ids:
            syn_mach_ids = [m.id for m in db.query(Machine.id).filter(Machine.factory_id.in_(syn_fac_ids)).all()]
            if syn_mach_ids:
                db.query(MachineDependency).filter(
                    (MachineDependency.upstream_machine_id.in_(syn_mach_ids))
                    | (MachineDependency.downstream_machine_id.in_(syn_mach_ids))
                ).delete(synchronize_session=False)
            db.query(Machine).filter(Machine.factory_id.in_(syn_fac_ids)).delete(synchronize_session=False)
            db.query(ProductionLine).filter(ProductionLine.factory_id.in_(syn_fac_ids)).delete(synchronize_session=False)
            db.query(Factory).filter(Factory.id.in_(syn_fac_ids)).delete(synchronize_session=False)

        db.query(DigitalPassport).filter(DigitalPassport.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(DemandHistory).filter(DemandHistory.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(SupplierPerformance).filter(SupplierPerformance.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(SafetyStockPolicy).filter(SafetyStockPolicy.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(Inventory).filter(Inventory.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(InventoryImport).filter(InventoryImport.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(BorrowingAgreement).filter(
            (BorrowingAgreement.lending_org_id.in_(syn_org_ids)) | (BorrowingAgreement.receiving_org_id.in_(syn_org_ids))
        ).delete(synchronize_session=False)
        db.query(Notification).filter(Notification.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(AuditLog).filter(AuditLog.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(OrganizationMember).filter(OrganizationMember.organization_id.in_(syn_org_ids)).delete(synchronize_session=False)
        db.query(Organization).filter(Organization.id.in_(syn_org_ids)).delete(synchronize_session=False)

    db.query(User).filter(User.is_demo.is_(True)).delete(synchronize_session=False)
    db.flush()


def seed_database(db: Session, force_reset: bool = False, reset_demo_only: bool = False) -> dict:
    if force_reset:
        # Full destructive reset (used only by CLI/test scripts)
        from app.database import Base, engine
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
    elif reset_demo_only:
        _clear_synthetic_demo_data(db)
    elif db.query(Organization).filter(Organization.is_synthetic.is_(True)).count() > 0:
        return {"seeded": False, "message": "Database already populated"}

    now = datetime.now(timezone.utc)
    demo_pw = hash_password("DemoPass@123")

    # 1. Organizations: 5 factories, 3 spare-part dealers, 2 repair workshops
    orgs_data = [
        ("ORG-FA", "Factory A — Apex Precision Industries", "factory", "Pimpri-Chinchwad", "Maharashtra", 18.6298, 73.7997, 0.96),
        ("ORG-FB", "Factory B — Bharat Precision Gears", "factory", "Bhosari, Pune", "Maharashtra", 18.6372, 73.8421, 0.96),
        ("ORG-FC", "Factory C — Chakan Auto Components", "factory", "Chakan, Pune", "Maharashtra", 18.7606, 73.8636, 0.95),
        ("ORG-SD", "Supplier D — Deccan Bearing Distributors", "dealer", "Hadapsar, Pune", "Maharashtra", 18.5089, 73.9259, 0.86),
        ("ORG-FE", "Factory E — Eastern Industrial Forge", "factory", "Ranjangaon, Pune", "Maharashtra", 18.7535, 74.2485, 0.94),
        ("ORG-FF", "Factory F — Sahyadri Metal Works", "factory", "Talegaon, Pune", "Maharashtra", 18.7376, 73.6754, 0.93),
        ("ORG-DG", "Dealer G — Western Industrial Bearings", "dealer", "Pimpri, Pune", "Maharashtra", 18.6186, 73.8037, 0.89),
        ("ORG-DH", "Dealer H — Kalyani Mechatronics Supply", "dealer", "Satara Road, Pune", "Maharashtra", 18.4792, 73.8586, 0.91),
        ("ORG-WI", "Workshop I — Precision Spindle Rebuilders", "workshop", "Bhosari MIDC, Pune", "Maharashtra", 18.6410, 73.8350, 0.95),
        ("ORG-WJ", "Workshop J — Navkar CNC & Drive Repair", "workshop", "Chakan MIDC, Pune", "Maharashtra", 18.7510, 73.8510, 0.92),
    ]
    orgs = {}
    for code, name, otype, city, state, lat, lon, trust in orgs_data:
        org = Organization(
            code=code,
            name=name,
            org_type=otype,
            city=city,
            state=state,
            address=f"MIDC Industrial Zone, {city}",
            latitude=lat,
            longitude=lon,
            verified=True,
            trust_score=trust,
            is_synthetic=True,
        )
        db.add(org)
        db.flush()
        orgs[code] = org

    # 2. Demo Users for EVERY Role
    users_data = [
        ("engineer@factorya.demo", "Aarav Deshmukh (Maintenance Engineer)", "maintenance_engineer", "ORG-FA"),
        ("procurement@factorya.demo", "Meera Kulkarni (Procurement Manager)", "procurement_manager", "ORG-FA"),
        ("storekeeper@factoryb.demo", "Rajesh Patil (Factory B Storekeeper)", "storekeeper", "ORG-FB"),
        ("storekeeper@factorye.demo", "Vikram Joshi (Factory E Storekeeper)", "storekeeper", "ORG-FE"),
        ("supplier@supplierd.demo", "Suresh Nair (Supplier D Manager)", "supplier", "ORG-SD"),
        ("dispatcher@sparelink.demo", "Kiran Pawar (Logistics Dispatcher)", "dispatcher", "ORG-FA"),
        ("admin@sparelink.demo", "Ananya Rao (Network Administrator)", "admin", "ORG-FA"),
    ]
    users = {}
    for email, full_name, role, org_code in users_data:
        u = User(email=email, full_name=full_name, password_hash=demo_pw, role=role, is_active=True, is_demo=True)
        db.add(u)
        db.flush()
        db.add(OrganizationMember(organization_id=orgs[org_code].id, user_id=u.id, member_role=role))
        users[email] = u

    # 3. Factories, Production Lines, Machines, Dependencies (for Domino Effect Analysis)
    factories = {}
    for idx, fcode in enumerate(["ORG-FA", "ORG-FB", "ORG-FC", "ORG-FE", "ORG-FF"], start=1):
        org = orgs[fcode]
        fac = Factory(
            organization_id=org.id,
            code=f"FAC-{idx}",
            name=org.name.split(" — ")[1],
            city=org.city,
            latitude=org.latitude,
            longitude=org.longitude,
            industry_sector="Precision Automotive & CNC Machining",
        )
        db.add(fac)
        db.flush()
        factories[fcode] = fac

    line_a1 = ProductionLine(factory_id=factories["ORG-FA"].id, code="LINE-A1", name="Precision Spindle Assembly Line A", hourly_output_value=50000.0, criticality="CRITICAL")
    line_a2 = ProductionLine(factory_id=factories["ORG-FA"].id, code="LINE-A2", name="Automated Assembly Line B", hourly_output_value=32000.0, criticality="HIGH")
    line_a3 = ProductionLine(factory_id=factories["ORG-FA"].id, code="LINE-A3", name="Final Packaging & QC Line C", hourly_output_value=18000.0, criticality="MEDIUM")
    db.add_all([line_a1, line_a2, line_a3])
    db.flush()

    m_spindle = Machine(factory_id=factories["ORG-FA"].id, production_line_id=line_a1.id, machine_code="CNC-SPINDLE-A1", name="CNC Milling Center #1", machine_type="CNC Spindle", manufacturer="Mazak", hourly_downtime_cost=50000.0, status="DOWN")
    m_grinder = Machine(factory_id=factories["ORG-FA"].id, production_line_id=line_a2.id, machine_code="GRIND-B2", name="Cylindrical Grinder B2", machine_type="Grinder", manufacturer="Schaudt", hourly_downtime_cost=32000.0, status="AT_RISK")
    m_pack = Machine(factory_id=factories["ORG-FA"].id, production_line_id=line_a3.id, machine_code="PACK-C3", name="Robotic Palletizer C3", machine_type="Packaging", manufacturer="KUKA", hourly_downtime_cost=18000.0, status="AT_RISK")
    m_conv = Machine(factory_id=factories["ORG-FB"].id, machine_code="PRESS-B1", name="Hydraulic Forge Press B1", machine_type="Hydraulic Press", manufacturer="Schuler", hourly_downtime_cost=28000.0, status="OPERATIONAL")
    db.add_all([m_spindle, m_grinder, m_pack, m_conv])
    db.flush()

    db.add_all([
        MachineDependency(upstream_machine_id=m_spindle.id, downstream_machine_id=m_grinder.id, downstream_line_id=line_a2.id, dependency_type="FEEDS_WIP", impact_factor=1.0, affected_customer_orders=4, is_synthetic=True),
        MachineDependency(upstream_machine_id=m_grinder.id, downstream_machine_id=m_pack.id, downstream_line_id=line_a3.id, dependency_type="FEEDS_PACKAGING", impact_factor=0.8, affected_customer_orders=3, is_synthetic=True),
    ])

    # 4. Parts Catalog + Digital DNA + Embeddings
    catalog_specs = [
        ("6205-2RS", "Deep Groove Ball Bearing 6205-2RS", "bearing", "SKF", "Explorer-6205", dict(bore_diameter_mm=25.0, outer_diameter_mm=52.0, width_mm=15.0, seal_type="2RS", material="Chrome Steel SAE 52100", operating_temp_min_c=-30.0, operating_temp_max_c=120.0, dynamic_load_rating_kn=14.8, max_rpm=8500, tolerance_class="P6", certifications=["ISO-15", "ISO-9001"], verification_status="VERIFIED")),
        ("6205-ZZ", "Deep Groove Ball Bearing 6205-ZZ (Metal Shield)", "bearing", "SKF", "6205-ZZ", dict(bore_diameter_mm=25.0, outer_diameter_mm=52.0, width_mm=15.0, seal_type="ZZ", material="Chrome Steel SAE 52100", operating_temp_min_c=-30.0, operating_temp_max_c=120.0, dynamic_load_rating_kn=14.8, max_rpm=11000, tolerance_class="P6", verification_status="VERIFIED")),
        ("6206-2RS", "Deep Groove Ball Bearing 6206-2RS (30mm Bore)", "bearing", "FAG", "6206-2RSR", dict(bore_diameter_mm=30.0, outer_diameter_mm=62.0, width_mm=16.0, seal_type="2RS", material="Chrome Steel", operating_temp_max_c=120.0, dynamic_load_rating_kn=20.3, max_rpm=7500, tolerance_class="P6", verification_status="VERIFIED")),
        ("6205-2RS-PREM", "Equivalent Precision Bearing 6205-2RS (FAG)", "bearing", "FAG", "6205-2RSR-C3", dict(bore_diameter_mm=25.0, outer_diameter_mm=52.0, width_mm=15.0, seal_type="2RS", material="Chrome Steel", operating_temp_min_c=-25.0, operating_temp_max_c=120.0, dynamic_load_rating_kn=15.1, max_rpm=8500, tolerance_class="P6", verification_status="VERIFIED")),
        ("6205-UNV", "Unverified Bearing 6205 (Missing Seal & Load Spec)", "bearing", "Generic", "6205-X", dict(bore_diameter_mm=25.0, outer_diameter_mm=52.0, width_mm=15.0, verification_status="UNVERIFIED")),
        ("6306-2RS", "Heavy Duty Ball Bearing 6306-2RS", "bearing", "NSK", "6306-DDU", dict(bore_diameter_mm=30.0, outer_diameter_mm=72.0, width_mm=19.0, seal_type="2RS", material="Chrome Steel", operating_temp_max_c=120.0, dynamic_load_rating_kn=26.7, max_rpm=6700, verification_status="VERIFIED")),
        ("MTR-7.5KW-IE3", "3-Phase Induction Motor 7.5 kW IE3", "motor", "Siemens", "1LE1003", dict(power_kw=7.5, voltage_v=415.0, max_rpm=1450, operating_temp_max_c=85.0, material="Cast Iron", certifications=["IEC-60034"], verification_status="VERIFIED")),
        ("SNS-IND-M12", "Inductive Proximity Sensor M12 PNP", "sensor", "Omron", "E2B-M12KS04", dict(voltage_v=24.0, operating_temp_max_c=70.0, material="Nickel-Brass", certifications=["CE", "IP67"], verification_status="VERIFIED")),
        ("BLT-SPZ-1250", "Narrow V-Belt SPZ 1250", "belt", "Gates", "SPZ1250", dict(width_mm=9.7, material="EPDM Rubber", operating_temp_max_c=95.0, verification_status="VERIFIED")),
        ("VLV-SOL-24V", "Hydraulic Directional Solenoid Valve 24V", "valve", "Bosch", "4WE6D6X", dict(pressure_rating_bar=315.0, bore_diameter_mm=6.0, voltage_v=24.0, material="Nodular Cast Iron", verification_status="VERIFIED")),
        ("PMP-CEN-3KW", "Coolant Centrifugal Pump 3.0 kW", "pump", "Grundfos", "CR-5-8", dict(power_kw=3.0, pressure_rating_bar=16.0, material="Stainless Steel 304", verification_status="VERIFIED")),
        ("GER-HEL-M4", "Precision Helical Gear Module 4 Z24", "gear", "BharatGears", "BG-M4-24", dict(bore_diameter_mm=35.0, outer_diameter_mm=104.0, width_mm=40.0, material="20MnCr5 Alloy Steel", max_rpm=3000, verification_status="VERIFIED")),
        ("SEL-VITON-25", "Viton Rotary Shaft Oil Seal 25x47x7", "seal", "Freudenberg", "BA25X47X7", dict(bore_diameter_mm=25.0, outer_diameter_mm=47.0, width_mm=7.0, material="FKM Viton", operating_temp_max_c=200.0, verification_status="VERIFIED")),
        ("ELC-VFD-11KW", "Variable Frequency Drive 11 kW 415V", "electrical", "ABB", "ACS380-040S", dict(voltage_v=415.0, power_kw=11.0, certifications=["CE", "UL", "IEC-61800"], verification_status="VERIFIED")),
    ]

    parts = {}
    for pn, name, cat, mfg, mod, spec_kwargs in catalog_specs:
        norm = normalize_part_number(pn)
        p = db.query(Part).filter(Part.normalized_part_number == norm).first()
        if not p:
            p = Part(
                part_number=pn,
                normalized_part_number=norm,
                name=name,
                category=cat,
                manufacturer=mfg,
                model_number=mod,
                description=f"{name} by {mfg}",
            )
            db.add(p)
            db.flush()
            db.add(PartSpecification(part_id=p.id, **spec_kwargs))
            db.flush()
            upsert_part_dna_and_embedding(db, p)
        parts[pn] = p

    # 5. Seed Flagship SL-001 Inventory (Exact math from Master Prompt Section 44)
    # Factory B: physical 8, protected 4 => shareable 4, delivery 15m
    # Factory C: physical 6, protected 3 => shareable 3, delivery 20m
    # Supplier D: physical 3, protected 0 => shareable 3, delivery 30m
    # Factory E: physical 5, protected 2 => shareable 3, delivery 40m
    inv_seed = [
        ("INV-FB-6205", "ORG-FB", "6205-2RS", "Bhosari Bay 2", 8, 0, 4, 0, 420.0, 250.0, 15, True, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), False),
        ("INV-FC-6205", "ORG-FC", "6205-2RS", "Chakan Rack B4", 6, 0, 3, 0, 430.0, 300.0, 20, True, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), False),
        ("INV-SD-6205", "ORG-SD", "6205-2RS", "Hadapsar Depot A", 3, 0, 0, 0, 410.0, 350.0, 30, False, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), False),
        ("INV-FE-6205", "ORG-FE", "6205-2RS", "Ranjangaon Store 1", 5, 0, 2, 0, 440.0, 450.0, 40, True, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), True),
        # Incompatible / Expired / Insufficient Info candidates for SL-001
        ("INV-DG-6205ZZ", "ORG-DG", "6205-ZZ", "Pimpri Shelf 3", 12, 0, 0, 0, 360.0, 200.0, 12, False, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), False),
        ("INV-DG-6206", "ORG-DG", "6206-2RS", "Pimpri Shelf 4", 10, 0, 0, 0, 520.0, 200.0, 14, False, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), False),
        ("INV-DG-6205-EXP", "ORG-DG", "6205-2RS", "Pimpri Quarantine Bin", 4, 0, 0, 0, 390.0, 200.0, 12, False, "NETWORK_SHAREABLE", "EXPIRED", now - timedelta(hours=2), False),
        ("INV-DH-6205PREM", "ORG-DH", "6205-2RS-PREM", "Satara Rd Vault 1", 6, 0, 0, 0, 495.0, 400.0, 35, False, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), False),
        ("INV-DH-6205UNV", "ORG-DH", "6205-UNV", "Satara Rd Old Stock", 5, 0, 0, 0, 340.0, 400.0, 35, False, "NETWORK_SHAREABLE", "CONFIRMED", now + timedelta(hours=12), True),
    ]

    # Expand to >= 105 inventory records across all 10 organizations & 14 part types
    other_pns = ["6306-2RS", "MTR-7.5KW-IE3", "SNS-IND-M12", "BLT-SPZ-1250", "VLV-SOL-24V", "PMP-CEN-3KW", "GER-HEL-M4", "SEL-VITON-25", "ELC-VFD-11KW", "6205-ZZ", "6206-2RS"]
    org_codes = list(orgs.keys())
    counter = 10
    for o_idx, ocode in enumerate(org_codes):
        for p_idx, pn in enumerate(other_pns):
            if len(inv_seed) >= 106:
                break
            counter += 1
            phys = 4 + ((o_idx + p_idx) % 14)
            prot = 1 + ((o_idx + p_idx) % 3) if ocode.startswith("ORG-F") else 0
            add_dem = 1 if (counter % 5 == 0 and phys > prot + 2) else 0
            is_dormant = (counter % 4 == 0)
            conf_status = "EXPIRED" if (counter % 17 == 0) else "CONFIRMED"
            exp_dt = (now - timedelta(days=2)) if conf_status == "EXPIRED" else (now + timedelta(days=3))
            inv_seed.append((
                f"INV-{ocode.split('-')[1]}-{counter}",
                ocode,
                pn,
                f"Bay {(o_idx % 4) + 1}-Rack {(p_idx % 6) + 1}",
                phys,
                0,
                prot,
                add_dem,
                round(350.0 + p_idx * 420.0 + o_idx * 15.0, 2),
                round(200.0 + o_idx * 35.0, 2),
                15 + ((o_idx * 7 + p_idx * 3) % 45),
                ocode.startswith("ORG-F"),
                "PRIVATE" if (counter % 19 == 0) else "NETWORK_SHAREABLE",
                conf_status,
                exp_dt,
                is_dormant,
            ))

    inv_map = {}
    for (
        icode, ocode, pn, loc, phys, res_q, prot, add_dem, price, trans, deliv, borrow, vis, cstat, cexp, dormant
    ) in inv_seed:
        inv = Inventory(
            inventory_code=icode,
            organization_id=orgs[ocode].id,
            part_id=parts[pn].id,
            warehouse_location=loc,
            physical_qty=phys,
            reserved_qty=res_q,
            protected_safety_stock=prot,
            additional_committed_demand=add_dem,
            unit_price=price,
            transport_base_cost=trans,
            estimated_delivery_minutes=deliv,
            is_dormant=dormant,
            borrowing_eligible=borrow,
            visibility_scope=vis,
            confirmation_status=cstat,
            confirmation_expires_at=cexp,
            last_physical_confirmation_at=now - timedelta(hours=1),
        )
        db.add(inv)
        db.flush()
        inv_map[icode] = inv
        if prot > 0:
            db.add(SafetyStockPolicy(
                organization_id=orgs[ocode].id,
                inventory_id=inv.id,
                min_protected_qty=prot,
                criticality_tier="CRITICAL" if pn == "6205-2RS" else "STANDARD",
                auto_lend_enabled=borrow,
                policy_notes="Protected operational safety stock policy",
            ))

    # 6. Supplier Performance & Demand History (synthetic baselines)
    for code, org in orgs.items():
        if code == "ORG-FA":
            continue
        is_d = code == "ORG-SD"
        db.add(SupplierPerformance(
            organization_id=org.id,
            total_orders=24 if not is_d else 18,
            fulfilled_orders=23 if not is_d else 15,
            cancelled_orders=1 if not is_d else 3,
            on_time_deliveries=22 if not is_d else 13,
            avg_eta_error_minutes=2.5 if not is_d else 6.8,
            stock_confirmation_accuracy=0.96 if not is_d else 0.85,
            compatibility_success_rate=0.99,
            reliability_score=org.trust_score,
            is_synthetic=True,
        ))

    for m_idx, month in enumerate(["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]):
        for pn, base_q in [("6205-2RS", 12), ("6306-2RS", 5), ("SNS-IND-M12", 8), ("BLT-SPZ-1250", 7), ("VLV-SOL-24V", 3)]:
            db.add(DemandHistory(
                organization_id=orgs["ORG-FA"].id,
                part_id=parts[pn].id,
                month_label=month,
                quantity_consumed=base_q + (m_idx % 3),
                emergency_requests_count=2 if pn == "6205-2RS" else (1 if m_idx % 2 == 0 else 0),
                is_synthetic=True,
            ))

    # 7. Digital Passports for key parts
    for idx, (icode, pn) in enumerate([("INV-FB-6205", "6205-2RS"), ("INV-FC-6205", "6205-2RS"), ("INV-FE-6205", "6205-2RS")], start=1):
        inv = inv_map[icode]
        p = parts[pn]
        qr_payload = json.dumps({"passport": f"PASS-2026-00{idx}", "part": pn, "dna_hash": p.digital_dna.fingerprint_hash[:16]})
        db.add(DigitalPassport(
            passport_code=f"PASS-2026-00{idx}",
            part_id=p.id,
            inventory_id=inv.id,
            organization_id=inv.organization_id,
            batch_number=f"SKF-IN-2026-B{idx}",
            verification_status="VERIFIED_RECORD",
            qr_payload=qr_payload,
            inspection_records=[{"date": now.date().isoformat(), "inspector": "QA Lab", "result": "PASS", "notes": "Micrometer bore 25.00mm, OD 52.00mm, 2RS seal intact"}],
            ownership_history=[{"org": orgs["ORG-FB" if idx == 1 else "ORG-FC" if idx == 2 else "ORG-FE"].name, "acquired": "2026-09-14"}],
            borrowing_history=[],
            installation_history=[],
            technical_docs=["SKF_6205-2RS_Datasheet.pdf"],
        ))

    # 8. Flagship Incident SL-001
    sl001 = Incident(
        incident_code="SL-001",
        organization_id=orgs["ORG-FA"].id,
        factory_id=factories["ORG-FA"].id,
        machine_id=m_spindle.id,
        production_line_id=line_a1.id,
        created_by=users["engineer@factorya.demo"].id,
        title="CNC Milling Center #1 Main Spindle Bearing Failure (6205-2RS)",
        status="CREATED",
        urgency="CRITICAL",
        breakdown_started_at=now - timedelta(minutes=12),
        recovery_deadline_at=now + timedelta(hours=2),
        hourly_production_loss=50000.0,
        traditional_recovery_hours=24.0,
        installation_duration_minutes=15,
        state_history=[{"from": None, "to": "CREATED", "actor_id": users["engineer@factorya.demo"].id, "reason": "Emergency SOS raised", "timestamp": (now - timedelta(minutes=12)).isoformat()}],
        is_synthetic=True,
    )
    db.add(sl001)
    db.flush()

    db.add(EmergencyRequest(
        incident_id=sl001.id,
        requested_part_id=parts["6205-2RS"].id,
        part_category="bearing",
        manufacturer="SKF",
        model_number="Explorer-6205",
        part_number="6205-2RS",
        required_quantity=10,
        technical_specs={
            "bore_diameter_mm": 25.0,
            "outer_diameter_mm": 52.0,
            "width_mm": 15.0,
            "seal_type": "2RS",
            "dynamic_load_rating_kn": 14.0,
            "max_rpm": 8000,
        },
        operating_requirements={"environment": "Coolant spray — double rubber seal mandatory", "max_temp_c": 110},
        input_notes="Main spindle rear bearing pack seized; require 10 verified 6205-2RS bearings immediately.",
        search_radius_km=100.0,
    ))
    db.flush()

    # Seed confirmed supplier offers for SL-001 (B: 4, C: 3, D: 3, E: 3)
    for icode, qty, price, trans, dmin, otype in [
        ("INV-FB-6205", 4, 420.0, 250.0, 15, "LENDING"),
        ("INV-FC-6205", 3, 430.0, 300.0, 20, "LENDING"),
        ("INV-SD-6205", 3, 410.0, 350.0, 30, "PURCHASE"),
        ("INV-FE-6205", 3, 440.0, 450.0, 40, "LENDING"),
    ]:
        inv = inv_map[icode]
        db.add(SupplierOffer(
            incident_id=sl001.id,
            inventory_id=inv.id,
            supplier_org_id=inv.organization_id,
            confirmed_qty=qty,
            unit_price=price,
            transport_cost=trans,
            prep_minutes=5,
            delivery_minutes=dmin,
            offer_type=otype,
            status="CONFIRMED",
            confirmation_expires_at=now + timedelta(hours=6),
            comments="Physical stock verified in store",
        ))

    db.add(AgentExecution(
        incident_id=sl001.id,
        agent_name="Identification Agent",
        task_name="Parse breakdown report & generate Spare Part Digital DNA",
        status="COMPLETED",
        method="DETERMINISTIC",
        input_summary={"part_number": "6205-2RS", "qty": 10},
        output_summary={"dna_hash": parts["6205-2RS"].digital_dna.fingerprint_hash[:16], "specs_verified": True},
        duration_ms=14,
        requires_manual_review=False,
    ))
    db.flush()

    # Run the real central orchestrator to generate PLAN-SL-001-V1 (B:4 + C:3 + D:3)!
    CentralRecoveryOrchestrator.run_discovery_and_planning_pipeline(
        db=db,
        incident=sl001,
        actor_id=users["engineer@factorya.demo"].id,
    )

    # 9. Additional synthetic incidents for Analytics, Priority Queue & History
    sl002 = Incident(
        incident_code="SL-002",
        organization_id=orgs["ORG-FB"].id,
        factory_id=factories["ORG-FB"].id,
        machine_id=m_conv.id,
        created_by=users["storekeeper@factoryb.demo"].id,
        title="Hydraulic Forge Press Directional Solenoid Valve Failure",
        status="PLAN_GENERATED",
        urgency="HIGH",
        breakdown_started_at=now - timedelta(minutes=38),
        hourly_production_loss=28000.0,
        traditional_recovery_hours=18.0,
        installation_duration_minutes=25,
        state_history=[{"from": None, "to": "CREATED", "reason": "Synthetic competing incident", "timestamp": (now - timedelta(minutes=38)).isoformat()}],
        is_synthetic=True,
    )
    db.add(sl002)
    db.flush()
    db.add(EmergencyRequest(
        incident_id=sl002.id,
        requested_part_id=parts["VLV-SOL-24V"].id,
        part_category="valve",
        manufacturer="Bosch",
        part_number="VLV-SOL-24V",
        required_quantity=2,
        technical_specs={"pressure_rating_bar": 300.0, "bore_diameter_mm": 6.0},
        input_notes="Competing synthetic incident for Priority Queue",
    ))

    # Historical resolved incident SL-000 for analytics & impact metrics
    sl000 = Incident(
        incident_code="SL-000",
        organization_id=orgs["ORG-FA"].id,
        factory_id=factories["ORG-FA"].id,
        machine_id=m_grinder.id,
        created_by=users["engineer@factorya.demo"].id,
        title="Cylindrical Grinder Proximity Sensor Replacement (Resolved)",
        status="RESOLVED",
        urgency="HIGH",
        breakdown_started_at=now - timedelta(days=3, hours=1),
        restarted_at=now - timedelta(days=3, minutes=12),
        hourly_production_loss=32000.0,
        traditional_recovery_hours=16.0,
        installation_duration_minutes=15,
        state_history=[{"from": None, "to": "CREATED", "reason": "Historical incident", "timestamp": (now - timedelta(days=3, hours=1)).isoformat()}, {"from": "INSTALLED", "to": "RESOLVED", "reason": "Restart verified", "timestamp": (now - timedelta(days=3, minutes=12)).isoformat()}],
        is_synthetic=True,
    )
    db.add(sl000)
    db.flush()
    db.add(EmergencyRequest(
        incident_id=sl000.id,
        requested_part_id=parts["SNS-IND-M12"].id,
        part_category="sensor",
        manufacturer="Omron",
        part_number="SNS-IND-M12",
        required_quantity=4,
        technical_specs={"voltage_v": 24.0},
    ))

    # Sample Borrowing Agreement for Mutual Aid page
    db.add(BorrowingAgreement(
        agreement_code="MA-2026-001",
        incident_id=sl001.id,
        lending_org_id=orgs["ORG-FB"].id,
        receiving_org_id=orgs["ORG-FA"].id,
        part_id=parts["6205-2RS"].id,
        inventory_id=inv_map["INV-FB-6205"].id,
        agreement_type="REPLACEMENT_BORROWING",
        quantity=4,
        return_terms="Receiving factory replenishes 4 verified new SKF 6205-2RS units within 14 days",
        expected_return_date=now + timedelta(days=14),
        deposit_or_replacement_cost=1680.0,
        lender_approved=True,
        receiver_approved=False,
        status="PENDING_APPROVAL",
    ))

    db.add(Notification(
        organization_id=orgs["ORG-SD"].id,
        incident_id=sl001.id,
        event_type="SOS_RECEIVED",
        severity="CRITICAL",
        title="Emergency SOS SL-001: 10x 6205-2RS Bearings",
        message="Factory A requires 6205-2RS bearings urgently. Your 3-unit offer is part of PLAN-SL-001-V1.",
    ))

    db.commit()
    return {
        "seeded": True,
        "organizations": len(orgs),
        "inventory_records": len(inv_seed),
        "flagship_incident": "SL-001",
    }
