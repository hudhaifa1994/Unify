from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import get_current_user, get_user_permissions
from app.core.security import (
    build_totp_uri,
    create_access_token,
    generate_refresh_token,
    generate_totp_secret,
    hash_password,
    hash_refresh_token,
    utcnow,
    verify_password,
    verify_totp,
)
from app.models.auth import RefreshToken, User, UserRole
from app.models.program import Program
from app.schemas.all_schemas import ChangePasswordRequest, LoginRequest, RefreshRequest, TokenResponse, TotpCodeRequest
from app.services.audit_service import log_audit

router = APIRouter(prefix="/auth", tags=["المصادقة والجلسات | Authentication"])


def _serialize_user(db: Session, user: User) -> dict:
    perms = sorted(get_user_permissions(db, user))
    urs = list(
        db.scalars(select(UserRole).options(selectinload(UserRole.role)).where(UserRole.user_id == user.id)).all()
    )
    has_global = user.is_superuser or any(ur.program_id is None for ur in urs)
    scoped_pids = sorted({ur.program_id for ur in urs if ur.program_id is not None})
    assigned_programs = []
    if scoped_pids:
        progs = list(db.scalars(select(Program).where(Program.id.in_(scoped_pids))).all())
        assigned_programs = [{"id": p.id, "code": p.code, "name": p.name} for p in progs]
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "totp_enabled": bool(user.totp_enabled),
        "is_program_scoped": (not has_global) and bool(scoped_pids),
        "assigned_program_ids": scoped_pids,
        "assigned_programs": assigned_programs,
        "roles": [
            {
                "id": ur.role.id,
                "code": ur.role.code,
                "name_ar": ur.role.name_ar,
                "program_id": ur.program_id,
            }
            for ur in urs
            if ur.role
        ],
        "permissions": perms,
    }


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(
        select(User).where((User.username == payload.username.strip()) | (User.email == payload.username.strip()))
    )
    now = utcnow()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="اسم المستخدم أو كلمة المرور غير صحيحة.")

    if user.locked_until:
        locked = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=now.tzinfo)
        if locked > now:
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="تم قفل الحساب مؤقتاً بسبب محاولات دخول فاشلة متكررة. حاول مجدداً لاحقاً.",
            )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="هذا الحساب موقوف. تواصل مع مدير النظام.")

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
            user.failed_login_attempts = 0
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="اسم المستخدم أو كلمة المرور غير صحيحة.")

    if user.totp_enabled and user.totp_secret:
        if not payload.totp_code:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="2FA_REQUIRED")
        if not verify_totp(user.totp_secret, payload.totp_code):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="رمز التحقق الثنائي (2FA) غير صحيح أو منتهي الصلاحية.")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    access = create_access_token(str(user.id), extra={"username": user.username})
    raw_refresh, refresh_hash = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            device_name=payload.device_name,
            ip_address=request.client.host if request.client else None,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    log_audit(
        db,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        summary=f"تسجيل دخول ناجح للمستخدم {user.username}",
        actor=user,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return TokenResponse(
        access_token=access,
        refresh_token=raw_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_serialize_user(db, user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_refresh_token(payload.refresh_token)
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = utcnow()
    if not rt or rt.revoked_at is not None:
        raise HTTPException(status_code=401, detail="رمز التحديث غير صالح أو تم إلغاؤه.")
    exp = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=now.tzinfo)
    if exp < now:
        raise HTTPException(status_code=401, detail="انتهت صلاحية رمز التحديث. يرجى تسجيل الدخول مجدداً.")

    user = db.get(User, rt.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="الحساب غير نشط.")

    # Rotate refresh token
    rt.revoked_at = now
    new_raw, new_hash = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=new_hash,
            device_name=rt.device_name,
            ip_address=request.client.host if request.client else None,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    access = create_access_token(str(user.id), extra={"username": user.username})
    db.commit()
    return TokenResponse(
        access_token=access,
        refresh_token=new_raw,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_serialize_user(db, user),
    )


@router.post("/logout")
def logout(payload: RefreshRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    token_hash = hash_refresh_token(payload.refresh_token)
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash, RefreshToken.user_id == user.id))
    if rt:
        rt.revoked_at = utcnow()
    log_audit(db, action="auth.logout", entity_type="user", entity_id=user.id, summary="تسجيل خروج", actor=user)
    db.commit()
    return {"message": "تم تسجيل الخروج بنجاح."}


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(db, user)


@router.post("/2fa/setup")
def setup_2fa(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Generate a new RFC 6238 TOTP secret & provisioning URI for Authenticator apps."""
    secret = generate_totp_secret()
    user.totp_secret = secret
    user.totp_enabled = False
    db.commit()
    return {
        "secret": secret,
        "otpauth_uri": build_totp_uri(user.username, secret),
        "totp_enabled": False,
    }


@router.post("/2fa/enable")
def enable_2fa(payload: TotpCodeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="يرجى بدء إعداد المصادقة الثنائية أولاً (/auth/2fa/setup).")
    if not verify_totp(user.totp_secret, payload.code):
        raise HTTPException(status_code=400, detail="رمز التحقق (6 أرقام) غير صحيح.")
    user.totp_enabled = True
    log_audit(db, action="auth.2fa.enable", entity_type="user", entity_id=user.id, summary="تفعيل المصادقة الثنائية (2FA)", actor=user)
    db.commit()
    return {"totp_enabled": True, "message": "تم تفعيل المصادقة الثنائية بنجاح."}


@router.post("/2fa/disable")
def disable_2fa(payload: TotpCodeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.totp_enabled or not user.totp_secret:
        return {"totp_enabled": False, "message": "المصادقة الثنائية غير مفعلة أصلاً."}
    if not verify_totp(user.totp_secret, payload.code):
        raise HTTPException(status_code=400, detail="رمز التحقق غير صحيح؛ تعذر تعطيل المصادقة الثنائية.")
    user.totp_enabled = False
    user.totp_secret = None
    log_audit(db, action="auth.2fa.disable", entity_type="user", entity_id=user.id, summary="تعطيل المصادقة الثنائية (2FA)", actor=user)
    db.commit()
    return {"totp_enabled": False, "message": "تم تعطيل المصادقة الثنائية."}


@router.post("/change-password")
def change_password(payload: ChangePasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Self-service password change with current password verification & active refresh-token revocation."""
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="كلمة المرور الحالية غير صحيحة.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="يجب أن تختلف كلمة المرور الجديدة عن الحالية.")
    user.password_hash = hash_password(payload.new_password)
    now = utcnow()
    for rt in db.scalars(select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))).all():
        rt.revoked_at = now
    log_audit(db, action="auth.change_password", entity_type="user", entity_id=user.id, summary="تغيير كلمة المرور بواسطة المستخدم", actor=user)
    db.commit()
    return {"message": "تم تغيير كلمة المرور بنجاح وتأمين الجلسات."}
