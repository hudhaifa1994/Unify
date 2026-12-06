"""End-to-end tests for Per-Program Production Manager scoping, Program Debts, and Automatic Sync to Admin/Manager."""
from decimal import Decimal


def test_program_production_manager_isolation_debts_and_auto_sync(client, admin_headers):
    cats = {c["code"]: c["id"] for c in client.get("/api/v1/budgets/categories", headers=admin_headers).json()}
    roles = {r["code"]: r["id"] for r in client.get("/api/v1/roles", headers=admin_headers).json()}
    assert "program_production_manager" in roles

    # 1. Create two separate programs: Program A and Program B
    p_a = client.post(
        "/api/v1/programs",
        headers=admin_headers,
        json={
            "code": "AKD-PM-A",
            "name": "برنامج أ — رحالة",
            "currency_code": "SAR",
            "episodes_count": 10,
            "budget_items": [{"category_id": cats["transport"], "approved_amount": "40000.00"}],
        },
    )
    assert p_a.status_code == 201
    pid_a = p_a.json()["id"]
    bi_a = client.get(f"/api/v1/budgets/program/{pid_a}", headers=admin_headers).json()["items"][0]["budget_item_id"]

    p_b = client.post(
        "/api/v1/programs",
        headers=admin_headers,
        json={
            "code": "AKD-PM-B",
            "name": "برنامج ب — بودكاست",
            "currency_code": "SAR",
            "episodes_count": 10,
            "budget_items": [{"category_id": cats["transport"], "approved_amount": "30000.00"}],
        },
    )
    assert p_b.status_code == 201
    pid_b = p_b.json()["id"]
    bi_b = client.get(f"/api/v1/budgets/program/{pid_b}", headers=admin_headers).json()["items"][0]["budget_item_id"]

    # Admin records an expense & debt on Program B (must NEVER be visible to Program A's production manager)
    eb = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid_b,
            "budget_item_id": bi_b,
            "amount": "3000.00",
            "currency_code": "SAR",
            "receiver_name": "مورد برنامج ب",
            "payment_method": "cash",
            "description": "مصروف خاص ببرنامج ب",
            "auto_approve_and_disburse": True,
        },
    )
    assert eb.status_code == 201
    db_debt = client.post(
        "/api/v1/debts",
        headers=admin_headers,
        json={
            "program_id": pid_b,
            "budget_item_id": bi_b,
            "creditor_name": "دائن برنامج ب",
            "amount": "5000.00",
            "currency_code": "SAR",
            "description": "دين خاص ببرنامج ب",
        },
    )
    assert db_debt.status_code == 201

    # 2. Create Program A Production Manager scoped strictly to Program A
    pm_user = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "pm_prog_a",
            "email": "pm_a@alakkad.media",
            "full_name": "مدير إنتاج برنامج أ",
            "password": "ProdManager@2026!",
            "role_ids": [roles["program_production_manager"]],
            "program_id": pid_a,
        },
    )
    assert pm_user.status_code == 201, pm_user.text

    pm_login = client.post("/api/v1/auth/login", json={"username": "pm_prog_a", "password": "ProdManager@2026!"})
    assert pm_login.status_code == 200, pm_login.text
    pm_data = pm_login.json()
    assert pm_data["user"]["is_program_scoped"] is True
    assert pm_data["user"]["assigned_program_ids"] == [pid_a]
    pm_headers = {"Authorization": f"Bearer {pm_data['access_token']}"}

    # 3. Verify strict isolation: PM A sees ONLY Program A (not Program B)
    pm_progs = client.get("/api/v1/programs", headers=pm_headers).json()
    assert [p["id"] for p in pm_progs] == [pid_a]

    pm_exps_before = client.get("/api/v1/expenses", headers=pm_headers).json()
    assert all(e["program_id"] == pid_a for e in pm_exps_before)
    assert len(pm_exps_before) == 0

    pm_debts_before = client.get("/api/v1/debts", headers=pm_headers).json()
    assert len(pm_debts_before["debts"]) == 0

    # Cross-program access MUST return 403 Forbidden
    assert client.get(f"/api/v1/debts?program_id={pid_b}", headers=pm_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/expenses",
            headers=pm_headers,
            json={
                "program_id": pid_b,
                "budget_item_id": bi_b,
                "amount": "500.00",
                "currency_code": "SAR",
                "receiver_name": "تسلل",
                "payment_method": "cash",
                "description": "محاولة على برنامج غير مصرح به",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/debts",
            headers=pm_headers,
            json={
                "program_id": pid_b,
                "creditor_name": "دائن غير مصرح",
                "amount": "1000.00",
                "currency_code": "SAR",
                "description": "محاولة على برنامج ب",
            },
        ).status_code
        == 403
    )

    # 4. PM A creates an Expense AND a Debt on Program A -> automatically synced to Admin!
    exp_a = client.post(
        "/api/v1/expenses",
        headers=pm_headers,
        json={
            "program_id": pid_a,
            "budget_item_id": bi_a,
            "amount": "1800.00",
            "currency_code": "SAR",
            "receiver_name": "وقود ونقل موقع أ",
            "payment_method": "cash",
            "episode_number": 1,
            "description": "مصروف تصوير الحلقة الأولى",
        },
    )
    assert exp_a.status_code == 201, exp_a.text

    debt_a = client.post(
        "/api/v1/debts",
        headers=pm_headers,
        json={
            "program_id": pid_a,
            "budget_item_id": bi_a,
            "creditor_name": "شركة الإضاءة السريعة",
            "debt_type": "equipment",
            "amount": "4500.00",
            "currency_code": "SAR",
            "due_date": "2026-08-01",
            "description": "إيجار إضاءة آجل لبرنامج أ",
        },
    )
    assert debt_a.status_code == 201, debt_a.text
    debt_a_id = debt_a.json()["id"]

    # PM A sees their own expense & debt ONLY
    assert len(client.get("/api/v1/expenses", headers=pm_headers).json()) == 1
    pm_debts = client.get("/api/v1/debts", headers=pm_headers).json()
    assert len(pm_debts["debts"]) == 1
    assert Decimal(pm_debts["summary"]["total_open_debts_base"]) == Decimal("4500.00")

    # 5. Admin IMMEDIATELY sees both synced records + receives automatic sync notifications!
    admin_debts = client.get("/api/v1/debts", headers=admin_headers).json()
    assert any(d["id"] == debt_a_id for d in admin_debts["debts"])

    admin_exps = client.get(f"/api/v1/expenses?program_id={pid_a}", headers=admin_headers).json()
    assert any(e["id"] == exp_a.json()["id"] for e in admin_exps)

    admin_notifs = client.get("/api/v1/notifications", headers=admin_headers).json()["items"]
    sync_notifs = [n for n in admin_notifs if n["category"] == "program_sync"]
    assert len(sync_notifs) >= 2  # both expense sync and debt sync arrived automatically!

    # 6. Admin settles/pays the debt -> issues official voucher and updates remaining amount
    pay = client.post(
        f"/api/v1/debts/{debt_a_id}/pay",
        headers=admin_headers,
        json={"amount": "4500.00", "payment_method": "bank_transfer", "notes": "سداد كامل للدين"},
    )
    assert pay.status_code == 200, pay.text
    assert pay.json()["debt"]["status"] == "paid"
    assert Decimal(pay.json()["debt"]["remaining_amount"]) == Decimal("0.00")
    assert pay.json()["voucher_number"].startswith("AKD-PV-")
