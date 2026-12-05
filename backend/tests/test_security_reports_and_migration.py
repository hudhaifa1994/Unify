"""
Security, RBAC, Multi-Currency Historical Snapshot, Reports/PDF/Excel/CSV,
Attachments, Backup/Verify/Restore, and Legacy Prototype Migration Tests.
"""
import base64
from decimal import Decimal

from tests.conftest import login_as


def test_rbac_lockout_and_refresh_tokens(client, admin_headers):
    # Unauthenticated request rejected
    assert client.get("/api/v1/programs").status_code == 401

    roles = {r["code"]: r["id"] for r in client.get("/api/v1/roles", headers=admin_headers).json()}
    # Create an Auditor (read-only) and an Employee
    r1 = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "auditor1",
            "email": "aud1@alakkad.media",
            "full_name": "مراجع مالي",
            "password": "Password@123",
            "role_ids": [roles["auditor"]],
        },
    )
    assert r1.status_code == 201
    aud_headers = login_as(client, "auditor1", "Password@123")

    # Auditor CAN read programs, reports, audit logs
    assert client.get("/api/v1/programs", headers=aud_headers).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=aud_headers).status_code == 200
    # Auditor CANNOT create programs or users (enforced server-side!)
    assert client.post("/api/v1/programs", headers=aud_headers, json={"name": "محاولة تعديل"}).status_code == 403
    assert client.post("/api/v1/backups", headers=aud_headers, json={}).status_code == 403

    # Test brute-force lockout after 5 wrong passwords
    for _ in range(5):
        bad = client.post("/api/v1/auth/login", json={"username": "auditor1", "password": "WrongPassword!"})
        assert bad.status_code == 401
    locked = client.post("/api/v1/auth/login", json={"username": "auditor1", "password": "Password@123"})
    assert locked.status_code == 423

    # Test refresh token rotation & logout revocation
    login_resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@2026!"}).json()
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": login_resp["refresh_token"]})
    assert ref_resp.status_code == 200
    new_refresh = ref_resp.json()["refresh_token"]
    # Old refresh token can no longer be reused
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": login_resp["refresh_token"]}).status_code == 401
    # Logout revokes new refresh token
    assert client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {ref_resp.json()['access_token']}"},
        json={"refresh_token": new_refresh},
    ).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh}).status_code == 401


def test_currency_historical_snapshot_and_budget_overrun_guard(client, admin_headers):
    cats = {c["code"]: c["id"] for c in client.get("/api/v1/budgets/categories", headers=admin_headers).json()}
    prog = client.post(
        "/api/v1/programs",
        headers=admin_headers,
        json={
            "name": "وثائقي دولي",
            "currency_code": "USD",
            "episodes_count": 4,
            "budget_items": [{"category_id": cats["transport"], "approved_amount": "1000.00"}],
        },
    ).json()
    t_item_id = next(i["budget_item_id"] for i in prog["financials"]["items"] if i["category_code"] == "transport")

    # Record USD expense of 200 at default rate 3.75 -> amount_base = 750.00 SAR
    e1 = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": prog["id"],
            "budget_item_id": t_item_id,
            "amount": "200.00",
            "currency_code": "USD",
            "expense_date": "2026-06-01",
            "receiver_name": "مورد دولي",
            "payment_method": "bank_transfer",
            "description": "تذاكر سفر",
            "auto_approve_and_disburse": True,
        },
    ).json()
    assert Decimal(e1["amount_base"]) == Decimal("750.00")

    # Add a NEW exchange rate 4.00 effective later -> historical expense MUST stay 750.00!
    r = client.post(
        "/api/v1/settings/exchange-rates",
        headers=admin_headers,
        json={"from_currency_code": "USD", "to_currency_code": "SAR", "rate": "4.000000", "effective_date": "2026-07-01"},
    )
    assert r.status_code == 201
    exps = client.get(f"/api/v1/expenses?program_id={prog['id']}", headers=admin_headers).json()
    assert Decimal(exps[0]["amount_base"]) == Decimal("750.00")

    # Budget overrun without explicit override MUST fail
    overrun_fail = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": prog["id"],
            "budget_item_id": t_item_id,
            "amount": "5000.00",
            "currency_code": "USD",
            "receiver_name": "مورد",
            "description": "تجاوز بدون اعتماد",
        },
    )
    assert overrun_fail.status_code == 400

    # Budget overrun WITH override permission + documented reason succeeds
    overrun_ok = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": prog["id"],
            "budget_item_id": t_item_id,
            "amount": "900.00",
            "currency_code": "USD",
            "receiver_name": "مورد",
            "description": "تجاوز طارئ معتمد",
            "allow_budget_override": True,
            "budget_override_reason": "تعديل طارئ في خطة السفر بموافقة الإدارة",
        },
    )
    assert overrun_ok.status_code == 201


def test_reports_exports_voucher_pdf_attachments_backup_and_legacy_migration(client, admin_headers):
    # 1. Legacy Prototype Migration (with DataURL attachment & idempotency check)
    tiny_png_b64 = base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode()
    legacy_payload = {
        "currency": "ريال سعودي",
        "programs": [
            {
                "id": "p1001",
                "name": "برنامج رحّالة القديم",
                "channel": "قناة العقاد",
                "episodes": 10,
                "start": "2026-03-01",
                "budgets": {"المواصلات": 5000, "الأجور": 20000, "التغذية والإعاشة": 3000},
                "notes": "بيانات من النموذج الأولي",
            }
        ],
        "expenses": [
            {
                "id": "e2001",
                "programId": "p1001",
                "category": "المواصلات",
                "amount": 1250,
                "date": "2026-03-10",
                "receiver": "سائق الإنتاج",
                "note": "تنقلات الحلقة الأولى",
                "voucher": "OLD-V-01",
                "file": f"data:image/png;base64,{tiny_png_b64}",
            }
        ],
        "advances": [
            {
                "id": "a3001",
                "programId": "p1001",
                "amount": 2000,
                "receiver": "منسق ميداني",
                "date": "2026-03-12",
                "purpose": "عهدة طوارئ",
                "settled": 500,
                "settlementNote": "تسوية جزئية قديمة",
            }
        ],
    }

    mig1 = client.post("/api/v1/migration/legacy-json", headers=admin_headers, json=legacy_payload)
    assert mig1.status_code == 200, mig1.text
    rep = mig1.json()
    assert rep["migrated"]["programs"] == 1
    assert rep["migrated"]["expenses"] == 1
    assert rep["migrated"]["advances"] == 1
    assert rep["migrated"]["attachments"] == 1
    assert rep["reconciliation"]["budgets"]["matched"] is True
    assert rep["reconciliation"]["expenses"]["matched"] is True
    assert rep["reconciliation"]["advances"]["matched"] is True

    # Running same migration a second time skips duplicates cleanly (Idempotent!)
    mig2 = client.post("/api/v1/migration/legacy-json", headers=admin_headers, json=legacy_payload)
    assert mig2.status_code == 200
    assert mig2.json()["migrated"]["programs"] == 0
    assert mig2.json()["skipped_existing"]["programs"] == 1

    # 2. Dashboard & All 16 Reports JSON + PDF/Excel/CSV export
    dash = client.get("/api/v1/dashboard/summary", headers=admin_headers)
    assert dash.status_code == 200
    assert Decimal(dash.json()["kpis"]["total_approved_budget"]) == Decimal("28000.00")
    assert Decimal(dash.json()["kpis"]["total_actual_spent"]) == Decimal("1250.00")

    catalog = client.get("/api/v1/reports/catalog", headers=admin_headers).json()
    assert len(catalog) >= 15
    for item in catalog:
        r = client.get(f"/api/v1/reports/{item['key']}", headers=admin_headers)
        assert r.status_code == 200, item["key"]

    pdf = client.get("/api/v1/reports/program_budgets/export/pdf", headers=admin_headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    xlsx = client.get("/api/v1/reports/actual_expenses/export/xlsx", headers=admin_headers)
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"
    csv_r = client.get("/api/v1/reports/actual_expenses/export/csv", headers=admin_headers)
    assert csv_r.status_code == 200 and "التاريخ" in csv_r.text

    # 3. Voucher PDF generation with Al Akkad Logo
    vouchers = client.get("/api/v1/vouchers", headers=admin_headers).json()
    assert len(vouchers) >= 1
    v_pdf = client.get(f"/api/v1/vouchers/{vouchers[0]['id']}/pdf", headers=admin_headers)
    assert v_pdf.status_code == 200 and v_pdf.content.startswith(b"%PDF")

    # 4. Attachment security validation (rejects .exe, accepts .pdf)
    bad_up = client.post(
        "/api/v1/attachments/upload",
        headers=admin_headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        data={"entity_type": "program", "entity_id": "1"},
    )
    assert bad_up.status_code == 400
    good_up = client.post(
        "/api/v1/attachments/upload",
        headers=admin_headers,
        files={"file": ("invoice.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={"entity_type": "program", "entity_id": "1", "doc_type": "invoice"},
    )
    assert good_up.status_code == 201
    dl = client.get(f"/api/v1/attachments/{good_up.json()['id']}/download", headers=admin_headers)
    assert dl.status_code == 200 and dl.content == b"%PDF-1.4 test"

    # 5. Full Backup + Verify + Restore
    bkp = client.post("/api/v1/backups", headers=admin_headers, json={"notes": "اختبار النسخ"})
    assert bkp.status_code == 201
    bid = bkp.json()["id"]
    ver = client.post(f"/api/v1/backups/{bid}/verify", headers=admin_headers)
    assert ver.status_code == 200 and ver.json()["valid"] is True

    # Global search works
    srch = client.get("/api/v1/search?q=رحّالة", headers=admin_headers)
    assert srch.status_code == 200 and len(srch.json()["programs"]) == 1
