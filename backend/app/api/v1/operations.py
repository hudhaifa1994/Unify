import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import get_current_user, get_user_accessible_program_ids, require_permission
from app.core.security import hash_password
from app.models.auth import Permission, Role, RolePermission, User, UserRole
from app.models.finance import Advance, AdvanceSettlement, Expense, PaymentVoucher
from app.models.operations import Attachment, AuditLog, Notification
from app.models.program import Program
from app.models.system import BackupRecord, Currency, ExchangeRate, SystemSetting
from app.models.team import Entitlement, TeamMember
from app.schemas.all_schemas import (
    BackupCreateRequest,
    BaseCurrencyUpdateRequest,
    CustomRoleCreateRequest,
    ExchangeRateCreateRequest,
    RoleUpdatePermissionsRequest,
    SettingUpdateRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from app.services.audit_service import create_notification, log_audit
from app.services.backup_service import create_full_backup, restore_from_backup, verify_backup_archive
from app.services.currency_service import quantize_rate
from app.services.migration_service import migrate_legacy_prototype_data

router = APIRouter(tags=["الإدارة والبحث والإعدادات والنسخ الاحتياطي | Operations"])


# ==================== 1. Unified Global Search (Section 7.10) ====================
@router.get("/search")
def global_search(
    q: str = Query(..., min_length=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip()}%"
    allowed = get_user_accessible_program_ids(db, user)

    def _prog_filter(model):
        if allowed is None:
            return True
        return model.program_id.in_(allowed) if allowed else False

    p_stmt = select(Program).where(Program.is_deleted == False, Program.name.ilike(term) | Program.code.ilike(term) | Program.channel.ilike(term))  # noqa: E712
    if allowed is not None:
        p_stmt = p_stmt.where(Program.id.in_(allowed)) if allowed else p_stmt.where(Program.id == -1)

    programs = [{"id": p.id, "code": p.code, "name": p.name, "status": p.status} for p in db.scalars(p_stmt.limit(10)).all()]
    members = [
        {"id": m.id, "internal_code": m.internal_code, "full_name": m.full_name, "phone": m.phone}
        for m in db.scalars(select(TeamMember).where(TeamMember.full_name.ilike(term) | TeamMember.internal_code.ilike(term)).limit(10)).all()
    ]
    expenses = [
        {"id": e.id, "receiver_name": e.receiver_name, "amount": str(e.amount), "currency_code": e.currency_code, "description": e.description, "status": e.status}
        for e in db.scalars(
            select(Expense).where(_prog_filter(Expense), Expense.receiver_name.ilike(term) | Expense.description.ilike(term) | Expense.voucher_number.ilike(term)).limit(10)
        ).all()
    ]
    advances = [
        {"id": a.id, "advance_number": a.advance_number, "beneficiary_name": a.beneficiary_name, "amount": str(a.amount), "status": a.status}
        for a in db.scalars(
            select(Advance).where(_prog_filter(Advance), Advance.advance_number.ilike(term) | Advance.beneficiary_name.ilike(term) | Advance.purpose.ilike(term)).limit(10)
        ).all()
    ]
    vouchers = [
        {"id": v.id, "voucher_number": v.voucher_number, "beneficiary_name": v.beneficiary_name, "amount": str(v.amount), "status": v.status}
        for v in db.scalars(
            select(PaymentVoucher).where(_prog_filter(PaymentVoucher), PaymentVoucher.voucher_number.ilike(term) | PaymentVoucher.beneficiary_name.ilike(term)).limit(10)
        ).all()
    ]
    attachments = [
        {"id": a.id, "original_filename": a.original_filename, "entity_type": a.entity_type, "doc_type": a.doc_type}
        for a in db.scalars(select(Attachment).where(Attachment.original_filename.ilike(term)).limit(10)).all()
    ]
    return {
        "query": q,
        "programs": programs,
        "team_members": members,
        "expenses": expenses,
        "advances": advances,
        "vouchers": vouchers,
        "attachments": attachments,
    }


# ==================== 2. Notifications (Section 7.11) ====================
@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    user: User = Depends(require_permission("notifications.view")),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(100)
    if unread_only:
        stmt = stmt.where(Notification.is_read == False)  # noqa: E712
    items = list(db.scalars(stmt).all())
    unread_count = len([n for n in items if not n.is_read]) if not unread_only else len(items)
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "category": n.category,
                "severity": n.severity,
                "title": n.title,
                "message": n.message,
                "entity_type": n.entity_type,
                "entity_id": n.entity_id,
                "program_id": n.program_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    user: User = Depends(require_permission("notifications.view")),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="الإشعار غير موجود.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    user: User = Depends(require_permission("notifications.view")),
    db: Session = Depends(get_db),
):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.is_read == False)).all():  # noqa: E712
        n.is_read = True
    db.commit()
    return {"message": "تم تعليم جميع الإشعارات كمقروءة."}


@router.post("/notifications/sweep-alerts")
def sweep_automated_alerts(
    user: User = Depends(require_permission("notifications.view")),
    db: Session = Depends(get_db),
):
    """Check upcoming/overdue entitlements & unsettled advances and emit notifications."""
    today = date.today()
    soon = today + timedelta(days=7)
    created = 0
    # Overdue or soon-due entitlements
    ents = db.scalars(
        select(Entitlement).where(
            Entitlement.status.in_(("approved", "partially_paid", "overdue")),
            Entitlement.due_date.is_not(None),
            Entitlement.due_date <= soon,
        )
    ).all()
    for ent in ents:
        is_overdue = ent.due_date < today
        create_notification(
            db,
            user_id=user.id,
            category="entitlement_overdue" if is_overdue else "payment_due",
            severity="danger" if is_overdue else "warning",
            title="مستحق مالي متأخر" if is_overdue else "اقتراب موعد صرف مستحق",
            message=f"المستحق {ent.code} متبقٍ منه {ent.remaining_amount:,.2f} {ent.currency_code} (الاستحقاق: {ent.due_date}).",
            entity_type="entitlement",
            entity_id=ent.id,
            program_id=ent.program_id,
        )
        created += 1

    # Unsettled advances past due date
    advs = db.scalars(
        select(Advance).where(
            Advance.status.in_(("disbursed", "settling", "partially_settled")),
            Advance.due_settlement_date.is_not(None),
            Advance.due_settlement_date <= today,
        )
    ).all()
    for adv in advs:
        create_notification(
            db,
            user_id=user.id,
            category="advance_unsettled",
            severity="warning",
            title="سلفة لم تتم تسويتها بعد",
            message=f"السلفة {adv.advance_number} لدى {adv.beneficiary_name} متبقٍ منها {adv.remaining_amount:,.2f} {adv.currency_code}.",
            entity_type="advance",
            entity_id=adv.id,
            program_id=adv.program_id,
        )
        created += 1
    db.commit()
    return {"alerts_generated": created}


# ==================== 3. Users, Roles & Permissions (Section 8) ====================
@router.get("/users")
def list_users(user: User = Depends(require_permission("users.view")), db: Session = Depends(get_db)):
    users = db.scalars(
        select(User).options(selectinload(User.user_roles).selectinload(UserRole.role)).order_by(User.id.asc())
    ).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "phone": u.phone,
            "is_active": u.is_active,
            "is_superuser": u.is_superuser,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "roles": [
                {"id": ur.role.id, "code": ur.role.code, "name_ar": ur.role.name_ar, "program_id": ur.program_id}
                for ur in u.user_roles
                if ur.role
            ],
        }
        for u in users
    ]


@router.post("/users", status_code=201)
def create_user(
    payload: UserCreateRequest,
    actor: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(User).where((User.username == payload.username.strip()) | (User.email == str(payload.email)))):
        raise HTTPException(status_code=409, detail="اسم المستخدم أو البريد الإلكتروني مسجل مسبقاً.")
    new_u = User(
        username=payload.username.strip(),
        email=str(payload.email),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(new_u)
    db.flush()
    for rid in payload.role_ids:
        db.add(UserRole(user_id=new_u.id, role_id=rid, program_id=payload.program_id, assigned_by_id=actor.id))
    log_audit(db, action="user.create", entity_type="user", entity_id=new_u.id, summary=f"إنشاء مستخدم جديد: {new_u.username}", actor=actor)
    db.commit()
    return {"id": new_u.id, "username": new_u.username, "full_name": new_u.full_name, "email": new_u.email}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    actor: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود.")
    if payload.full_name is not None:
        u.full_name = payload.full_name.strip()
    if payload.phone is not None:
        u.phone = payload.phone
    if payload.email is not None:
        u.email = str(payload.email)
    if payload.is_active is not None:
        u.is_active = payload.is_active
    if payload.password:
        u.password_hash = hash_password(payload.password)
    if payload.role_ids is not None:
        for old_ur in list(db.scalars(select(UserRole).where(UserRole.user_id == u.id)).all()):
            db.delete(old_ur)
        db.flush()
        for rid in payload.role_ids:
            db.add(UserRole(user_id=u.id, role_id=rid, program_id=payload.program_id, assigned_by_id=actor.id))
    log_audit(db, action="user.update", entity_type="user", entity_id=u.id, summary=f"تعديل حساب المستخدم {u.username}", actor=actor)
    db.commit()
    return {"id": u.id, "username": u.username, "is_active": u.is_active}


@router.get("/roles")
def list_roles(user: User = Depends(require_permission("users.view")), db: Session = Depends(get_db)):
    roles = db.scalars(
        select(Role).options(selectinload(Role.role_permissions).selectinload(RolePermission.permission)).order_by(Role.id)
    ).all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "name_ar": r.name_ar,
            "name_en": r.name_en,
            "description": r.description,
            "is_system": r.is_system,
            "permissions": [rp.permission.code for rp in r.role_permissions if rp.permission],
        }
        for r in roles
    ]


@router.get("/permissions")
def list_permissions(user: User = Depends(require_permission("users.view")), db: Session = Depends(get_db)):
    perms = db.scalars(select(Permission).order_by(Permission.module, Permission.id)).all()
    return [{"id": p.id, "code": p.code, "module": p.module, "action": p.action, "name_ar": p.name_ar} for p in perms]


@router.post("/roles", status_code=201)
def create_custom_role(
    payload: CustomRoleCreateRequest,
    actor: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Role).where(Role.code == payload.code.strip())):
        raise HTTPException(status_code=409, detail="يوجد دور بنفس الرمز مسبقاً.")
    role = Role(
        code=payload.code.strip(),
        name_ar=payload.name_ar.strip(),
        name_en=payload.name_en.strip(),
        description=payload.description,
        is_system=False,
    )
    db.add(role)
    db.flush()
    perms = {p.code: p.id for p in db.scalars(select(Permission)).all()}
    for pcode in set(payload.permission_codes):
        if pcode in perms:
            db.add(RolePermission(role_id=role.id, permission_id=perms[pcode]))
    log_audit(db, action="role.create", entity_type="role", entity_id=role.id, summary=f"إنشاء دور مخصص: {role.name_ar}", actor=actor)
    db.commit()
    return {"id": role.id, "code": role.code, "name_ar": role.name_ar, "permissions": payload.permission_codes}


@router.patch("/roles/{role_id}")
def update_role_permissions(
    role_id: int,
    payload: RoleUpdatePermissionsRequest,
    actor: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
):
    role = db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="الدور غير موجود.")
    if payload.name_ar:
        role.name_ar = payload.name_ar.strip()
    if payload.description is not None:
        role.description = payload.description
    for rp in list(db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all()):
        db.delete(rp)
    db.flush()
    perms = {p.code: p.id for p in db.scalars(select(Permission)).all()}
    for pcode in set(payload.permission_codes):
        if pcode in perms:
            db.add(RolePermission(role_id=role.id, permission_id=perms[pcode]))
    log_audit(db, action="role.update", entity_type="role", entity_id=role.id, summary=f"تحديث صلاحيات الدور: {role.name_ar}", actor=actor)
    db.commit()
    return {"id": role.id, "name_ar": role.name_ar, "permissions": payload.permission_codes}


# ==================== 4. Immutable Audit Logs (Section 9) ====================
@router.get("/audit-logs")
def list_audit_logs(
    entity_type: Optional[str] = Query(default=None),
    program_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, le=500),
    user: User = Depends(require_permission("audit.view")),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if program_id is not None:
        stmt = stmt.where(AuditLog.program_id == program_id)
    return [
        {
            "id": log.id,
            "actor_username": log.actor_username,
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "program_id": log.program_id,
            "summary": log.summary,
            "before_json": log.before_json,
            "after_json": log.after_json,
            "created_at": log.created_at.isoformat(),
        }
        for log in db.scalars(stmt).all()
    ]


# ==================== 5. Settings, Currencies & Exchange Rates (Section 7.9) ====================
@router.get("/settings")
def get_settings(user: User = Depends(require_permission("settings.view")), db: Session = Depends(get_db)):
    currencies = db.scalars(select(Currency).order_by(Currency.is_base.desc(), Currency.code)).all()
    rates = db.scalars(select(ExchangeRate).order_by(ExchangeRate.effective_date.desc(), ExchangeRate.id.desc()).limit(50)).all()
    sys_settings = db.scalars(select(SystemSetting).order_by(SystemSetting.key)).all()
    return {
        "currencies": [
            {"code": c.code, "name_ar": c.name_ar, "name_en": c.name_en, "symbol": c.symbol, "is_base": c.is_base, "is_active": c.is_active}
            for c in currencies
        ],
        "exchange_rates": [
            {
                "id": r.id,
                "from_currency_code": r.from_currency_code,
                "to_currency_code": r.to_currency_code,
                "rate": str(r.rate),
                "effective_date": str(r.effective_date),
                "notes": r.notes,
            }
            for r in rates
        ],
        "system_settings": [
            {"key": s.key, "value": s.value, "description": s.description} for s in sys_settings
        ],
    }


@router.post("/settings/exchange-rates", status_code=201)
def add_exchange_rate(
    payload: ExchangeRateCreateRequest,
    actor: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
):
    """Adds a new exchange rate effective from effective_date — NEVER alters historical transaction amounts."""
    er = ExchangeRate(
        from_currency_code=payload.from_currency_code.upper(),
        to_currency_code=payload.to_currency_code.upper(),
        rate=quantize_rate(payload.rate),
        effective_date=payload.effective_date,
        notes=payload.notes,
        created_by_id=actor.id,
    )
    db.add(er)
    db.flush()
    log_audit(
        db,
        action="exchange_rate.create",
        entity_type="exchange_rate",
        entity_id=er.id,
        summary=f"إضافة سعر صرف {er.from_currency_code} -> {er.to_currency_code} = {er.rate} بتاريخ {er.effective_date}",
        actor=actor,
    )
    db.commit()
    return {"id": er.id, "from_currency_code": er.from_currency_code, "to_currency_code": er.to_currency_code, "rate": str(er.rate), "effective_date": str(er.effective_date)}


@router.post("/settings/base-currency")
def set_base_currency(
    payload: BaseCurrencyUpdateRequest,
    actor: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(Currency).where(Currency.code == payload.currency_code.upper()))
    if not target:
        raise HTTPException(status_code=404, detail="العملة غير مدعومة.")
    for c in db.scalars(select(Currency)).all():
        c.is_base = c.code == target.code
    setting = db.scalar(select(SystemSetting).where(SystemSetting.key == "base_currency"))
    if setting:
        setting.value = target.code
    log_audit(db, action="settings.base_currency", entity_type="currency", entity_id=target.code, summary=f"تحديث العملة الأساسية للنظام إلى {target.code}", actor=actor)
    db.commit()
    return {"base_currency": target.code, "message": f"تم تعيين {target.name_ar} كعملة أساسية للنظام."}


@router.put("/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    actor: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
):
    s = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    if not s:
        s = SystemSetting(key=key, value=payload.value, description=payload.description, updated_by_id=actor.id)
        db.add(s)
    else:
        s.value = payload.value
        if payload.description is not None:
            s.description = payload.description
        s.updated_by_id = actor.id
    log_audit(db, action="settings.update", entity_type="system_setting", entity_id=key, summary=f"تعديل الإعداد {key}", actor=actor)
    db.commit()
    return {"key": s.key, "value": s.value}


# ==================== 6. Backup & Verified Restore (Section 14) ====================
@router.get("/backups")
def list_backups(user: User = Depends(require_permission("backup.manage")), db: Session = Depends(get_db)):
    records = db.scalars(select(BackupRecord).order_by(BackupRecord.created_at.desc())).all()
    return [
        {
            "id": b.id,
            "filename": b.filename,
            "size_bytes": b.size_bytes,
            "sha256_checksum": b.sha256_checksum,
            "backup_type": b.backup_type,
            "status": b.status,
            "includes_attachments": b.includes_attachments,
            "notes": b.notes,
            "created_at": b.created_at.isoformat(),
            "verified_at": b.verified_at.isoformat() if b.verified_at else None,
        }
        for b in records
    ]


@router.post("/backups", status_code=201)
def create_backup_endpoint(
    payload: BackupCreateRequest = BackupCreateRequest(),
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    rec = create_full_backup(db, backup_type="manual", notes=payload.notes, actor=actor)
    db.commit()
    return {
        "id": rec.id,
        "filename": rec.filename,
        "size_bytes": rec.size_bytes,
        "sha256_checksum": rec.sha256_checksum,
        "includes_attachments": rec.includes_attachments,
        "created_at": rec.created_at.isoformat(),
    }


@router.post("/backups/{backup_id}/verify")
def verify_backup_endpoint(
    backup_id: int,
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    rec = db.get(BackupRecord, backup_id)
    if not rec:
        raise HTTPException(status_code=404, detail="سجل النسخة الاحتياطية غير موجود.")
    return verify_backup_archive(Path(rec.file_path))


@router.get("/backups/{backup_id}/download")
def download_backup_endpoint(
    backup_id: int,
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    rec = db.get(BackupRecord, backup_id)
    if not rec or not Path(rec.file_path).exists():
        raise HTTPException(status_code=404, detail="ملف النسخة الاحتياطية غير موجود.")
    return FileResponse(path=rec.file_path, media_type="application/zip", filename=rec.filename)


@router.post("/backups/{backup_id}/restore")
def restore_backup_endpoint(
    backup_id: int,
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    rec = db.get(BackupRecord, backup_id)
    if not rec:
        raise HTTPException(status_code=404, detail="سجل النسخة الاحتياطية غير موجود.")
    return restore_from_backup(db, rec, actor)


@router.post("/backups/upload-restore")
async def upload_and_restore_backup_endpoint(
    file: UploadFile = File(...),
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    """Upload an external verified .zip backup archive and restore from it safely."""
    import hashlib
    from app.core.config import settings as app_settings

    raw = await file.read()
    if not raw or not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="يرجى رفع ملف نسخة احتياطية صالح بصيغة .zip.")

    backup_root = Path(app_settings.BACKUP_ROOT)
    backup_root.mkdir(parents=True, exist_ok=True)
    dest = backup_root / f"uploaded_{Path(file.filename or 'backup.zip').name}"
    dest.write_bytes(raw)
    verify_backup_archive(dest)

    rec = BackupRecord(
        filename=dest.name,
        file_path=str(dest),
        backup_type="uploaded",
        size_bytes=len(raw),
        sha256_checksum=hashlib.sha256(raw).hexdigest(),
        includes_attachments=True,
        notes="نسخة احتياطية مرفوعة خارجياً للاستعادة",
        created_by_id=actor.id,
    )
    db.add(rec)
    db.flush()
    return restore_from_backup(db, rec, actor)


# ==================== 7. Legacy Prototype Migration (Section 15) ====================
@router.post("/migration/legacy-json")
def migrate_legacy_json_endpoint(
    payload: dict[str, Any],
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    report = migrate_legacy_prototype_data(db, payload, actor=actor, create_pre_backup=True)
    db.commit()
    return report


@router.post("/migration/legacy-file")
async def migrate_legacy_file_endpoint(
    file: UploadFile = File(...),
    actor: User = Depends(require_permission("backup.manage")),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="ملف JSON غير صالح.")
    report = migrate_legacy_prototype_data(db, payload, actor=actor, create_pre_backup=True)
    db.commit()
    return report
