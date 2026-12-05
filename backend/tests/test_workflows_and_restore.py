"""
Additional tests covering Approval Queue, Payment Reversal, Custom Roles,
Budget Approval & Categories, Notifications Sweep, Program Archiving, and Verified Backup Restore.
"""
from datetime import date, timedelta
from decimal import Decimal


def test_approvals_payment_reversal_custom_roles_notifications_and_restore(client, admin_headers):
    # 1. Create custom expense category & job role & custom role
    cat = client.post(
        "/api/v1/budgets/categories",
        headers=admin_headers,
        json={"code": "equipment_rent", "name_ar": "تأجير معدات التصوير", "name_en": "Camera Rental"},
    )
    assert cat.status_code == 201
    jr = client.post(
        "/api/v1/team/job-roles",
        headers=admin_headers,
        json={"name_ar": "مصمم ألوان Colorist", "name_en": "Colorist"},
    )
    assert jr.status_code == 201

    crole = client.post(
        "/api/v1/roles",
        headers=admin_headers,
        json={
            "code": "field_coordinator",
            "name_ar": "منسق ميداني",
            "name_en": "Field Coordinator",
            "permission_codes": ["dashboard.view", "programs.view", "expenses.view", "expenses.create"],
        },
    )
    assert crole.status_code == 201
    assert client.patch(
        f"/api/v1/roles/{crole.json()['id']}",
        headers=admin_headers,
        json={"name_ar": "منسق إنتاج ميداني", "permission_codes": ["dashboard.view", "programs.view"]},
    ).status_code == 200

    # 2. Program + add custom budget item + approve budget + update program
    cats = {c["code"]: c["id"] for c in client.get("/api/v1/budgets/categories", headers=admin_headers).json()}
    prog = client.post(
        "/api/v1/programs",
        headers=admin_headers,
        json={
            "name": "برنامج وثائقي تجريبي",
            "episodes_count": 6,
            "currency_code": "SAR",
            "budget_items": [
                {"category_id": cats["wages"], "approved_amount": "12000.00"},
                {"category_id": cats["transport"], "approved_amount": "3000.00"},
            ],
        },
    ).json()
    pid = prog["id"]

    add_bi = client.post(
        f"/api/v1/budgets/program/{pid}/items",
        headers=admin_headers,
        json={"category_id": cat.json()["id"], "approved_amount": "2500.00", "reason": "عدسات سينمائية"},
    )
    assert add_bi.status_code == 201
    assert client.post(f"/api/v1/budgets/program/{pid}/approve", headers=admin_headers).status_code == 200
    assert client.patch(f"/api/v1/programs/{pid}", headers=admin_headers, json={"status": "in_progress"}).status_code == 200

    # 3. Create expense -> appears in approvals queue -> reject with reason, then create another -> approve -> disburse
    t_item_id = next(i["budget_item_id"] for i in prog["financials"]["items"] if i["category_code"] == "transport")
    e_rej = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": t_item_id,
            "amount": "500.00",
            "receiver_name": "مورد تجريبي",
            "description": "مصروف للرفض",
        },
    ).json()
    reqs = client.get(f"/api/v1/approvals?status=pending&program_id={pid}", headers=admin_headers).json()
    assert len(reqs) == 1
    assert client.post(
        f"/api/v1/approvals/{reqs[0]['id']}/reject",
        headers=admin_headers,
        json={"reason": "الفاتورة غير مكتملة"},
    ).status_code == 200

    e_ok = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": t_item_id,
            "amount": "600.00",
            "receiver_name": "سائق الإنتاج",
            "description": "وقود مركبات",
        },
    ).json()
    # Edit pending expense before approval
    assert client.patch(f"/api/v1/expenses/{e_ok['id']}", headers=admin_headers, json={"amount": "650.00"}).status_code == 200
    reqs2 = client.get(f"/api/v1/approvals?status=pending&program_id={pid}", headers=admin_headers).json()
    assert client.post(f"/api/v1/approvals/{reqs2[0]['id']}/approve", headers=admin_headers, json={}).status_code == 200
    disb = client.post(f"/api/v1/expenses/{e_ok['id']}/disburse", headers=admin_headers)
    assert disb.status_code == 200 and disb.json()["status"] == "disbursed"

    # 4. Entitlement with scheduled installments + payment + payment reversal (restores balance cleanly!)
    m = client.post("/api/v1/team/members", headers=admin_headers, json={"full_name": "زياد مصمم الألوان"}).json()
    asgn = client.post(
        f"/api/v1/team/program/{pid}/assign",
        headers=admin_headers,
        json={
            "team_member_id": m["id"],
            "job_role_id": jr.json()["id"],
            "contract_type": "installments",
            "unit_rate": "4000.00",
            "due_date": str(date.today() - timedelta(days=2)),
            "installments": [
                {"title": "الدفعة 1", "amount": "2000.00", "due_date": str(date.today() - timedelta(days=2))},
                {"title": "الدفعة 2", "amount": "2000.00", "due_date": str(date.today() + timedelta(days=10))},
            ],
        },
    )
    assert asgn.status_code == 201, asgn.text
    ent = asgn.json()["entitlement"]
    client.post(f"/api/v1/team/entitlements/{ent['id']}/approve", headers=admin_headers, json={})
    pay = client.post(
        f"/api/v1/team/entitlements/{ent['id']}/pay",
        headers=admin_headers,
        json={"amount": "2000.00", "installment_id": ent["installments"][0]["id"], "payment_method": "bank_transfer"},
    ).json()

    # Reverse the team payment -> restores remaining_amount to 4000 & actual_spent on Wages to 0!
    rev = client.post(
        f"/api/v1/team/payments/{pay['payment_id']}/reverse",
        headers=admin_headers,
        json={"reason": "خطأ في رقم الحساب البنكي"},
    )
    assert rev.status_code == 200
    team_view = client.get(f"/api/v1/team/program/{pid}", headers=admin_headers).json()
    assert Decimal(team_view["wages_budget"]["actual_spent"]) == Decimal("0.00")
    assert Decimal(team_view["wages_budget"]["committed_unpaid"]) == Decimal("4000.00")

    # 5. Notifications sweep picks up overdue entitlement
    sweep = client.post("/api/v1/notifications/sweep-alerts", headers=admin_headers)
    assert sweep.status_code == 200 and sweep.json()["alerts_generated"] >= 1
    notifs = client.get("/api/v1/notifications", headers=admin_headers).json()
    assert notifs["unread_count"] >= 1
    assert client.post("/api/v1/notifications/read-all", headers=admin_headers).status_code == 200

    # 6. Backup -> modify data -> Restore -> verify pre-change state is restored!
    bkp = client.post("/api/v1/backups", headers=admin_headers, json={"notes": "نقطة استعادة"}).json()
    assert client.post(f"/api/v1/programs/{pid}/archive", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/programs/{pid}", headers=admin_headers).json()["status"] == "archived"

    restore = client.post(f"/api/v1/backups/{bkp['id']}/restore", headers=admin_headers)
    assert restore.status_code == 200, restore.text
    # After restore, program status should be back to 'in_progress' (before archiving)!
    restored_prog = client.get(f"/api/v1/programs/{pid}", headers=admin_headers).json()
    assert restored_prog["status"] == "in_progress"
