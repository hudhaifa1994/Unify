"""End-to-end tests for Multi-Device Linking, Instant Account Propagation, and Local Snapshot Push."""


def test_multi_device_linking_and_instant_account_sync(client, admin_headers):
    # 1. Public ping returns link_code and live sync_version
    ping = client.get("/api/v1/sync/ping")
    assert ping.status_code == 200
    pdata = ping.json()
    assert pdata["status"] == "online"
    assert pdata["link_code"].startswith("AKKAD-LINK://")
    v_before = pdata["sync_version"]

    # 2. Authenticated status returns counts & link info
    st = client.get("/api/v1/sync/status", headers=admin_headers)
    assert st.status_code == 200
    assert st.json()["counts"]["users"] >= 1

    # 3. Manager pushes local offline snapshot (a new program + a new scoped PM user + a debt)
    push = client.post(
        "/api/v1/sync/push-local",
        headers=admin_headers,
        json={
            "programs": [
                {
                    "id": 77,
                    "code": "AKD-SYNC-77",
                    "name": "برنامج المزامنة السحابية",
                    "currency_code": "SAR",
                    "episodes_count": 12,
                    "items": [{"category_code": "transport", "approved_amount": "25000.00"}],
                }
            ],
            "users": [
                {
                    "username": "pm_synced_device",
                    "full_name": "مدير إنتاج مضاف من جهاز المدير",
                    "password": "SyncUser@2026!",
                    "assigned_program_ids": [77],
                    "roles": [{"code": "program_production_manager", "program_id": 77}],
                }
            ],
            "program_debts": [
                {
                    "code": "AKD-DBT-SYNC-01",
                    "program_id": 77,
                    "creditor_name": "شركة معدات المزامنة",
                    "amount": "3200.00",
                    "currency_code": "SAR",
                    "description": "تأجير معدات آجل",
                }
            ],
        },
    )
    assert push.status_code == 200, push.text
    res = push.json()
    assert res["merged_programs"] == 1
    assert res["merged_users"] == 1
    assert res["merged_debts"] == 1
    assert res["sync_version"] != v_before

    # 4. Any other device (e.g. Android phone or second Windows PC) IMMEDIATELY logs in with the new account!
    login_other_device = client.post(
        "/api/v1/auth/login",
        json={"username": "pm_synced_device", "password": "SyncUser@2026!", "device_name": "Android Phone #2"},
    )
    assert login_other_device.status_code == 200, login_other_device.text
    u_info = login_other_device.json()["user"]
    assert u_info["is_program_scoped"] is True
    assert len(u_info["assigned_program_ids"]) == 1

    # 5. That other device sees ONLY their assigned program and its synced debt!
    pm_headers = {"Authorization": f"Bearer {login_other_device.json()['access_token']}"}
    pm_progs = client.get("/api/v1/programs", headers=pm_headers).json()
    assert len(pm_progs) == 1
    assert pm_progs[0]["code"] == "AKD-SYNC-77"
    pm_debts = client.get("/api/v1/debts", headers=pm_headers).json()["debts"]
    assert any(d["code"] == "AKD-DBT-SYNC-01" for d in pm_debts)

    # 6. Pushing the exact same snapshot again is 100% idempotent (zero duplicates)
    push2 = client.post(
        "/api/v1/sync/push-local",
        headers=admin_headers,
        json={
            "programs": [{"id": 77, "code": "AKD-SYNC-77", "name": "برنامج المزامنة السحابية"}],
            "users": [{"username": "pm_synced_device", "password": "SyncUser@2026!", "roles": [{"code": "program_production_manager", "program_id": 77}]}],
            "program_debts": [{"code": "AKD-DBT-SYNC-01", "program_id": 77, "creditor_name": "شركة معدات المزامنة", "amount": "3200.00"}],
        },
    )
    assert push2.status_code == 200
    assert push2.json()["merged_users"] == 0
    assert push2.json()["merged_programs"] == 0
    assert push2.json()["merged_debts"] == 0
