from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.finance import Advance, AdvanceSettlement, Expense, Payment
from app.models.program import Program
from app.models.team import Contract, Entitlement, EntitlementInstallment, JobRole, ProgramTeamMember, TeamMember
from app.models.treasury import ProgramRevenue, TreasuryAccount, TreasuryTransaction
from app.services.accounting import compute_program_financials
from app.services.currency_service import get_base_currency, quantize_money as q2
from app.services.voucher_service import (
    COLOR_BG,
    COLOR_GOLD,
    COLOR_INK,
    COLOR_NAVY,
    COLOR_ROYAL,
    ar,
    build_qr_drawing,
    ensure_arabic_fonts,
    get_official_logo_path,
)

ZERO = Decimal("0.00")

CHART_OF_ACCOUNTS: dict[str, tuple[str, str]] = {
    "1110": ("الصندوق النقدي والخزائن", "asset"),
    "1120": ("الحسابات البنكية", "asset"),
    "1210": ("السلف والعهد تحت التسوية", "asset"),
    "2110": ("مستحقات فريق العمل الدائنة", "liability"),
    "3100": ("الأرصدة الافتتاحية والتمويل التشغيلي", "equity"),
    "4100": ("إيرادات البرامج والرعايات", "revenue"),
    "5100": ("تكاليف الإنتاج والمصروفات التشغيلية", "expense"),
    "5200": ("أجور ومستحقات فريق العمل", "expense"),
}

COMPENSATION_TYPE_AR = {
    "per_episode": "بالحلقة",
    "flat_fee": "مبلغ مقطوع",
    "daily": "أجر يومي",
    "monthly": "راتب شهري",
    "per_task": "بالمهمة / التسليم",
}


# ==============================================================================
# 1. PER-EPISODE & SHOOTING-DAY COSTING ANALYTICS
# ==============================================================================
def compute_episode_costing(db: Session, program: Program) -> dict:
    fin = compute_program_financials(db, program)
    episodes_count = max(1, int(program.episodes_count or 1))
    planned_per_ep = q2(Decimal(fin["approved_budget"]) / Decimal(episodes_count))

    exps = list(
        db.scalars(
            select(Expense)
            .where(Expense.program_id == program.id, Expense.status == "disbursed")
            .order_by(Expense.expense_date.asc(), Expense.id.asc())
        ).all()
    )

    by_ep: dict[int, dict] = {}
    by_day: dict[int, dict] = {}
    unassigned_total = ZERO
    unassigned_count = 0

    for e in exps:
        amt = q2(e.amount)
        if e.episode_number is not None:
            bucket = by_ep.setdefault(
                e.episode_number,
                {"episode_number": e.episode_number, "actual_cost": ZERO, "expenses_count": 0},
            )
            bucket["actual_cost"] = q2(bucket["actual_cost"] + amt)
            bucket["expenses_count"] += 1
        else:
            unassigned_total = q2(unassigned_total + amt)
            unassigned_count += 1

        if e.shooting_day is not None:
            dbucket = by_day.setdefault(
                e.shooting_day,
                {"shooting_day": e.shooting_day, "actual_cost": ZERO, "expenses_count": 0},
            )
            dbucket["actual_cost"] = q2(dbucket["actual_cost"] + amt)
            dbucket["expenses_count"] += 1

    episodes_rows = []
    for ep_no in sorted(by_ep.keys()):
        row = by_ep[ep_no]
        variance = q2(planned_per_ep - row["actual_cost"])
        episodes_rows.append(
            {
                "episode_number": ep_no,
                "planned_budget": str(planned_per_ep),
                "actual_cost": str(row["actual_cost"]),
                "variance": str(variance),
                "over_budget": row["actual_cost"] > planned_per_ep,
                "expenses_count": row["expenses_count"],
            }
        )

    shooting_days_rows = [
        {
            "shooting_day": d_no,
            "actual_cost": str(by_day[d_no]["actual_cost"]),
            "expenses_count": by_day[d_no]["expenses_count"],
        }
        for d_no in sorted(by_day.keys())
    ]

    return {
        "program_id": program.id,
        "program_name": program.name,
        "currency_code": program.currency_code,
        "episodes_count": episodes_count,
        "approved_budget": str(fin["approved_budget"]),
        "planned_budget_per_episode": str(planned_per_ep),
        "total_actual_spent": str(fin["actual_spent"]),
        "unassigned_cost": str(unassigned_total),
        "unassigned_count": unassigned_count,
        "episodes": episodes_rows,
        "shooting_days": shooting_days_rows,
    }


# ==============================================================================
# 2. AUTOMATIC OFFICIAL TEAM CONTRACT PDF GENERATOR
# ==============================================================================
def render_team_contract_pdf(db: Session, assignment: ProgramTeamMember) -> bytes:
    """Render an official Arabic RTL Production Crew Contract PDF with Al Akkad Logo & QR Strip."""
    reg_font, bold_font = ensure_arabic_fonts()
    program = db.get(Program, assignment.program_id)
    member = db.get(TeamMember, assignment.team_member_id)
    role = db.get(JobRole, assignment.job_role_id) if assignment.job_role_id else None
    contract = db.scalar(select(Contract).where(Contract.program_team_member_id == assignment.id))
    entitlement = db.scalar(select(Entitlement).where(Entitlement.program_team_member_id == assignment.id))
    installments = (
        list(
            db.scalars(
                select(EntitlementInstallment)
                .where(EntitlementInstallment.entitlement_id == entitlement.id)
                .order_by(EntitlementInstallment.sequence_no.asc())
            ).all()
        )
        if entitlement
        else []
    )

    contract_code = f"AKD-CNT-{contract.id:05d}" if contract else f"AKD-CNT-{assignment.id:05d}"

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Contract {contract_code}",
    )

    s_title = ParagraphStyle("ct", fontName=bold_font, fontSize=14, textColor=colors.white, alignment=2, leading=19)
    s_sub = ParagraphStyle("cs", fontName=reg_font, fontSize=9.5, textColor=COLOR_GOLD, alignment=2, leading=14)
    s_head = ParagraphStyle("ch", fontName=bold_font, fontSize=10, textColor=COLOR_NAVY, alignment=2, leading=15)
    s_body = ParagraphStyle("cb", fontName=reg_font, fontSize=9.2, textColor=COLOR_INK, alignment=2, leading=15)
    s_tbl_h = ParagraphStyle("cth", fontName=bold_font, fontSize=8.5, textColor=colors.white, alignment=1, leading=12)
    s_foot = ParagraphStyle("cf", fontName=reg_font, fontSize=8, textColor=colors.grey, alignment=1, leading=12)

    story = []
    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=24 * mm, height=24 * mm) if logo_path else Paragraph("", s_body)
    hdr = Table(
        [
            [
                logo_cell,
                [
                    Paragraph(ar("شركة العقاد للإنتاج الإعلامي والفني"), s_title),
                    Paragraph("AL AKKAD MEDIA & ARTISTIC PRODUCTION", s_sub),
                    Paragraph(ar(f"عقد تعاون وعمل إنتاجي فني — رقم {contract_code}"), s_sub),
                ],
            ]
        ],
        colWidths=[30 * mm, 148 * mm],
    )
    hdr.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("LINEBELOW", (0, 0), (-1, -1), 3, COLOR_GOLD),
            ]
        )
    )
    story.append(hdr)
    story.append(Spacer(1, 6 * mm))

    comp_label = COMPENSATION_TYPE_AR.get(contract.contract_type if contract else "flat_fee", "مبلغ متفق عليه")
    gross_str = f"{Decimal(entitlement.gross_amount):,.2f} {entitlement.currency_code}" if entitlement else "—"
    net_str = f"{Decimal(entitlement.net_amount):,.2f} {entitlement.currency_code}" if entitlement else "—"

    story.append(
        Paragraph(
            ar(
                f"إنه في يوم {date.today()} تم الاتفاق والتعاقد بين كل من: الطرف الأول (شركة العقاد للإنتاج الإعلامي والفني) "
                f"والطرف الثاني ({member.full_name if member else '—'}) للعمل ضمن فريق إنتاج برنامج «{program.name if program else '—'}» "
                f"وفق البنود والشروط الموضحة أدناه:"
            ),
            s_body,
        )
    )
    story.append(Spacer(1, 4 * mm))

    summary_rows = [
        [Paragraph(ar(contract_code), s_body), Paragraph(ar("رقم العقد"), s_head)],
        [Paragraph(ar(program.name if program else "—"), s_body), Paragraph(ar("البرنامج / المشروع الإنتاجي"), s_head)],
        [Paragraph(ar(member.full_name if member else "—"), s_body), Paragraph(ar("الطرف الثاني (عضو الفريق)"), s_head)],
        [Paragraph(ar(member.phone or "—" if member else "—"), s_body), Paragraph(ar("رقم الهاتف"), s_head)],
        [Paragraph(ar(role.name_ar if role else "—"), s_body), Paragraph(ar("الدور الوظيفي المعتمد"), s_head)],
        [Paragraph(ar(comp_label), s_body), Paragraph(ar("نظام الاحتساب والتعاقد"), s_head)],
        [Paragraph(ar(gross_str), s_body), Paragraph(ar("القيمة الإجمالية المتفق عليها"), s_head)],
        [Paragraph(ar(net_str), s_head), Paragraph(ar("صافي الاستحقاق المالي"), s_head)],
        [Paragraph(ar(str(contract.start_date) if (contract and contract.start_date) else str(date.today())), s_body), Paragraph(ar("تاريخ بداية التكليف"), s_head)],
    ]
    tbl = Table(summary_rows, colWidths=[122 * mm, 56 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (1, 0), (1, -1), COLOR_BG),
                ("BACKGROUND", (0, 7), (-1, 7), colors.HexColor("#FFF8E1")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 5 * mm))

    if installments:
        story.append(Paragraph(ar("جدول الدفعات المتفق عليه:"), s_head))
        story.append(Spacer(1, 2 * mm))
        inst_rows = [
            [
                Paragraph(ar("الحالة"), s_tbl_h),
                Paragraph(ar("المبلغ"), s_tbl_h),
                Paragraph(ar("تاريخ الاستحقاق"), s_tbl_h),
                Paragraph(ar("الدفعة"), s_tbl_h),
            ]
        ]
        for ins in installments:
            inst_rows.append(
                [
                    Paragraph(ar(ins.status), s_body),
                    Paragraph(f"{Decimal(ins.amount):,.2f} {entitlement.currency_code if entitlement else ''}", s_body),
                    Paragraph(str(ins.due_date or "—"), s_body),
                    Paragraph(ar(f"الدفعة #{ins.sequence_no}"), s_body),
                ]
            )
        inst_tbl = Table(inst_rows, colWidths=[40 * mm, 52 * mm, 46 * mm, 40 * mm])
        inst_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(inst_tbl)
        story.append(Spacer(1, 5 * mm))

    story.append(Paragraph(ar("الأحكام العامة:"), s_head))
    story.append(
        Paragraph(
            ar(
                "1. يلتزم الطرف الثاني بأداء مهامه الفنية والإنتاجية وفق الجدول الزمني المعتمد من إدارة الإنتاج. "
                "2. تُصرف جميع المستحقات بسندات صرف رسمية معتمدة من الإدارة المالية لشركة العقاد. "
                "3. تخضع كافة الحقوق الفكرية والفنية للعمل المنتج لملكية شركة العقاد للإنتاج الإعلامي والفني."
            ),
            s_body,
        )
    )
    story.append(Spacer(1, 8 * mm))

    sig_tbl = Table(
        [
            [Paragraph(ar("توقيع الطرف الثاني (عضو الفريق)"), s_head), Paragraph(ar("توقيع الطرف الأول (شركة العقاد)"), s_head)],
            [Paragraph(ar(member.full_name if member else "—"), s_body), Paragraph(ar("المدير العام / مدير الإنتاج"), s_body)],
            [Paragraph("__________________________", s_foot), Paragraph("__________________________", s_foot)],
        ],
        colWidths=[89 * mm, 89 * mm],
    )
    sig_tbl.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 6)]))
    story.append(sig_tbl)
    story.append(Spacer(1, 6 * mm))

    qr_box = build_qr_drawing(f"AKKAD-CONTRACT|{contract_code}|PROG:{assignment.program_id}|MEMBER:{assignment.team_member_id}", size_mm=20.0)
    qr_tbl = Table(
        [[qr_box, Paragraph(ar(f"عقد رسمي صادر آلياً من نظام العقاد المحاسبي — {contract_code} — بتاريخ {datetime.now().strftime('%Y-%m-%d %H:%M')}"), s_body)]],
        colWidths=[24 * mm, 154 * mm],
    )
    qr_tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), COLOR_BG), ("BOX", (0, 0), (-1, -1), 0.6, COLOR_ROYAL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(qr_tbl)

    doc.build(story)
    return buf.getvalue()


# ==============================================================================
# 3. DOUBLE-ENTRY GENERAL LEDGER & TRIAL BALANCE (ميزان المراجعة)
# ==============================================================================
def compute_general_ledger_and_trial_balance(db: Session) -> dict:
    """
    Synthesize mathematically balanced Double-Entry Journal Entries & Trial Balance
    strictly from canonical tables (Total Debits == Total Credits verified to the penny).
    """
    base_cur = get_base_currency(db)
    entries: list[dict] = []
    balances: dict[str, dict[str, Decimal]] = {
        code: {"debit": ZERO, "credit": ZERO} for code in CHART_OF_ACCOUNTS
    }

    def post(entry_date: str, ref: str, desc: str, debit_acc: str, credit_acc: str, amount_base: Decimal):
        amt = q2(amount_base)
        if amt <= ZERO:
            return
        balances[debit_acc]["debit"] = q2(balances[debit_acc]["debit"] + amt)
        balances[credit_acc]["credit"] = q2(balances[credit_acc]["credit"] + amt)
        entries.append(
            {
                "entry_no": len(entries) + 1,
                "date": entry_date,
                "ref": ref,
                "description": desc,
                "debit_account": debit_acc,
                "debit_account_name": CHART_OF_ACCOUNTS[debit_acc][0],
                "credit_account": credit_acc,
                "credit_account_name": CHART_OF_ACCOUNTS[credit_acc][0],
                "amount_base": str(amt),
            }
        )

    def _cash_or_bank(method: str) -> str:
        return "1110" if method == "cash" else "1120"

    # 1. Opening Treasury Balances
    for acc in db.scalars(select(TreasuryAccount).where(TreasuryAccount.is_active.is_(True)).order_by(TreasuryAccount.id.asc())).all():
        ob = q2(acc.opening_balance)
        if ob > ZERO:
            gl_acc = "1110" if acc.account_type == "cashbox" else "1120"
            post(str(acc.created_at.date()), acc.code, f"الرصيد الافتتاحي: {acc.name_ar}", gl_acc, "3100", ob)

    # 2. Manual Treasury Deposits / Withdrawals / Transfers
    for tx in db.scalars(
        select(TreasuryTransaction)
        .where(TreasuryTransaction.source_type.in_(["manual_deposit", "manual_withdrawal", "transfer"]))
        .order_by(TreasuryTransaction.tx_date.asc(), TreasuryTransaction.id.asc())
    ).all():
        acc = db.get(TreasuryAccount, tx.account_id)
        gl_acc = "1110" if (acc and acc.account_type == "cashbox") else "1120"
        if tx.source_type == "manual_deposit":
            post(str(tx.tx_date), f"TR-{tx.id}", tx.description, gl_acc, "3100", Decimal(tx.amount_base))
        elif tx.source_type == "manual_withdrawal":
            post(str(tx.tx_date), f"TR-{tx.id}", tx.description, "3100", gl_acc, Decimal(tx.amount_base))

    # 3. Direct Disbursed Expenses & Advance Settlement Expenses
    for e in db.scalars(
        select(Expense)
        .where(Expense.status == "disbursed", Expense.source_type.in_(["direct", "advance_settlement"]))
        .order_by(Expense.expense_date.asc(), Expense.id.asc())
    ).all():
        credit = _cash_or_bank(e.payment_method) if e.source_type == "direct" else "1210"
        post(str(e.expense_date), e.voucher_number or f"EXP-{e.id}", e.description, "5100", credit, Decimal(e.amount_base))

    # 4. Approved / Paid Entitlements (Accrual: DR 5200 Wages / CR 2110 Crew Payables)
    for ent in db.scalars(
        select(Entitlement)
        .where(Entitlement.status.in_(["approved", "partially_paid", "paid", "overdue"]))
        .order_by(Entitlement.id.asc())
    ).all():
        post(str(ent.created_at.date()), ent.code, f"استحقاق أجر فريق عمل ({ent.code})", "5200", "2110", Decimal(ent.net_amount_base))

    # 5. Completed Entitlement Payments (Settlement: DR 2110 Crew Payables / CR Cash/Bank)
    for pay in db.scalars(
        select(Payment).where(Payment.status == "completed").order_by(Payment.payment_date.asc(), Payment.id.asc())
    ).all():
        post(
            str(pay.payment_date),
            f"PAY-{pay.id}",
            pay.notes or f"صرف دفعة مستحق #{pay.entitlement_id}",
            "2110",
            _cash_or_bank(pay.payment_method),
            Decimal(pay.amount_base),
        )

    # 6. Disbursed Advances (DR 1210 Advances Receivable / CR Cash/Bank) & Cash Returns
    for adv in db.scalars(
        select(Advance)
        .where(Advance.status.in_(["disbursed", "settling", "partially_settled", "fully_settled"]))
        .order_by(Advance.advance_date.asc(), Advance.id.asc())
    ).all():
        post(str(adv.advance_date), adv.advance_number, f"صرف سلفة/عهدة: {adv.beneficiary_name}", "1210", "1110", Decimal(adv.amount_base))

    for st in db.scalars(
        select(AdvanceSettlement)
        .where(AdvanceSettlement.settlement_type == "cash_return")
        .order_by(AdvanceSettlement.settlement_date.asc(), AdvanceSettlement.id.asc())
    ).all():
        post(str(st.settlement_date), f"RET-{st.id}", f"إرجاع نقدي من عهدة: {st.description}", "1110", "1210", Decimal(st.amount_base))

    # 7. Collected Program Revenues (DR Cash/Bank / CR 4100 Revenues)
    for rev in db.scalars(
        select(ProgramRevenue).where(ProgramRevenue.status == "received").order_by(ProgramRevenue.received_date.asc(), ProgramRevenue.id.asc())
    ).all():
        acc = db.get(TreasuryAccount, rev.treasury_account_id) if rev.treasury_account_id else None
        gl_acc = "1110" if (acc and acc.account_type == "cashbox") else "1120"
        post(
            str(rev.received_date or rev.expected_date),
            rev.contract_ref or f"REV-{rev.id}",
            f"تحصيل إيراد برنامج: {rev.client_name}",
            gl_acc,
            "4100",
            Decimal(rev.amount_base),
        )

    tb_rows = []
    tot_dr = ZERO
    tot_cr = ZERO
    tot_net_dr = ZERO
    tot_net_cr = ZERO

    for code, (name_ar, acc_type) in CHART_OF_ACCOUNTS.items():
        dr = balances[code]["debit"]
        cr = balances[code]["credit"]
        net = q2(dr - cr)
        net_dr = net if net > ZERO else ZERO
        net_cr = q2(-net) if net < ZERO else ZERO
        tot_dr = q2(tot_dr + dr)
        tot_cr = q2(tot_cr + cr)
        tot_net_dr = q2(tot_net_dr + net_dr)
        tot_net_cr = q2(tot_net_cr + net_cr)
        tb_rows.append(
            {
                "account_code": code,
                "account_name_ar": name_ar,
                "account_type": acc_type,
                "total_debit": str(dr),
                "total_credit": str(cr),
                "net_debit": str(net_dr),
                "net_credit": str(net_cr),
            }
        )

    return {
        "base_currency": base_cur,
        "generated_at": datetime.now().isoformat(),
        "is_balanced": (tot_dr == tot_cr) and (tot_net_dr == tot_net_cr),
        "totals": {
            "total_debit": str(tot_dr),
            "total_credit": str(tot_cr),
            "total_net_debit": str(tot_net_dr),
            "total_net_credit": str(tot_net_cr),
        },
        "trial_balance": tb_rows,
        "journal_entries": list(reversed(entries))[:300],
        "journal_entries_count": len(entries),
    }


def render_trial_balance_pdf(db: Session) -> bytes:
    """Render Official Arabic RTL Trial Balance PDF with Al Akkad untouched logo."""
    reg_font, bold_font = ensure_arabic_fonts()
    tb = compute_general_ledger_and_trial_balance(db)
    cur = tb["base_currency"]

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=14 * mm, leftMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    s_t = ParagraphStyle("tbt", fontName=bold_font, fontSize=14, textColor=COLOR_NAVY, alignment=1, leading=19)
    s_s = ParagraphStyle("tbs", fontName=reg_font, fontSize=9, textColor=COLOR_ROYAL, alignment=1, leading=13)
    s_h = ParagraphStyle("tbh", fontName=bold_font, fontSize=8.5, textColor=colors.white, alignment=1, leading=12)
    s_c = ParagraphStyle("tbc", fontName=reg_font, fontSize=8.5, textColor=COLOR_INK, alignment=2, leading=12)

    story = []
    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=22 * mm, height=22 * mm) if logo_path else Paragraph("", s_c)
    hdr = Table(
        [[Paragraph(f"{ar('ميزان المراجعة العام')}<br/>GENERAL TRIAL BALANCE", s_t), Paragraph(f"{ar('شركة العقاد للإنتاج الإعلامي والفني')}<br/>{ar(f'العملة الأساسية: {cur}')}", s_s), logo_cell]],
        colWidths=[66 * mm, 88 * mm, 26 * mm],
    )
    hdr.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 2, COLOR_GOLD), ("BOTTOMPADDING", (0, 0), (-1, 0), 6)]))
    story.append(hdr)
    story.append(Spacer(1, 6 * mm))

    rows = [
        [
            Paragraph(ar("رصيد دائن"), s_h),
            Paragraph(ar("رصيد مدين"), s_h),
            Paragraph(ar("حركة دائنة"), s_h),
            Paragraph(ar("حركة مدينة"), s_h),
            Paragraph(ar("اسم الحساب"), s_h),
            Paragraph(ar("الرمز"), s_h),
        ]
    ]
    for r in tb["trial_balance"]:
        rows.append(
            [
                Paragraph(f"{Decimal(r['net_credit']):,.2f}", s_c),
                Paragraph(f"{Decimal(r['net_debit']):,.2f}", s_c),
                Paragraph(f"{Decimal(r['total_credit']):,.2f}", s_c),
                Paragraph(f"{Decimal(r['total_debit']):,.2f}", s_c),
                Paragraph(ar(r["account_name_ar"]), s_c),
                Paragraph(r["account_code"], s_c),
            ]
        )
    rows.append(
        [
            Paragraph(f"{Decimal(tb['totals']['total_net_credit']):,.2f}", s_h),
            Paragraph(f"{Decimal(tb['totals']['total_net_debit']):,.2f}", s_h),
            Paragraph(f"{Decimal(tb['totals']['total_credit']):,.2f}", s_h),
            Paragraph(f"{Decimal(tb['totals']['total_debit']):,.2f}", s_h),
            Paragraph(ar("الإجمالي (متوازن ✓)" if tb["is_balanced"] else "الإجمالي"), s_h),
            Paragraph("TOTAL", s_h),
        ]
    )

    tbl = Table(rows, colWidths=[28 * mm, 28 * mm, 28 * mm, 28 * mm, 52 * mm, 16 * mm], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
                ("BACKGROUND", (0, -1), (-1, -1), COLOR_ROYAL),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, COLOR_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)
    doc.build(story)
    return buf.getvalue()
