from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import user_has_permission
from app.core.security import utcnow
from app.models.auth import User
from app.models.finance import Expense
from app.models.operations import ApprovalAction, ApprovalRequest
from app.models.program import BudgetItem, Program
from app.models.treasury import Vendor
from app.services.accounting import compute_budget_item_metrics
from app.services.audit_service import create_notification, log_audit
from app.services.currency_service import convert_to_base, quantize_money
from app.services.treasury_service import (
    assert_date_not_locked,
    get_required_approval_rules,
    record_treasury_movement,
    user_has_role_code,
)
from app.services.voucher_service import create_payment_voucher, get_or_create_beneficiary


def _check_budget_overrun(
    db: Session,
    budget_item: BudgetItem,
    amount: Decimal,
    actor: User,
    allow_override: bool,
    override_reason: Optional[str],
) -> bool:
    """
    Prevent exceeding budget item unless user holds `budgets.override` permission
    and supplies a documented reason.
    """
    metrics = compute_budget_item_metrics(db, budget_item)
    available = metrics["remaining_available_for_commitment"]
    if amount > available:
        if not allow_override:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"المبلغ المطلوب ({amount:,.2f}) يتجاوز المتبقي المتاح في بند "
                    f"«{metrics['name_ar']}» ({available:,.2f}). "
                    "يتطلب تجاوز الميزانية صلاحية اعتماد تجاوز وتوثيق السبب."
                ),
            )
        if not user_has_permission(db, actor, "budgets.override", program_id=budget_item.program_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="لا تملك صلاحية اعتماد تجاوز الميزانية (budgets.override).",
            )
        if not override_reason or not override_reason.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="يجب توثيق سبب تجاوز الميزانية قبل المتابعة.",
            )
        return True
    return False


def _notify_approvers(db: Session, program_id: int, title: str, message: str, entity_type: str, entity_id: int):
    approvers = list(db.scalars(select(User).where(User.is_active == True)).all())  # noqa: E712
    for u in approvers:
        if user_has_permission(db, u, "approvals.decide", program_id=program_id):
            create_notification(
                db,
                user_id=u.id,
                category="approval_request",
                severity="info",
                title=title,
                message=message,
                entity_type=entity_type,
                entity_id=entity_id,
                program_id=program_id,
            )


def create_expense(
    db: Session,
    *,
    program_id: int,
    budget_item_id: int,
    amount: Decimal,
    currency_code: str,
    expense_date: date,
    receiver_name: str,
    payment_method: str,
    description: str,
    actor: User,
    vendor_id: Optional[int] = None,
    voucher_number: Optional[str] = None,
    episode_number: Optional[int] = None,
    shooting_day: Optional[int] = None,
    explicit_rate: Optional[Decimal] = None,
    allow_budget_override: bool = False,
    budget_override_reason: Optional[str] = None,
    submit_immediately: bool = True,
    auto_approve_and_disburse: bool = False,
) -> Expense:
    assert_date_not_locked(db, expense_date)
    amt = quantize_money(amount)
    if amt <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="يجب أن يكون مبلغ المصروف أكبر من صفر.")

    resolved_receiver = receiver_name.strip()
    if vendor_id is not None:
        vendor = db.get(Vendor, vendor_id)
        if not vendor:
            raise HTTPException(status_code=404, detail="المورد المحدد غير موجود.")
        if not resolved_receiver:
            resolved_receiver = vendor.name

    program = db.get(Program, program_id)
    if not program or program.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")

    budget_item = db.get(BudgetItem, budget_item_id)
    if not budget_item or budget_item.program_id != program_id:
        raise HTTPException(status_code=400, detail="بند الميزانية غير مرتبط بهذا البرنامج.")

    if voucher_number and voucher_number.strip():
        dup = db.scalar(select(Expense.id).where(Expense.voucher_number == voucher_number.strip()))
        if dup:
            raise HTTPException(status_code=409, detail=f"رقم السند ({voucher_number}) مستخدم مسبقاً ولا يمكن تكراره.")

    override_used = _check_budget_overrun(db, budget_item, amt, actor, allow_budget_override, budget_override_reason)

    amount_base, rate_used, rate_date = convert_to_base(
        db, amt, currency_code, on_date=expense_date, explicit_rate=explicit_rate
    )
    beneficiary = get_or_create_beneficiary(db, resolved_receiver, beneficiary_type="vendor")

    initial_status = "pending_approval" if submit_immediately else "draft"
    expense = Expense(
        program_id=program_id,
        budget_item_id=budget_item_id,
        beneficiary_id=beneficiary.id,
        vendor_id=vendor_id,
        receiver_name=resolved_receiver,
        amount=amt,
        currency_code=currency_code,
        exchange_rate_used=rate_used,
        rate_date=rate_date,
        amount_base=amount_base,
        expense_date=expense_date,
        payment_method=payment_method,
        voucher_number=voucher_number.strip() if voucher_number and voucher_number.strip() else None,
        episode_number=episode_number,
        shooting_day=shooting_day,
        description=description.strip(),
        source_type="direct",
        status=initial_status,
        budget_override_approved=override_used,
        budget_override_reason=budget_override_reason.strip() if override_used and budget_override_reason else None,
        created_by_id=actor.id,
    )
    db.add(expense)
    db.flush()

    if submit_immediately and not auto_approve_and_disburse:
        req = ApprovalRequest(
            entity_type="expense",
            entity_id=expense.id,
            program_id=program_id,
            title=f"طلب اعتماد مصروف: {description[:80]}",
            summary=f"المبلغ: {amt:,.2f} {currency_code} — المستلم: {receiver_name}",
            status="pending",
            requested_by_id=actor.id,
        )
        db.add(req)
        db.flush()
        db.add(ApprovalAction(approval_request_id=req.id, step_no=1, action="submitted", actor_id=actor.id))
        _notify_approvers(
            db,
            program_id,
            title="طلب صرف جديد بانتظار الاعتماد",
            message=f"تم إنشاء طلب صرف بمبلغ {amt:,.2f} {currency_code} على برنامج {program.name}.",
            entity_type="expense",
            entity_id=expense.id,
        )

    log_audit(
        db,
        action="expense.create",
        entity_type="expense",
        entity_id=expense.id,
        program_id=program_id,
        summary=f"تسجيل مصروف بمبلغ {amt} {currency_code} للمستلم {receiver_name}",
        after={"amount": str(amt), "currency": currency_code, "status": expense.status},
        actor=actor,
    )

    if auto_approve_and_disburse:
        if not (
            user_has_permission(db, actor, "expenses.approve", program_id=program_id)
            and user_has_permission(db, actor, "expenses.disburse", program_id=program_id)
        ):
            raise HTTPException(
                status_code=403,
                detail="لا تملك صلاحيتي الاعتماد والصرف الفوري معاً.",
            )
        expense = approve_expense(db, expense, actor)
        expense = disburse_expense(db, expense, actor)

    return expense


def approve_expense(db: Session, expense: Expense, actor: User, notes: Optional[str] = None) -> Expense:
    if expense.status not in ("draft", "pending_approval"):
        raise HTTPException(status_code=400, detail=f"لا يمكن اعتماد المصروف في حالته الحالية ({expense.status}).")
    assert_date_not_locked(db, expense.expense_date)
    before = {"status": expense.status}

    req = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.entity_type == "expense",
            ApprovalRequest.entity_id == expense.id,
            ApprovalRequest.status == "pending",
        )
    )

    # Multi-level Tiered Approval Matrix check (when multiple rules apply to this amount_base)
    rules = get_required_approval_rules(db, "expense", Decimal(expense.amount_base))
    if len(rules) > 1 and req is not None:
        current_idx = max(0, (req.current_step or 1) - 1)
        if current_idx < len(rules):
            active_rule = rules[current_idx]
            if not user_has_role_code(actor, active_rule.required_role_code):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"المستوى {active_rule.step_order} من الاعتماد يتطلب دور ({active_rule.required_role_code}): {active_rule.description_ar}",
                )
            if current_idx + 1 < len(rules):
                next_rule = rules[current_idx + 1]
                db.add(
                    ApprovalAction(
                        approval_request_id=req.id,
                        step_no=req.current_step,
                        action="step_approved",
                        actor_id=actor.id,
                        notes=notes or f"اعتماد المستوى {active_rule.step_order}",
                    )
                )
                req.current_step = (req.current_step or 1) + 1
                req.summary = f"تم اعتماد المستوى {active_rule.step_order} — بانتظار: {next_rule.description_ar}"
                log_audit(
                    db,
                    action="expense.approve.step",
                    entity_type="expense",
                    entity_id=expense.id,
                    program_id=expense.program_id,
                    summary=f"اعتماد المستوى {active_rule.step_order} للمصروف #{expense.id} (بانتظار المستوى {next_rule.step_order})",
                    before=before,
                    after={"status": expense.status, "next_step": req.current_step, "required_role": next_rule.required_role_code},
                    actor=actor,
                )
                return expense

    expense.status = "approved"
    expense.approved_by_id = actor.id
    expense.approved_at = utcnow()

    if req:
        req.status = "approved"
        req.decided_by_id = actor.id
        req.decided_at = utcnow()
        req.decision_notes = notes
        db.add(ApprovalAction(approval_request_id=req.id, step_no=req.current_step, action="approved", actor_id=actor.id, notes=notes))

    log_audit(
        db,
        action="expense.approve",
        entity_type="expense",
        entity_id=expense.id,
        program_id=expense.program_id,
        summary=f"اعتماد المصروف #{expense.id}",
        before=before,
        after={"status": expense.status},
        actor=actor,
    )
    return expense


def reject_expense(db: Session, expense: Expense, actor: User, reason: str) -> Expense:
    if expense.status not in ("draft", "pending_approval", "approved"):
        raise HTTPException(status_code=400, detail="لا يمكن رفض مصروف تم صرفه أو عكسه.")
    if not reason or not reason.strip():
        raise HTTPException(status_code=400, detail="يجب توضيح سبب الرفض.")
    before = {"status": expense.status}
    expense.status = "rejected"
    expense.rejection_reason = reason.strip()

    req = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.entity_type == "expense",
            ApprovalRequest.entity_id == expense.id,
            ApprovalRequest.status == "pending",
        )
    )
    if req:
        req.status = "rejected"
        req.decided_by_id = actor.id
        req.decided_at = utcnow()
        req.decision_notes = reason.strip()
        db.add(ApprovalAction(approval_request_id=req.id, step_no=req.current_step, action="rejected", actor_id=actor.id, notes=reason.strip()))

    if expense.created_by_id:
        create_notification(
            db,
            user_id=expense.created_by_id,
            category="rejection",
            severity="danger",
            title="تم رفض طلب الصرف",
            message=f"تم رفض المصروف #{expense.id}: {reason.strip()}",
            entity_type="expense",
            entity_id=expense.id,
            program_id=expense.program_id,
        )

    log_audit(
        db,
        action="expense.reject",
        entity_type="expense",
        entity_id=expense.id,
        program_id=expense.program_id,
        summary=f"رفض المصروف #{expense.id}: {reason.strip()}",
        before=before,
        after={"status": "rejected", "reason": reason.strip()},
        actor=actor,
    )
    return expense


def disburse_expense(db: Session, expense: Expense, actor: User) -> Expense:
    """Atomically disburse an approved expense and generate its linked PaymentVoucher."""
    if expense.status == "disbursed":
        raise HTTPException(status_code=409, detail="تم صرف هذا المصروف مسبقاً ولا يمكن صرفه مرة أخرى.")
    if expense.status != "approved":
        raise HTTPException(status_code=400, detail="يجب اعتماد المصروف أولاً قبل صرفه.")
    assert_date_not_locked(db, expense.expense_date)

    voucher = create_payment_voucher(
        db,
        program_id=expense.program_id,
        budget_item_id=expense.budget_item_id,
        beneficiary_id=expense.beneficiary_id,
        beneficiary_name=expense.receiver_name,
        voucher_type="expense",
        amount=expense.amount,
        currency_code=expense.currency_code,
        exchange_rate_used=expense.exchange_rate_used,
        rate_date=expense.rate_date,
        amount_base=expense.amount_base,
        payment_method=expense.payment_method,
        purpose=expense.description,
        issue_date=expense.expense_date,
        voucher_number=expense.voucher_number,
        approved_by_id=expense.approved_by_id or actor.id,
        created_by_id=actor.id,
    )

    expense.voucher_id = voucher.id
    expense.voucher_number = voucher.voucher_number
    expense.status = "disbursed"
    expense.disbursed_by_id = actor.id
    expense.disbursed_at = utcnow()

    # Check if budget threshold warning should be raised
    item = db.get(BudgetItem, expense.budget_item_id)
    program = db.get(Program, expense.program_id)
    if item and program:
        metrics = compute_budget_item_metrics(db, item)
        if metrics["total_utilization_pct"] >= float(program.budget_alert_threshold_pct):
            _notify_approvers(
                db,
                program.id,
                title=f"تنبيه ميزانية: {program.name}",
                message=f"وصل استهلاك بند «{metrics['name_ar']}» إلى {metrics['total_utilization_pct']:.1f}%.",
                entity_type="program",
                entity_id=program.id,
            )

    log_audit(
        db,
        action="expense.disburse",
        entity_type="expense",
        entity_id=expense.id,
        program_id=expense.program_id,
        summary=f"صرف المصروف #{expense.id} وإصدار السند {voucher.voucher_number}",
        after={"status": "disbursed", "voucher_number": voucher.voucher_number},
        actor=actor,
    )
    return expense


def reverse_expense(db: Session, expense: Expense, actor: User, reason: str) -> Expense:
    """Accounting reversal (never hard-deletes approved/disbursed expenses)."""
    if expense.status == "reversed":
        raise HTTPException(status_code=409, detail="تم عكس هذه المعاملة مسبقاً.")
    if expense.source_type == "entitlement_payment":
        raise HTTPException(
            status_code=400,
            detail="هذا المصروف ناتج عن دفعة مستحق فريق عمل؛ يرجى عكس الدفعة من وحدة المستحقات لضمان تطابق الأرصدة.",
        )
    if not reason or not reason.strip():
        raise HTTPException(status_code=400, detail="يجب توثيق سبب الإلغاء / العكس المحاسبي.")
    assert_date_not_locked(db, expense.expense_date)

    before = {"status": expense.status, "amount": str(expense.amount)}
    expense.status = "reversed"
    expense.reversal_reason = reason.strip()
    expense.reversed_by_id = actor.id
    expense.reversed_at = utcnow()

    if expense.voucher:
        expense.voucher.status = "reversed"
        expense.voucher.reversal_reason = reason.strip()
        expense.voucher.reversed_by_id = actor.id
        expense.voucher.reversed_at = utcnow()
        record_treasury_movement(
            db,
            account_id=None,
            payment_method=expense.payment_method,
            tx_date=date.today(),
            direction="inflow",
            amount=expense.amount,
            currency_code=expense.currency_code,
            source_type="voucher_reversal",
            source_ref_id=expense.voucher.id,
            program_id=expense.program_id,
            description=f"عكس السند {expense.voucher.voucher_number}: {reason.strip()}",
            created_by_id=actor.id,
        )

    log_audit(
        db,
        action="expense.reverse",
        entity_type="expense",
        entity_id=expense.id,
        program_id=expense.program_id,
        summary=f"عكس المصروف #{expense.id}: {reason.strip()}",
        before=before,
        after={"status": "reversed", "reversal_reason": reason.strip()},
        actor=actor,
    )
    return expense
