import io
import openpyxl

from app.models import Delivery, Incident, Inventory, Organization, Part, PartSpecification, Reservation
from app.services.digital_dna import build_canonical_dna, evaluate_compatibility
from app.services.safe_to_share import calculate_safe_to_share
from tests.conftest import login_as


def test_auth_and_role_permissions_and_org_isolation(client):
    # Login works for all seeded roles
    eng_hdr = login_as(client, "engineer@factorya.demo")
    me = client.get("/api/auth/me", headers=eng_hdr)
    assert me.status_code == 200
    assert me.json()["role"] == "maintenance_engineer"

    # Bad password rejected
    bad = client.post("/api/auth/login", json={"email": "engineer@factorya.demo", "password": "wrong"})
    assert bad.status_code == 401

    # Role permission: engineer cannot perform procurement approval
    plans_res = client.get("/api/requests/SL-001/plans", headers=eng_hdr)
    assert plans_res.status_code == 200
    plan_id = plans_res.json()["plans"][0]["id"]
    proc_deny = client.post(f"/api/plans/{plan_id}/procurement-approval", json={"decision": "APPROVED"}, headers=eng_hdr)
    assert proc_deny.status_code == 403

    # Org isolation: Factory B storekeeper cannot modify Factory A inventory or private stock
    fb_hdr = login_as(client, "storekeeper@factoryb.demo")
    fa_inv_resp = client.get("/api/inventory", headers=eng_hdr)
    fa_items = fa_inv_resp.json()["items"]
    assert len(fa_items) > 0
    fa_item_id = fa_items[0]["id"]
    cross_patch = client.patch(f"/api/inventory/{fa_item_id}", json={"physical_qty": 999}, headers=fb_hdr)
    assert cross_patch.status_code == 403


def test_inventory_crud_csv_excel_and_ocr_uncertainty(client):
    fb_hdr = login_as(client, "storekeeper@factoryb.demo")

    # Create
    create_resp = client.post(
        "/api/inventory",
        json={
            "part_number": "6208-2RS",
            "name": "Deep Groove Bearing 6208-2RS",
            "category": "bearing",
            "manufacturer": "SKF",
            "physical_qty": 12,
            "protected_safety_stock": 4,
            "unit_price": 750.0,
        },
        headers=fb_hdr,
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["safe_to_share_qty"] == 8

    # Update
    upd = client.patch(f"/api/inventory/{created['id']}", json={"protected_safety_stock": 6}, headers=fb_hdr)
    assert upd.status_code == 200
    assert upd.json()["safe_to_share_qty"] == 6

    # Archive
    arch = client.delete(f"/api/inventory/{created['id']}", headers=fb_hdr)
    assert arch.status_code == 200

    # CSV Import
    csv_content = "part_number,name,category,manufacturer,physical_qty,protected_safety_stock,unit_price\n6209-2RS,Bearing 6209-2RS,bearing,FAG,10,2,820\n"
    imp_csv = client.post(
        "/api/inventory/import",
        files={"file": ("stock.csv", csv_content.encode("utf-8"), "text/csv")},
        headers=fb_hdr,
    )
    assert imp_csv.status_code == 200
    assert len(imp_csv.json()["parsed_rows"]) == 1

    # Confirm CSV Import
    conf = client.post(
        "/api/inventory/import/confirm",
        json={"import_id": imp_csv.json()["import_id"], "rows": imp_csv.json()["parsed_rows"]},
        headers=fb_hdr,
    )
    assert conf.status_code == 200
    assert conf.json()["published_count"] == 1

    # Excel Import
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["part_number", "name", "category", "manufacturer", "physical_qty", "protected_safety_stock", "unit_price"])
    ws.append(["6210-2RS", "Bearing 6210-2RS", "bearing", "NSK", 7, 2, 910])
    buf = io.BytesIO()
    wb.save(buf)
    imp_xl = client.post(
        "/api/inventory/import",
        files={"file": ("stock.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=fb_hdr,
    )
    assert imp_xl.status_code == 200
    assert imp_xl.json()["source_type"] == "excel"
    assert imp_xl.json()["parsed_rows"][0]["part_number"] == "6210-2RS"

    # OCR uncertainty handling: never treat uncertain OCR as confirmed physical stock
    imp_ocr = client.post(
        "/api/inventory/import",
        files={"file": ("handwritten_6205.txt", b"handwritten note unclear qty", "text/plain")},
        headers=fb_hdr,
    )
    assert imp_ocr.status_code == 200
    assert imp_ocr.json()["requires_human_review"] is True
    assert imp_ocr.json()["parsed_rows"][0]["confirmed_physical"] is False


def test_safe_to_share_and_digital_dna_compatibility(db_session):
    # Prompt formula example: 20 - 2 - 8 - 5 = 5
    assert calculate_safe_to_share(20, 2, 8, 5) == 5
    assert calculate_safe_to_share(5, 2, 4, 2) == 0

    req_specs = {"bore_diameter_mm": 25.0, "outer_diameter_mm": 52.0, "width_mm": 15.0, "seal_type": "2RS"}
    p_exact = db_session.query(Part).filter(Part.part_number == "6205-2RS").first()
    p_zz = db_session.query(Part).filter(Part.part_number == "6205-ZZ").first()
    p_6206 = db_session.query(Part).filter(Part.part_number == "6206-2RS").first()
    p_unv = db_session.query(Part).filter(Part.part_number == "6205-UNV").first()

    # Deterministic hash check
    _, h1, _ = build_canonical_dna(p_exact, p_exact.specifications)
    _, h2, _ = build_canonical_dna(p_exact, p_exact.specifications)
    assert h1 == h2 and len(h1) == 64

    # Exact match
    r1 = evaluate_compatibility("bearing", "6205-2RS", req_specs, p_exact, p_exact.specifications, p_exact.digital_dna)
    assert r1["status"] == "EXACT_VERIFIED_MATCH"

    # Incompatible seal (ZZ vs 2RS)
    r2 = evaluate_compatibility("bearing", "6205-2RS", req_specs, p_zz, p_zz.specifications, p_zz.digital_dna)
    assert r2["status"] == "INCOMPATIBLE"

    # Incompatible bore (30mm vs 25mm)
    r3 = evaluate_compatibility("bearing", "6205-2RS", req_specs, p_6206, p_6206.specifications, p_6206.digital_dna)
    assert r3["status"] == "INCOMPATIBLE"

    # Insufficient info
    r4 = evaluate_compatibility("bearing", "6205-2RS", req_specs, p_unv, p_unv.specifications, p_unv.digital_dna)
    assert r4["status"] == "INSUFFICIENT_INFO"


def test_flagship_sl001_split_sourcing_approvals_reserve_cancel_replan_and_restart(client, db_session):
    eng_hdr = login_as(client, "engineer@factorya.demo")
    proc_hdr = login_as(client, "procurement@factorya.demo")
    sup_d_hdr = login_as(client, "supplier@supplierd.demo")
    disp_hdr = login_as(client, "dispatcher@sparelink.demo")

    # 1. Verify initial flagship optimization PLAN-SL-001-V1
    plans_resp = client.get("/api/requests/SL-001/plans", headers=eng_hdr)
    assert plans_resp.status_code == 200
    plans = plans_resp.json()["plans"]
    rec = next(p for p in plans if p["is_recommended"])
    assert rec["total_allocated_qty"] == 10
    assert rec["sourcing_completion_minutes"] == 30
    assert rec["expected_restart_minutes"] == 45
    assert rec["projected_downtime_loss"] == 37500.0
    assert rec["potential_gross_savings"] == 1162500.0

    alloc_map = {a["supplier_name"]: a["allocated_qty"] for a in rec["allocations"]}
    assert any("Factory B" in k and v == 4 for k, v in alloc_map.items())
    assert any("Factory C" in k and v == 3 for k, v in alloc_map.items())
    assert any("Supplier D" in k and v == 3 for k, v in alloc_map.items())

    # 2. Cannot reserve before approvals
    no_app = client.post(f"/api/plans/{rec['id']}/reserve", json={"idempotency_key": "idem-early-1"}, headers=proc_hdr)
    assert no_app.status_code == 409

    # 3. Technical + Procurement Approvals
    assert client.post(f"/api/plans/{rec['id']}/technical-approval", json={"decision": "APPROVED"}, headers=eng_hdr).status_code == 200
    assert client.post(f"/api/plans/{rec['id']}/procurement-approval", json={"decision": "APPROVED"}, headers=proc_hdr).status_code == 200

    # 4. Atomic Reservation + Idempotency
    res1 = client.post(f"/api/plans/{rec['id']}/reserve", json={"idempotency_key": "idem-sl001-v1"}, headers=proc_hdr)
    assert res1.status_code == 200
    assert len(res1.json()["reservations"]) == 3
    res_dup = client.post(f"/api/plans/{rec['id']}/reserve", json={"idempotency_key": "idem-sl001-v1"}, headers=proc_hdr)
    assert res_dup.status_code == 200
    assert [r["id"] for r in res_dup.json()["reservations"]] == [r["id"] for r in res1.json()["reservations"]]

    # 5. Supplier D Cancels -> Self-Healing Replan!
    cancel_resp = client.post(
        "/api/requests/SL-001/simulate-supplier-cancellation",
        json={"reason": "Forklift accident damaged depot bin", "cancellation_elapsed_minutes": 0},
        headers=sup_d_hdr,
    )
    assert cancel_resp.status_code == 200
    rev = cancel_resp.json()["revised_plan"]
    assert rev["total_allocated_qty"] == 10
    assert rev["sourcing_completion_minutes"] == 40
    assert rev["expected_restart_minutes"] == 55
    assert round(rev["projected_downtime_loss"]) == 45833
    assert round(rev["potential_gross_savings"]) == 1154167

    rev_allocs = {a["supplier_name"]: a["allocated_qty"] for a in rev["allocations"]}
    assert any("Factory B" in k and v == 4 for k, v in rev_allocs.items())
    assert any("Factory C" in k and v == 3 for k, v in rev_allocs.items())
    assert any("Factory E" in k and v == 3 for k, v in rev_allocs.items())

    # Unaffected Factory B & Factory C reservations were preserved!
    inc_obj = db_session.query(Incident).filter(Incident.incident_code == "SL-001").first()
    preserved = db_session.query(Reservation).filter(Reservation.incident_id == inc_obj.id, Reservation.status == "PRESERVED").all()
    assert len(preserved) == 2

    # 6. Revised plan requires renewed approvals before reserving replacement stock!
    rev_no_app = client.post(f"/api/plans/{rev['id']}/reserve", json={"idempotency_key": "idem-rev-1"}, headers=proc_hdr)
    assert rev_no_app.status_code == 409

    assert client.post(f"/api/plans/{rev['id']}/technical-approval", json={"decision": "APPROVED"}, headers=eng_hdr).status_code == 200
    assert client.post(f"/api/plans/{rev['id']}/procurement-approval", json={"decision": "APPROVED"}, headers=proc_hdr).status_code == 200
    rev_res = client.post(f"/api/plans/{rev['id']}/reserve", json={"idempotency_key": "idem-rev-1"}, headers=proc_hdr)
    assert rev_res.status_code == 200

    # 7. Delivery delay, OTP verification, and production restart confirmation
    orders = client.get(f"/api/orders?incident_id={inc_obj.id}", headers=disp_hdr).json()["items"]
    active_deliveries = [o["delivery"] for o in orders if o["delivery"] and o["delivery"]["status"] != "CANCELLED"]
    assert len(active_deliveries) == 3

    d0 = active_deliveries[0]
    assert client.patch(f"/api/deliveries/{d0['id']}", json={"status": "DELAYED", "delay_reason": "Heavy MIDC traffic", "revised_eta_minutes": 25}, headers=disp_hdr).status_code == 200
    bad_otp = client.post(f"/api/deliveries/{d0['id']}/verify-otp", json={"otp_code": "000000"}, headers=disp_hdr)
    assert bad_otp.status_code == 400
    good_otp = client.post(f"/api/deliveries/{d0['id']}/verify-otp", json={"otp_code": d0["otp_demo_hint"]}, headers=disp_hdr)
    assert good_otp.status_code == 200
    assert good_otp.json()["otp_verified"] is True

    # Delivery completion alone does NOT mark production restarted
    inc_check = client.get("/api/requests/SL-001", headers=eng_hdr).json()
    assert inc_check["status"] != "RESOLVED"

    # Authorized restart stops timer and marks RESOLVED
    restart = client.post("/api/requests/SL-001/restart-confirmation", json={"notes": "Spindle vibration nominal"}, headers=eng_hdr)
    assert restart.status_code == 200
    assert restart.json()["status"] == "RESOLVED"
    assert restart.json()["restarted_at"] is not None


def test_invalid_state_transition_concurrency_and_p1_p2_endpoints(client, db_session):
    eng_hdr = login_as(client, "engineer@factorya.demo")
    proc_hdr = login_as(client, "procurement@factorya.demo")

    # Create a new SOS incident requiring 1 unit of a scarce part
    sos = client.post(
        "/api/requests",
        json={
            "title": "Test Scarce Part SOS",
            "part_category": "bearing",
            "part_number": "6205-2RS",
            "required_quantity": 1,
            "hourly_production_loss": 20000.0,
            "technical_specs": {"bore_diameter_mm": 25.0, "outer_diameter_mm": 52.0, "width_mm": 15.0, "seal_type": "2RS"},
        },
        headers=eng_hdr,
    )
    assert sos.status_code == 201
    code = sos.json()["incident_code"]

    # Invalid state transition: cannot restart a CREATED incident directly
    from app.workflows.state_machine import transition_incident_state
    import pytest
    from fastapi import HTTPException
    inc_obj = db_session.query(Incident).filter(Incident.incident_code == code).first()
    with pytest.raises(HTTPException) as exc:
        transition_incident_state(inc_obj, "RESOLVED")
    assert exc.value.status_code == 409

    # Identification endpoint
    ident = client.post(
        f"/api/requests/{code}/identify",
        data={"notes": "SKF 6205-2RS 25x52x15 QTY 1"},
        headers=eng_hdr,
    )
    assert ident.status_code == 200
    assert ident.json()["extracted_fields"]["part_number"] == "6205-2RS"

    # P1/P2 endpoints: graph, simulator, copilot, benchmark, passports, borrowing, predictions, analytics
    assert client.get("/api/requests/SL-001/graph", headers=eng_hdr).status_code == 200
    assert client.get("/api/requests/SL-001/agents", headers=eng_hdr).status_code == 200
    assert client.get("/api/requests/SL-001/matches", headers=eng_hdr).status_code == 200
    plans = client.get("/api/requests/SL-001/plans", headers=eng_hdr).json()["plans"]
    sim = client.post(f"/api/plans/{plans[0]['id']}/simulate", json={"hourly_production_loss": 80000}, headers=eng_hdr)
    assert sim.status_code == 200
    assert sim.json()["mutates_database"] is False

    cop = client.post("/api/copilot/query", json={"question": "Why was this supplier selected?"}, headers=eng_hdr)
    assert cop.status_code == 200
    assert "SL-001" in cop.json()["answer"]

    bench = client.post("/api/benchmark/run", headers=eng_hdr)
    assert bench.status_code == 200
    assert len(bench.json()["summary"]) == 5

    csv_bench = client.get("/api/benchmark/results?format=csv", headers=eng_hdr)
    assert csv_bench.status_code == 200
    assert "SpareLink Adaptive Constrained Optimization" in csv_bench.text

    assert client.get("/api/analytics", headers=proc_hdr).status_code == 200
    assert client.get("/api/analytics/predictions", headers=proc_hdr).status_code == 200
    assert client.get("/api/analytics/network", headers=proc_hdr).status_code == 200
    assert client.get("/api/passports", headers=eng_hdr).status_code == 200
    assert client.get("/api/borrowing", headers=eng_hdr).status_code == 200


def test_concurrent_reservations_only_one_wins(test_engine, db_session):
    """Two concurrent transactions competing for the final shareable unit: only one succeeds."""
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import update
    from app.database import atomic_write_session

    inv = db_session.query(Inventory).filter(Inventory.inventory_code == "INV-SD-6205").first()
    # Set shareable stock to exactly 1 unit (physical=1, reserved=0, protected=0)
    inv.physical_qty = 1
    inv.reserved_qty = 0
    inv.protected_safety_stock = 0
    inv.additional_committed_demand = 0
    db_session.commit()
    inv_id = inv.id

    SessionRace = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    def try_reserve_one(_worker_idx: int) -> bool:
        s = SessionRace()
        try:
            with atomic_write_session(s):
                stmt = (
                    update(Inventory)
                    .where(
                        Inventory.id == inv_id,
                        (Inventory.physical_qty - Inventory.reserved_qty - Inventory.protected_safety_stock - Inventory.additional_committed_demand) >= 1,
                    )
                    .values(reserved_qty=Inventory.reserved_qty + 1)
                )
                res = s.execute(stmt)
                return res.rowcount == 1
        except Exception:
            return False
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(try_reserve_one, [1, 2]))

    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 1
    db_session.expire_all()
    inv_after = db_session.query(Inventory).filter(Inventory.id == inv_id).first()
    assert inv_after.reserved_qty == 1
    assert inv_after.safe_to_share_qty == 0


def test_demo_reset_isolation_preserves_real_users(client, db_session):
    from app.models import User

    # Register a real (non-demo) user
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "real.engineer@acmemfg.com",
            "full_name": "Real User",
            "password": "StrongPassword123!",
            "role": "maintenance_engineer",
            "organization_name": "Acme Real Mfg",
            "org_type": "factory",
            "city": "Pune",
            "state": "Maharashtra",
        },
    )
    assert reg.status_code == 201
    real_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Real non-demo user cannot trigger demo reset
    denied = client.post("/api/demo/reset", headers=real_hdr)
    assert denied.status_code == 403

    # Admin triggers isolated demo reset -> SL-001 resets cleanly AND real user remains intact
    admin_hdr = login_as(client, "admin@sparelink.demo")
    reset_resp = client.post("/api/demo/reset", headers=admin_hdr)
    assert reset_resp.status_code == 200
    assert reset_resp.json()["isolated_demo_only"] is True

    real_user_after = db_session.query(User).filter(User.email == "real.engineer@acmemfg.com").first()
    assert real_user_after is not None


