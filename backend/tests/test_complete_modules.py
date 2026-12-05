"""Comprehensive tests covering all remaining endpoints & edge cases across all 12 modules."""

import io


def test_budget_transfer_and_custom_categories(client, admin_headers):
    h = admin_headers
    cats = client.get("/api/v1/budgets/categories", headers=h).json()
    assert len(cats) >= 7

    # Create a custom expense category
    c_resp = client.post(
        "/api/v1/budgets/categories",
        headers=h,
        json={"code": "studio_rent", "name_ar": "إيجار الاستوديوهات", "name_en": "Studio Rent", "is_wages": False},
    )
    assert c_resp.status_code == 201
    custom_cat_id = c_resp.json()["id"]

    # Create a program with initial items
    p = client.post(
        "/api/v1/programs",
        headers=h,
        json={
            "name": "برنامج الميزانيات والمناقلات",
            "currency_code": "SAR",
            "episodes_count": 12,
            "budget_items": [
                {"category_id": cats[0]["id"], "approved_amount": "20000"},
                {"category_id": cats[1]["id"], "approved_amount": "10000"},
            ],
        },
    ).json()
    pid = p["id"]

    # Add custom budget item to program
    add_it = client.post(
        f"/api/v1/budgets/program/{pid}/items",
        headers=h,
        json={"category_id": custom_cat_id, "approved_amount": "5000", "reason": "حجز استوديو إضافي"},
    )
    assert add_it.status_code == 201

    b = client.get(f"/api/v1/budgets/program/{pid}", headers=h).json()
    it_from = b["items"][0]
    it_to = b["items"][1]

    # Transfer 4000 from item 0 to item 1
    tr = client.post(
        f"/api/v1/budgets/program/{pid}/transfer",
        headers=h,
        json={"from_item_id": it_from["budget_item_id"], "to_item_id": it_to["budget_item_id"], "amount": "4000", "reason": "تعزيز بند التغذية"},
    )
    assert tr.status_code == 200
    assert tr.json()["from_item"]["approved_amount"] == "16000.00"
    assert tr.json()["to_item"]["approved_amount"] == "14000.00"

    # Attempting to transfer more than available fails with 400
    bad_tr = client.post(
        f"/api/v1/budgets/program/{pid}/transfer",
        headers=h,
        json={"from_item_id": it_from["budget_item_id"], "to_item_id": it_to["budget_item_id"], "amount": "999999", "reason": "تجاوز"},
    )
    assert bad_tr.status_code == 400

    # Approve budget and verify revision logs recorded
    ap = client.post(f"/api/v1/budgets/program/{pid}/approve", headers=h)
    assert ap.status_code == 200
    b2 = client.get(f"/api/v1/budgets/program/{pid}", headers=h).json()
    assert b2["budget_status"] == "approved"
    assert len(b2["revisions"]) >= 2


def test_advance_settlement_pdf_member_statement_pdf_and_approvals(client, admin_headers):
    h = admin_headers
    cats = client.get("/api/v1/budgets/categories", headers=h).json()
    wages_cat = next(c for c in cats if c["is_wages"])
    misc_cat = next(c for c in cats if not c["is_wages"])

    p = client.post(
        "/api/v1/programs",
        headers=h,
        json={
            "name": "برنامج التقارير والاعتمادات",
            "currency_code": "SAR",
            "budget_items": [
                {"category_id": wages_cat["id"], "approved_amount": "50000"},
                {"category_id": misc_cat["id"], "approved_amount": "20000"},
            ],
        },
    ).json()
    pid = p["id"]
    b = client.get(f"/api/v1/budgets/program/{pid}", headers=h).json()
    misc_item_id = next(i["budget_item_id"] for i in b["items"] if not i["is_wages"])

    # 1. Expense submission -> approval via /approvals/{id}/approve + rejection path
    exp1 = client.post(
        "/api/v1/expenses",
        headers=h,
        json={
            "program_id": pid,
            "budget_item_id": misc_item_id,
            "amount": "1200",
            "currency_code": "SAR",
            "receiver_name": "مورد معدات",
            "description": "كابلات إضاءة",
            "submit_immediately": True,
        },
    ).json()
    exp2 = client.post(
        "/api/v1/expenses",
        headers=h,
        json={
            "program_id": pid,
            "budget_item_id": misc_item_id,
            "amount": "900",
            "currency_code": "SAR",
            "receiver_name": "مورد ثانٍ",
            "description": "طلب مرفوض",
            "submit_immediately": True,
        },
    ).json()

    # Edit draft expense flow
    draft = client.post(
        "/api/v1/expenses",
        headers=h,
        json={
            "program_id": pid,
            "budget_item_id": misc_item_id,
            "amount": "500",
            "currency_code": "SAR",
            "receiver_name": "مسودة",
            "description": "مسودة قبل التعديل",
            "submit_immediately": False,
        },
    ).json()
    upd = client.patch(f"/api/v1/expenses/{draft['id']}", headers=h, json={"amount": "650", "description": "تم تعديل المسودة"})
    assert upd.status_code == 200
    assert upd.json()["amount"] == "650.00"

    pending = client.get("/api/v1/approvals?status=pending", headers=h).json()
    req1 = next(r for r in pending if r["entity_type"] == "expense" and r["entity_id"] == exp1["id"])
    req2 = next(r for r in pending if r["entity_type"] == "expense" and r["entity_id"] == exp2["id"])

    assert client.post(f"/api/v1/approvals/{req1['id']}/approve", headers=h, json={"notes": "موافق"}).status_code == 200
    assert client.post(f"/api/v1/approvals/{req2['id']}/reject", headers=h, json={"reason": "تكرار فاتورة"}).status_code == 200

    # 2. Advance -> approve -> disburse -> settle -> Official Advance Settlement PDF
    adv = client.post(
        "/api/v1/advances",
        headers=h,
        json={
            "program_id": pid,
            "budget_item_id": misc_item_id,
            "beneficiary_name": "سالم العهدة",
            "amount": "3000",
            "currency_code": "SAR",
            "purpose": "مصاريف تصوير ميداني",
            "submit_for_approval": True,
        },
    ).json()
    assert client.post(f"/api/v1/advances/{adv['id']}/approve", headers=h, json={}).status_code == 200
    assert client.post(f"/api/v1/advances/{adv['id']}/disburse", headers=h, json={"payment_method": "cash"}).status_code == 200
    assert (
        client.post(
            f"/api/v1/advances/{adv['id']}/settle",
            headers=h,
            json={
                "settlement_type": "expense",
                "amount": "2200",
                "budget_item_id": misc_item_id,
                "receipt_number": "INV-88",
                "description": "فواتير تنقل وضيافة",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/advances/{adv['id']}/settle",
            headers=h,
            json={"settlement_type": "cash_return", "amount": "800", "description": "إرجاع المتبقي للصندوق"},
        ).status_code
        == 201
    )
    adv_pdf = client.get(f"/api/v1/advances/{adv['id']}/settlement-report/pdf", headers=h)
    assert adv_pdf.status_code == 200
    assert adv_pdf.content[:4] == b"%PDF"

    # Cancel un-disbursed advance
    adv2 = client.post(
        "/api/v1/advances",
        headers=h,
        json={
            "program_id": pid,
            "beneficiary_name": "ملغاة",
            "amount": "500",
            "currency_code": "SAR",
            "purpose": "طلب ملغى",
            "submit_for_approval": False,
        },
    ).json()
    assert client.post(f"/api/v1/advances/{adv2['id']}/cancel", headers=h, json={"reason": "لم تعد مطلوبة"}).status_code == 200

    # 3. Team member + assignment with immediate contract & entitlement + Unified Member Statement PDF
    roles = client.get("/api/v1/team/job-roles", headers=h).json()
    m = client.post("/api/v1/team/members", headers=h, json={"full_name": "ياسر المخرج", "phone": "0500001111"}).json()
    assigned = client.post(
        f"/api/v1/team/program/{pid}/assign",
        headers=h,
        json={
            "team_member_id": m["id"],
            "job_role_id": roles[0]["id"],
            "contract_type": "per_episode",
            "quantity": "5",
            "unit_rate": "1000",
            "currency_code": "SAR",
            "submit_for_approval": True,
        },
    )
    assert assigned.status_code == 201, assigned.text
    assert assigned.json()["entitlement"]["net_amount"] == "5000.00"
    stmt_pdf = client.get(f"/api/v1/team/members/{m['id']}/statement/pdf", headers=h)
    assert stmt_pdf.status_code == 200
    assert stmt_pdf.content[:4] == b"%PDF"

    # 4. Attachment upload, list filtering & download
    up = client.post(
        "/api/v1/attachments/upload",
        headers=h,
        files={"file": ("invoice_test.pdf", io.BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"), "application/pdf")},
        data={"entity_type": "expense", "entity_id": str(exp1["id"]), "doc_type": "invoice", "program_id": str(pid)},
    )
    assert up.status_code == 201
    att_id = up.json()["id"]
    listed = client.get(f"/api/v1/attachments?program_id={pid}&entity_type=expense&search=invoice", headers=h).json()
    assert any(a["id"] == att_id for a in listed)
    dl = client.get(f"/api/v1/attachments/{att_id}/download", headers=h)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF")

    # 5. Settings update, global search, and upload-restore backup verification
    st_upd = client.put("/api/v1/settings/company_name_ar", headers=h, json={"value": "شركة العقاد للإنتاج الإعلامي والفني"})
    assert st_upd.status_code == 200
    srch = client.get("/api/v1/search?q=ياسر", headers=h).json()
    assert len(srch["team_members"]) >= 1

    bkp = client.post("/api/v1/backups", headers=h, json={"notes": "نسخة لاختبار الرفع والاستعادة"}).json()
    bkp_bytes = client.get(f"/api/v1/backups/{bkp['id']}/download", headers=h).content
    assert bkp_bytes[:2] == b"PK"
    rest = client.post(
        "/api/v1/backups/upload-restore",
        headers=h,
        files={"file": ("uploaded_backup.zip", io.BytesIO(bkp_bytes), "application/zip")},
    )
    assert rest.status_code == 200
