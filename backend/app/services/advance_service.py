"""
Advances & Settlements Service (Zero Double-Counting Guarantee — Section 7.6 & Section 13).

ACCOUNTING DESIGN:
1. Disbursing an Advance (`disburse_advance`):
   - Issues a PaymentVoucher (`voucher_type='advance_disbursement'`) to document custody hand-off.
   - Does NOT create an `Expense` row! The cash is held as custody (`remaining_amount`),
     counted in `reserved_advances` (reserving budget capacity) and reported in `السلف القائمة`.
2. Settling an Advance (`settle_advance`):
   - Case A (`settlement_type='expense'`): Custodian spent money on verified bills.
     * Creates `AdvanceSettlement` + single `Expense` (`source_type='advance_settlement'`, `source_ref_id=settlement.id`, `status='disbursed'`).
     * Reduces `Advance.remaining_amount` by `amount` and increases `Advance.settled_expense_amount` by `amount`.
     * Net effect: `reserved_advances` drops by `amount`, `actual_spent` increases by `amount` -> ZERO double-counting!
   - Case B (`settlement_type='cash_return'`): Custodian returns leftover cash.
     * Creates `AdvanceSettlement` ONLY (NO Expense created!).
     * Reduces `Advance.remaining_amount` by `amount` and increases `Advance.returned_cash_amount` by `amount`.
     * Net effect: `reserved_advances` drops by `amount`, `actual_spent` is unchanged, `remaining_available_for_commitment` increases by `amount`!
"""
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.models.auth import User
from app.models.finance import Advance, AdvanceSettlement, Expense
from app.models.operations import ApprovalAction, ApprovalRequest
from app.models.program import BudgetItem, Program
from app.services.accounting import compute_budget_item_metrics
from app.services.audit_service import log_audit
from app.services.currency_service import convert_to_base, quantize_money
from app.services.treasury_service import assert_date_not_locked, record_treasury_movement
from app.services.voucher_service import create_payment_voucher, get_or_create_beneficiary

ZERO = Decimal("0.00")


def generate_advance_number(db: Session, prefix: str = "AKD-ADV") -> str:
    year = date.today().year
    count = db.scalar(select(func.count(Advance.id))) or 0
    seq = count + 1
    while True:
        code = f"{prefix}-{year}-{seq:05d}"
        if not db.scalar(select(Advance.id).where(Advance.advance_number == code)):
            return code
        seq += 1


def create_advance(
    db: Session,
    *,
    program_id: int,
    budget_item_id: Optional[int],
    beneficiary_name: str,
    amount: Decimal,
    currency_code: str,
    advance_date: date,
    due_settlement_date: Optional[date],
    purpose: str,
    actor: User,
    explicit_rate: Optional[Decimal] = None,
    submit_for_approval: bool = True,
) -> Advance:
    amt = quantize_money(amount)
    if amt <= ZERO:
        raise HTTPException(status_code=400, detail="يجب أن يكون مبلغ السلفة أكبر من صفر.")

    program = db.get(Program, program_id)
    if not program or program.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")

    if budget_item_id is not None:
        item = db.get(BudgetItem, budget_item_id)
        if not item or item.program_id != program_id:
            raise HTTPException(status_code=400, detail="بند الميزانية غير مرتبط بهذا البرنامج.")
        metrics = compute_budget_item_metrics(db, item)
        if amt > metrics["remaining_available_for_commitment"]:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"مبلغ السلفة ({amt:,.2f}) يتجاوز المتبقي المتاح في البند "
                    f"({metrics['remaining_available_for_commitment']:,.2f})."
                ),
            )

    amount_base, rate_used, rate_date = convert_to_base(
        db, amt, currency_code, on_date=advance_date, explicit_rate=explicit_rate
    )
    beneficiary = get_or_create_beneficiary(db, beneficiary_name, beneficiary_type="custodian")

    adv = Advance(
        advance_number=generate_advance_number(db),
        program_id=program_id,
        budget_item_id=budget_item_id,
        beneficiary_id=beneficiary.id,
        beneficiary_name=beneficiary_name.strip(),
        amount=amt,
        settled_expense_amount=ZERO,
        returned_cash_amount=ZERO,
        remaining_amount=amt,
        currency_code=currency_code,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        amount_base=amount_base,
        remaining_amount_base=amount_base,
        advance_date=advance_date,
        due_settlement_date=due_settlement_date,
        purpose=purpose.strip(),
        status="pending_approval" if submit_for_approval else "new",
        created_by_id=actor.id,
    )
    db.add(adv)
    db.flush()

    if submit_for_approval:
        req = ApprovalRequest(
            entity_type="advance",
            entity_id=adv.id,
            program_id=program_id,
            title=f"طلب اعتماد سلفة {adv.advance_number}",
            summary=f"المبلغ: {amt:,.2f} {currency_code} — المستفيد: {beneficiary_name}",
            status="pending",
            requested_by_id=actor.id,
        )
        db.add(req)
        db.flush()
        db.add(ApprovalAction(approval_request_id=req.id, step_no=1, action="submitted", actor_id=actor.id))

    log_audit(
        db,
        action="advance.create",
        entity_type="advance",
        entity_id=adv.id,
        program_id=program_id,
        summary=f"إنشاء سلفة {adv.advance_number} بمبلغ {amt} {currency_code} للمستفيد {beneficiary_name}",
        after={"advance_number": adv.advance_number, "amount": str(amt), "status": adv.status},
        actor=actor,
    )
    return adv


def approve_advance(db: Session, advance: Advance, actor: User, notes: Optional[str] = None) -> Advance:
    if advance.status not in ("new", "pending_approval"):
        raise HTTPException(status_code=400, detail=f"لا يمكن اعتماد السلفة في حالتها الحالية ({advance.status}).")
    advance.status = "approved"
    advance.approved_by_id = actor.id
    advance.approved_at = utcnow()

    req = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.entity_type == "advance",
            ApprovalRequest.entity_id == advance.id,
            ApprovalRequest.status == "pending",
        )
    )
    if req:
        req.status = "approved"
        req.decided_by_id = actor.id
        req.decided_at = utcnow()
        req.decision_notes = notes
        db.add(ApprovalAction(approval_request_id=req.id, step_no=req.current_step, action="approved", actor_id=actor.id, notes=notes))

    log_audit(
        db,
        action="advance.approve",
        entity_type="advance",
        entity_id=advance.id,
        program_id=advance.program_id,
        summary=f"اعتماد السلفة {advance.advance_number}",
        after={"status": "approved"},
        actor=actor,
    )
    return advance


def disburse_advance(db: Session, advance: Advance, actor: User, payment_method: str = "cash") -> Advance:
    """Disburse custody cash and issue voucher WITHOUT recording an actual expense."""
    if advance.status == "disbursed":
        raise HTTPException(status_code=409, detail="تم صرف السلفة مسبقاً.")
    if advance.status != "approved":
        raise HTTPException(status_code=400, detail="يجب اعتماد السلفة أولاً قبل صرفها.")
    assert_date_not_locked(db, advance.advance_date)

    voucher = create_payment_voucher(
        db,
        program_id=advance.program_id,
        budget_item_id=advance.budget_item_id,
        beneficiary_id=advance.beneficiary_id,
        beneficiary_name=advance.beneficiary_name,
        voucher_type="advance_disbursement",
        amount=advance.amount,
        currency_code=advance.currency_code,
        exchange_rate_used=advance.exchange_rate_used,
        rate_date=advance.rate_date,
        amount_base=advance.amount_base,
        payment_method=payment_method,
        purpose=f"صرف عهدة/سلفة رقم {advance.advance_number}: {advance.purpose}",
        issue_date=advance.advance_date,
        approved_by_id=advance.approved_by_id or actor.id,
        created_by_id=actor.id,
    )
    advance.voucher_id = voucher.id
    advance.status = "disbursed"
    advance.disbursed_by_id = actor.id
    advance.disbursed_at = utcnow()

    log_audit(
        db,
        action="advance.disburse",
        entity_type="advance",
        entity_id=advance.id,
        program_id=advance.program_id,
        summary=f"صرف السلفة {advance.advance_number} بالسند {voucher.voucher_number} (عهدة غير مصروفة فعلياً بعد)",
        after={"status": "disbursed", "voucher_number": voucher.voucher_number},
        actor=actor,
    )
    return advance


def settle_advance(
    db: Session,
    advance: Advance,
    *,
    settlement_type: str,
    amount: Decimal,
    settlement_date: date,
    description: str,
    actor: User,
    budget_item_id: Optional[int] = None,
    receipt_number: Optional[str] = None,
) -> AdvanceSettlement:
    """
    Settle part or all of a disbursed advance either via:
    - `expense`: records an actual Expense linked to the budget item & reduces unsettled advance balance.
    - `cash_return`: records returned cash & reduces unsettled advance balance WITHOUT creating an Expense.
    """
    if advance.status not in ("disbursed", "settling", "partially_settled"):
        raise HTTPException(
            status_code=400,
            detail=f"لا يمكن تسوية السلفة في حالتها الحالية ({advance.status}). يجب أن تكون السلفة مصروفة.",
        )
    if settlement_type not in ("expense", "cash_return"):
        raise HTTPException(status_code=400, detail="نوع التسوية يجب أن يكون expense أو cash_return.")
    assert_date_not_locked(db, settlement_date)

    amt = quantize_money(amount)
    if amt <= ZERO:
        raise HTTPException(status_code=400, detail="يجب أن يكون مبلغ التسوية أكبر من صفر.")
    if amt > advance.remaining_amount:
        raise HTTPException(
            status_code=400,
            detail=f"مبلغ التسوية ({amt:,.2f}) يتجاوز المتبقي غير المسوّى في السلفة ({advance.remaining_amount:,.2f}).",
        )

    target_item_id = budget_item_id or advance.budget_item_id
    if settlement_type == "expense":
        if not target_item_id:
            raise HTTPException(status_code=400, detail="يجب تحديد بند الميزانية لتسوية مصروف من السلفة.")
        item = db.get(BudgetItem, target_item_id)
        if not item or item.program_id != advance.program_id:
            raise HTTPException(status_code=400, detail="بند الميزانية غير مرتبط ببرنامج السلفة.")

    amount_base = quantize_money(amt * advance.exchange_rate_used)

    settlement = AdvanceSettlement(
        advance_id=advance.id,
        settlement_type=settlement_type,
        budget_item_id=target_item_id if settlement_type == "expense" else None,
        amount=amt,
        amount_base=amount_base,
        settlement_date=settlement_date,
        receipt_number=receipt_number,
        description=description.strip(),
        created_by_id=actor.id,
    )
    db.add(settlement)
    db.flush()

    if settlement_type == "expense":
        exp = Expense(
            program_id=advance.program_id,
            budget_item_id=target_item_id,
            beneficiary_id=advance.beneficiary_id,
            receiver_name=advance.beneficiary_name,
            amount=amt,
            currency_code=advance.currency_code,
            exchange_rate_used=advance.exchange_rate_used,
            rate_date=advance.rate_date,
            amount_base=amount_base,
            expense_date=settlement_date,
            payment_method="cash",
            description=f"تسوية سلفة {advance.advance_number}: {description.strip()}",
            source_type="advance_settlement",
            source_ref_id=settlement.id,
            advance_id=advance.id,
            status="disbursed",
            approved_by_id=advance.approved_by_id or actor.id,
            approved_at=advance.approved_at or utcnow(),
            disbursed_by_id=actor.id,
            disbursed_at=utcnow(),
            created_by_id=actor.id,
        )
        db.add(exp)
        db.flush()
        settlement.created_expense_id = exp.id
        advance.settled_expense_amount = quantize_money(advance.settled_expense_amount + amt)
    else:
        advance.returned_cash_amount = quantize_money(advance.returned_cash_amount + amt)
        # Automatically credit cashbox when advance cash is returned
        record_treasury_movement(
            db,
            account_id=None,
            payment_method="cash",
            tx_date=settlement_date,
            direction="inflow",
            amount=amt,
            currency_code=advance.currency_code,
            source_type="advance_cash_return",
            source_ref_id=settlement.id,
            program_id=advance.program_id,
            description=f"إرجاع نقدي من السلفة {advance.advance_number}: {description.strip()}",
            created_by_id=actor.id,
        )

    advance.remaining_amount = quantize_money(
        advance.amount - advance.settled_expense_amount - advance.returned_cash_amount
    )
    advance.remaining_amount_base = quantize_money(advance.remaining_amount * advance.exchange_rate_used)
    advance.status = "fully_settled" if advance.remaining_amount == ZERO else "partially_settled"

    log_audit(
        db,
        action=f"advance.settle.{settlement_type}",
        entity_type="advance",
        entity_id=advance.id,
        program_id=advance.program_id,
        summary=f"تسوية ({settlement_type}) للسلفة {advance.advance_number} بمبلغ {amt} {advance.currency_code}",
        after={
            "settlement_id": settlement.id,
            "settled_expense_amount": str(advance.settled_expense_amount),
            "returned_cash_amount": str(advance.returned_cash_amount),
            "remaining_amount": str(advance.remaining_amount),
            "status": advance.status,
        },
        actor=actor,
    )
    return settlement


def cancel_advance(db: Session, advance: Advance, actor: User, reason: str) -> Advance:
    if advance.status not in ("new", "pending_approval", "approved"):
        raise HTTPException(
            status_code=400,
            detail="لا يمكن إلغاء سلفة تم صرفها بالفعل؛ يرجى استرداد المبلغ عبر تسوية إرجاع نقدي (cash_return).",
        )
    if not reason or not reason.strip():
        raise HTTPException(status_code=400, detail="يجب توثيق سبب إلغاء السلفة.")
    advance.status = "cancelled"
    advance.remaining_amount = ZERO
    advance.remaining_amount_base = ZERO
    advance.cancellation_reason = reason.strip()

    log_audit(
        db,
        action="advance.cancel",
        entity_type="advance",
        entity_id=advance.id,
        program_id=advance.program_id,
        summary=f"إلغاء السلفة {advance.advance_number}: {reason.strip()}",
        actor=actor,
    )
    return advance
