"""Multi-Device Synchronization & Instant Account Linking API.

Enables Windows Desktop, Android, iOS, and Web clients to connect to a single Central
Company Server (Cloud or LAN) so that whenever the Manager creates an account, program,
expense, or debt on their device, it is immediately available across all linked devices.
"""
import base64
import hashlib
import socket
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_current_user, require_permission
from app.core.security import hash_password
from app.models.auth import Role, User, UserRole
from app.models.finance import Expense
from app.models.operations import Notification
from app.models.program import BudgetItem, ExpenseCategory, Program, ProgramBudget
from app.models.treasury import ProgramDebt
from app.services.audit_service import log_audit

router = APIRouter(prefix="/sync", tags=["ربط الأجهزة والمزامنة | Multi-Device Sync"])


def _detect_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            ips.append(ip)
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return ips


def _encode_link_code(api_base_url: str) -> str:
    raw = base64.urlsafe_b64encode(api_base_url.strip().rstrip("/").encode("utf-8")).decode("ascii")
    return f"AKKAD-LINK://{raw}"


def _compute_sync_version(db: Session) -> tuple[str, dict[str, int]]:
    users_count = db.scalar(select(func.count(User.id))) or 0
    progs_count = db.scalar(select(func.count(Program.id)).where(Program.is_deleted == False)) or 0  # noqa: E712
    exps_count = db.scalar(select(func.count(Expense.id))) or 0
    debts_count = db.scalar(select(func.count(ProgramDebt.id))) or 0
    notifs_count = db.scalar(select(func.count(Notification.id))) or 0
    max_uid = db.scalar(select(func.max(User.id))) or 0
    max_pid = db.scalar(select(func.max(Program.id))) or 0
    max_eid = db.scalar(select(func.max(Expense.id))) or 0
    max_did = db.scalar(select(func.max(ProgramDebt.id))) or 0
    raw = f"u:{users_count}:{max_uid}|p:{progs_count}:{max_pid}|e:{exps_count}:{max_eid}|d:{debts_count}:{max_did}|n:{notifs_count}"
    version = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return version, {
        "users": int(users_count),
        "programs": int(progs_count),
        "expenses": int(exps_count),
        "debts": int(debts_count),
    }


@router.get("/ping")
def sync_ping(request: Request, db: Session = Depends(get_db)):
    """Public lightweight connectivity check used by Windows/Android/iOS before login."""
    version, counts = _compute_sync_version(db)
    base_url = f"{str(request.base_url).rstrip('/')}/api/v1"
    return {
        "status": "online",
        "app": "Al Akkad Accounting System",
        "version": "1.3.0",
        "sync_version": version,
        "api_base_url": base_url,
        "link_code": _encode_link_code(base_url),
        "server_time": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
    }


@router.get("/status")
def sync_status(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Authenticated live sync heartbeat + shareable device-linking codes & LAN URLs."""
    version, counts = _compute_sync_version(db)
    unread = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user.id,
            Notification.is_read == False,  # noqa: E712
        )
    ) or 0
    base_url = f"{str(request.base_url).rstrip('/')}/api/v1"
    port = request.url.port or (443 if request.url.scheme == "https" else 80)
    lan_urls = [f"http://{ip}:{port}/api/v1" for ip in _detect_lan_ips()]
    return {
        "status": "online",
        "version": "1.3.0",
        "sync_version": version,
        "server_time": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "unread_notifications": int(unread),
        "api_base_url": base_url,
        "link_code": _encode_link_code(base_url),
        "lan_urls": lan_urls,
        "lan_link_codes": [{"url": u, "link_code": _encode_link_code(u)} for u in lan_urls],
        "current_user": {"id": user.id, "username": user.username, "full_name": user.full_name},
    }


class LocalSnapshotPushRequest(BaseModel):
    programs: list[dict[str, Any]] = []
    users: list[dict[str, Any]] = []
    program_debts: list[dict[str, Any]] = []


@router.post("/push-local")
def push_local_snapshot(
    payload: LocalSnapshotPushRequest,
    actor: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
):
    """Idempotently merge local standalone programs, user accounts (including per-program
    production managers), and debts into the central company database so every linked
    device receives them immediately."""
    merged_programs = 0
    merged_users = 0
    merged_debts = 0
    skipped_existing = 0

    default_cat = db.scalar(select(ExpenseCategory).order_by(ExpenseCategory.id.asc()).limit(1))
    cat_by_code = {c.code: c for c in db.scalars(select(ExpenseCategory)).all()}
    role_by_code = {r.code: r for r in db.scalars(select(Role)).all()}

    # Map local program_id -> central Program.id
    local_to_central_prog: dict[int, int] = {}
    existing_progs_by_code = {p.code: p for p in db.scalars(select(Program).where(Program.is_deleted == False)).all()}  # noqa: E712

    for lp in payload.programs:
        code = str(lp.get("code") or "").strip()
        if not code:
            continue
        local_pid = int(lp.get("id") or 0)
        if code in existing_progs_by_code:
            local_to_central_prog[local_pid] = existing_progs_by_code[code].id
            skipped_existing += 1
            continue
        curr_code = str(lp.get("currency_code") or "SAR")
        prog = Program(
            code=code,
            name=str(lp.get("name") or code),
            channel=str(lp.get("channel") or "قناة العقاد"),
            episodes_count=int(lp.get("episodes_count") or 10),
            currency_code=curr_code,
            status=str(lp.get("status") or "in_progress"),
            manager_name=str(lp.get("manager_name") or actor.full_name),
            description=str(lp.get("description") or ""),
            created_by_id=actor.id,
        )
        db.add(prog)
        db.flush()
        pbudget = ProgramBudget(program_id=prog.id, currency_code=curr_code, status="approved")
        db.add(pbudget)
        db.flush()
        for idx, it in enumerate(lp.get("items") or []):
            cat = cat_by_code.get(str(it.get("category_code") or "")) or default_cat
            if cat:
                amt = Decimal(str(it.get("approved_amount") or "0"))
                db.add(
                    BudgetItem(
                        program_budget_id=pbudget.id,
                        program_id=prog.id,
                        category_id=cat.id,
                        approved_amount=amt,
                        approved_amount_base=amt,
                        exchange_rate_used=Decimal("1.000000"),
                        sort_order=idx,
                    )
                )
        existing_progs_by_code[code] = prog
        local_to_central_prog[local_pid] = prog.id
        merged_programs += 1

    # Merge user accounts (so accounts created on Manager's device immediately work on ALL devices!)
    existing_usernames = {u.username.lower(): u for u in db.scalars(select(User)).all()}
    for lu in payload.users:
        uname = str(lu.get("username") or "").strip()
        if not uname:
            continue
        if uname.lower() in existing_usernames:
            skipped_existing += 1
            continue
        email = str(lu.get("email") or f"{uname}@alakkad.media").strip()
        if db.scalar(select(User.id).where(User.email == email)):
            email = f"{uname}_{merged_users + 1}@alakkad.media"
        raw_pwd = str(lu.get("password") or "Prod@2026!")
        u = User(
            username=uname,
            email=email,
            full_name=str(lu.get("full_name") or uname),
            password_hash=hash_password(raw_pwd),
            is_active=True,
            is_superuser=bool(lu.get("is_superuser", False)),
        )
        db.add(u)
        db.flush()
        roles_list = lu.get("roles") or []
        assigned_local_pids = lu.get("assigned_program_ids") or []
        for r_info in roles_list:
            rcode = str(r_info.get("code") or "")
            role = role_by_code.get(rcode)
            if not role:
                continue
            r_pid = r_info.get("program_id")
            if r_pid is None and assigned_local_pids:
                r_pid = assigned_local_pids[0]
            central_pid: Optional[int] = None
            if r_pid is not None:
                central_pid = local_to_central_prog.get(int(r_pid))
                if central_pid is None:
                    # Fallback if a central program with same id exists
                    if db.get(Program, int(r_pid)):
                        central_pid = int(r_pid)
            db.add(UserRole(user_id=u.id, role_id=role.id, program_id=central_pid))
        existing_usernames[uname.lower()] = u
        merged_users += 1

    # Merge program debts
    existing_debt_codes = set(db.scalars(select(ProgramDebt.code)).all())
    for ld in payload.program_debts:
        dcode = str(ld.get("code") or "").strip()
        if not dcode or dcode in existing_debt_codes:
            skipped_existing += 1
            continue
        local_pid = int(ld.get("program_id") or 0)
        central_pid = local_to_central_prog.get(local_pid)
        if not central_pid:
            continue
        amt = Decimal(str(ld.get("amount") or "0"))
        paid = Decimal(str(ld.get("paid_amount") or "0"))
        rem = Decimal(str(ld.get("remaining_amount") or max(amt - paid, Decimal("0"))))
        db.add(
            ProgramDebt(
                code=dcode,
                program_id=central_pid,
                creditor_name=str(ld.get("creditor_name") or "دائن"),
                debt_type=str(ld.get("debt_type") or "supplier"),
                amount=amt,
                currency_code=str(ld.get("currency_code") or "SAR"),
                exchange_rate_used=Decimal("1.000000"),
                rate_date=date.today(),
                amount_base=amt,
                paid_amount=paid,
                remaining_amount=rem,
                debt_date=date.today(),
                status=str(ld.get("status") or "open"),
                description=str(ld.get("description") or ""),
                created_by_id=actor.id,
            )
        )
        existing_debt_codes.add(dcode)
        merged_debts += 1

    log_audit(
        db,
        actor=actor,
        action="sync.push_local",
        entity_type="system",
        entity_id=actor.id,
        summary=f"مزامنة ورفع بيانات محلية للخادم المركزي: {merged_users} مستخدم، {merged_programs} برنامج، {merged_debts} دين",
    )
    db.commit()
    version, counts = _compute_sync_version(db)
    return {
        "status": "synced",
        "merged_users": merged_users,
        "merged_programs": merged_programs,
        "merged_debts": merged_debts,
        "skipped_existing": skipped_existing,
        "sync_version": version,
        "counts": counts,
    }
