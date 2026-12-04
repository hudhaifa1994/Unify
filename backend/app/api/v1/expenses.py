from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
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
from app.models.finance import Expense
from app.models.program import BudgetItem, Program
from app.models.treasury import Vendor
from app.schemas.all_schemas import ExpenseCreateRequest, ExpenseUpdateRequest, NotesRequest, ReasonRequest
from app.api.v1.debts import notify_managers_program_sync
from app.services.audit_service import log_audit
from app.services.currency_service import convert_to_base, quantize_money
from app.services.expense_service import (
    approve_expense,
    create_expense,
    disburse_expense,
    reject_expense,
    reverse_expense,
)

router = APIRouter(prefix="/expenses", tags=["المصروفات | Expenses"])


def _serialize_expense(db: Session, e: Expense) -> dict:
    prog = db.get(Program, e.program_id)
    item = db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == e.budget_item_id))
    item_name = (item.custom_name_ar or (item.category.name_ar if item.category else "—")) if item else "—"
    vendor = db.get(Vendor, e.vendor_id) if e.vendor_id else None
    return {
        "id": e.id,
        "program_id": e.program_id,
        "program_name": prog.name if prog else f"#{e.program_id}",
        "budget_item_id": e.budget_item_id,
        "budget_item_name": item_name,
        "beneficiary_id": e.beneficiary_id,
        "vendor_id": e.vendor_id,
        "vendor_name": vendor.name if vendor else None,
        "receiver_name": e.receiver_name,
        "amount": str(e.amount),
        "currency_code": e.currency_code,
        "exchange_rate_used": str(e.exchange_rate_used),
        "rate_date": str(e.rate_date),
        "amount_base": str(e.amount_base),
        "expense_date": str(e.expense_date),
        "payment_method": e.payment_method,
        "voucher_number": e.voucher_number,
        "voucher_id": e.voucher_id,
        "episode_number": e.episode_number,
        "shooting_day": e.shooting_day,
        "description": e.description,
        "source_type": e.source_type,
        "advance_id": e.advance_id,
        "status": e.status,
        "budget_override_approved": e.budget_override_approved,
        "budget_override_reason": e.budget_override_reason,
        "rejection_reason": e.rejection_reason,
        "reversal_reason": e.reversal_reason,
        "created_by_id": e.created_by_id,
        "created_at": e.created_at.isoformat(),
    }


@router.get("")
def list_expenses(
    program_id: Optional[int] = Query(default=None),
    budget_item_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    source_type: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("expenses.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(Expense).order_by(Expense.expense_date.desc(), Expense.id.desc())
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Expense.program_id.in_(allowed))
    if program_id is not None:
        stmt = stmt.where(Expense.program_id == program_id)
    if budget_item_id is not None:
        stmt = stmt.where(Expense.budget_item_id == budget_item_id)
    if status:
        stmt = stmt.where(Expense.status == status)
    if source_type:
        stmt = stmt.where(Expense.source_type == source_type)
    if date_from:
        stmt = stmt.where(Expense.expense_date >= date_from)
    if date_to:
        stmt = stmt.where(Expense.expense_date <= date_to)
    if search:
        stmt = stmt.where(
            Expense.receiver_name.ilike(f"%{search}%")
            | Expense.description.ilike(f"%{search}%")
            | Expense.voucher_number.ilike(f"%{search}%")
        )
    return [_serialize_expense(db, e) for e in db.scalars(stmt).all()]


@router.post("", status_code=201)
def create_expense_endpoint(
    payload: ExpenseCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "expenses.create", program_id=payload.program_id)
    cached = check_idempotency(db, idempotency_key, "POST:/expenses", user.id, payload.model_dump())
    if cached is not None:
        return cached

    exp = create_expense(
        db,
        program_id=payload.program_id,
        budget_item_id=payload.budget_item_id,
        vendor_id=payload.vendor_id,
        amount=payload.amount,
        currency_code=payload.currency_code,
        expense_date=payload.expense_date,
        receiver_name=payload.receiver_name,
        payment_method=payload.payment_method,
        description=payload.description,
        actor=user,
        voucher_number=payload.voucher_number,
        episode_number=payload.episode_number,
        shooting_day=payload.shooting_day,
        explicit_rate=payload.explicit_rate,
        allow_budget_override=payload.allow_budget_override,
        budget_override_reason=payload.budget_override_reason,
        submit_immediately=payload.submit_immediately,
        auto_approve_and_disburse=payload.auto_approve_and_disburse,
    )
    resp = _serialize_expense(db, exp)
    prog = db.get(Program, payload.program_id)
    notify_managers_program_sync(
        db,
        actor=user,
        program_id=payload.program_id,
        title=f"مزامنة تلقائية — مصروف جديد على برنامج «{prog.name if prog else payload.program_id}»",
        message=f"سجّل {user.full_name} مصروفاً لصالح «{exp.receiver_name}» بمبلغ {exp.amount} {exp.currency_code}: {exp.description}",
        entity_type="expense",
        entity_id=exp.id,
    )
    save_idempotency(db, idempotency_key, "POST:/expenses", user.id, payload.model_dump(), resp, 201)
    db.commit()
    return resp


@router.patch("/{expense_id}")
def update_expense_endpoint(
    expense_id: int,
    payload: ExpenseUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp:
        raise HTTPException(status_code=404, detail="المصروف غير موجود.")
    assert_permission(db, user, "expenses.edit", program_id=exp.program_id)
    if exp.status not in ("draft", "pending_approval"):
        raise HTTPException(status_code=400, detail="لا يمكن تعديل مصروف بعد اعتماده أو صرفه؛ استخدم العكس المحاسبي عند الحاجة.")

    before = {"amount": str(exp.amount), "description": exp.description}
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(exp, field, val)
    if payload.amount is not None:
        amt_base, rate, rdate = convert_to_base(db, quantize_money(payload.amount), exp.currency_code, on_date=exp.expense_date)
        exp.amount = quantize_money(payload.amount)
        exp.amount_base = amt_base
        exp.exchange_rate_used = rate
        exp.rate_date = rdate

    log_audit(db, action="expense.update", entity_type="expense", entity_id=exp.id, program_id=exp.program_id, before=before, after={"amount": str(exp.amount)}, actor=user)
    db.commit()
    return _serialize_expense(db, exp)


@router.post("/{expense_id}/approve")
def approve_expense_endpoint(
    expense_id: int,
    payload: NotesRequest = NotesRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp:
        raise HTTPException(status_code=404, detail="المصروف غير موجود.")
    assert_permission(db, user, "expenses.approve", program_id=exp.program_id)
    approve_expense(db, exp, user, notes=payload.notes)
    db.commit()
    return _serialize_expense(db, exp)


@router.post("/{expense_id}/reject")
def reject_expense_endpoint(
    expense_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp:
        raise HTTPException(status_code=404, detail="المصروف غير موجود.")
    assert_permission(db, user, "expenses.approve", program_id=exp.program_id)
    reject_expense(db, exp, user, reason=payload.reason)
    db.commit()
    return _serialize_expense(db, exp)


@router.post("/{expense_id}/disburse")
def disburse_expense_endpoint(
    expense_id: int,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp:
        raise HTTPException(status_code=404, detail="المصروف غير موجود.")
    assert_permission(db, user, "expenses.disburse", program_id=exp.program_id)
    cached = check_idempotency(db, idempotency_key, f"POST:/expenses/{expense_id}/disburse", user.id, {"id": expense_id})
    if cached is not None:
        return cached
    disburse_expense(db, exp, user)
    resp = _serialize_expense(db, exp)
    save_idempotency(db, idempotency_key, f"POST:/expenses/{expense_id}/disburse", user.id, {"id": expense_id}, resp, 200)
    db.commit()
    return resp


@router.post("/{expense_id}/reverse")
def reverse_expense_endpoint(
    expense_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp:
        raise HTTPException(status_code=404, detail="المصروف غير موجود.")
    assert_permission(db, user, "expenses.reverse", program_id=exp.program_id)
    reverse_expense(db, exp, user, reason=payload.reason)
    db.commit()
    return _serialize_expense(db, exp)
