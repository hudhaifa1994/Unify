from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_user_accessible_program_ids, require_permission
from app.models.auth import User
from app.models.finance import Expense, PaymentVoucher
from app.models.operations import ApprovalRequest
from app.models.program import Program
from app.models.team import Entitlement
from app.services.accounting import compute_program_financials, refresh_overdue_entitlements
from app.services.currency_service import get_base_currency, quantize_money

router = APIRouter(prefix="/dashboard", tags=["لوحة التحكم | Dashboard"])
ZERO = Decimal("0.00")


@router.get("/summary")
def get_dashboard_summary(
    program_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    user: User = Depends(require_permission("dashboard.view")),
    db: Session = Depends(get_db),
):
    refresh_overdue_entitlements(db)
    db.commit()

    base_currency = get_base_currency(db)
    allowed_ids = get_user_accessible_program_ids(db, user)

    stmt = select(Program).where(Program.is_deleted == False).order_by(Program.id.desc())  # noqa: E712
    if allowed_ids is not None:
        if not allowed_ids:
            return {"base_currency": base_currency.code, "kpis": {}, "charts": {}, "alerts": [], "recent_transactions": [], "programs": []}
        stmt = stmt.where(Program.id.in_(allowed_ids))
    if program_id is not None:
        stmt = stmt.where(Program.id == program_id)
    if status:
        stmt = stmt.where(Program.status == status)

    programs = list(db.scalars(stmt).all())
    prog_ids = [p.id for p in programs]
    prog_map = {p.id: p for p in programs}

    total_approved_budget = ZERO
    total_actual_spent = ZERO
    total_committed_unpaid = ZERO
    total_team_paid = ZERO
    total_outstanding_advances = ZERO
    total_remaining_cash = ZERO
    total_remaining_available = ZERO

    active_programs_count = 0
    completed_programs_count = 0
    alerts = []
    program_summaries = []
    budget_vs_actual_chart = []
    category_totals: dict[str, dict[str, Decimal]] = defaultdict(lambda: {"approved": ZERO, "actual": ZERO})

    for p in programs:
        if p.status in ("planning", "pending_approval", "approved", "in_progress"):
            active_programs_count += 1
        elif p.status == "completed":
            completed_programs_count += 1

        fin = compute_program_financials(db, p)
        total_approved_budget += fin["approved_budget_base"]
        total_actual_spent += fin["actual_spent_base"]
        total_committed_unpaid += fin["committed_unpaid_base"]
        total_team_paid += fin["team_paid_base"]
        total_outstanding_advances += fin["outstanding_advances_base"]
        total_remaining_cash += fin["remaining_cash_budget_base"]
        total_remaining_available += fin["remaining_available_for_commitment_base"]

        program_summaries.append(
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "channel": p.channel,
                "status": p.status,
                "currency_code": p.currency_code,
                "approved_budget": str(fin["approved_budget"]),
                "actual_spent": str(fin["actual_spent"]),
                "committed_unpaid": str(fin["committed_unpaid"]),
                "outstanding_advances": str(fin["outstanding_advances"]),
                "remaining_cash_budget": str(fin["remaining_cash_budget"]),
                "remaining_available_for_commitment": str(fin["remaining_available_for_commitment"]),
                "actual_consumption_pct": fin["actual_consumption_pct"],
                "total_utilization_pct": fin["total_utilization_pct"],
                "alert_level": fin["alert_level"],
            }
        )

        budget_vs_actual_chart.append(
            {
                "program_name": p.name,
                "approved_budget": float(fin["approved_budget_base"]),
                "actual_spent": float(fin["actual_spent_base"]),
                "committed_unpaid": float(fin["committed_unpaid_base"]),
            }
        )

        for item in fin["items"]:
            category_totals[item["name_ar"]]["approved"] += item["approved_amount_base"]
            category_totals[item["name_ar"]]["actual"] += item["actual_spent_base"]

        if fin["alert_level"] in ("warning", "exceeded"):
            alerts.append(
                {
                    "program_id": p.id,
                    "program_name": p.name,
                    "severity": "danger" if fin["alert_level"] == "exceeded" else "warning",
                    "utilization_pct": fin["total_utilization_pct"],
                    "message": (
                        f"تجاوز الميزانية في برنامج «{p.name}» ({fin['total_utilization_pct']:.1f}%)"
                        if fin["alert_level"] == "exceeded"
                        else f"برنامج «{p.name}» اقترب من حد الميزانية ({fin['total_utilization_pct']:.1f}%)"
                    ),
                }
            )

    # Pending approvals & overdue entitlements
    pending_approvals_stmt = select(func.count(ApprovalRequest.id)).where(ApprovalRequest.status == "pending")
    overdue_ent_stmt = select(func.count(Entitlement.id)).where(Entitlement.status == "overdue")
    paid_ent_stmt = select(func.coalesce(func.sum(Entitlement.paid_amount_base), 0)).where(Entitlement.status != "cancelled")
    unpaid_ent_stmt = select(func.coalesce(func.sum(Entitlement.remaining_amount_base), 0)).where(
        Entitlement.status.in_(("approved", "partially_paid", "overdue"))
    )

    if prog_ids:
        pending_approvals_stmt = pending_approvals_stmt.where(ApprovalRequest.program_id.in_(prog_ids))
        overdue_ent_stmt = overdue_ent_stmt.where(Entitlement.program_id.in_(prog_ids))
        paid_ent_stmt = paid_ent_stmt.where(Entitlement.program_id.in_(prog_ids))
        unpaid_ent_stmt = unpaid_ent_stmt.where(Entitlement.program_id.in_(prog_ids))
    elif program_id is not None or allowed_ids is not None:
        pending_approvals_count = 0
        overdue_entitlements_count = 0
        ent_paid_total = ZERO
        ent_unpaid_total = ZERO
    if prog_ids or (program_id is None and allowed_ids is None):
        pending_approvals_count = int(db.scalar(pending_approvals_stmt) or 0)
        overdue_entitlements_count = int(db.scalar(overdue_ent_stmt) or 0)
        ent_paid_total = quantize_money(db.scalar(paid_ent_stmt) or 0)
        ent_unpaid_total = quantize_money(db.scalar(unpaid_ent_stmt) or 0)

    # Spending trend over time (by YYYY-MM)
    exp_stmt = select(Expense).where(Expense.status == "disbursed").order_by(Expense.expense_date.asc())
    if prog_ids:
        exp_stmt = exp_stmt.where(Expense.program_id.in_(prog_ids))
    if date_from:
        exp_stmt = exp_stmt.where(Expense.expense_date >= date_from)
    if date_to:
        exp_stmt = exp_stmt.where(Expense.expense_date <= date_to)
    monthly_spend: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for e in db.scalars(exp_stmt).all():
        ym = e.expense_date.strftime("%Y-%m")
        monthly_spend[ym] += quantize_money(e.amount_base)

    # Recent financial transactions (vouchers)
    v_stmt = select(PaymentVoucher).order_by(PaymentVoucher.created_at.desc()).limit(10)
    if prog_ids:
        v_stmt = v_stmt.where(PaymentVoucher.program_id.in_(prog_ids))
    recent = [
        {
            "id": v.id,
            "voucher_number": v.voucher_number,
            "issue_date": str(v.issue_date),
            "program_name": prog_map[v.program_id].name if v.program_id in prog_map else f"#{v.program_id}",
            "beneficiary_name": v.beneficiary_name,
            "voucher_type": v.voucher_type,
            "amount": str(v.amount),
            "currency_code": v.currency_code,
            "amount_base": str(v.amount_base),
            "status": v.status,
            "purpose": v.purpose,
        }
        for v in db.scalars(v_stmt).all()
    ]

    return {
        "base_currency": base_currency.code,
        "base_currency_symbol": base_currency.symbol,
        "kpis": {
            "total_approved_budget": str(quantize_money(total_approved_budget)),
            "total_actual_spent": str(quantize_money(total_actual_spent)),
            "total_committed_unpaid_entitlements": str(quantize_money(ent_unpaid_total)),
            "total_committed_unpaid": str(quantize_money(total_committed_unpaid)),
            "total_team_paid": str(quantize_money(total_team_paid)),
            "total_outstanding_advances": str(quantize_money(total_outstanding_advances)),
            "total_remaining_cash_budget": str(quantize_money(total_remaining_cash)),
            "total_remaining_available_for_commitment": str(quantize_money(total_remaining_available)),
            "active_programs_count": active_programs_count,
            "completed_programs_count": completed_programs_count,
            "pending_approvals_count": pending_approvals_count,
            "overdue_entitlements_count": overdue_entitlements_count,
        },
        "charts": {
            "budget_vs_actual": budget_vs_actual_chart,
            "expenses_by_category": [
                {
                    "category": cat,
                    "approved": float(quantize_money(vals["approved"])),
                    "actual": float(quantize_money(vals["actual"])),
                }
                for cat, vals in category_totals.items()
            ],
            "program_cost_distribution": [
                {"name": row["program_name"], "value": row["actual_spent"]}
                for row in budget_vs_actual_chart
                if row["actual_spent"] > 0
            ],
            "spending_over_time": [
                {"month": ym, "amount": float(quantize_money(val))} for ym, val in sorted(monthly_spend.items())
            ],
            "entitlements_paid_vs_unpaid": [
                {"name": "المدفوع لفريق العمل", "value": float(ent_paid_total)},
                {"name": "مستحقات معتمدة غير مدفوعة", "value": float(ent_unpaid_total)},
            ],
        },
        "alerts": alerts,
        "recent_transactions": recent,
        "programs": program_summaries,
    }
