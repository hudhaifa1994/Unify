"""
Official Financial & Team Reporting Center (All 15 Mandatory Reports + PDF / Excel / CSV Export).
All numbers are computed dynamically from real SQL accounting queries (ZERO static/hardcoded figures).
All PDF reports carry the untouched official AL AKKAD logo and brand color palette.
"""
import csv
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO, StringIO
from typing import Any, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from app.models.finance import Advance, AdvanceSettlement, Beneficiary, Expense, Payment, PaymentVoucher
from app.models.program import BudgetItem, ExpenseCategory, Program
from app.models.team import Entitlement, JobRole, ProgramTeamMember, TeamMember
from app.services.accounting import compute_program_financials
from app.services.currency_service import get_base_currency, quantize_money
from app.services.voucher_service import (
    COLOR_BG,
    COLOR_GOLD,
    COLOR_INK,
    COLOR_NAVY,
    COLOR_ROYAL,
    PAYMENT_METHOD_AR,
    ar,
    ensure_arabic_fonts,
    get_official_logo_path,
)

ZERO = Decimal("0.00")

REPORT_TITLES: dict[str, str] = {
    "program_budgets": "تقرير ميزانيات البرامج والمشاريع",
    "actual_expenses": "تقرير المصروفات الفعلية",
    "expenses_by_category": "تقرير المصروفات حسب بنود الميزانية",
    "budget_vs_actual": "تقرير مقارنة الميزانية بالمصروف الفعلي والالتزامات",
    "entitlements": "تقرير المستحقات المالية لفريق العمل",
    "team_payments": "تقرير المدفوعات الفعلية لفريق العمل",
    "remaining_entitlements": "تقرير المتبقي من مستحقات فريق العمل والمتأخرات",
    "outstanding_advances": "تقرير السلف القائمة غير المسوّاة",
    "advance_settlements": "تقرير تسويات السلف المالية",
    "episode_cost": "تقرير تكلفة الحلقة وتكلفة الفريق لكل حلقة",
    "program_total_cost": "تقرير التكلفة الشاملة لكل برنامج",
    "over_budget_programs": "تقرير البرامج والبنود المتجاوزة لميزانياتها",
    "period_transactions": "تقرير العمليات المالية حسب الفترة الزمنية",
    "beneficiary_statement": "كشف حساب المستفيد",
    "payment_methods_movement": "تقرير حركة وسائل الدفع والصندوق",
    "team_role_cost": "تقرير تكلفة الأدوار الوظيفية لفريق العمل",
}


def _filter_programs(db: Session, program_id: Optional[int], allowed_program_ids: Optional[set[int]]) -> list[Program]:
    stmt = select(Program).where(Program.is_deleted == False).order_by(Program.id.desc())  # noqa: E712
    if program_id is not None:
        stmt = stmt.where(Program.id == program_id)
    if allowed_program_ids is not None:
        if not allowed_program_ids:
            return []
        stmt = stmt.where(Program.id.in_(allowed_program_ids))
    return list(db.scalars(stmt).all())


def build_report_data(
    db: Session,
    report_key: str,
    *,
    program_id: Optional[int] = None,
    category_id: Optional[int] = None,
    beneficiary_id: Optional[int] = None,
    beneficiary_name: Optional[str] = None,
    status_filter: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    allowed_program_ids: Optional[set[int]] = None,
) -> dict[str, Any]:
    base_currency = get_base_currency(db).code
    programs = _filter_programs(db, program_id, allowed_program_ids)
    prog_ids = [p.id for p in programs]
    prog_map = {p.id: p for p in programs}
    title = REPORT_TITLES.get(report_key, report_key)

    columns: list[dict[str, str]] = []
    rows: list[dict[str, Any]] = []
    totals: dict[str, Any] = {}

    if report_key in ("program_budgets", "budget_vs_actual", "program_total_cost"):
        columns = [
            {"key": "program_code", "label": "الرمز"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "approved_budget", "label": "الميزانية المعتمدة"},
            {"key": "committed_unpaid", "label": "التزامات غير مدفوعة"},
            {"key": "outstanding_advances", "label": "سلف قائمة محجوزة"},
            {"key": "actual_spent", "label": "المصروف الفعلي"},
            {"key": "remaining_cash_budget", "label": "المتبقي النقدي"},
            {"key": "remaining_available_for_commitment", "label": "المتاح للالتزام"},
            {"key": "actual_consumption_pct", "label": "نسبة الصرف %"},
        ]
        tot_b = tot_c = tot_adv = tot_act = tot_rc = tot_ra = ZERO
        for p in programs:
            fin = compute_program_financials(db, p)
            rows.append(
                {
                    "program_id": p.id,
                    "program_code": p.code,
                    "program_name": p.name,
                    "currency_code": p.currency_code,
                    "approved_budget": str(fin["approved_budget"]),
                    "committed_unpaid": str(fin["committed_unpaid"]),
                    "outstanding_advances": str(fin["outstanding_advances"]),
                    "actual_spent": str(fin["actual_spent"]),
                    "remaining_cash_budget": str(fin["remaining_cash_budget"]),
                    "remaining_available_for_commitment": str(fin["remaining_available_for_commitment"]),
                    "actual_consumption_pct": fin["actual_consumption_pct"],
                }
            )
            tot_b += fin["approved_budget_base"]
            tot_c += fin["committed_unpaid_base"]
            tot_adv += fin["outstanding_advances_base"]
            tot_act += fin["actual_spent_base"]
            tot_rc += fin["remaining_cash_budget_base"]
            tot_ra += fin["remaining_available_for_commitment_base"]
        totals = {
            "base_currency": base_currency,
            "approved_budget_base": str(quantize_money(tot_b)),
            "committed_unpaid_base": str(quantize_money(tot_c)),
            "outstanding_advances_base": str(quantize_money(tot_adv)),
            "actual_spent_base": str(quantize_money(tot_act)),
            "remaining_cash_budget_base": str(quantize_money(tot_rc)),
            "remaining_available_for_commitment_base": str(quantize_money(tot_ra)),
        }

    elif report_key == "actual_expenses":
        columns = [
            {"key": "expense_date", "label": "التاريخ"},
            {"key": "voucher_number", "label": "رقم السند"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "category_name", "label": "بند الميزانية"},
            {"key": "receiver_name", "label": "المستلم"},
            {"key": "source_type", "label": "المصدر"},
            {"key": "amount", "label": "المبلغ"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "amount_base", "label": f"المعادل ({base_currency})"},
            {"key": "description", "label": "البيان"},
        ]
        stmt = select(Expense).where(Expense.status == "disbursed").order_by(Expense.expense_date.desc(), Expense.id.desc())
        if prog_ids:
            stmt = stmt.where(Expense.program_id.in_(prog_ids))
        elif program_id is not None or allowed_program_ids is not None:
            stmt = stmt.where(Expense.id == -1)
        if date_from:
            stmt = stmt.where(Expense.expense_date >= date_from)
        if date_to:
            stmt = stmt.where(Expense.expense_date <= date_to)
        if beneficiary_id:
            stmt = stmt.where(Expense.beneficiary_id == beneficiary_id)
        if category_id:
            stmt = stmt.join(BudgetItem, Expense.budget_item_id == BudgetItem.id).where(BudgetItem.category_id == category_id)
        exps = list(db.scalars(stmt).all())
        items_map = {bi.id: bi for bi in db.scalars(select(BudgetItem).options(selectinload(BudgetItem.category))).all()}
        src_ar = {"direct": "مصروف مباشر", "entitlement_payment": "دفعة فريق عمل", "advance_settlement": "تسوية سلفة"}
        tot_base = ZERO
        for e in exps:
            bi = items_map.get(e.budget_item_id)
            cat_label = (bi.custom_name_ar or (bi.category.name_ar if bi.category else "—")) if bi else "—"
            rows.append(
                {
                    "id": e.id,
                    "expense_date": str(e.expense_date),
                    "voucher_number": e.voucher_number or "—",
                    "program_name": prog_map[e.program_id].name if e.program_id in prog_map else f"#{e.program_id}",
                    "category_name": cat_label,
                    "receiver_name": e.receiver_name,
                    "source_type": src_ar.get(e.source_type, e.source_type),
                    "amount": str(e.amount),
                    "currency_code": e.currency_code,
                    "amount_base": str(e.amount_base),
                    "description": e.description,
                }
            )
            tot_base += quantize_money(e.amount_base)
        totals = {"count": len(rows), "total_base": str(quantize_money(tot_base)), "base_currency": base_currency}

    elif report_key == "expenses_by_category":
        columns = [
            {"key": "category_name", "label": "بند الميزانية"},
            {"key": "approved_base", "label": f"إجمالي المعتمد ({base_currency})"},
            {"key": "committed_base", "label": f"التزامات غير مدفوعة ({base_currency})"},
            {"key": "reserved_advances_base", "label": f"سلف محجوزة ({base_currency})"},
            {"key": "actual_base", "label": f"المصروف الفعلي ({base_currency})"},
            {"key": "remaining_available_base", "label": f"المتبقي المتاح ({base_currency})"},
            {"key": "consumption_pct", "label": "نسبة الصرف %"},
        ]
        agg: dict[str, dict[str, Decimal]] = {}
        for p in programs:
            fin = compute_program_financials(db, p)
            for item in fin["items"]:
                if category_id and item["category_id"] != category_id:
                    continue
                k = item["name_ar"]
                if k not in agg:
                    agg[k] = {"approved": ZERO, "committed": ZERO, "adv": ZERO, "actual": ZERO, "rem": ZERO}
                agg[k]["approved"] += item["approved_amount_base"]
                agg[k]["committed"] += item["committed_unpaid_base"]
                agg[k]["adv"] += item["reserved_advances_base"]
                agg[k]["actual"] += item["actual_spent_base"]
                agg[k]["rem"] += item["remaining_available_for_commitment_base"]
        tot_app = tot_act = tot_rem = ZERO
        for cat_name, vals in agg.items():
            pct = float((vals["actual"] / vals["approved"] * Decimal("100")).quantize(Decimal("0.01"))) if vals["approved"] > ZERO else 0.0
            rows.append(
                {
                    "category_name": cat_name,
                    "approved_base": str(quantize_money(vals["approved"])),
                    "committed_base": str(quantize_money(vals["committed"])),
                    "reserved_advances_base": str(quantize_money(vals["adv"])),
                    "actual_base": str(quantize_money(vals["actual"])),
                    "remaining_available_base": str(quantize_money(vals["rem"])),
                    "consumption_pct": pct,
                }
            )
            tot_app += vals["approved"]
            tot_act += vals["actual"]
            tot_rem += vals["rem"]
        totals = {
            "approved_base": str(quantize_money(tot_app)),
            "actual_base": str(quantize_money(tot_act)),
            "remaining_available_base": str(quantize_money(tot_rem)),
            "base_currency": base_currency,
        }

    elif report_key in ("entitlements", "remaining_entitlements"):
        columns = [
            {"key": "code", "label": "رمز المستحق"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "member_name", "label": "عضو الفريق"},
            {"key": "job_role", "label": "الدور الوظيفي"},
            {"key": "net_amount", "label": "إجمالي المستحق"},
            {"key": "paid_amount", "label": "المدفوع"},
            {"key": "remaining_amount", "label": "المتبقي"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "due_date", "label": "تاريخ الاستحقاق"},
            {"key": "status", "label": "الحالة"},
        ]
        stmt = (
            select(Entitlement)
            .options(selectinload(Entitlement.team_member))
            .order_by(Entitlement.id.desc())
        )
        if prog_ids:
            stmt = stmt.where(Entitlement.program_id.in_(prog_ids))
        elif program_id is not None or allowed_program_ids is not None:
            stmt = stmt.where(Entitlement.id == -1)
        if report_key == "remaining_entitlements":
            stmt = stmt.where(Entitlement.remaining_amount > ZERO, Entitlement.status.in_(("approved", "partially_paid", "overdue")))
        elif status_filter:
            stmt = stmt.where(Entitlement.status == status_filter)
        ents = list(db.scalars(stmt).all())
        ptm_map = {
            ptm.id: ptm
            for ptm in db.scalars(select(ProgramTeamMember).options(selectinload(ProgramTeamMember.job_role))).all()
        }
        tot_net = tot_paid = tot_rem = ZERO
        for ent in ents:
            ptm = ptm_map.get(ent.program_team_member_id)
            rows.append(
                {
                    "id": ent.id,
                    "code": ent.code,
                    "program_name": prog_map[ent.program_id].name if ent.program_id in prog_map else f"#{ent.program_id}",
                    "member_name": ent.team_member.full_name if ent.team_member else "—",
                    "job_role": ptm.job_role.name_ar if ptm and ptm.job_role else "—",
                    "net_amount": str(ent.net_amount),
                    "paid_amount": str(ent.paid_amount),
                    "remaining_amount": str(ent.remaining_amount),
                    "currency_code": ent.currency_code,
                    "due_date": str(ent.due_date) if ent.due_date else "—",
                    "status": ent.status,
                }
            )
            if ent.status != "cancelled":
                tot_net += quantize_money(ent.net_amount_base)
                tot_paid += quantize_money(ent.paid_amount_base)
                tot_rem += quantize_money(ent.remaining_amount_base)
        totals = {
            "count": len(rows),
            "net_base": str(quantize_money(tot_net)),
            "paid_base": str(quantize_money(tot_paid)),
            "remaining_base": str(quantize_money(tot_rem)),
            "base_currency": base_currency,
        }

    elif report_key == "team_payments":
        columns = [
            {"key": "payment_date", "label": "تاريخ الصرف"},
            {"key": "voucher_number", "label": "رقم السند"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "member_name", "label": "عضو الفريق"},
            {"key": "amount", "label": "المبلغ"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "payment_method", "label": "وسيلة الدفع"},
            {"key": "status", "label": "الحالة"},
        ]
        stmt = select(Payment).options(selectinload(Payment.voucher)).where(Payment.status == "completed").order_by(Payment.payment_date.desc())
        if prog_ids:
            stmt = stmt.where(Payment.program_id.in_(prog_ids))
        elif program_id is not None or allowed_program_ids is not None:
            stmt = stmt.where(Payment.id == -1)
        if date_from:
            stmt = stmt.where(Payment.payment_date >= date_from)
        if date_to:
            stmt = stmt.where(Payment.payment_date <= date_to)
        pays = list(db.scalars(stmt).all())
        members = {m.id: m.full_name for m in db.scalars(select(TeamMember)).all()}
        tot_base = ZERO
        for pay in pays:
            rows.append(
                {
                    "id": pay.id,
                    "payment_date": str(pay.payment_date),
                    "voucher_number": pay.voucher.voucher_number if pay.voucher else "—",
                    "program_name": prog_map[pay.program_id].name if pay.program_id in prog_map else f"#{pay.program_id}",
                    "member_name": members.get(pay.team_member_id, "—"),
                    "amount": str(pay.amount),
                    "currency_code": pay.currency_code,
                    "payment_method": PAYMENT_METHOD_AR.get(pay.payment_method, pay.payment_method),
                    "status": pay.status,
                }
            )
            tot_base += quantize_money(pay.amount_base)
        totals = {"count": len(rows), "total_paid_base": str(quantize_money(tot_base)), "base_currency": base_currency}

    elif report_key == "outstanding_advances":
        columns = [
            {"key": "advance_number", "label": "رقم السلفة"},
            {"key": "advance_date", "label": "التاريخ"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "beneficiary_name", "label": "المستفيد"},
            {"key": "amount", "label": "قيمة السلفة"},
            {"key": "settled_expense_amount", "label": "مصروف مسوّى"},
            {"key": "returned_cash_amount", "label": "مرتجع نقدي"},
            {"key": "remaining_amount", "label": "المتبقي القائم"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "status", "label": "الحالة"},
        ]
        stmt = select(Advance).where(Advance.status.in_(("disbursed", "settling", "partially_settled"))).order_by(Advance.advance_date.desc())
        if prog_ids:
            stmt = stmt.where(Advance.program_id.in_(prog_ids))
        elif program_id is not None or allowed_program_ids is not None:
            stmt = stmt.where(Advance.id == -1)
        advs = list(db.scalars(stmt).all())
        tot_rem = ZERO
        for a in advs:
            rows.append(
                {
                    "advance_number": a.advance_number,
                    "advance_date": str(a.advance_date),
                    "program_name": prog_map[a.program_id].name if a.program_id in prog_map else f"#{a.program_id}",
                    "beneficiary_name": a.beneficiary_name,
                    "amount": str(a.amount),
                    "settled_expense_amount": str(a.settled_expense_amount),
                    "returned_cash_amount": str(a.returned_cash_amount),
                    "remaining_amount": str(a.remaining_amount),
                    "currency_code": a.currency_code,
                    "status": a.status,
                }
            )
            tot_rem += quantize_money(a.remaining_amount_base)
        totals = {"count": len(rows), "outstanding_base": str(quantize_money(tot_rem)), "base_currency": base_currency}

    elif report_key == "advance_settlements":
        columns = [
            {"key": "settlement_date", "label": "تاريخ التسوية"},
            {"key": "advance_number", "label": "رقم السلفة"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "beneficiary_name", "label": "المستفيد"},
            {"key": "settlement_type", "label": "نوع التسوية"},
            {"key": "amount", "label": "المبلغ"},
            {"key": "receipt_number", "label": "رقم الفاتورة/الإيصال"},
            {"key": "description", "label": "البيان"},
        ]
        stmt = select(AdvanceSettlement).options(selectinload(AdvanceSettlement.advance)).order_by(AdvanceSettlement.settlement_date.desc())
        if date_from:
            stmt = stmt.where(AdvanceSettlement.settlement_date >= date_from)
        if date_to:
            stmt = stmt.where(AdvanceSettlement.settlement_date <= date_to)
        sett_list = list(db.scalars(stmt).all())
        tot_exp = tot_ret = ZERO
        for s in sett_list:
            if prog_ids and s.advance.program_id not in prog_ids:
                continue
            rows.append(
                {
                    "settlement_date": str(s.settlement_date),
                    "advance_number": s.advance.advance_number,
                    "program_name": prog_map[s.advance.program_id].name if s.advance.program_id in prog_map else f"#{s.advance.program_id}",
                    "beneficiary_name": s.advance.beneficiary_name,
                    "settlement_type": "مصروف فعلي بفواتير" if s.settlement_type == "expense" else "إرجاع نقدي للصندوق",
                    "amount": str(s.amount),
                    "receipt_number": s.receipt_number or "—",
                    "description": s.description,
                }
            )
            if s.settlement_type == "expense":
                tot_exp += quantize_money(s.amount_base)
            else:
                tot_ret += quantize_money(s.amount_base)
        totals = {
            "count": len(rows),
            "settled_expenses_base": str(quantize_money(tot_exp)),
            "returned_cash_base": str(quantize_money(tot_ret)),
            "base_currency": base_currency,
        }

    elif report_key == "episode_cost":
        columns = [
            {"key": "program_name", "label": "البرنامج"},
            {"key": "episodes_count", "label": "عدد الحلقات"},
            {"key": "approved_budget", "label": "الميزانية المعتمدة"},
            {"key": "actual_spent", "label": "المصروف الفعلي"},
            {"key": "team_paid", "label": "المدفوع للفريق"},
            {"key": "budget_per_episode", "label": "ميزانية الحلقة"},
            {"key": "cost_per_episode", "label": "التكلفة الفعلية للحلقة"},
            {"key": "team_cost_per_episode", "label": "تكلفة الفريق للحلقة"},
            {"key": "currency_code", "label": "العملة"},
        ]
        for p in programs:
            fin = compute_program_financials(db, p)
            team_per_ep = (
                quantize_money(fin["team_paid"] / Decimal(p.episodes_count)) if p.episodes_count > 0 else ZERO
            )
            rows.append(
                {
                    "program_name": p.name,
                    "episodes_count": p.episodes_count,
                    "approved_budget": str(fin["approved_budget"]),
                    "actual_spent": str(fin["actual_spent"]),
                    "team_paid": str(fin["team_paid"]),
                    "budget_per_episode": str(fin["budget_per_episode"]),
                    "cost_per_episode": str(fin["cost_per_episode"]),
                    "team_cost_per_episode": str(team_per_ep),
                    "currency_code": p.currency_code,
                }
            )
        totals = {"programs_count": len(rows)}

    elif report_key == "over_budget_programs":
        columns = [
            {"key": "program_name", "label": "البرنامج"},
            {"key": "item_name", "label": "البند"},
            {"key": "approved_amount", "label": "المعتمد"},
            {"key": "actual_spent", "label": "المصروف الفعلي"},
            {"key": "committed_unpaid", "label": "الالتزامات"},
            {"key": "remaining_available", "label": "العجز / المتبقي"},
            {"key": "utilization_pct", "label": "نسبة الارتباط %"},
            {"key": "currency_code", "label": "العملة"},
        ]
        for p in programs:
            fin = compute_program_financials(db, p)
            for item in fin["items"]:
                if item["is_over_budget"] or item["total_utilization_pct"] >= float(p.budget_alert_threshold_pct):
                    rows.append(
                        {
                            "program_name": p.name,
                            "item_name": item["name_ar"],
                            "approved_amount": str(item["approved_amount"]),
                            "actual_spent": str(item["actual_spent"]),
                            "committed_unpaid": str(item["committed_unpaid"]),
                            "remaining_available": str(item["remaining_available_for_commitment"]),
                            "utilization_pct": item["total_utilization_pct"],
                            "currency_code": p.currency_code,
                        }
                    )
        totals = {"alerts_count": len(rows)}

    elif report_key == "period_transactions":
        columns = [
            {"key": "issue_date", "label": "التاريخ"},
            {"key": "voucher_number", "label": "رقم السند"},
            {"key": "voucher_type", "label": "نوع العملية"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "beneficiary_name", "label": "المستفيد"},
            {"key": "amount", "label": "المبلغ"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "amount_base", "label": f"المعادل ({base_currency})"},
            {"key": "status", "label": "الحالة"},
        ]
        stmt = select(PaymentVoucher).order_by(PaymentVoucher.issue_date.desc(), PaymentVoucher.id.desc())
        if prog_ids:
            stmt = stmt.where(PaymentVoucher.program_id.in_(prog_ids))
        elif program_id is not None or allowed_program_ids is not None:
            stmt = stmt.where(PaymentVoucher.id == -1)
        if date_from:
            stmt = stmt.where(PaymentVoucher.issue_date >= date_from)
        if date_to:
            stmt = stmt.where(PaymentVoucher.issue_date <= date_to)
        vouchers = list(db.scalars(stmt).all())
        tot_issued = ZERO
        for v in vouchers:
            rows.append(
                {
                    "issue_date": str(v.issue_date),
                    "voucher_number": v.voucher_number,
                    "voucher_type": v.voucher_type,
                    "program_name": prog_map[v.program_id].name if v.program_id in prog_map else f"#{v.program_id}",
                    "beneficiary_name": v.beneficiary_name,
                    "amount": str(v.amount),
                    "currency_code": v.currency_code,
                    "amount_base": str(v.amount_base),
                    "status": v.status,
                }
            )
            if v.status == "issued":
                tot_issued += quantize_money(v.amount_base)
        totals = {"count": len(rows), "issued_total_base": str(quantize_money(tot_issued)), "base_currency": base_currency}

    elif report_key == "beneficiary_statement":
        columns = [
            {"key": "date", "label": "التاريخ"},
            {"key": "type", "label": "نوع الحركة"},
            {"key": "reference", "label": "المرجع / السند"},
            {"key": "program_name", "label": "البرنامج"},
            {"key": "amount", "label": "المبلغ"},
            {"key": "currency_code", "label": "العملة"},
            {"key": "amount_base", "label": f"المعادل ({base_currency})"},
            {"key": "notes", "label": "البيان"},
        ]
        v_stmt = select(PaymentVoucher).where(PaymentVoucher.status == "issued").order_by(PaymentVoucher.issue_date.desc())
        if beneficiary_id:
            v_stmt = v_stmt.where(PaymentVoucher.beneficiary_id == beneficiary_id)
        elif beneficiary_name:
            v_stmt = v_stmt.where(PaymentVoucher.beneficiary_name.ilike(f"%{beneficiary_name}%"))
        if prog_ids:
            v_stmt = v_stmt.where(PaymentVoucher.program_id.in_(prog_ids))
        tot_base = ZERO
        for v in db.scalars(v_stmt).all():
            rows.append(
                {
                    "date": str(v.issue_date),
                    "type": v.voucher_type,
                    "reference": v.voucher_number,
                    "program_name": prog_map[v.program_id].name if v.program_id in prog_map else f"#{v.program_id}",
                    "amount": str(v.amount),
                    "currency_code": v.currency_code,
                    "amount_base": str(v.amount_base),
                    "notes": v.purpose,
                }
            )
            tot_base += quantize_money(v.amount_base)
        totals = {"count": len(rows), "total_disbursed_base": str(quantize_money(tot_base)), "base_currency": base_currency}

    elif report_key == "payment_methods_movement":
        columns = [
            {"key": "payment_method", "label": "وسيلة الدفع"},
            {"key": "vouchers_count", "label": "عدد السندات"},
            {"key": "total_amount_base", "label": f"إجمالي الصرف ({base_currency})"},
        ]
        stmt = select(PaymentVoucher).where(PaymentVoucher.status == "issued")
        if prog_ids:
            stmt = stmt.where(PaymentVoucher.program_id.in_(prog_ids))
        if date_from:
            stmt = stmt.where(PaymentVoucher.issue_date >= date_from)
        if date_to:
            stmt = stmt.where(PaymentVoucher.issue_date <= date_to)
        buckets: dict[str, dict[str, Any]] = {}
        grand_total = ZERO
        for v in db.scalars(stmt).all():
            m = v.payment_method
            if m not in buckets:
                buckets[m] = {"count": 0, "sum": ZERO}
            buckets[m]["count"] += 1
            buckets[m]["sum"] += quantize_money(v.amount_base)
            grand_total += quantize_money(v.amount_base)
        for m, b in buckets.items():
            rows.append(
                {
                    "payment_method": PAYMENT_METHOD_AR.get(m, m),
                    "vouchers_count": b["count"],
                    "total_amount_base": str(quantize_money(b["sum"])),
                }
            )
        totals = {"grand_total_base": str(quantize_money(grand_total)), "base_currency": base_currency}

    elif report_key == "team_role_cost":
        columns = [
            {"key": "job_role", "label": "الدور الوظيفي"},
            {"key": "members_count", "label": "عدد المشاركات"},
            {"key": "approved_entitlements_base", "label": f"إجمالي المستحقات ({base_currency})"},
            {"key": "paid_base", "label": f"إجمالي المدفوع ({base_currency})"},
            {"key": "remaining_base", "label": f"المتبقي ({base_currency})"},
        ]
        stmt = select(Entitlement).where(Entitlement.status != "cancelled")
        if prog_ids:
            stmt = stmt.where(Entitlement.program_id.in_(prog_ids))
        ptms = {
            ptm.id: ptm
            for ptm in db.scalars(select(ProgramTeamMember).options(selectinload(ProgramTeamMember.job_role))).all()
        }
        agg_roles: dict[str, dict[str, Any]] = {}
        for ent in db.scalars(stmt).all():
            ptm = ptms.get(ent.program_team_member_id)
            rname = ptm.job_role.name_ar if ptm and ptm.job_role else "أدوار أخرى"
            if rname not in agg_roles:
                agg_roles[rname] = {"count": 0, "net": ZERO, "paid": ZERO, "rem": ZERO}
            agg_roles[rname]["count"] += 1
            agg_roles[rname]["net"] += quantize_money(ent.net_amount_base)
            agg_roles[rname]["paid"] += quantize_money(ent.paid_amount_base)
            agg_roles[rname]["rem"] += quantize_money(ent.remaining_amount_base)
        for rname, d in agg_roles.items():
            rows.append(
                {
                    "job_role": rname,
                    "members_count": d["count"],
                    "approved_entitlements_base": str(quantize_money(d["net"])),
                    "paid_base": str(quantize_money(d["paid"])),
                    "remaining_base": str(quantize_money(d["rem"])),
                }
            )
        totals = {"roles_count": len(rows), "base_currency": base_currency}

    return {
        "report_key": report_key,
        "title_ar": title,
        "company_ar": "شركة العقاد للإنتاج الإعلامي والفني",
        "company_en": "AL AKKAD MEDIA & ARTISTIC PRODUCTION",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "base_currency": base_currency,
        "filters": {
            "program_id": program_id,
            "program_name": prog_map[program_id].name if program_id and program_id in prog_map else "جميع البرامج",
            "date_from": str(date_from) if date_from else None,
            "date_to": str(date_to) if date_to else None,
        },
        "columns": columns,
        "rows": rows,
        "totals": totals,
    }


def export_report_csv(report_data: dict[str, Any]) -> bytes:
    buf = StringIO()
    cols = report_data["columns"]
    writer = csv.writer(buf)
    writer.writerow([c["label"] for c in cols])
    for row in report_data["rows"]:
        writer.writerow([row.get(c["key"], "") for c in cols])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_report_excel(report_data: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "التقرير"
    ws.views.sheetView[0].rightToLeft = True

    navy_fill = PatternFill(start_color="071D49", end_color="071D49", fill_type="solid")
    royal_fill = PatternFill(start_color="0755B8", end_color="0755B8", fill_type="solid")
    bg_fill = PatternFill(start_color="F3F6FA", end_color="F3F6FA", fill_type="solid")
    gold_fill = PatternFill(start_color="FFF6D6", end_color="FFF6D6", fill_type="solid")
    thin = Side(border_style="thin", color="D4DFEC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    cols = report_data["columns"]
    col_count = max(len(cols), 1)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_count)
    c1 = ws.cell(row=1, column=1, value=f"{report_data['company_ar']} — {report_data['title_ar']}")
    c1.font = Font(name="Arial", size=14, bold=True, color="FFFFFF")
    c1.fill = navy_fill
    c1.alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_count)
    meta = f"البرنامج: {report_data['filters']['program_name']} | تاريخ الإصدار: {report_data['generated_at']}"
    c2 = ws.cell(row=2, column=1, value=meta)
    c2.font = Font(name="Arial", size=10, color="26364B")
    c2.fill = gold_fill
    c2.alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[2].height = 22

    # Header row
    for idx, col in enumerate(cols, start=1):
        cell = ws.cell(row=4, column=idx, value=col["label"])
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = royal_fill
        cell.alignment = Alignment(horizontal="right", vertical="center")
        cell.border = border
    ws.row_dimensions[4].height = 24

    for r_idx, row in enumerate(report_data["rows"], start=5):
        for c_idx, col in enumerate(cols, start=1):
            val = row.get(col["key"], "")
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = Font(name="Arial", size=10, color="26364B")
            if r_idx % 2 == 0:
                cell.fill = bg_fill
            cell.alignment = Alignment(horizontal="right", vertical="center")
            cell.border = border

    # Auto column width
    for c_idx in range(1, col_count + 1):
        letter = ws.cell(row=4, column=c_idx).column_letter
        ws.column_dimensions[letter].width = 20

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def export_report_pdf(report_data: dict[str, Any]) -> bytes:
    reg_font, bold_font = ensure_arabic_fonts()
    buf = BytesIO()
    page_size = landscape(A4) if len(report_data["columns"]) > 6 else A4
    doc = SimpleDocTemplate(
        buf,
        pagesize=page_size,
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
    )

    s_title = ParagraphStyle("t", fontName=bold_font, fontSize=13, textColor=colors.white, alignment=2, leading=18)
    s_sub = ParagraphStyle("s", fontName=reg_font, fontSize=9, textColor=COLOR_GOLD, alignment=2, leading=13)
    s_th = ParagraphStyle("th", fontName=bold_font, fontSize=8, textColor=colors.white, alignment=2, leading=11)
    s_td = ParagraphStyle("td", fontName=reg_font, fontSize=7.8, textColor=COLOR_INK, alignment=2, leading=11)
    s_foot = ParagraphStyle("f", fontName=reg_font, fontSize=8, textColor=colors.grey, alignment=1, leading=11)

    elements = []
    usable_w = page_size[0] - 24 * mm

    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=22 * mm, height=22 * mm) if logo_path else Paragraph("", s_td)
    header_info = [
        Paragraph(ar(report_data["company_ar"]), s_title),
        Paragraph(ar(report_data["title_ar"]), s_sub),
        Paragraph(
            ar(f"البرنامج: {report_data['filters']['program_name']}  |  تاريخ الإصدار: {report_data['generated_at']}"),
            s_sub,
        ),
    ]
    hdr = Table([[logo_cell, header_info]], colWidths=[28 * mm, usable_w - 28 * mm])
    hdr.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -1), 2.5, COLOR_GOLD),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    elements.append(hdr)
    elements.append(Spacer(1, 6 * mm))

    # Reverse columns visually for RTL table layout
    cols = list(reversed(report_data["columns"]))
    if cols:
        col_w = usable_w / len(cols)
        table_data = [[Paragraph(ar(c["label"]), s_th) for c in cols]]
        for row in report_data["rows"]:
            table_data.append([Paragraph(ar(str(row.get(c["key"], "—"))), s_td) for c in cols])
        if not report_data["rows"]:
            table_data.append([Paragraph(ar("لا توجد بيانات مطابقة للفلاتر المحددة"), s_td)] + [""] * (len(cols) - 1))

        tbl = Table(table_data, colWidths=[col_w] * len(cols), repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), COLOR_ROYAL),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D2DCE8")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(tbl)

    if report_data.get("totals"):
        elements.append(Spacer(1, 5 * mm))
        tot_pairs = "  |  ".join(f"{k}: {v}" for k, v in report_data["totals"].items())
        elements.append(Paragraph(ar(f"ملخص الإجماليات: {tot_pairs}"), s_td))

    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph(ar("العقاد – النظام المحاسبي | AL AKKAD ACCOUNTING SYSTEM — تقرير رسمي"), s_foot))

    def _on_page(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(reg_font, 8)
        canvas.setFillColor(colors.grey)
        canvas.drawCentredString(page_size[0] / 2, 7 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(elements, onFirstPage=_on_page, onLaterPages=_on_page)
    return buf.getvalue()
