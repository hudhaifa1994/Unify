from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Optional

from fastapi import HTTPException, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.finance import Expense
from app.models.program import Program
from app.models.treasury import (
    ApprovalRule,
    FiscalPeriodLock,
    ProgramRevenue,
    TreasuryAccount,
    TreasuryTransaction,
    Vendor,
)
from app.services.accounting import compute_program_financials
from app.services.currency_service import convert_to_base, get_base_currency, quantize_money as q2
from app.services.voucher_service import (
    COLOR_BG,
    COLOR_GOLD,
    COLOR_INK,
    COLOR_NAVY,
    COLOR_ROYAL,
    ar,
    ensure_arabic_fonts,
    get_official_logo_path,
)


def assert_date_not_locked(db: Session, target_date: date) -> None:
    """Enforce fiscal period locks server-side before any financial posting or reversal."""
    lock = db.scalar(
        select(FiscalPeriodLock).where(
            FiscalPeriodLock.is_locked.is_(True),
            FiscalPeriodLock.start_date <= target_date,
            FiscalPeriodLock.end_date >= target_date,
        )
    )
    if lock:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"التاريخ {target_date} يقع ضمن فترة مالية مقفلة ({lock.period_name}: {lock.start_date} إلى {lock.end_date}). لا يمكن تسجيل أو تعديل أو عكس حركات مالية فيها.",
        )


def get_required_approval_rules(db: Session, entity_type: str, amount_base: Decimal) -> list[ApprovalRule]:
    """Return ordered approval steps applicable to the given entity_type and base amount."""
    rules = list(
        db.scalars(
            select(ApprovalRule)
            .where(
                ApprovalRule.entity_type == entity_type,
                ApprovalRule.is_active.is_(True),
                ApprovalRule.min_amount_base <= amount_base,
            )
            .order_by(ApprovalRule.step_order.asc())
        ).all()
    )
    return [r for r in rules if r.max_amount_base is None or amount_base <= Decimal(r.max_amount_base)]


def user_has_role_code(user: User, role_code: str) -> bool:
    if user.is_superuser:
        return True
    return any(ur.role and ur.role.code == role_code for ur in user.user_roles)


def resolve_default_treasury_account(
    db: Session,
    payment_method: str,
    preferred_account_id: Optional[int] = None,
) -> Optional[TreasuryAccount]:
    if preferred_account_id:
        acc = db.get(TreasuryAccount, preferred_account_id)
        if acc and acc.is_active:
            return acc
    desired_type = "cashbox" if payment_method == "cash" else "bank"
    acc = db.scalar(
        select(TreasuryAccount)
        .where(
            TreasuryAccount.account_type == desired_type,
            TreasuryAccount.is_active.is_(True),
        )
        .order_by(TreasuryAccount.is_default.desc(), TreasuryAccount.id.asc())
    )
    if acc:
        return acc
    return db.scalar(
        select(TreasuryAccount)
        .where(TreasuryAccount.is_active.is_(True))
        .order_by(TreasuryAccount.is_default.desc(), TreasuryAccount.id.asc())
    )


def record_treasury_movement(
    db: Session,
    *,
    account_id: Optional[int],
    payment_method: str = "cash",
    tx_date: Optional[date] = None,
    direction: str,
    amount: Decimal,
    currency_code: str,
    source_type: str,
    source_ref_id: Optional[int] = None,
    program_id: Optional[int] = None,
    description: str,
    created_by_id: Optional[int] = None,
) -> Optional[TreasuryTransaction]:
    acc = resolve_default_treasury_account(db, payment_method, account_id)
    if not acc:
        return None
    d = tx_date or date.today()
    amt_base, rate, _ = convert_to_base(db, q2(amount), currency_code, on_date=d)
    tx = TreasuryTransaction(
        account_id=acc.id,
        tx_date=d,
        direction=direction,
        amount=q2(amount),
        currency_code=currency_code,
        exchange_rate_used=rate,
        amount_base=amt_base,
        source_type=source_type,
        source_ref_id=source_ref_id,
        program_id=program_id,
        description=description,
        created_by_id=created_by_id,
    )
    db.add(tx)
    db.flush()
    return tx


def compute_account_summary(db: Session, acc: TreasuryAccount) -> dict:
    inflow = db.scalar(
        select(func.coalesce(func.sum(TreasuryTransaction.amount), Decimal("0.00"))).where(
            TreasuryTransaction.account_id == acc.id,
            TreasuryTransaction.direction == "inflow",
        )
    ) or Decimal("0.00")
    outflow = db.scalar(
        select(func.coalesce(func.sum(TreasuryTransaction.amount), Decimal("0.00"))).where(
            TreasuryTransaction.account_id == acc.id,
            TreasuryTransaction.direction == "outflow",
        )
    ) or Decimal("0.00")
    opening = q2(acc.opening_balance)
    total_in = q2(inflow)
    total_out = q2(outflow)
    current = q2(opening + total_in - total_out)
    return {
        "id": acc.id,
        "code": acc.code,
        "name_ar": acc.name_ar,
        "account_type": acc.account_type,
        "currency_code": acc.currency_code,
        "bank_name": acc.bank_name,
        "iban": acc.iban,
        "opening_balance": str(opening),
        "total_inflow": str(total_in),
        "total_outflow": str(total_out),
        "current_balance": str(current),
        "is_default": acc.is_default,
        "is_active": acc.is_active,
        "notes": acc.notes,
    }


def compute_program_pnl(db: Session, program: Program) -> dict:
    fin = compute_program_financials(db, program)
    revs = list(
        db.scalars(
            select(ProgramRevenue).where(
                ProgramRevenue.program_id == program.id,
                ProgramRevenue.status != "cancelled",
            )
        ).all()
    )
    contracted_base = q2(sum((Decimal(r.amount_base) for r in revs), Decimal("0.00")))
    received_base = q2(sum((Decimal(r.amount_base) for r in revs if r.status == "received"), Decimal("0.00")))
    pending_base = q2(contracted_base - received_base)

    # Use exact historical-rate-snapshotted base amounts from the core accounting engine
    spent_base = q2(fin["actual_spent_base"])
    committed_base = q2(fin["committed_unpaid_base"])
    advances_base = q2(fin["outstanding_advances_base"])
    total_projected_cost = q2(spent_base + committed_base + advances_base)

    realized_net_profit = q2(received_base - spent_base)
    projected_net_profit = q2(contracted_base - total_projected_cost)
    margin_pct = (
        q2((projected_net_profit / contracted_base) * Decimal("100"))
        if contracted_base > Decimal("0.00")
        else Decimal("0.00")
    )

    return {
        "program_id": program.id,
        "program_code": program.code,
        "program_name": program.name,
        "status": program.status,
        "base_currency": get_base_currency(db),
        "contracted_revenue_base": str(contracted_base),
        "received_revenue_base": str(received_base),
        "pending_revenue_base": str(pending_base),
        "actual_spent_base": str(spent_base),
        "committed_unpaid_base": str(committed_base),
        "reserved_advances_base": str(advances_base),
        "total_projected_cost_base": str(total_projected_cost),
        "realized_net_profit_base": str(realized_net_profit),
        "projected_net_profit_base": str(projected_net_profit),
        "profit_margin_pct": str(margin_pct),
    }


def render_vendor_statement_pdf(db: Session, vendor: Vendor) -> bytes:
    """Official Arabic RTL PDF Statement for a Vendor across all programs."""
    reg_font, bold_font = ensure_arabic_fonts()
    base_cur = get_base_currency(db)
    exps = list(
        db.scalars(
            select(Expense)
            .where(
                Expense.vendor_id == vendor.id,
                Expense.status == "disbursed",
            )
            .order_by(Expense.expense_date.asc(), Expense.id.asc())
        ).all()
    )
    total_base = q2(sum((Decimal(e.amount_base) for e in exps), Decimal("0.00")))

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Vendor Statement {vendor.code}",
    )

    title_style = ParagraphStyle("vt", fontName=bold_font, fontSize=14, textColor=COLOR_NAVY, alignment=1, leading=20)
    sub_style = ParagraphStyle("vs", fontName=reg_font, fontSize=9.5, textColor=COLOR_ROYAL, alignment=1, leading=14)
    cell_style = ParagraphStyle("vc", fontName=reg_font, fontSize=8.5, textColor=COLOR_INK, alignment=2, leading=12)
    head_style = ParagraphStyle("vh", fontName=bold_font, fontSize=8.5, textColor=colors.white, alignment=1, leading=12)

    story = []
    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=22 * mm, height=22 * mm) if logo_path else Paragraph("", cell_style)
    header_tbl = Table(
        [
            [
                Paragraph(f"{ar('كشف حساب مورد رسمي')}<br/>VENDOR ACCOUNT STATEMENT", title_style),
                Paragraph(f"{ar('شركة العقاد للإنتاج الإعلامي والفني')}<br/>{ar('العقاد – النظام المحاسبي')}", sub_style),
                logo_cell,
            ]
        ],
        colWidths=[65 * mm, 88 * mm, 27 * mm],
    )
    header_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 2, COLOR_GOLD),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ]
        )
    )
    story.append(header_tbl)
    story.append(Spacer(1, 5 * mm))

    info_rows = [
        [Paragraph(ar(vendor.code), cell_style), Paragraph(ar("رمز المورد:"), cell_style), Paragraph(ar(vendor.name), cell_style), Paragraph(ar("اسم المورد:"), cell_style)],
        [Paragraph(ar(vendor.tax_number or "—"), cell_style), Paragraph(ar("الرقم الضريبي:"), cell_style), Paragraph(ar(vendor.phone or "—"), cell_style), Paragraph(ar("الهاتف:"), cell_style)],
        [Paragraph(ar(f"{total_base:,.2f} {base_cur}"), cell_style), Paragraph(ar("إجمالي المدفوع (عملة الأساس):"), cell_style), Paragraph(ar(str(len(exps))), cell_style), Paragraph(ar("عدد العمليات المصروفة:"), cell_style)],
    ]
    info_tbl = Table(info_rows, colWidths=[50 * mm, 40 * mm, 50 * mm, 40 * mm])
    info_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(info_tbl)
    story.append(Spacer(1, 6 * mm))

    table_rows = [
        [
            Paragraph(ar("رقم السند"), head_style),
            Paragraph(ar("المبلغ"), head_style),
            Paragraph(ar("البيان"), head_style),
            Paragraph(ar("البرنامج"), head_style),
            Paragraph(ar("التاريخ"), head_style),
        ]
    ]
    for e in exps:
        prog = db.get(Program, e.program_id)
        table_rows.append(
            [
                Paragraph(ar(e.voucher_number or "—"), cell_style),
                Paragraph(ar(f"{Decimal(e.amount):,.2f} {e.currency_code}"), cell_style),
                Paragraph(ar(e.description), cell_style),
                Paragraph(ar(prog.name if prog else "—"), cell_style),
                Paragraph(ar(str(e.expense_date)), cell_style),
            ]
        )
    if len(table_rows) == 1:
        table_rows.append([Paragraph(ar("لا توجد حركات مصروفة لهذا المورد بعد."), cell_style), "", "", "", ""])

    ledger_tbl = Table(table_rows, colWidths=[30 * mm, 32 * mm, 58 * mm, 36 * mm, 24 * mm], repeatRows=1)
    ledger_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(ledger_tbl)
    doc.build(story)
    return buf.getvalue()
