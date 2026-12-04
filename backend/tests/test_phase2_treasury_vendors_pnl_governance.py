from decimal import Decimal


def _create_user_with_role(client, headers, username, password, full_name, role_code):
    roles = client.get("/api/v1/roles", headers=headers).json()
    role_id = next(r["id"] for r in roles if r["code"] == role_code)
    resp = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": username,
            "email": f"{username}@alakkad.media",
            "full_name": full_name,
            "password": password,
            "role_ids": [role_id],
        },
    )
    assert resp.status_code == 201, resp.text
    login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_phase2_treasury_vendors_qr_revenues_pnl_locks_and_tiered_approvals(client, admin_headers):
    # 1. Verify default Treasury Accounts (Cashbox & Bank)
    tr0 = client.get("/api/v1/treasury/accounts", headers=admin_headers)
    assert tr0.status_code == 200
    accs = {a["code"]: a for a in tr0.json()["accounts"]}
    assert "CASH-MAIN" in accs and "BANK-MAIN" in accs
    cash_id = accs["CASH-MAIN"]["id"]
    bank_id = accs["BANK-MAIN"]["id"]
    assert Decimal(accs["CASH-MAIN"]["current_balance"]) == Decimal("250000.00")
    assert Decimal(accs["BANK-MAIN"]["current_balance"]) == Decimal("1000000.00")

    # Setup Program with Budget
    cats = {c["code"]: c["id"] for c in client.get("/api/v1/budgets/categories", headers=admin_headers).json()}
    prog = client.post(
        "/api/v1/programs",
        headers=admin_headers,
        json={
            "code": "AKD-P2-01",
            "name": "مسلسل العقاد الإنتاجي",
            "currency_code": "SAR",
            "episodes_count": 30,
            "budget_items": [
                {"category_id": cats["wages"], "approved_amount": "100000.00"},
                {"category_id": cats["transport"], "approved_amount": "80000.00"},
            ],
        },
    )
    assert prog.status_code == 201, prog.text
    pid = prog.json()["id"]
    b_items = {it["category_code"]: it["budget_item_id"] for it in client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()["items"]}
    transport_item_id = b_items["transport"]

    # 2. Vendor Directory + Linked Expense -> Auto Treasury Outflow + Official QR Verification
    vend = client.post(
        "/api/v1/vendors",
        headers=admin_headers,
        json={
            "name": "شركة النور لتأجير الكاميرات",
            "category": "cameras",
            "phone": "+966500112233",
            "tax_number": "310000998800003",
        },
    )
    assert vend.status_code == 201, vend.text
    vendor_id = vend.json()["id"]

    exp = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": transport_item_id,
            "vendor_id": vendor_id,
            "amount": "4000.00",
            "currency_code": "SAR",
            "expense_date": "2026-06-10",
            "payment_method": "cash",
            "description": "استئجار عدسات وكاميرا سينمائية",
            "auto_approve_and_disburse": True,
        },
    )
    assert exp.status_code == 201, exp.text
    assert exp.json()["receiver_name"] == "شركة النور لتأجير الكاميرات"
    v_id = exp.json()["voucher_id"]
    v_num = exp.json()["voucher_number"]

    # Cashbox automatically deducted by 4,000
    tr1 = {a["code"]: a for a in client.get("/api/v1/treasury/accounts", headers=admin_headers).json()["accounts"]}
    assert Decimal(tr1["CASH-MAIN"]["current_balance"]) == Decimal("246000.00")

    # Official Voucher PDF (with embedded QR code) + QR Verification API
    pdf_resp = client.get(f"/api/v1/vouchers/{v_id}/pdf", headers=admin_headers)
    assert pdf_resp.status_code == 200 and pdf_resp.content.startswith(b"%PDF")

    v_list = client.get(f"/api/v1/vouchers?search={v_num}", headers=admin_headers).json()
    sig = v_list[0]["verification_signature"]
    ver_ok = client.get(f"/api/v1/vouchers/verify/{v_num}?sig={sig}")
    assert ver_ok.status_code == 200
    assert ver_ok.json()["authentic"] is True
    assert ver_ok.json()["status"] == "issued"

    ver_bad = client.get(f"/api/v1/vouchers/verify/{v_num}?sig=BADSIGNATURE0000")
    assert ver_bad.status_code == 200
    assert ver_bad.json()["authentic"] is False

    # Vendor Statement JSON & PDF
    v_stmt = client.get(f"/api/v1/vendors/{vendor_id}/statement", headers=admin_headers)
    assert v_stmt.status_code == 200
    assert Decimal(v_stmt.json()["vendor"]["total_paid_base"]) == Decimal("4000.00")
    v_pdf = client.get(f"/api/v1/vendors/{vendor_id}/statement/pdf", headers=admin_headers)
    assert v_pdf.status_code == 200 and v_pdf.content.startswith(b"%PDF")

    # Treasury Transfer: 20,000 from BANK-MAIN to CASH-MAIN
    xfer = client.post(
        "/api/v1/treasury/transfer",
        headers=admin_headers,
        json={"from_account_id": bank_id, "to_account_id": cash_id, "amount": "20000.00", "description": "تغذية صندوق الإنتاج"},
    )
    assert xfer.status_code == 201
    assert Decimal(xfer.json()["from_account"]["current_balance"]) == Decimal("980000.00")
    assert Decimal(xfer.json()["to_account"]["current_balance"]) == Decimal("266000.00")

    # 3. Program Revenues & P&L Analysis
    rev1 = client.post(
        "/api/v1/revenues",
        headers=admin_headers,
        json={
            "program_id": pid,
            "revenue_type": "broadcast_sale",
            "client_name": "قناة البث الفضائية",
            "contract_ref": "CNT-2026-88",
            "amount": "120000.00",
            "currency_code": "SAR",
            "expected_date": "2026-06-15",
        },
    )
    assert rev1.status_code == 201, rev1.text
    rev2 = client.post(
        "/api/v1/revenues",
        headers=admin_headers,
        json={
            "program_id": pid,
            "revenue_type": "sponsorship",
            "client_name": "راعي الإنتاج الذهبي",
            "amount": "30000.00",
            "currency_code": "SAR",
            "expected_date": "2026-07-01",
        },
    )
    assert rev2.status_code == 201

    # Collect rev1 (120,000) into BANK-MAIN -> Bank goes 980,000 + 120,000 = 1,100,000
    col = client.post(
        f"/api/v1/revenues/{rev1.json()['id']}/collect",
        headers=admin_headers,
        json={"received_date": "2026-06-16", "treasury_account_id": bank_id},
    )
    assert col.status_code == 200 and col.json()["status"] == "received"
    tr2 = {a["code"]: a for a in client.get("/api/v1/treasury/accounts", headers=admin_headers).json()["accounts"]}
    assert Decimal(tr2["BANK-MAIN"]["current_balance"]) == Decimal("1100000.00")

    pnl = client.get(f"/api/v1/revenues/pnl/{pid}", headers=admin_headers).json()
    assert Decimal(pnl["contracted_revenue_base"]) == Decimal("150000.00")
    assert Decimal(pnl["received_revenue_base"]) == Decimal("120000.00")
    assert Decimal(pnl["actual_spent_base"]) == Decimal("4000.00")
    assert Decimal(pnl["realized_net_profit_base"]) == Decimal("116000.00")
    assert Decimal(pnl["projected_net_profit_base"]) == Decimal("146000.00")

    # 4. Fiscal Period Locking blocks postings inside locked date range
    lock = client.post(
        "/api/v1/governance/period-locks",
        headers=admin_headers,
        json={
            "period_name": "السنة المالية 2025",
            "start_date": "2025-01-01",
            "end_date": "2025-12-31",
            "reason": "إقفال الحسابات الختامية لعام 2025",
        },
    )
    assert lock.status_code == 201
    blocked = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": transport_item_id,
            "amount": "500.00",
            "currency_code": "SAR",
            "expense_date": "2025-08-20",
            "receiver_name": "مورد قديم",
            "description": "محاولة قيد في فترة مقفلة",
        },
    )
    assert blocked.status_code == 400
    assert "فترة مالية مقفلة" in blocked.json()["detail"]

    # 5. Multi-Level Tiered Approval Matrix (>= 25,000 requires Financial Manager then General Manager)
    fm_headers = _create_user_with_role(client, admin_headers, "fm_tier", "Fm@2026!", "المدير المالي", "financial_manager")
    gm_headers = _create_user_with_role(client, admin_headers, "gm_tier", "Gm@2026!", "المدير العام", "general_manager")

    big_exp = client.post(
        "/api/v1/expenses",
        headers=fm_headers,
        json={
            "program_id": pid,
            "budget_item_id": transport_item_id,
            "amount": "30000.00",
            "currency_code": "SAR",
            "expense_date": "2026-06-20",
            "receiver_name": "استوديو التصوير الرئيسي",
            "description": "حجز استوديو رئيسي 15 يوماً",
            "submit_immediately": True,
        },
    )
    assert big_exp.status_code == 201
    big_id = big_exp.json()["id"]

    # GM cannot skip Step 1 (Financial Manager)
    gm_early = client.post(f"/api/v1/expenses/{big_id}/approve", headers=gm_headers, json={})
    assert gm_early.status_code == 403

    # Step 1: Financial Manager approves -> stays pending_approval awaiting GM
    fm_step1 = client.post(f"/api/v1/expenses/{big_id}/approve", headers=fm_headers, json={"notes": "موافق مالياً"})
    assert fm_step1.status_code == 200
    assert fm_step1.json()["status"] == "pending_approval"

    # FM cannot approve Step 2 (General Manager required)
    fm_step2 = client.post(f"/api/v1/expenses/{big_id}/approve", headers=fm_headers, json={})
    assert fm_step2.status_code == 403

    # Step 2: General Manager approves -> becomes fully approved!
    gm_step2 = client.post(f"/api/v1/expenses/{big_id}/approve", headers=gm_headers, json={"notes": "موافق نهائياً"})
    assert gm_step2.status_code == 200
    assert gm_step2.json()["status"] == "approved"
