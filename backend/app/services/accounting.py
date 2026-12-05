"""
Core Accounting Engine for AL AKKAD - ACCOUNTING SYSTEM.

STRICT FINANCIAL SEPARATION RULES (Section 7 & Section 13):
1. Approved Budget (`approved_budget`): Authorized allocation per budget item.
2. Actual Spent (`actual_spent`): Disbursed cash outflows ONLY (`expenses.status == 'disbursed'`).
   Includes direct disbursed expenses, completed team entitlement payments (via unique ledger row),
   and verified advance-settlement expenses. NEVER includes unsettled advances or unpaid entitlements.
3. Committed / Unpaid Obligations (`committed_unpaid`):
   - For Wages item: remaining unpaid balance on approved/partially_paid/overdue entitlements.
   - For all items: approved expenses awaiting disbursement (`expenses.status == 'approved'`).
4. Reserved Advances (`reserved_advances`):
   - Unsettled portion (`remaining_amount`) of disbursed/settling/partially_settled advances.
5. Remaining Cash Budget (`remaining_cash_budget`):
   - `approved_budget - actual_spent` (how much cash budget remains unspent).
6. Remaining Available for New Commitment (`remaining_available_for_commitment`):
   - `approved_budget - actual_spent - committed_unpaid - reserved_advances`
   (how much can safely be committed without exceeding budget).
"""
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.finance import Advance, Expense, Payment
from app.models.program import BudgetItem, ExpenseCategory, Program, ProgramBudget
from app.models.team import Entitlement
from app.services.currency_service import quantize_money

ZERO = Decimal("0.00")
ACTIVE_COMMITMENT_ENTITLEMENT_STATUSES = ("approved", "partially_paid", "overdue")
ACTIVE_ADVANCE_STATUSES = ("disbursed", "settling", "partially_settled")


def compute_budget_item_metrics(db: Session, item: BudgetItem) -> dict:
    approved = quantize_money(item.approved_amount)
    approved_base = quantize_money(item.approved_amount_base)

    # 1. Actual disbursed expenses (direct + entitlement payments + advance settled expenses; never reversed)
    actual_row = db.execute(
        select(
            func.coalesce(func.sum(Expense.amount), 0),
            func.coalesce(func.sum(Expense.amount_base), 0),
        ).where(
            Expense.budget_item_id == item.id,
            Expense.status == "disbursed",
        )
    ).one()
    actual_spent = quantize_money(actual_row[0])
    actual_spent_base = quantize_money(actual_row[1])

    # 2. Approved expenses not yet disbursed (reserved obligations)
    approved_unpaid_exp_row = db.execute(
        select(
            func.coalesce(func.sum(Expense.amount), 0),
            func.coalesce(func.sum(Expense.amount_base), 0),
        ).where(
            Expense.budget_item_id == item.id,
            Expense.status == "approved",
        )
    ).one()
    reserved_expenses = quantize_money(approved_unpaid_exp_row[0])
    reserved_expenses_base = quantize_money(approved_unpaid_exp_row[1])

    # 3. Approved unpaid team entitlements (obligations linked to this item, typically Wages)
    ent_row = db.execute(
        select(
            func.coalesce(func.sum(Entitlement.remaining_amount), 0),
            func.coalesce(func.sum(Entitlement.remaining_amount_base), 0),
        ).where(
            Entitlement.budget_item_id == item.id,
            Entitlement.status.in_(ACTIVE_COMMITMENT_ENTITLEMENT_STATUSES),
        )
    ).one()
    committed_entitlements = quantize_money(ent_row[0])
    committed_entitlements_base = quantize_money(ent_row[1])

    # 4. Unsettled advances reserved against this item
    adv_row = db.execute(
        select(
            func.coalesce(func.sum(Advance.remaining_amount), 0),
            func.coalesce(func.sum(Advance.remaining_amount_base), 0),
        ).where(
            Advance.budget_item_id == item.id,
            Advance.status.in_(ACTIVE_ADVANCE_STATUSES),
        )
    ).one()
    reserved_advances = quantize_money(adv_row[0])
    reserved_advances_base = quantize_money(adv_row[1])

    committed_total = quantize_money(committed_entitlements + reserved_expenses)
    committed_total_base = quantize_money(committed_entitlements_base + reserved_expenses_base)

    reserved_total = quantize_money(committed_total + reserved_advances)
    reserved_total_base = quantize_money(committed_total_base + reserved_advances_base)

    remaining_cash = quantize_money(approved - actual_spent)
    remaining_cash_base = quantize_money(approved_base - actual_spent_base)

    remaining_available = quantize_money(approved - actual_spent - reserved_total)
    remaining_available_base = quantize_money(approved_base - actual_spent_base - reserved_total_base)

    actual_pct = float((actual_spent / approved * Decimal("100")).quantize(Decimal("0.01"))) if approved > ZERO else 0.0
    utilization_pct = (
        float(((actual_spent + reserved_total) / approved * Decimal("100")).quantize(Decimal("0.01")))
        if approved > ZERO
        else 0.0
    )

    display_name = item.custom_name_ar or (item.category.name_ar if item.category else f"بند #{item.id}")

    return {
        "budget_item_id": item.id,
        "program_id": item.program_id,
        "category_id": item.category_id,
        "category_code": item.category.code if item.category else None,
        "name_ar": display_name,
        "is_wages": bool(item.category.is_wages) if item.category else False,
        "approved_amount": approved,
        "approved_amount_base": approved_base,
        "committed_entitlements": committed_entitlements,
        "reserved_expenses": reserved_expenses,
        "committed_unpaid": committed_total,
        "committed_unpaid_base": committed_total_base,
        "reserved_advances": reserved_advances,
        "reserved_advances_base": reserved_advances_base,
        "total_reserved_and_committed": reserved_total,
        "actual_spent": actual_spent,
        "actual_spent_base": actual_spent_base,
        "remaining_cash_budget": remaining_cash,
        "remaining_cash_budget_base": remaining_cash_base,
        "remaining_available_for_commitment": remaining_available,
        "remaining_available_for_commitment_base": remaining_available_base,
        "actual_consumption_pct": actual_pct,
        "total_utilization_pct": utilization_pct,
        "is_over_budget": remaining_available < ZERO or remaining_cash < ZERO,
        "notes": item.notes,
    }


def compute_program_financials(db: Session, program: Program) -> dict:
    budget = db.scalar(
        select(ProgramBudget)
        .options(selectinload(ProgramBudget.items).selectinload(BudgetItem.category))
        .where(ProgramBudget.program_id == program.id)
    )
    items_metrics = [compute_budget_item_metrics(db, item) for item in (budget.items if budget else [])]

    # Advances linked to program without a specific budget_item_id
    unassigned_adv_row = db.execute(
        select(
            func.coalesce(func.sum(Advance.remaining_amount), 0),
            func.coalesce(func.sum(Advance.remaining_amount_base), 0),
        ).where(
            Advance.program_id == program.id,
            Advance.budget_item_id.is_(None),
            Advance.status.in_(ACTIVE_ADVANCE_STATUSES),
        )
    ).one()
    unassigned_adv = quantize_money(unassigned_adv_row[0])
    unassigned_adv_base = quantize_money(unassigned_adv_row[1])

    approved_budget = quantize_money(sum((m["approved_amount"] for m in items_metrics), ZERO))
    approved_budget_base = quantize_money(sum((m["approved_amount_base"] for m in items_metrics), ZERO))
    actual_spent = quantize_money(sum((m["actual_spent"] for m in items_metrics), ZERO))
    actual_spent_base = quantize_money(sum((m["actual_spent_base"] for m in items_metrics), ZERO))
    committed_unpaid = quantize_money(sum((m["committed_unpaid"] for m in items_metrics), ZERO))
    committed_unpaid_base = quantize_money(sum((m["committed_unpaid_base"] for m in items_metrics), ZERO))
    committed_entitlements = quantize_money(sum((m["committed_entitlements"] for m in items_metrics), ZERO))
    reserved_advances = quantize_money(sum((m["reserved_advances"] for m in items_metrics), ZERO) + unassigned_adv)
    reserved_advances_base = quantize_money(
        sum((m["reserved_advances_base"] for m in items_metrics), ZERO) + unassigned_adv_base
    )

    team_paid_row = db.execute(
        select(
            func.coalesce(func.sum(Payment.amount), 0),
            func.coalesce(func.sum(Payment.amount_base), 0),
        ).where(Payment.program_id == program.id, Payment.status == "completed")
    ).one()
    team_paid = quantize_money(team_paid_row[0])
    team_paid_base = quantize_money(team_paid_row[1])

    remaining_cash = quantize_money(approved_budget - actual_spent)
    remaining_cash_base = quantize_money(approved_budget_base - actual_spent_base)
    remaining_available = quantize_money(approved_budget - actual_spent - committed_unpaid - reserved_advances)
    remaining_available_base = quantize_money(
        approved_budget_base - actual_spent_base - committed_unpaid_base - reserved_advances_base
    )

    actual_pct = float((actual_spent / approved_budget * Decimal("100")).quantize(Decimal("0.01"))) if approved_budget > ZERO else 0.0
    utilization_pct = (
        float(((actual_spent + committed_unpaid + reserved_advances) / approved_budget * Decimal("100")).quantize(Decimal("0.01")))
        if approved_budget > ZERO
        else 0.0
    )

    cost_per_episode = (
        quantize_money(actual_spent / Decimal(program.episodes_count))
        if program.episodes_count and program.episodes_count > 0
        else ZERO
    )
    budget_per_episode = (
        quantize_money(approved_budget / Decimal(program.episodes_count))
        if program.episodes_count and program.episodes_count > 0
        else ZERO
    )

    threshold = float(program.budget_alert_threshold_pct)
    alert_level = "normal"
    if remaining_cash < ZERO or remaining_available < ZERO:
        alert_level = "exceeded"
    elif utilization_pct >= threshold:
        alert_level = "warning"

    return {
        "program_id": program.id,
        "program_code": program.code,
        "program_name": program.name,
        "currency_code": program.currency_code,
        "budget_status": budget.status if budget else "draft",
        "approved_budget": approved_budget,
        "approved_budget_base": approved_budget_base,
        "actual_spent": actual_spent,
        "actual_spent_base": actual_spent_base,
        "committed_unpaid": committed_unpaid,
        "committed_unpaid_base": committed_unpaid_base,
        "committed_entitlements": committed_entitlements,
        "team_paid": team_paid,
        "team_paid_base": team_paid_base,
        "outstanding_advances": reserved_advances,
        "outstanding_advances_base": reserved_advances_base,
        "remaining_cash_budget": remaining_cash,
        "remaining_cash_budget_base": remaining_cash_base,
        "remaining_available_for_commitment": remaining_available,
        "remaining_available_for_commitment_base": remaining_available_base,
        "actual_consumption_pct": actual_pct,
        "total_utilization_pct": utilization_pct,
        "episodes_count": program.episodes_count,
        "cost_per_episode": cost_per_episode,
        "budget_per_episode": budget_per_episode,
        "alert_level": alert_level,
        "items": items_metrics,
    }


def get_program_wages_budget_item(db: Session, program_id: int) -> Optional[BudgetItem]:
    """Locate the program's 'الأجور' (Wages) budget item for mandatory entitlement accounting linkage."""
    return db.scalar(
        select(BudgetItem)
        .join(ExpenseCategory, BudgetItem.category_id == ExpenseCategory.id)
        .where(
            BudgetItem.program_id == program_id,
            ExpenseCategory.is_wages == True,  # noqa: E712
        )
    )


def refresh_overdue_entitlements(db: Session, today: Optional[date] = None) -> int:
    """Mark approved/partially_paid entitlements past due_date as overdue."""
    ref_date = today or date.today()
    rows = list(
        db.scalars(
            select(Entitlement).where(
                Entitlement.status.in_(("approved", "partially_paid")),
                Entitlement.remaining_amount > ZERO,
                Entitlement.due_date.is_not(None),
                Entitlement.due_date < ref_date,
            )
        ).all()
    )
    for ent in rows:
        ent.status = "overdue"
    return len(rows)
