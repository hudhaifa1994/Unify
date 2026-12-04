from decimal import Decimal

from app.core.security import compute_totp


def test_phase3_episode_costing_contract_pdf_trial_balance_and_2fa(client, admin_headers):
    # 1. Create Program (10 episodes, 50,000 SAR -> 5,000 planned/episode)
    cats = {c["code"]: c["id"] for c in client.get("/api/v1/budgets/categories", headers=admin_headers).json()}
    prog = client.post(
        "/api/v1/programs",
        headers=admin_headers,
        json={
            "code": "AKD-P3-01",
            "name": "وثائقي العقاد – موسم 2026",
            "currency_code": "SAR",
            "episodes_count": 10,
            "budget_items": [
                {"category_id": cats["wages"], "approved_amount": "30000.00"},
                {"category_id": cats["transport"], "approved_amount": "20000.00"},
            ],
        },
    )
    assert prog.status_code == 201, prog.text
    pid = prog.json()["id"]
    b_items = {
        it["category_code"]: it["budget_item_id"]
        for it in client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()["items"]
    }

    # Record expenses tagged with episode_number & shooting_day
    e1 = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": b_items["transport"],
            "amount": "6200.00",
            "currency_code": "SAR",
            "expense_date": "2026-07-05",
            "receiver_name": "فريق التصوير الجوي",
            "payment_method": "cash",
            "episode_number": 1,
            "shooting_day": 1,
            "description": "تصوير جوي للحلقة الأولى",
            "auto_approve_and_disburse": True,
        },
    )
    assert e1.status_code == 201 and e1.json()["episode_number"] == 1
    e2 = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": b_items["transport"],
            "amount": "2500.00",
            "currency_code": "SAR",
            "expense_date": "2026-07-06",
            "receiver_name": "مواصلات الميدان",
            "payment_method": "bank_transfer",
            "episode_number": 2,
            "shooting_day": 1,
            "description": "نقل الطاقم للحلقة الثانية",
            "auto_approve_and_disburse": True,
        },
    )
    assert e2.status_code == 201

    ep_rep = client.get(f"/api/v1/programs/{pid}/episode-costing", headers=admin_headers)
    assert ep_rep.status_code == 200
    ep_data = ep_rep.json()
    assert Decimal(ep_data["planned_budget_per_episode"]) == Decimal("5000.00")
    ep1 = next(x for x in ep_data["episodes"] if x["episode_number"] == 1)
    ep2 = next(x for x in ep_data["episodes"] if x["episode_number"] == 2)
    assert ep1["over_budget"] is True  # 6200 > 5000
    assert ep2["over_budget"] is False  # 2500 <= 5000
    assert Decimal(ep_data["shooting_days"][0]["actual_cost"]) == Decimal("8700.00")

    # 2. Assign Team Member + Automatic Official Contract PDF
    roles = client.get("/api/v1/team/job-roles", headers=admin_headers).json()
    mem = client.post(
        "/api/v1/team/members",
        headers=admin_headers,
        json={"full_name": "أحمد العقاد المخرج", "phone": "+966555001122"},
    )
    assert mem.status_code == 201
    assign = client.post(
        f"/api/v1/team/program/{pid}/assign",
        headers=admin_headers,
        json={
            "team_member_id": mem.json()["id"],
            "job_role_id": roles[0]["id"],
            "contract_type": "per_episode",
            "unit_rate": "1500.00",
            "quantity": "10",
            "installments": [
                {"installment_no": 1, "amount": "7500.00", "due_date": "2026-07-15"},
                {"installment_no": 2, "amount": "7500.00", "due_date": "2026-08-15"},
            ],
            "submit_for_approval": True,
        },
    )
    assert assign.status_code == 201, assign.text
    assignment_id = assign.json()["entitlement"]["program_team_member_id"]
    ent_id = assign.json()["entitlement"]["id"]
    client.post(f"/api/v1/team/entitlements/{ent_id}/approve", headers=admin_headers, json={})

    contract_pdf = client.get(f"/api/v1/team/assignments/{assignment_id}/contract/pdf", headers=admin_headers)
    assert contract_pdf.status_code == 200 and contract_pdf.content.startswith(b"%PDF")

    # 3. Double-Entry General Ledger & Balanced Trial Balance (JSON + Official PDF)
    tb_resp = client.get("/api/v1/gl/trial-balance", headers=admin_headers)
    assert tb_resp.status_code == 200
    tb = tb_resp.json()
    assert tb["is_balanced"] is True
    assert Decimal(tb["totals"]["total_debit"]) == Decimal(tb["totals"]["total_credit"])
    assert Decimal(tb["totals"]["total_net_debit"]) == Decimal(tb["totals"]["total_net_credit"])
    assert tb["journal_entries_count"] >= 4

    tb_pdf = client.get("/api/v1/gl/trial-balance/pdf", headers=admin_headers)
    assert tb_pdf.status_code == 200 and tb_pdf.content.startswith(b"%PDF")

    # 4. Full RFC 6238 TOTP Two-Factor Authentication Lifecycle
    setup = client.post("/api/v1/auth/2fa/setup", headers=admin_headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["otpauth_uri"].startswith("otpauth://totp/")

    valid_code = compute_totp(secret)
    en = client.post("/api/v1/auth/2fa/enable", headers=admin_headers, json={"code": valid_code})
    assert en.status_code == 200 and en.json()["totp_enabled"] is True

    # Login without code -> 403 2FA_REQUIRED
    l_no = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@2026!"})
    assert l_no.status_code == 403 and l_no.json()["detail"] == "2FA_REQUIRED"

    # Login with invalid code -> 401
    l_bad = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@2026!", "totp_code": "000000"})
    assert l_bad.status_code == 401

    # Login with valid code -> 200 OK
    l_ok = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@2026!", "totp_code": compute_totp(secret)})
    assert l_ok.status_code == 200 and l_ok.json()["user"]["totp_enabled"] is True

    # Disable 2FA cleanly
    dis = client.post("/api/v1/auth/2fa/disable", headers=admin_headers, json={"code": compute_totp(secret)})
    assert dis.status_code == 200 and dis.json()["totp_enabled"] is False
