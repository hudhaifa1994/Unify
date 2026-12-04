"""
Team Members, Contracts, Entitlements & Atomic Payment Disbursement Service.

MANDATORY ACCOUNTING RULE (Section 7.5.هـ & Section 13):
- Every Entitlement is bound to the Program's 'الأجور' (Wages) BudgetItem.
- Approving an Entitlement creates a financial COMMITMENT (`committed_unpaid`), NOT an actual expense.
- Disbursing a partial or full Payment executes an ATOMIC transaction that:
  1. Validates remaining balance (cannot overpay or pay unapproved/cancelled entitlement).
  2. Creates `Payment` record.
  3. Creates linked `PaymentVoucher`.
  4. Creates single linked `Expense` (`source_type='entitlement_payment'`, `source_ref_id=payment.id`, `status='disbursed'`)
     protected by unique `(source_type, source_ref_id)` constraint so a payment is NEVER double-counted!
  5. Updates `Entitlement.paid_amount`, `remaining_amount`, `status`, `last_payment_date` and optional `Installment`.
  6. Writes immutable `AuditLog`.
"""
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import user_has_permission
from app.core.security import utcnow
from app.models.auth import User
from app.models.finance import Expense, Payment
from app.models.operations import ApprovalAction, ApprovalRequest
from app.models.program import Program
from app.models.team import (
    CONTRACT_TYPES,
    Contract,
    Entitlement,
    EntitlementAdjustment,
    EntitlementInstallment,
    ProgramTeamMember,
    TeamMember,
)
from app.services.accounting import compute_budget_item_metrics, get_program_wages_budget_item
from app.services.audit_service import create_notification, log_audit
from app.services.currency_service import convert_to_base, quantize_money
from app.services.treasury_service import assert_date_not_locked, record_treasury_movement
from app.services.voucher_service import create_payment_voucher, get_or_create_beneficiary

ZERO = Decimal("0.00")


def generate_team_member_code(db: Session) -> str:
    count = db.scalar(select(func.count(TeamMember.id))) or 0
    seq = count + 1
    while True:
        code = f"TM-{seq:04d}"
        if not db.scalar(select(TeamMember.id).where(TeamMember.internal_code == code)):
            return code
        seq += 1


def generate_entitlement_code(db: Session) -> str:
    year = date.today().year
    count = db.scalar(select(func.count(Entitlement.id))) or 0
    seq = count + 1
    while True:
        code = f"ENT-{year}-{seq:05d}"
        if not db.scalar(select(Entitlement.id).where(Entitlement.code == code)):
            return code
        seq += 1


def calculate_contract_total(contract_type: str, unit_rate: Decimal, quantity: Decimal) -> Decimal:
    if contract_type not in CONTRACT_TYPES:
        raise HTTPException(status_code=400, detail=f"نوع التعاقد غير مدعوم: {contract_type}")
    rate = quantize_money(unit_rate)
    qty = Decimal(str(quantity))
    if rate < ZERO or qty <= Decimal("0"):
        raise HTTPException(status_code=400, detail="يجب أن تكون القيمة والكمية صالحة وأكبر من صفر.")
    if contract_type in ("fixed", "installments"):
        return rate
    # per_episode, daily, monthly, per_task -> unit_rate * quantity
    return quantize_money(rate * qty)


def create_contract_and_entitlement(
    db: Session,
    *,
    program_team_member: ProgramTeamMember,
    contract_type: str,
    currency_code: str,
    unit_rate: Decimal,
    quantity: Decimal,
    agreed_total_override: Optional[Decimal],
    manual_override_reason: Optional[str],
    start_date: Optional[date],
    end_date: Optional[date],
    due_date: Optional[date],
    installments: Optional[list[dict]],
    notes: Optional[str],
    actor: User,
    explicit_rate: Optional[Decimal] = None,
    submit_for_approval: bool = True,
) -> tuple[Contract, Entitlement]:
    program = db.get(Program, program_team_member.program_id)
    if not program:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")

    wages_item = get_program_wages_budget_item(db, program.id)
    if not wages_item:
        raise HTTPException(
            status_code=400,
            detail="لا يوجد بند «الأجور» في ميزانية هذا البرنامج. يرجى التأكد من وجود بند الأجور أولاً.",
        )

    calculated_total = calculate_contract_total(contract_type, unit_rate, quantity)
    agreed_total = quantize_money(agreed_total_override) if agreed_total_override is not None else calculated_total
    if agreed_total != calculated_total and (not manual_override_reason or not manual_override_reason.strip()):
        raise HTTPException(
            status_code=400,
            detail="عند تعديل إجمالي المستحق يدوياً عن القيمة المحسوبة آلياً يجب توثيق سبب التعديل.",
        )

    if agreed_total <= ZERO:
        raise HTTPException(status_code=400, detail="يجب أن يكون إجمالي المستحق أكبر من صفر.")

    amount_base, rate_used, rate_date = convert_to_base(
        db, agreed_total, currency_code, on_date=start_date or date.today(), explicit_rate=explicit_rate
    )

    contract = Contract(
        program_id=program.id,
        program_team_member_id=program_team_member.id,
        contract_type=contract_type,
        currency_code=currency_code,
        unit_rate=quantize_money(unit_rate),
        quantity=Decimal(str(quantity)),
        calculated_total=calculated_total,
        agreed_total=agreed_total,
        manual_override_reason=manual_override_reason.strip() if manual_override_reason else None,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        agreed_total_base=amount_base,
        start_date=start_date,
        end_date=end_date,
        notes=notes,
        created_by_id=actor.id,
    )
    db.add(contract)
    db.flush()

    ent = Entitlement(
        code=generate_entitlement_code(db),
        program_id=program.id,
        budget_item_id=wages_item.id,
        team_member_id=program_team_member.team_member_id,
        program_team_member_id=program_team_member.id,
        contract_id=contract.id,
        currency_code=currency_code,
        gross_amount=agreed_total,
        adjustments_total=ZERO,
        net_amount=agreed_total,
        paid_amount=ZERO,
        remaining_amount=agreed_total,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        net_amount_base=amount_base,
        paid_amount_base=ZERO,
        remaining_amount_base=amount_base,
        status="pending_approval" if submit_for_approval else "unapproved",
        due_date=due_date,
        notes=notes,
        created_by_id=actor.id,
    )
    db.add(ent)
    db.flush()

    if installments:
        inst_sum = quantize_money(sum((quantize_money(i["amount"]) for i in installments), ZERO))
        if inst_sum != agreed_total:
            raise HTTPException(
                status_code=400,
                detail=f"مجموع الدفعات المجدولة ({inst_sum:,.2f}) لا يساوي إجمالي المستحق ({agreed_total:,.2f}).",
            )
        for idx, inst in enumerate(installments, start=1):
            db.add(
                EntitlementInstallment(
                    entitlement_id=ent.id,
                    sequence_no=idx,
                    title=inst.get("title") or f"الدفعة {idx}",
                    amount=quantize_money(inst["amount"]),
                    due_date=inst["due_date"],
                    notes=inst.get("notes"),
                )
            )

    if submit_for_approval:
        member = db.get(TeamMember, program_team_member.team_member_id)
        req = ApprovalRequest(
            entity_type="entitlement",
            entity_id=ent.id,
            program_id=program.id,
            title=f"اعتماد مستحق مالي: {member.full_name if member else ent.code}",
            summary=f"المبلغ: {agreed_total:,.2f} {currency_code} — العقد: {contract_type}",
            status="pending",
            requested_by_id=actor.id,
        )
        db.add(req)
        db.flush()
        db.add(ApprovalAction(approval_request_id=req.id, step_no=1, action="submitted", actor_id=actor.id))

    log_audit(
        db,
        action="entitlement.create",
        entity_type="entitlement",
        entity_id=ent.id,
        program_id=program.id,
        summary=f"إنشاء عقد ومستحق {ent.code} بمبلغ {agreed_total} {currency_code}",
        after={"code": ent.code, "net_amount": str(agreed_total), "status": ent.status},
        actor=actor,
    )
    return contract, ent


def approve_entitlement(
    db: Session,
    entitlement: Entitlement,
    actor: User,
    *,
    allow_budget_override: bool = False,
    override_reason: Optional[str] = None,
    notes: Optional[str] = None,
) -> Entitlement:
    if entitlement.status not in ("unapproved", "pending_approval"):
        raise HTTPException(status_code=400, detail=f"لا يمكن اعتماد المستحق في حالته الحالية ({entitlement.status}).")

    # Verify Wages budget availability before committing the obligation
    wages_item = get_program_wages_budget_item(db, entitlement.program_id)
    if wages_item:
        metrics = compute_budget_item_metrics(db, wages_item)
        if entitlement.net_amount > metrics["remaining_available_for_commitment"]:
            if not allow_budget_override:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"اعتماد المستحق ({entitlement.net_amount:,.2f}) يتجاوز المتاح في بند الأجور "
                        f"({metrics['remaining_available_for_commitment']:,.2f}). "
                        "يرجى زيادة ميزانية الأجور أو تقديم اعتماد تجاوز موثّق."
                    ),
                )
            if not user_has_permission(db, actor, "budgets.override", program_id=entitlement.program_id):
                raise HTTPException(status_code=403, detail="لا تملك صلاحية اعتماد تجاوز الميزانية.")
            if not override_reason or not override_reason.strip():
                raise HTTPException(status_code=400, detail="يجب توثيق سبب تجاوز بند الأجور.")

    before = {"status": entitlement.status}
    entitlement.status = "approved"
    entitlement.approved_by_id = actor.id
    entitlement.approved_at = utcnow()

    req = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.entity_type == "entitlement",
            ApprovalRequest.entity_id == entitlement.id,
            ApprovalRequest.status == "pending",
        )
    )
    if req:
        req.status = "approved"
        req.decided_by_id = actor.id
        req.decided_at = utcnow()
        req.decision_notes = notes
        db.add(ApprovalAction(approval_request_id=req.id, step_no=req.current_step, action="approved", actor_id=actor.id, notes=notes))

    if entitlement.created_by_id:
        create_notification(
            db,
            user_id=entitlement.created_by_id,
            category="entitlement_approved",
            severity="success",
            title="تم اعتماد المستحق المالي",
            message=f"تم اعتماد المستحق {entitlement.code} بمبلغ {entitlement.net_amount:,.2f} {entitlement.currency_code}.",
            entity_type="entitlement",
            entity_id=entitlement.id,
            program_id=entitlement.program_id,
        )

    log_audit(
        db,
        action="entitlement.approve",
        entity_type="entitlement",
        entity_id=entitlement.id,
        program_id=entitlement.program_id,
        summary=f"اعتماد المستحق {entitlement.code} كالتزام مالي على بند الأجور (دون صرف نقدي بعد)",
        before=before,
        after={"status": "approved", "net_amount": str(entitlement.net_amount)},
        actor=actor,
    )
    return entitlement


def adjust_entitlement(
    db: Session,
    entitlement: Entitlement,
    *,
    adjustment_type: str,
    amount: Decimal,
    reason: str,
    actor: User,
) -> EntitlementAdjustment:
    """Apply a documented deduction or bonus adjustment to an entitlement."""
    if entitlement.status in ("cancelled", "paid"):
        raise HTTPException(status_code=400, detail="لا يمكن تعديل مستحق ملغى أو مدفوع بالكامل.")
    if adjustment_type not in ("deduction", "bonus", "settlement_waiver"):
        raise HTTPException(status_code=400, detail="نوع التسوية غير صالح.")
    if not reason or not reason.strip():
        raise HTTPException(status_code=400, detail="يجب توثيق سبب الخصم أو التسوية.")

    amt = quantize_money(abs(amount))
    if amt <= ZERO:
        raise HTTPException(status_code=400, detail="يجب أن يكون مبلغ التسوية أكبر من صفر.")

    signed_amount = -amt if adjustment_type in ("deduction", "settlement_waiver") else amt
    new_net = quantize_money(entitlement.net_amount + signed_amount)
    if new_net < entitlement.paid_amount:
        raise HTTPException(
            status_code=400,
            detail=f"لا يمكن أن يقل صافي المستحق ({new_net:,.2f}) عن المبلغ المدفوع فعلياً ({entitlement.paid_amount:,.2f}).",
        )

    adj = EntitlementAdjustment(
        entitlement_id=entitlement.id,
        adjustment_type=adjustment_type,
        amount=signed_amount,
        reason=reason.strip(),
        approved_by_id=actor.id,
        created_by_id=actor.id,
    )
    db.add(adj)

    before = {"net_amount": str(entitlement.net_amount), "remaining_amount": str(entitlement.remaining_amount)}
    entitlement.adjustments_total = quantize_money(entitlement.adjustments_total + signed_amount)
    entitlement.net_amount = new_net
    entitlement.remaining_amount = quantize_money(new_net - entitlement.paid_amount)
    entitlement.net_amount_base = quantize_money(entitlement.net_amount * entitlement.exchange_rate_used)
    entitlement.remaining_amount_base = quantize_money(entitlement.net_amount_base - entitlement.paid_amount_base)
    if entitlement.remaining_amount == ZERO and entitlement.paid_amount > ZERO:
        entitlement.status = "paid"

    log_audit(
        db,
        action="entitlement.adjust",
        entity_type="entitlement",
        entity_id=entitlement.id,
        program_id=entitlement.program_id,
        summary=f"تسوية ({adjustment_type}) على المستحق {entitlement.code} بمبلغ {signed_amount}: {reason.strip()}",
        before=before,
        after={"net_amount": str(entitlement.net_amount), "remaining_amount": str(entitlement.remaining_amount)},
        actor=actor,
    )
    return adj


def cancel_entitlement(db: Session, entitlement: Entitlement, actor: User, reason: str) -> Entitlement:
    """Cancel an unpaid entitlement before disbursement (releases commitment cleanly)."""
    if entitlement.status == "cancelled":
        raise HTTPException(status_code=409, detail="تم إلغاء هذا المستحق مسبقاً.")
    if entitlement.paid_amount > ZERO:
        raise HTTPException(
            status_code=400,
            detail="لا يمكن إلغاء مستحق تم صرف دفعات منه؛ يجب عكس الدفعات أولاً أو عمل تسوية خصم للرصيد المتبقي.",
        )
    if not reason or not reason.strip():
        raise HTTPException(status_code=400, detail="يجب توثيق سبب إلغاء المستحق.")

    before = {"status": entitlement.status, "remaining_amount": str(entitlement.remaining_amount)}
    entitlement.status = "cancelled"
    entitlement.remaining_amount = ZERO
    entitlement.remaining_amount_base = ZERO
    entitlement.cancellation_reason = reason.strip()
    entitlement.cancelled_by_id = actor.id
    entitlement.cancelled_at = utcnow()
    for inst in entitlement.installments:
        if inst.status in ("pending", "overdue"):
            inst.status = "cancelled"

    log_audit(
        db,
        action="entitlement.cancel",
        entity_type="entitlement",
        entity_id=entitlement.id,
        program_id=entitlement.program_id,
        summary=f"إلغاء المستحق {entitlement.code} قبل الصرف: {reason.strip()}",
        before=before,
        after={"status": "cancelled"},
        actor=actor,
    )
    return entitlement


def disburse_entitlement_payment(
    db: Session,
    entitlement: Entitlement,
    *,
    amount: Decimal,
    payment_date: date,
    payment_method: str,
    actor: User,
    installment_id: Optional[int] = None,
    reference_no: Optional[str] = None,
    notes: Optional[str] = None,
    explicit_rate: Optional[Decimal] = None,
) -> Payment:
    """
    ATOMIC disbursement of partial or full payment for an approved team entitlement:
    - Creates PaymentVoucher
    - Creates Payment
    - Creates single Expense row (source_type='entitlement_payment', source_ref_id=payment.id, status='disbursed')
    - Updates Entitlement paid/remaining/status & Installment
    """
    if entitlement.status not in ("approved", "partially_paid", "overdue"):
        raise HTTPException(
            status_code=400,
            detail=f"لا يمكن الصرف لمستحق في حالته الحالية ({entitlement.status}). يجب اعتماد المستحق أولاً.",
        )

    pay_amt = quantize_money(amount)
    assert_date_not_locked(db, payment_date)
    if pay_amt <= ZERO:
        raise HTTPException(status_code=400, detail="يجب أن يكون مبلغ الدفعة أكبر من صفر.")
    if pay_amt > entitlement.remaining_amount:
        raise HTTPException(
            status_code=400,
            detail=f"مبلغ الدفعة ({pay_amt:,.2f}) يتجاوز المتبقي من المستحق ({entitlement.remaining_amount:,.2f}).",
        )

    installment = None
    if installment_id is not None:
        installment = db.get(EntitlementInstallment, installment_id)
        if not installment or installment.entitlement_id != entitlement.id:
            raise HTTPException(status_code=400, detail="الدفعة المجدولة غير مرتبطة بهذا المستحق.")
        inst_rem = quantize_money(installment.amount - installment.paid_amount)
        if pay_amt > inst_rem:
            raise HTTPException(
                status_code=400,
                detail=f"مبلغ الصرف ({pay_amt:,.2f}) يتجاوز المتبقي في هذه الدفعة المجدولة ({inst_rem:,.2f}).",
            )

    member = db.get(TeamMember, entitlement.team_member_id)
    member_name = member.full_name if member else f"عضو #{entitlement.team_member_id}"
    beneficiary = (
        get_or_create_beneficiary(db, member_name, beneficiary_type="team_member", phone=member.phone if member else None)
    )
    if member and not member.beneficiary_id:
        member.beneficiary_id = beneficiary.id

    # Keep base currency consistent with entitlement's rate unless explicitly overridden
    rate_to_use = explicit_rate if explicit_rate is not None else entitlement.exchange_rate_used
    amount_base, rate_used, rate_date = convert_to_base(
        db, pay_amt, entitlement.currency_code, on_date=payment_date, explicit_rate=rate_to_use
    )

    purpose = notes.strip() if notes and notes.strip() else f"صرف دفعة من المستحق {entitlement.code} — {member_name}"

    # 1. Create linked PaymentVoucher
    voucher = create_payment_voucher(
        db,
        program_id=entitlement.program_id,
        budget_item_id=entitlement.budget_item_id,
        beneficiary_id=beneficiary.id,
        beneficiary_name=member_name,
        voucher_type="entitlement_payment",
        amount=pay_amt,
        currency_code=entitlement.currency_code,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        amount_base=amount_base,
        payment_method=payment_method,
        purpose=purpose,
        issue_date=payment_date,
        approved_by_id=entitlement.approved_by_id or actor.id,
        created_by_id=actor.id,
    )

    # 2. Create Payment
    payment = Payment(
        entitlement_id=entitlement.id,
        installment_id=installment.id if installment else None,
        program_id=entitlement.program_id,
        team_member_id=entitlement.team_member_id,
        voucher_id=voucher.id,
        amount=pay_amt,
        currency_code=entitlement.currency_code,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        amount_base=amount_base,
        payment_date=payment_date,
        payment_method=payment_method,
        reference_no=reference_no,
        notes=notes,
        status="completed",
        executed_by_id=actor.id,
    )
    db.add(payment)
    db.flush()

    # 3. Create single canonical Expense ledger entry on Wages item (unique source_type+source_ref_id prevents duplicates)
    expense = Expense(
        program_id=entitlement.program_id,
        budget_item_id=entitlement.budget_item_id,
        beneficiary_id=beneficiary.id,
        receiver_name=member_name,
        amount=pay_amt,
        currency_code=entitlement.currency_code,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        amount_base=amount_base,
        expense_date=payment_date,
        payment_method=payment_method,
        voucher_number=voucher.voucher_number,
        voucher_id=voucher.id,
        description=purpose,
        source_type="entitlement_payment",
        source_ref_id=payment.id,
        status="disbursed",
        approved_by_id=entitlement.approved_by_id or actor.id,
        approved_at=entitlement.approved_at or utcnow(),
        disbursed_by_id=actor.id,
        disbursed_at=utcnow(),
        created_by_id=actor.id,
    )
    db.add(expense)

    # 4. Update Entitlement balances & status
    entitlement.paid_amount = quantize_money(entitlement.paid_amount + pay_amt)
    entitlement.remaining_amount = quantize_money(entitlement.net_amount - entitlement.paid_amount)
    entitlement.paid_amount_base = quantize_money(entitlement.paid_amount_base + amount_base)
    entitlement.remaining_amount_base = quantize_money(max(ZERO, entitlement.net_amount_base - entitlement.paid_amount_base))
    entitlement.last_payment_date = payment_date
    entitlement.status = "paid" if entitlement.remaining_amount == ZERO else "partially_paid"

    # 5. Update optional installment
    if installment:
        installment.paid_amount = quantize_money(installment.paid_amount + pay_amt)
        if installment.paid_amount >= installment.amount:
            installment.status = "paid"
            installment.paid_at = utcnow()
        else:
            installment.status = "partially_paid"

    log_audit(
        db,
        action="entitlement.pay",
        entity_type="payment",
        entity_id=payment.id,
        program_id=entitlement.program_id,
        summary=f"صرف دفعة {pay_amt} {entitlement.currency_code} للمستحق {entitlement.code} بالسند {voucher.voucher_number}",
        after={
            "payment_id": payment.id,
            "voucher_number": voucher.voucher_number,
            "entitlement_paid": str(entitlement.paid_amount),
            "entitlement_remaining": str(entitlement.remaining_amount),
            "entitlement_status": entitlement.status,
        },
        actor=actor,
    )
    return payment


def reverse_entitlement_payment(db: Session, payment: Payment, actor: User, reason: str) -> Payment:
    """Atomically reverse a completed team payment, its voucher, its expense row, and restore entitlement balance."""
    if payment.status == "reversed":
        raise HTTPException(status_code=409, detail="تم عكس هذه الدفعة مسبقاً.")
    if not reason or not reason.strip():
        raise HTTPException(status_code=400, detail="يجب توثيق سبب عكس الدفعة.")
    assert_date_not_locked(db, payment.payment_date)

    entitlement = db.get(Entitlement, payment.entitlement_id)
    if not entitlement:
        raise HTTPException(status_code=404, detail="المستحق المرتبط غير موجود.")

    payment.status = "reversed"
    payment.reversal_reason = reason.strip()
    payment.reversed_by_id = actor.id
    payment.reversed_at = utcnow()

    # Reverse linked voucher
    if payment.voucher:
        payment.voucher.status = "reversed"
        payment.voucher.reversal_reason = reason.strip()
        payment.voucher.reversed_by_id = actor.id
        payment.voucher.reversed_at = utcnow()
        record_treasury_movement(
            db,
            account_id=None,
            payment_method=payment.payment_method,
            tx_date=date.today(),
            direction="inflow",
            amount=payment.amount,
            currency_code=payment.currency_code,
            source_type="voucher_reversal",
            source_ref_id=payment.voucher.id,
            program_id=payment.program_id,
            description=f"عكس سند دفعة المستحق {payment.voucher.voucher_number}: {reason.strip()}",
            created_by_id=actor.id,
        )

    # Reverse linked Expense row
    linked_exp = db.scalar(
        select(Expense).where(
            Expense.source_type == "entitlement_payment",
            Expense.source_ref_id == payment.id,
        )
    )
    if linked_exp:
        linked_exp.status = "reversed"
        linked_exp.reversal_reason = reason.strip()
        linked_exp.reversed_by_id = actor.id
        linked_exp.reversed_at = utcnow()

    # Restore Entitlement balance
    entitlement.paid_amount = quantize_money(max(ZERO, entitlement.paid_amount - payment.amount))
    entitlement.remaining_amount = quantize_money(entitlement.net_amount - entitlement.paid_amount)
    entitlement.paid_amount_base = quantize_money(max(ZERO, entitlement.paid_amount_base - payment.amount_base))
    entitlement.remaining_amount_base = quantize_money(entitlement.net_amount_base - entitlement.paid_amount_base)
    entitlement.status = "approved" if entitlement.paid_amount == ZERO else "partially_paid"

    if payment.installment_id:
        inst = db.get(EntitlementInstallment, payment.installment_id)
        if inst:
            inst.paid_amount = quantize_money(max(ZERO, inst.paid_amount - payment.amount))
            inst.status = "pending" if inst.paid_amount == ZERO else "partially_paid"
            inst.paid_at = None

    log_audit(
        db,
        action="payment.reverse",
        entity_type="payment",
        entity_id=payment.id,
        program_id=payment.program_id,
        summary=f"عكس دفعة المستحق #{payment.id}: {reason.strip()}",
        after={"status": "reversed", "entitlement_remaining": str(entitlement.remaining_amount)},
        actor=actor,
    )
    return payment
