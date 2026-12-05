"""Tests for Production Hardening: Self-service password change, clean production bootstrap CLI, and SMTP alerts."""
from decimal import Decimal
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.cli import init_production_database
from app.core.config import settings
from app.core.database import Base
from app.core.security import verify_password
from app.models.auth import User
from app.models.program import Program
from app.models.treasury import TreasuryAccount
from app.services.email_service import send_email_alert


def test_self_service_change_password(client, admin_headers):
    roles = {r["code"]: r["id"] for r in client.get("/api/v1/roles", headers=admin_headers).json()}
    u = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "pwd_user",
            "email": "pwd_user@alakkad.media",
            "full_name": "مستخدم تغيير كلمة المرور",
            "password": "OldPassword@2026!",
            "role_ids": [roles["auditor"]],
        },
    )
    assert u.status_code == 201, u.text

    login1 = client.post("/api/v1/auth/login", json={"username": "pwd_user", "password": "OldPassword@2026!"})
    assert login1.status_code == 200
    headers = {"Authorization": f"Bearer {login1.json()['access_token']}"}

    # Wrong current password rejected
    bad = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPassword!", "new_password": "NewPassword@2026!"},
    )
    assert bad.status_code == 400

    # Same password rejected
    same = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword@2026!", "new_password": "OldPassword@2026!"},
    )
    assert same.status_code == 400

    # Valid change succeeds
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword@2026!", "new_password": "NewPassword@2026!"},
    )
    assert ok.status_code == 200

    # Old password fails, new password succeeds
    fail_old = client.post("/api/v1/auth/login", json={"username": "pwd_user", "password": "OldPassword@2026!"})
    assert fail_old.status_code == 401
    ok_new = client.post("/api/v1/auth/login", json={"username": "pwd_user", "password": "NewPassword@2026!"})
    assert ok_new.status_code == 200


def test_clean_production_bootstrap_and_smtp_service(tmp_path):
    db_file = tmp_path / "prod_clean.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    with Session() as db:
        res = init_production_database(
            db,
            admin_username="akkad_ceo",
            admin_email="ceo@alakkad-media.com",
            admin_password="ProdSuperSecret!2026",
            company_name="شركة العقاد للإنتاج الإعلامي والفني",
            base_currency="SAR",
            zero_opening_balances=True,
        )
        assert res["mode"] == "clean_production"
        assert res["admin_username"] == "akkad_ceo"

        # Verify ZERO demo programs exist
        assert list(db.scalars(select(Program)).all()) == []
        # Verify treasury accounts start clean at 0.00
        accs = list(db.scalars(select(TreasuryAccount)).all())
        assert len(accs) >= 2
        assert all(Decimal(a.opening_balance) == Decimal("0.00") for a in accs)
        # Verify production admin credentials
        ceo = db.scalar(select(User).where(User.username == "akkad_ceo"))
        assert ceo is not None and ceo.is_superuser is True
        assert verify_password("ProdSuperSecret!2026", ceo.password_hash)

    # SMTP disabled -> safe no-op returning False
    assert send_email_alert("test@alakkad-media.com", "Test", "Body") is False

    # SMTP enabled -> sends via smtplib.SMTP cleanly
    mock_smtp = MagicMock()
    with patch.object(settings, "SMTP_ENABLED", True), patch.object(settings, "SMTP_HOST", "smtp.alakkad.test"), patch(
        "app.services.email_service.smtplib.SMTP"
    ) as smtp_cls:
        smtp_cls.return_value.__enter__.return_value = mock_smtp
        sent = send_email_alert("finance@alakkad-media.com", "تنبيه اعتماد", "يرجى مراجعة طلب الصرف", body_html="<p>تنبيه</p>")
        assert sent is True
        mock_smtp.send_message.assert_called_once()
