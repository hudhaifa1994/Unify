"""Per-Program Debts & Obligations API + Real-Time Automatic Sync Notifications to Admin/Managers."""
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.models.auth import Role, User, UserRole
from app.models.finance import Advance
from app.models.operations import Notification
from app.models.program import BudgetItem, Program
from app.models.team import Entitlement, TeamMember
from app.models.treasury import ProgramDebt, Vendor
from app.services.audit_service import log_audit
from app.services.currency_service import convert_to_base, quantize_money
from app.services.expense_service import create_expense

router = APIRouter(prefix="/debts", tags=["ديون والتزامات البرامج | Program Debts"])

ZERO = Decimal("0.00")


class ProgramDebtCreateRequest(BaseModel):
    program_id: int
    budget_item_id: Optional[int] = None
    vendor_id: Optional[int] = None
    creditor_name: str = Field(..., min_length=2, max_length=200)
    debt_type: str = Field(default="supplier")
    amount: Decimal = Field(..., gt=0)
    currency_code: str = Field(default="SAR", max_length=10)
    debt_date: Optional[date] = None
    due_date: Optional[date] = None
    description: str = Field(..., min_length=2)
    notes: Optional[str] = None


class ProgramDebtPayRequest(BaseModel):
    amount: Decimal = Field(..., gt=0)
    budget_item_id: Optional[int] = None
    payment_method: str = Field(default="bank_transfer")
    notes: Optional[str] = None


def notify_managers_program_sync(
    db: Session,
    *,
    actor: User,
    program_id: int,
    title: str,
    message: str,
    entity_type: str,
    entity_id: int,
) -> int:
    """Automatically notify Admin, General Manager & Financial Manager whenever a program expense or debt is synced."""
    mgr_role_ids = list(
        db.scalars(select(Role.id).where(Role.code.in_(["system_admin", "general_manager", "financial_manager"]))).all()
    )
    recipient_ids: set[int] = set(db.scalars(select(User.id).where(User.is_active.is_(True), User.is_superuser.is_(True))).all())
    if mgr_role_ids:
        recipient_ids.update(
            db.scalars(
                select(UserRole.user_id).where(UserRole.role_id.in_(mgr_role_ids))
            ).all()
        )
    recipient_ids.discard(actor.id)

    count = 0
    for uid in sorted(recipient_ids):
        db.add(
            Notification(
                user_id=uid,
                category="program_sync",
                title=title,
                message=message,
                severity="info",
                entity_type=entity_type,
                entity_id=entity_id,
                program_id=program_id,
                is_read=False,
            )
        )
        count += 1
    return count


def _next_debt_code(db: Session, debt_date: date) -> str:
    cnt = (db.scalar(select(func.count(ProgramDebt.id))) or 0) + 1
    return f"AKD-DBT-{debt_date.year}-{cnt:05d}"


def _serialize_debt(db: Session, d: ProgramDebt) -> dict:
    prog = db.get(Program, d.program_id)
    item = (
        db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == d.budget_item_id))
        if d.budget_item_id
        else None
    )
    vendor = db.get(Vendor, d.vendor_id) if d.vendor_id else None
    creator = db.get(User, d.created_by_id) if d.created_by_id else None
    return {
        "id": d.id,
        "code": d.code,
        "program_id": d.program_id,
        "program_name": prog.name if prog else f"#{d.program_id}",
        "budget_item_id": d.budget_item_id,
        "budget_item_name": (item.custom_name_ar or (item.category.name_ar if item.category else None)) if item else None,
        "vendor_id": d.vendor_id,
        "vendor_name": vendor.name if vendor else None,
        "creditor_name": d.creditor_name,
        "debt_type": d.debt_type,
        "amount": str(d.amount),
        "currency_code": d.currency_code,
        "amount_base": str(d.amount_base),
        "paid_amount": str(d.paid_amount),
        "remaining_amount": str(d.remaining_amount),
        "debt_date": str(d.debt_date),
        "due_date": str(d.due_date) if d.due_date else None,
        "status": d.status,
        "description": d.description,
        "notes": d.notes,
        "created_by_name": creator.full_name if creator else None,
        "created_at": d.created_at.isoformat(),
    }


@router.get("")
def list_program_debts(
    program_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("debts.view")),
    db: Session = Depends(get_db),
):
    """Return scoped program debts + unpaid crew entitlements + open advances strictly for allowed program(s)."""
    accessible = get_user_accessible_program_ids(db, user)
    if program_id is not None and accessible is not None and program_id not in accessible:
        raise HTTPException(status_code=403, detail="غير مصرح لك بالاطلاع على ديون هذا البرنامج.")

    # 1. Direct Program Debts
    d_stmt = select(ProgramDebt).order_by(ProgramDebt.debt_date.desc(), ProgramDebt.id.desc())
    if accessible is not None:
        if not accessible:
            return {"debts": [], "unpaid_entitlements": [], "open_advances": [], "summary": {"total_open_debts_base": "0.00", "total_unpaid_entitlements_base": "0.00", "total_open_advances_base": "0.00", "grand_total_obligations_base": "0.00"}}
        d_stmt = d_stmt.where(ProgramDebt.program_id.in_(accessible))
    if program_id is not None:
        d_stmt = d_stmt.where(ProgramDebt.program_id == program_id)
    if status:
        d_stmt = d_stmt.where(ProgramDebt.status == status)
    debts = [_serialize_debt(db, d) for d in db.scalars(d_stmt).all()]

    # 2. Unpaid Crew Entitlements (also crew obligations for the program)
    e_stmt = select(Entitlement).where(Entitlement.status.in_(["approved", "partially_paid", "overdue"]))
    if accessible is not None:
        e_stmt = e_stmt.where(Entitlement.program_id.in_(accessible))
    if program_id is not None:
        e_stmt = e_stmt.where(Entitlement.program_id == program_id)
    unpaid_ents = []
    tot_ent_base = ZERO
    for ent in db.scalars(e_stmt).all():
        prog = db.get(Program, ent.program_id)
        mem = db.get(TeamMember, ent.team_member_id)
        rem_base = quantize_money(ent.remaining_amount_base)
        tot_ent_base = quantize_money(tot_ent_base + rem_base)
        unpaid_ents.append(
            {
                "id": ent.id,
                "code": ent.code,
                "program_id": ent.program_id,
                "program_name": prog.name if prog else f"#{ent.program_id}",
                "team_member_name": mem.full_name if mem else f"#{ent.team_member_id}",
                "currency_code": ent.currency_code,
                "net_amount": str(ent.net_amount),
                "paid_amount": str(ent.paid_amount),
                "remaining_amount": str(ent.remaining_amount),
                "remaining_amount_base": str(rem_base),
                "due_date": str(ent.due_date) if ent.due_date else None,
                "status": ent.status,
            }
        )

    # 3. Open Advances for the program
    a_stmt = select(Advance).where(Advance.status.in_(["disbursed", "settling", "partially_settled"]))
    if accessible is not None:
        a_stmt = a_stmt.where(Advance.program_id.in_(accessible))
    if program_id is not None:
        a_stmt = a_stmt.where(Advance.program_id == program_id)
    open_advs = []
    tot_adv_base = ZERO
    for adv in db.scalars(a_stmt).all():
        prog = db.get(Program, adv.program_id)
        rem_base = quantize_money(adv.remaining_amount_base)
        tot_adv_base = quantize_money(tot_adv_base + rem_base)
        open_advs.append(
            {
                "id": adv.id,
                "advance_number": adv.advance_number,
                "program_id": adv.program_id,
                "program_name": prog.name if prog else f"#{adv.program_id}",
                "beneficiary_name": adv.beneficiary_name,
                "currency_code": adv.currency_code,
                "amount": str(adv.amount),
                "remaining_amount": str(adv.remaining_amount),
                "status": adv.status,
            }
        )

    tot_debts_base = quantize_money(
        sum(
            (quantize_money(Decimal(d["remaining_amount"])) for d in debts if d["status"] in ("open", "partially_paid")),
            ZERO,
        )
    )
    grand = quantize_money(tot_debts_base + tot_ent_base + tot_adv_base)

    return {
        "debts": debts,
        "unpaid_entitlements": unpaid_ents,
        "open_advances": open_advs,
        "summary": {
            "total_open_debts_base": str(tot_debts_base),
            "total_unpaid_entitlements_base": str(tot_ent_base),
            "total_open_advances_base": str(tot_adv_base),
            "grand_total_obligations_base": str(grand),
        },
    }


@router.post("", status_code=201)
def create_program_debt(
    payload: ProgramDebtCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "debts.create", program_id=payload.program_id)
    prog = db.get(Program, payload.program_id)
    if not prog:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")

    d_date = payload.debt_date or date.today()
    amt = quantize_money(payload.amount)
    amt_base, rate_used, rate_date = convert_to_base(db, amt, payload.currency_code, d_date)

    debt = ProgramDebt(
        code=_next_debt_code(db, d_date),
        program_id=payload.program_id,
        budget_item_id=payload.budget_item_id,
        vendor_id=payload.vendor_id,
        creditor_name=payload.creditor_name.strip(),
        debt_type=payload.debt_type,
        amount=amt,
        currency_code=payload.currency_code,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        amount_base=amt_base,
        paid_amount=ZERO,
        remaining_amount=amt,
        debt_date=d_date,
        due_date=payload.due_date,
        status="open",
        description=payload.description.strip(),
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(debt)
    db.flush()

    log_audit(
        db,
        action="debt.create",
        entity_type="program_debt",
        entity_id=debt.id,
        summary=f"تسجيل دين/التزام ({debt.code}) على برنامج {prog.name} لصالح {debt.creditor_name} بمبلغ {amt} {debt.currency_code}",
        actor=user,
    )
    notify_managers_program_sync(
        db,
        actor=user,
        program_id=prog.id,
        title=f"مزامنة تلقائية — دين جديد على برنامج «{prog.name}»",
        message=f"قام {user.full_name} بتسجيل دين/التزام ({debt.code}) لصالح «{debt.creditor_name}» بمبلغ {amt} {debt.currency_code}: {debt.description}",
        entity_type="program_debt",
        entity_id=debt.id,
    )
    db.commit()
    return _serialize_debt(db, debt)


@router.post("/{debt_id}/pay")
def pay_program_debt(
    debt_id: int,
    payload: ProgramDebtPayRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    debt = db.get(ProgramDebt, debt_id)
    if not debt:
        raise HTTPException(status_code=404, detail="سجل الدين غير موجود.")
    assert_permission(db, user, "debts.pay", program_id=debt.program_id)
    if debt.status in ("paid", "cancelled"):
        raise HTTPException(status_code=400, detail="هذا الدين مسدّد بالكامل أو ملغى.")

    pay_amt = quantize_money(payload.amount)
    if pay_amt > quantize_money(debt.remaining_amount):
        raise HTTPException(status_code=400, detail="مبلغ السداد أكبر من الرصيد المتبقي للدين.")

    bi_id = payload.budget_item_id or debt.budget_item_id
    if not bi_id:
        bi = db.scalar(select(BudgetItem).where(BudgetItem.program_id == debt.program_id).limit(1))
        if not bi:
            raise HTTPException(status_code=400, detail="لا يوجد بند ميزانية مرتبط بهذا البرنامج لسداد الدين.")
        bi_id = bi.id

    # Create canonical disbursed Expense + PaymentVoucher (zero double counting)
    exp = create_expense(
        db,
        program_id=debt.program_id,
        budget_item_id=bi_id,
        vendor_id=debt.vendor_id,
        amount=pay_amt,
        currency_code=debt.currency_code,
        expense_date=date.today(),
        receiver_name=debt.creditor_name,
        payment_method=payload.payment_method,
        description=f"سداد دين ({debt.code}): {payload.notes or debt.description}",
        actor=user,
        allow_budget_override=True,
        budget_override_reason=f"سداد دين معتمد ({debt.code})",
        auto_approve_and_disburse=True,
    )

    debt.paid_amount = quantize_money(Decimal(debt.paid_amount) + pay_amt)
    debt.remaining_amount = quantize_money(Decimal(debt.amount) - Decimal(debt.paid_amount))
    debt.status = "paid" if debt.remaining_amount <= ZERO else "partially_paid"
    log_audit(
        db,
        action="debt.pay",
        entity_type="program_debt",
        entity_id=debt.id,
        summary=f"سداد مبلغ {pay_amt} {debt.currency_code} من الدين {debt.code} (سند {exp.voucher_number})",
        actor=user,
    )
    db.commit()
    return {"debt": _serialize_debt(db, debt), "voucher_number": exp.voucher_number, "expense_id": exp.id}
