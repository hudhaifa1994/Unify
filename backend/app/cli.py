"""Production CLI for Al Akkad Accounting System.

Usage:
    python -m app.cli init-production \
        --admin-username admin \
        --admin-email admin@alakkad-media.com \
        --admin-password 'StrongPassword!2026' \
        --company-name 'شركة العقاد للإنتاج الإعلامي والفني' \
        --base-currency SAR \
        --zero-opening-balances
"""
import argparse
from decimal import Decimal
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.auth import Role, User, UserRole
from app.models.system import SystemSetting
from app.models.treasury import TreasuryAccount
from app.services.seed_service import seed_core_reference_data


def init_production_database(
    db: Session,
    *,
    admin_username: str = "admin",
    admin_email: str = "admin@alakkad-media.com",
    admin_password: str = "ChangeMe@2026!",
    admin_full_name: str = "مدير النظام – العقاد",
    company_name: str = "شركة العقاد للإنتاج الإعلامي والفني",
    base_currency: str = "SAR",
    zero_opening_balances: bool = True,
) -> dict:
    """Bootstrap a clean, zero-demo-data production database with a custom admin account."""
    if len(admin_password) < 8:
        raise ValueError("Admin password must be at least 8 characters long.")

    # Seed permissions, 7 roles, currencies, exchange rates, categories, job roles, treasury & approval rules
    seed_core_reference_data(db)

    # Set company name & base currency settings
    for key, value in [("company_name", company_name), ("base_currency", base_currency.upper())]:
        setting = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
        if setting:
            setting.value = value
        else:
            db.add(SystemSetting(key=key, value=value))

    # Optionally reset default treasury opening balances to 0.00 for a clean production start
    if zero_opening_balances:
        for acc in db.scalars(select(TreasuryAccount)).all():
            acc.opening_balance = Decimal("0.00")

    # Configure or update the production superuser account
    sys_admin_role = db.scalar(select(Role).where(Role.code == "system_admin"))
    existing = db.scalar(select(User).where(User.username == admin_username))
    if existing:
        existing.email = admin_email
        existing.full_name = admin_full_name
        existing.password_hash = hash_password(admin_password)
        existing.is_active = True
        existing.is_superuser = True
        admin_user = existing
    else:
        # Replace default seeded 'admin' if a custom username was requested and no other users exist
        default_admin = db.scalar(select(User).where(User.username == "admin"))
        if default_admin and admin_username != "admin":
            default_admin.username = admin_username
            default_admin.email = admin_email
            default_admin.full_name = admin_full_name
            default_admin.password_hash = hash_password(admin_password)
            admin_user = default_admin
        else:
            admin_user = User(
                username=admin_username,
                email=admin_email,
                full_name=admin_full_name,
                password_hash=hash_password(admin_password),
                is_active=True,
                is_superuser=True,
            )
            db.add(admin_user)
            db.flush()
            if sys_admin_role:
                db.add(UserRole(user_id=admin_user.id, role_id=sys_admin_role.id, program_id=None))

    db.commit()
    return {
        "status": "initialized",
        "mode": "clean_production",
        "admin_username": admin_user.username,
        "admin_email": admin_user.email,
        "company_name": company_name,
        "base_currency": base_currency.upper(),
        "zero_opening_balances": zero_opening_balances,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Al Akkad Accounting System Production CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Idempotently ensure core tables, roles, permissions & default accounts exist")

    p_init = sub.add_parser("init-production", help="Initialize a clean production database with zero demo records")
    p_init.add_argument("--admin-username", default="admin")
    p_init.add_argument("--admin-email", default="admin@alakkad-media.com")
    p_init.add_argument("--admin-password", required=True)
    p_init.add_argument("--admin-full-name", default="مدير النظام – العقاد")
    p_init.add_argument("--company-name", default="شركة العقاد للإنتاج الإعلامي والفني")
    p_init.add_argument("--base-currency", default="SAR")
    p_init.add_argument("--keep-default-balances", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "init-db":
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_core_reference_data(db)
        print("[OK] Core database schema and reference accounts verified.")
        return 0
    if args.command == "init-production":
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            res = init_production_database(
                db,
                admin_username=args.admin_username,
                admin_email=args.admin_email,
                admin_password=args.admin_password,
                admin_full_name=args.admin_full_name,
                company_name=args.company_name,
                base_currency=args.base_currency,
                zero_opening_balances=not args.keep_default_balances,
            )
        print(f"[OK] Clean production database initialized: {res}")
        return 0
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
