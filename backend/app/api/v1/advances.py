from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.idempotency import check_idempotency, save_idempotency
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.models.auth import User
from app.models.finance import Advance
from app.models.program import BudgetItem, Program
from app.schemas.all_schemas import (
    AdvanceCreateRequest,
    AdvanceDisburseRequest,
    AdvanceSettleRequest,
    NotesRequest,
    ReasonRequest,
)
from app.services.advance_service import (
    approve_advance,
    cancel_advance,
    create_advance,
    disburse_advance,
    settle_advance,
)
from app.services.voucher_service import render_advance_settlement_pdf

router = APIRouter(prefix="/advances", tags=["السلف والتسويات | Advances & Settlements"])


def _serialize_advance(db: Session, a: Advance) -> dict:
    prog = db.get(Program, a.program_id)
    item = (
        db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == a.budget_item_id))
        if a.budget_item_id
        else None
    )
    item_name = (item.custom_name_ar or (item.category.name_ar if item.category else None)) if item else None
    return {
        "id": a.id,
        "advance_number": a.advance_number,
        "program_id": a.program_id,
        "program_name": prog.name if prog else f"#{a.program_id}",
        "budget_item_id": a.budget_item_id,
        "budget_item_name": item_name,
        "beneficiary_id": a.beneficiary_id,
        "beneficiary_name": a.beneficiary_name,
        "amount": str(a.amount),
        "settled_expense_amount": str(a.settled_expense_amount),
        "returned_cash_amount": str(a.returned_cash_amount),
        "remaining_amount": str(a.remaining_amount),
        "currency_code": a.currency_code,
        "exchange_rate_used": str(a.exchange_rate_used),
        "amount_base": str(a.amount_base),
        "remaining_amount_base": str(a.remaining_amount_base),
        "advance_date": str(a.advance_date),
        "due_settlement_date": str(a.due_settlement_date) if a.due_settlement_date else None,
        "purpose": a.purpose,
        "voucher_id": a.voucher_id,
        "status": a.status,
        "settlements": [
            {
                "id": s.id,
                "settlement_type": s.settlement_type,
                "budget_item_id": s.budget_item_id,
                "amount": str(s.amount),
                "settlement_date": str(s.settlement_date),
                "receipt_number": s.receipt_number,
                "description": s.description,
                "created_expense_id": s.created_expense_id,
            }
            for s in a.settlements
        ],
    }


@router.get("")
def list_advances(
    program_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("advances.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(Advance).options(selectinload(Advance.settlements)).order_by(Advance.advance_date.desc(), Advance.id.desc())
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Advance.program_id.in_(allowed))
    if program_id is not None:
        stmt = stmt.where(Advance.program_id == program_id)
    if status:
        stmt = stmt.where(Advance.status == status)
    return [_serialize_advance(db, a) for a in db.scalars(stmt).all()]


@router.post("", status_code=201)
def create_advance_endpoint(
    payload: AdvanceCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "advances.create", program_id=payload.program_id)
    cached = check_idempotency(db, idempotency_key, "POST:/advances", user.id, payload.model_dump())
    if cached is not None:
        return cached
    adv = create_advance(
        db,
        program_id=payload.program_id,
        budget_item_id=payload.budget_item_id,
        beneficiary_name=payload.beneficiary_name,
        amount=payload.amount,
        currency_code=payload.currency_code,
        advance_date=payload.advance_date,
        due_settlement_date=payload.due_settlement_date,
        purpose=payload.purpose,
        actor=user,
        explicit_rate=payload.explicit_rate,
        submit_for_approval=payload.submit_for_approval,
    )
    resp = _serialize_advance(db, adv)
    save_idempotency(db, idempotency_key, "POST:/advances", user.id, payload.model_dump(), resp, 201)
    db.commit()
    return resp


@router.post("/{advance_id}/approve")
def approve_advance_endpoint(
    advance_id: int,
    payload: NotesRequest = NotesRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adv = db.scalar(select(Advance).options(selectinload(Advance.settlements)).where(Advance.id == advance_id))
    if not adv:
        raise HTTPException(status_code=404, detail="السلفة غير موجودة.")
    assert_permission(db, user, "advances.approve", program_id=adv.program_id)
    approve_advance(db, adv, user, notes=payload.notes)
    db.commit()
    return _serialize_advance(db, adv)


@router.post("/{advance_id}/disburse")
def disburse_advance_endpoint(
    advance_id: int,
    payload: AdvanceDisburseRequest = AdvanceDisburseRequest(),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adv = db.scalar(select(Advance).options(selectinload(Advance.settlements)).where(Advance.id == advance_id))
    if not adv:
        raise HTTPException(status_code=404, detail="السلفة غير موجودة.")
    assert_permission(db, user, "advances.disburse", program_id=adv.program_id)
    ep = f"POST:/advances/{advance_id}/disburse"
    cached = check_idempotency(db, idempotency_key, ep, user.id, payload.model_dump())
    if cached is not None:
        return cached
    disburse_advance(db, adv, user, payment_method=payload.payment_method)
    resp = _serialize_advance(db, adv)
    save_idempotency(db, idempotency_key, ep, user.id, payload.model_dump(), resp, 200)
    db.commit()
    return resp


@router.post("/{advance_id}/settle", status_code=201)
def settle_advance_endpoint(
    advance_id: int,
    payload: AdvanceSettleRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adv = db.scalar(select(Advance).options(selectinload(Advance.settlements)).where(Advance.id == advance_id))
    if not adv:
        raise HTTPException(status_code=404, detail="السلفة غير موجودة.")
    assert_permission(db, user, "advances.settle", program_id=adv.program_id)
    ep = f"POST:/advances/{advance_id}/settle"
    cached = check_idempotency(db, idempotency_key, ep, user.id, payload.model_dump())
    if cached is not None:
        return cached
    settle_advance(
        db,
        adv,
        settlement_type=payload.settlement_type,
        amount=payload.amount,
        settlement_date=payload.settlement_date,
        description=payload.description,
        actor=user,
        budget_item_id=payload.budget_item_id,
        receipt_number=payload.receipt_number,
    )
    db.flush()
    db.refresh(adv)
    resp = _serialize_advance(db, adv)
    save_idempotency(db, idempotency_key, ep, user.id, payload.model_dump(), resp, 201)
    db.commit()
    return resp


@router.post("/{advance_id}/cancel")
def cancel_advance_endpoint(
    advance_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adv = db.scalar(select(Advance).options(selectinload(Advance.settlements)).where(Advance.id == advance_id))
    if not adv:
        raise HTTPException(status_code=404, detail="السلفة غير موجودة.")
    assert_permission(db, user, "advances.approve", program_id=adv.program_id)
    cancel_advance(db, adv, user, reason=payload.reason)
    db.commit()
    return _serialize_advance(db, adv)


@router.get("/{advance_id}/settlement-report/pdf")
def download_advance_settlement_pdf(
    advance_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adv = db.scalar(select(Advance).options(selectinload(Advance.settlements)).where(Advance.id == advance_id))
    if not adv:
        raise HTTPException(status_code=404, detail="السلفة غير موجودة.")
    assert_permission(db, user, "advances.view", program_id=adv.program_id)
    pdf_bytes = render_advance_settlement_pdf(db, adv)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="advance_settlement_{adv.advance_number}.pdf"'},
    )

