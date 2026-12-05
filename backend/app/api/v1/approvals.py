from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.core.security import utcnow
from app.models.auth import User
from app.models.finance import Advance, Expense
from app.models.operations import ApprovalAction, ApprovalRequest
from app.models.program import Program
from app.models.team import Entitlement
from app.schemas.all_schemas import NotesRequest, ReasonRequest
from app.services.advance_service import approve_advance, cancel_advance
from app.services.entitlement_service import approve_entitlement, cancel_entitlement
from app.services.expense_service import approve_expense, reject_expense

router = APIRouter(prefix="/approvals", tags=["سير الموافقات والاعتمادات | Approvals"])


@router.get("")
def list_approvals(
    status: Optional[str] = Query(default="pending"),
    program_id: Optional[int] = Query(default=None),
    user: User = Depends(require_permission("approvals.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(ApprovalRequest).options(selectinload(ApprovalRequest.actions)).order_by(ApprovalRequest.created_at.desc())
    if status:
        stmt = stmt.where(ApprovalRequest.status == status)
    if program_id is not None:
        stmt = stmt.where(ApprovalRequest.program_id == program_id)
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(ApprovalRequest.program_id.in_(allowed))

    progs = {p.id: p.name for p in db.scalars(select(Program)).all()}
    users = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    return [
        {
            "id": r.id,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "program_id": r.program_id,
            "program_name": progs.get(r.program_id, "—") if r.program_id else "—",
            "title": r.title,
            "summary": r.summary,
            "status": r.status,
            "requested_by_name": users.get(r.requested_by_id, "—") if r.requested_by_id else "—",
            "decided_by_name": users.get(r.decided_by_id, None) if r.decided_by_id else None,
            "decision_notes": r.decision_notes,
            "created_at": r.created_at.isoformat(),
            "decided_at": r.decided_at.isoformat() if r.decided_at else None,
        }
        for r in db.scalars(stmt).all()
    ]


@router.post("/{request_id}/approve")
def approve_request(
    request_id: int,
    payload: NotesRequest = NotesRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="طلب الاعتماد غير موجود.")
    assert_permission(db, user, "approvals.decide", program_id=req.program_id)
    if req.status != "pending":
        raise HTTPException(status_code=400, detail="تم البت في هذا الطلب مسبقاً.")

    if req.entity_type == "expense":
        exp = db.get(Expense, req.entity_id)
        if exp:
            approve_expense(db, exp, user, notes=payload.notes)
    elif req.entity_type == "entitlement":
        ent = db.get(Entitlement, req.entity_id)
        if ent:
            approve_entitlement(
                db,
                ent,
                user,
                allow_budget_override=payload.allow_budget_override,
                override_reason=payload.override_reason,
                notes=payload.notes,
            )
    elif req.entity_type == "advance":
        adv = db.get(Advance, req.entity_id)
        if adv:
            approve_advance(db, adv, user, notes=payload.notes)
    else:
        req.status = "approved"
        req.decided_by_id = user.id
        req.decided_at = utcnow()
        req.decision_notes = payload.notes
        db.add(ApprovalAction(approval_request_id=req.id, step_no=req.current_step, action="approved", actor_id=user.id, notes=payload.notes))

    db.commit()
    return {"id": req.id, "status": "approved", "message": "تم اعتماد الطلب بنجاح."}


@router.post("/{request_id}/reject")
def reject_request(
    request_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="طلب الاعتماد غير موجود.")
    assert_permission(db, user, "approvals.decide", program_id=req.program_id)
    if req.status != "pending":
        raise HTTPException(status_code=400, detail="تم البت في هذا الطلب مسبقاً.")

    if req.entity_type == "expense":
        exp = db.get(Expense, req.entity_id)
        if exp:
            reject_expense(db, exp, user, reason=payload.reason)
    elif req.entity_type == "entitlement":
        ent = db.get(Entitlement, req.entity_id)
        if ent:
            cancel_entitlement(db, ent, user, reason=payload.reason)
            req.status = "rejected"
            req.decided_by_id = user.id
            req.decided_at = utcnow()
            req.decision_notes = payload.reason
    elif req.entity_type == "advance":
        adv = db.get(Advance, req.entity_id)
        if adv:
            cancel_advance(db, adv, user, reason=payload.reason)
            req.status = "rejected"
            req.decided_by_id = user.id
            req.decided_at = utcnow()
            req.decision_notes = payload.reason
    else:
        req.status = "rejected"
        req.decided_by_id = user.id
        req.decided_at = utcnow()
        req.decision_notes = payload.reason

    db.commit()
    return {"id": req.id, "status": "rejected", "message": "تم رفض الطلب مع توثيق السبب."}
