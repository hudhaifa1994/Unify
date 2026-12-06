"""
Comprehensive tests verifying ALL 10 mandatory accounting rules from Section 13:
1. Approving entitlement without paying (Commitment vs Actual separation).
2. Partial payment of entitlement (atomic payment + voucher + expense, zero double-count).
3. Full payment of entitlement.
4. Cancelling approved unpaid entitlement.
5. Documented deduction/adjustment on entitlement.
6. Advance disbursement & verified expense settlement (zero double-count).
7. Returning leftover cash from advance (zero expense created).
8. Reversing payment voucher (both expense & entitlement payment).
9. Modifying program budget after spending begins (with revision log & lower-bound guard).
10. Same team member participating in multiple programs (unified profile & cross-program statement).
"""
from decimal import Decimal


def _create_program_with_budgets(client, headers, name="برنامج اختبار المحاسبة", currency="SAR", wages=10000, transport=5000, episodes=10):
    cats = client.get("/api/v1/budgets/categories", headers=headers).json()
    cat_by_code = {c["code"]: c["id"] for c in cats}
    resp = client.post(
        "/api/v1/programs",
        headers=headers,
        json={
            "name": name,
            "channel": "قناة العقاد",
            "episodes_count": episodes,
            "currency_code": currency,
            "status": "in_progress",
            "budget_items": [
                {"category_id": cat_by_code["wages"], "approved_amount": str(wages)},
                {"category_id": cat_by_code["transport"], "approved_amount": str(transport)},
            ],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_scenarios_1_2_3_4_5_entitlements_and_atomic_payments(client, admin_headers):
    prog = _create_program_with_budgets(client, admin_headers, wages=10000, transport=5000)
    pid = prog["id"]

    # Create unified team member & get job role
    roles = client.get("/api/v1/team/job-roles", headers=admin_headers).json()
    director_role_id = roles[0]["id"]
    m_resp = client.post("/api/v1/team/members", headers=admin_headers, json={"full_name": "أحمد المخرج", "phone": "0500000001"})
    assert m_resp.status_code == 201
    mid = m_resp.json()["id"]

    # Assign with per_episode contract: 400 * 10 = 4,000 SAR
    assign = client.post(
        f"/api/v1/team/program/{pid}/assign",
        headers=admin_headers,
        json={
            "team_member_id": mid,
            "job_role_id": director_role_id,
            "contract_type": "per_episode",
            "unit_rate": "400.00",
            "quantity": "10",
            "submit_for_approval": True,
        },
    )
    assert assign.status_code == 201, assign.text
    ent_id = assign.json()["entitlement"]["id"]
    assert Decimal(assign.json()["entitlement"]["net_amount"]) == Decimal("4000.00")

    # Cannot pay before approval
    bad_pay = client.post(
        f"/api/v1/team/entitlements/{ent_id}/pay",
        headers=admin_headers,
        json={"amount": "1000.00", "payment_method": "bank_transfer"},
    )
    assert bad_pay.status_code == 400

    # SCENARIO 1: Approve entitlement WITHOUT paying -> Commitment = 4000, Actual = 0
    app_resp = client.post(f"/api/v1/team/entitlements/{ent_id}/approve", headers=admin_headers, json={})
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "approved"

    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    wages_item = next(i for i in bud["items"] if i["is_wages"])
    assert Decimal(wages_item["approved_amount"]) == Decimal("10000.00")
    assert Decimal(wages_item["committed_unpaid"]) == Decimal("4000.00")
    assert Decimal(wages_item["actual_spent"]) == Decimal("0.00")
    assert Decimal(wages_item["remaining_cash_budget"]) == Decimal("10000.00")
    assert Decimal(wages_item["remaining_available_for_commitment"]) == Decimal("6000.00")

    # SCENARIO 5: Documented deduction of 500 -> Net becomes 3500, Committed drops to 3500, Available becomes 6500
    adj_resp = client.post(
        f"/api/v1/team/entitlements/{ent_id}/adjust",
        headers=admin_headers,
        json={"adjustment_type": "deduction", "amount": "500.00", "reason": "خصم تأخير تسليم حلقتين"},
    )
    assert adj_resp.status_code == 200
    assert Decimal(adj_resp.json()["net_amount"]) == Decimal("3500.00")
    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    wages_item = next(i for i in bud["items"] if i["is_wages"])
    assert Decimal(wages_item["committed_unpaid"]) == Decimal("3500.00")
    assert Decimal(wages_item["remaining_available_for_commitment"]) == Decimal("6500.00")

    # SCENARIO 2: Partial payment of 1500 -> Committed = 2000, Actual = 1500, Available STILL 6500 (NO DOUBLE COUNT!)
    pay1 = client.post(
        f"/api/v1/team/entitlements/{ent_id}/pay",
        headers={**admin_headers, "Idempotency-Key": "pay-ent-1-part-1"},
        json={"amount": "1500.00", "payment_method": "bank_transfer"},
    )
    assert pay1.status_code == 201, pay1.text
    assert pay1.json()["entitlement"]["status"] == "partially_paid"
    assert pay1.json()["voucher_number"].startswith("AKD-PV-")

    # Replay same Idempotency-Key -> returns exact cached result without creating second payment!
    pay1_retry = client.post(
        f"/api/v1/team/entitlements/{ent_id}/pay",
        headers={**admin_headers, "Idempotency-Key": "pay-ent-1-part-1"},
        json={"amount": "1500.00", "payment_method": "bank_transfer"},
    )
    assert pay1_retry.status_code == 201
    assert pay1_retry.json()["payment_id"] == pay1.json()["payment_id"]

    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    wages_item = next(i for i in bud["items"] if i["is_wages"])
    assert Decimal(wages_item["actual_spent"]) == Decimal("1500.00")
    assert Decimal(wages_item["committed_unpaid"]) == Decimal("2000.00")
    assert Decimal(wages_item["remaining_cash_budget"]) == Decimal("8500.00")
    assert Decimal(wages_item["remaining_available_for_commitment"]) == Decimal("6500.00")

    # SCENARIO 3: Pay remaining 2000 -> Status = paid, Committed = 0, Actual = 3500
    pay2 = client.post(
        f"/api/v1/team/entitlements/{ent_id}/pay",
        headers=admin_headers,
        json={"amount": "2000.00", "payment_method": "bank_transfer"},
    )
    assert pay2.status_code == 201
    assert pay2.json()["entitlement"]["status"] == "paid"
    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    wages_item = next(i for i in bud["items"] if i["is_wages"])
    assert Decimal(wages_item["actual_spent"]) == Decimal("3500.00")
    assert Decimal(wages_item["committed_unpaid"]) == Decimal("0.00")
    assert Decimal(wages_item["remaining_cash_budget"]) == Decimal("6500.00")
    assert Decimal(wages_item["remaining_available_for_commitment"]) == Decimal("6500.00")

    # SCENARIO 4: Create & approve a second entitlement of 2000 then cancel BEFORE payment -> commitment released cleanly
    m2 = client.post("/api/v1/team/members", headers=admin_headers, json={"full_name": "سالم المصور"}).json()
    a2 = client.post(
        f"/api/v1/team/program/{pid}/assign",
        headers=admin_headers,
        json={"team_member_id": m2["id"], "job_role_id": roles[1]["id"], "contract_type": "fixed", "unit_rate": "2000.00"},
    ).json()
    ent2_id = a2["entitlement"]["id"]
    client.post(f"/api/v1/team/entitlements/{ent2_id}/approve", headers=admin_headers, json={})
    bud_before_cancel = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    wages_before = next(i for i in bud_before_cancel["items"] if i["is_wages"])
    assert Decimal(wages_before["remaining_available_for_commitment"]) == Decimal("4500.00")

    cancel_resp = client.post(
        f"/api/v1/team/entitlements/{ent2_id}/cancel",
        headers=admin_headers,
        json={"reason": "اعتذار المصور قبل بدء التصوير"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"
    bud_after_cancel = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    wages_after = next(i for i in bud_after_cancel["items"] if i["is_wages"])
    assert Decimal(wages_after["committed_unpaid"]) == Decimal("0.00")
    assert Decimal(wages_after["remaining_available_for_commitment"]) == Decimal("6500.00")


def test_scenarios_6_and_7_advances_settlement_and_cash_return_no_double_count(client, admin_headers):
    prog = _create_program_with_budgets(client, admin_headers, name="برنامج السلف", wages=10000, transport=5000)
    pid = prog["id"]
    transport_item = next(i for i in prog["financials"]["items"] if i["category_code"] == "transport")

    # Create, approve, and disburse Advance of 3000 on Transport
    adv = client.post(
        "/api/v1/advances",
        headers=admin_headers,
        json={
            "program_id": pid,
            "budget_item_id": transport_item["budget_item_id"],
            "beneficiary_name": "خالد منسق النقل",
            "amount": "3000.00",
            "currency_code": "SAR",
            "purpose": "عهدة مواصلات ميدانية",
        },
    ).json()
    aid = adv["id"]
    assert client.post(f"/api/v1/advances/{aid}/approve", headers=admin_headers, json={}).status_code == 200
    assert client.post(f"/api/v1/advances/{aid}/disburse", headers=admin_headers, json={"payment_method": "cash"}).status_code == 200

    # CRITICAL CHECK: Disbursing advance -> Actual Spent = 0, Reserved Advances = 3000, Available = 2000
    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    t_metrics = next(i for i in bud["items"] if i["category_code"] == "transport")
    assert Decimal(t_metrics["actual_spent"]) == Decimal("0.00")
    assert Decimal(t_metrics["reserved_advances"]) == Decimal("3000.00")
    assert Decimal(t_metrics["remaining_available_for_commitment"]) == Decimal("2000.00")

    # SCENARIO 6: Settle 2200 as verified expense -> Actual = 2200, Reserved = 800, Available STILL 2000 (ZERO DOUBLE COUNT!)
    s1 = client.post(
        f"/api/v1/advances/{aid}/settle",
        headers=admin_headers,
        json={
            "settlement_type": "expense",
            "amount": "2200.00",
            "budget_item_id": transport_item["budget_item_id"],
            "receipt_number": "REC-101",
            "description": "فواتير وقود وتنقلات",
        },
    )
    assert s1.status_code == 201, s1.text
    assert s1.json()["status"] == "partially_settled"
    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    t_metrics = next(i for i in bud["items"] if i["category_code"] == "transport")
    assert Decimal(t_metrics["actual_spent"]) == Decimal("2200.00")
    assert Decimal(t_metrics["reserved_advances"]) == Decimal("800.00")
    assert Decimal(t_metrics["remaining_available_for_commitment"]) == Decimal("2000.00")

    # SCENARIO 7: Return leftover 800 cash -> Actual STILL 2200, Reserved = 0, Available rises to 2800!
    s2 = client.post(
        f"/api/v1/advances/{aid}/settle",
        headers=admin_headers,
        json={
            "settlement_type": "cash_return",
            "amount": "800.00",
            "description": "إرجاع الفائض النقدي للصندوق",
        },
    )
    assert s2.status_code == 201
    assert s2.json()["status"] == "fully_settled"
    assert Decimal(s2.json()["remaining_amount"]) == Decimal("0.00")

    bud = client.get(f"/api/v1/budgets/program/{pid}", headers=admin_headers).json()
    t_metrics = next(i for i in bud["items"] if i["category_code"] == "transport")
    assert Decimal(t_metrics["actual_spent"]) == Decimal("2200.00")
    assert Decimal(t_metrics["reserved_advances"]) == Decimal("0.00")
    assert Decimal(t_metrics["remaining_cash_budget"]) == Decimal("2800.00")
    assert Decimal(t_metrics["remaining_available_for_commitment"]) == Decimal("2800.00")


def test_scenarios_8_9_10_voucher_reversal_budget_revision_and_multi_program_person(client, admin_headers):
    p1 = _create_program_with_budgets(client, admin_headers, name="برنامج أ", wages=10000, transport=4000)
    p2 = _create_program_with_budgets(client, admin_headers, name="برنامج ب", wages=15000, transport=6000)
    t1_id = next(i["budget_item_id"] for i in p1["financials"]["items"] if i["category_code"] == "transport")

    # Create & disburse direct expense of 1500
    exp = client.post(
        "/api/v1/expenses",
        headers=admin_headers,
        json={
            "program_id": p1["id"],
            "budget_item_id": t1_id,
            "amount": "1500.00",
            "currency_code": "SAR",
            "receiver_name": "شركة النقل",
            "payment_method": "cash",
            "description": "نقل معدات",
            "auto_approve_and_disburse": True,
        },
    ).json()
    assert exp["status"] == "disbursed"
    vid = exp["voucher_id"]

    # SCENARIO 9: Modifying budget after spending begins
    # Trying to lower budget below actual spent (1000 < 1500) must FAIL
    bad_rev = client.patch(
        f"/api/v1/budgets/items/{t1_id}",
        headers=admin_headers,
        json={"approved_amount": "1000.00", "reason": "تخفيض خاطئ"},
    )
    assert bad_rev.status_code == 400
    # Increasing budget to 6000 succeeds and records BudgetRevisionLog
    ok_rev = client.patch(
        f"/api/v1/budgets/items/{t1_id}",
        headers=admin_headers,
        json={"approved_amount": "6000.00", "reason": "زيادة أيام التصوير الميداني"},
    )
    assert ok_rev.status_code == 200
    assert Decimal(ok_rev.json()["approved_amount"]) == Decimal("6000.00")
    assert Decimal(ok_rev.json()["remaining_cash_budget"]) == Decimal("4500.00")

    # SCENARIO 8: Reverse payment voucher -> reverses linked expense and restores budget balance to 6000
    rev_v = client.post(
        f"/api/v1/vouchers/{vid}/reverse",
        headers=admin_headers,
        json={"reason": "إلغاء فاتورة مكررة من المورد"},
    )
    assert rev_v.status_code == 200
    assert rev_v.json()["status"] == "reversed"
    bud = client.get(f"/api/v1/budgets/program/{p1['id']}", headers=admin_headers).json()
    t_after = next(i for i in bud["items"] if i["budget_item_id"] == t1_id)
    assert Decimal(t_after["actual_spent"]) == Decimal("0.00")
    assert Decimal(t_after["remaining_cash_budget"]) == Decimal("6000.00")

    # SCENARIO 10: Same person participates in BOTH Program 1 and Program 2 without duplicate identity
    roles = client.get("/api/v1/team/job-roles", headers=admin_headers).json()
    person = client.post("/api/v1/team/members", headers=admin_headers, json={"full_name": "ماجد المونتير"}).json()
    a1 = client.post(
        f"/api/v1/team/program/{p1['id']}/assign",
        headers=admin_headers,
        json={"team_member_id": person["id"], "job_role_id": roles[8]["id"], "contract_type": "fixed", "unit_rate": "3000.00"},
    ).json()
    a2 = client.post(
        f"/api/v1/team/program/{p2['id']}/assign",
        headers=admin_headers,
        json={"team_member_id": person["id"], "job_role_id": roles[8]["id"], "contract_type": "fixed", "unit_rate": "4500.00"},
    ).json()
    client.post(f"/api/v1/team/entitlements/{a1['entitlement']['id']}/approve", headers=admin_headers, json={})
    client.post(f"/api/v1/team/entitlements/{a2['entitlement']['id']}/approve", headers=admin_headers, json={})
    client.post(
        f"/api/v1/team/entitlements/{a1['entitlement']['id']}/pay",
        headers=admin_headers,
        json={"amount": "1000.00", "payment_method": "bank_transfer"},
    )

    stmt = client.get(f"/api/v1/team/members/{person['id']}/statement", headers=admin_headers).json()
    assert stmt["summary_base"]["programs_count"] == 2
    assert Decimal(stmt["summary_base"]["total_entitlements_base"]) == Decimal("7500.00")
    assert Decimal(stmt["summary_base"]["total_paid_base"]) == Decimal("1000.00")
    assert Decimal(stmt["summary_base"]["total_remaining_base"]) == Decimal("6500.00")
