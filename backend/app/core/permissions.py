from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.auth import Role, RolePermission, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def get_user_permissions(db: Session, user: User, program_id: Optional[int] = None) -> set[str]:
    """Resolve effective permission codes for user (optionally scoped to a specific program)."""
    if user.is_superuser:
        return {"*"}

    stmt = (
        select(UserRole)
        .options(selectinload(UserRole.role).selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        .where(UserRole.user_id == user.id)
    )
    user_roles = list(db.scalars(stmt).all())
    perms: set[str] = set()
    for ur in user_roles:
        # When program_id is None (general list/UI check), grant permissions from all assigned roles
        # while data endpoints enforce get_user_accessible_program_ids().
        # When program_id is specified, enforce strict per-program scoping!
        if program_id is None or ur.program_id is None or ur.program_id == program_id:
            for rp in ur.role.role_permissions:
                if rp.permission:
                    perms.add(rp.permission.code)
    return perms


def get_user_accessible_program_ids(db: Session, user: User) -> Optional[set[int]]:
    """
    Returns None if user has global access (superuser or any global role),
    or a set of allowed program IDs if user only has program-scoped roles.
    """
    if user.is_superuser:
        return None
    user_roles = list(db.scalars(select(UserRole).where(UserRole.user_id == user.id)).all())
    if not user_roles:
        return set()
    if any(ur.program_id is None for ur in user_roles):
        return None
    return {ur.program_id for ur in user_roles if ur.program_id is not None}


def user_has_permission(db: Session, user: User, permission_code: str, program_id: Optional[int] = None) -> bool:
    perms = get_user_permissions(db, user, program_id=program_id)
    return "*" in perms or permission_code in perms


def assert_permission(db: Session, user: User, permission_code: str, program_id: Optional[int] = None) -> None:
    if not user_has_permission(db, user, permission_code, program_id=program_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"ليس لديك صلاحية تنفيذ هذا الإجراء ({permission_code}).",
        )


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token: Optional[str] = None
    if request.headers.get("x-akkad-token"):
        token = request.headers.get("x-akkad-token", "").strip()
    elif credentials and credentials.credentials:
        token = credentials.credentials
    elif request.query_params.get("token"):
        # Allowed ONLY for browser PDF/Excel/file download links when headers cannot be attached
        token = request.query_params.get("token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="مطلوب تسجيل الدخول للوصول إلى هذا المورد.",
        )

    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="رمز الدخول غير صالح أو منتهي الصلاحية.",
        )

    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="الحساب غير نشط أو غير موجود.",
        )
    return user


def require_permission(permission_code: str):
    """FastAPI dependency enforcing server-side RBAC."""

    def _dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        assert_permission(db, user, permission_code)
        return user

    return _dependency
