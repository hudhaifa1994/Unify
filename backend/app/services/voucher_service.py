from datetime import date, datetime
from decimal import Decimal
import hashlib
import hmac
from io import BytesIO
from pathlib import Path
from typing import Optional

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import utcnow
from app.models.auth import User
from app.models.finance import Beneficiary, PaymentVoucher
from app.models.program import BudgetItem, Program

# Official Al Akkad Palette (Section 4.2)
COLOR_NAVY = colors.HexColor("#071D49")
COLOR_ROYAL = colors.HexColor("#0755B8")
COLOR_SKY = colors.HexColor("#6DAFFF")
COLOR_GOLD = colors.HexColor("#FFC21A")
COLOR_ORANGE = colors.HexColor("#FF7900")
COLOR_BG = colors.HexColor("#F3F6FA")
COLOR_INK = colors.HexColor("#26364B")

_FONTS_REGISTERED = False


def ensure_arabic_fonts() -> tuple[str, str]:
    global _FONTS_REGISTERED
    if not _FONTS_REGISTERED:
        fonts_dir = Path(settings.FONTS_DIR)
        reg_path = fonts_dir / "DejaVuSans.ttf"
        bold_path = fonts_dir / "DejaVuSans-Bold.ttf"
        if not reg_path.exists():
            reg_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
            bold_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        if reg_path.exists():
            pdfmetrics.registerFont(TTFont("AkkadAr", str(reg_path)))
            pdfmetrics.registerFont(TTFont("AkkadArBold", str(bold_path if bold_path.exists() else reg_path)))
            _FONTS_REGISTERED = True
    return ("AkkadAr", "AkkadArBold") if _FONTS_REGISTERED else ("Helvetica", "Helvetica-Bold")


def ar(text: Optional[str]) -> str:
    """Shape and apply BiDi to Arabic text for crisp ReportLab PDF output."""
    if not text:
        return ""
    s = str(text)
    reshaped = arabic_reshaper.reshape(s)
    return get_display(reshaped)


def get_official_logo_path() -> Optional[Path]:
    p = Path(settings.BRANDING_DIR) / "logo_report_256.png"
    if p.exists():
        return p
    orig = Path(settings.BRANDING_DIR) / "logo_original.png"
    return orig if orig.exists() else None


def get_or_create_beneficiary(
    db: Session,
    name: str,
    beneficiary_type: str = "individual",
    phone: Optional[str] = None,
) -> Beneficiary:
    clean_name = name.strip()
    existing = db.scalar(select(Beneficiary).where(Beneficiary.name == clean_name))
    if existing:
        return existing
    b = Beneficiary(name=clean_name, beneficiary_type=beneficiary_type, phone=phone)
    db.add(b)
    db.flush()
    return b


def generate_voucher_number(db: Session, prefix: str = "AKD-PV") -> str:
    year = date.today().year
    count = db.scalar(select(func.count(PaymentVoucher.id))) or 0
    seq = count + 1
    while True:
        candidate = f"{prefix}-{year}-{seq:05d}"
        exists = db.scalar(select(PaymentVoucher.id).where(PaymentVoucher.voucher_number == candidate))
        if not exists:
            return candidate
        seq += 1


def compute_voucher_signature(voucher: PaymentVoucher) -> str:
    """Deterministic HMAC-SHA256 verification code printed in the official QR code."""
    msg = f"{voucher.voucher_number}|{Decimal(voucher.amount):.2f}|{voucher.currency_code}|{voucher.issue_date}|{voucher.program_id}"
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()[:16].upper()


def verify_voucher_signature(voucher: PaymentVoucher, sig: Optional[str]) -> bool:
    if not sig:
        return False
    expected = compute_voucher_signature(voucher)
    return hmac.compare_digest(expected, sig.strip().upper())


def build_qr_drawing(payload: str, size_mm: float = 24.0) -> Drawing:
    widget = qr.QrCodeWidget(payload)
    bounds = widget.getBounds()
    w = bounds[2] - bounds[0]
    h = bounds[3] - bounds[1]
    sz = size_mm * mm
    d = Drawing(sz, sz, transform=[sz / w, 0, 0, sz / h, 0, 0])
    d.add(widget)
    return d


def create_payment_voucher(
    db: Session,
    *,
    program_id: int,
    budget_item_id: Optional[int],
    beneficiary_id: Optional[int],
    beneficiary_name: str,
    voucher_type: str,
    amount: Decimal,
    currency_code: str,
    exchange_rate_used: Decimal,
    rate_date: date,
    amount_base: Decimal,
    payment_method: str,
    purpose: str,
    issue_date: Optional[date] = None,
    voucher_number: Optional[str] = None,
    approved_by_id: Optional[int] = None,
    created_by_id: Optional[int] = None,
    treasury_account_id: Optional[int] = None,
) -> PaymentVoucher:
    v_num = voucher_number.strip() if voucher_number and voucher_number.strip() else generate_voucher_number(db)
    voucher = PaymentVoucher(
        voucher_number=v_num,
        issue_date=issue_date or date.today(),
        program_id=program_id,
        budget_item_id=budget_item_id,
        beneficiary_id=beneficiary_id,
        beneficiary_name=beneficiary_name,
        voucher_type=voucher_type,
        amount=amount,
        currency_code=currency_code,
        exchange_rate_used=exchange_rate_used,
        rate_date=rate_date,
        amount_base=amount_base,
        payment_method=payment_method,
        purpose=purpose,
        status="issued",
        approved_by_id=approved_by_id,
        approved_at=utcnow() if approved_by_id else None,
        created_by_id=created_by_id,
    )
    db.add(voucher)
    db.flush()

    # Automatically post treasury outflow against cashbox/bank ledger
    from app.services.treasury_service import record_treasury_movement

    record_treasury_movement(
        db,
        account_id=treasury_account_id,
        payment_method=payment_method,
        tx_date=voucher.issue_date,
        direction="outflow",
        amount=amount,
        currency_code=currency_code,
        source_type="voucher_disbursement",
        source_ref_id=voucher.id,
        program_id=program_id,
        description=f"صرف السند {voucher.voucher_number} — {beneficiary_name}: {purpose}",
        created_by_id=created_by_id,
    )
    return voucher


PAYMENT_METHOD_AR = {
    "cash": "نقداً",
    "bank_transfer": "تحويل بنكي",
    "check": "شيك",
    "electronic_wallet": "محفظة إلكترونية",
    "other": "أخرى",
}

VOUCHER_TYPE_AR = {
    "expense": "سند صرف مصروفات",
    "entitlement_payment": "سند صرف مستحقات فريق عمل",
    "advance_disbursement": "سند صرف سلفة / عهدة مالية",
}

VOUCHER_STATUS_AR = {
    "issued": "صادر ومعتمد",
    "reversed": "معكوس / ملغى محاسبياً",
}


def render_voucher_pdf(db: Session, voucher: PaymentVoucher) -> bytes:
    """Generate official Al Akkad Payment Voucher PDF with untouched official logo & brand palette."""
    reg_font, bold_font = ensure_arabic_fonts()
    program = db.get(Program, voucher.program_id)
    budget_item = db.get(BudgetItem, voucher.budget_item_id) if voucher.budget_item_id else None
    creator = db.get(User, voucher.created_by_id) if voucher.created_by_id else None
    approver = db.get(User, voucher.approved_by_id) if voucher.approved_by_id else None

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
    )

    style_title = ParagraphStyle("title", fontName=bold_font, fontSize=15, textColor=colors.white, alignment=2, leading=20)
    style_sub = ParagraphStyle("sub", fontName=reg_font, fontSize=9.5, textColor=COLOR_GOLD, alignment=2, leading=14)
    style_label = ParagraphStyle("lbl", fontName=bold_font, fontSize=9.5, textColor=COLOR_NAVY, alignment=2, leading=14)
    style_val = ParagraphStyle("val", fontName=reg_font, fontSize=9.5, textColor=COLOR_INK, alignment=2, leading=14)
    style_foot = ParagraphStyle("foot", fontName=reg_font, fontSize=8, textColor=colors.grey, alignment=1, leading=12)

    elements = []

    # Branded Header Bar with Untouched Official Logo
    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=26 * mm, height=26 * mm) if logo_path else Paragraph("", style_val)
    header_text = [
        Paragraph(ar("شركة العقاد للإنتاج الإعلامي والفني"), style_title),
        Paragraph("AL AKKAD MEDIA & ARTISTIC PRODUCTION — ACCOUNTING SYSTEM", style_sub),
        Paragraph(ar(VOUCHER_TYPE_AR.get(voucher.voucher_type, "سند صرف رسمي")), style_sub),
    ]
    hdr_table = Table([[logo_cell, header_text]], colWidths=[32 * mm, 146 * mm])
    hdr_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LINEBELOW", (0, 0), (-1, -1), 3, COLOR_GOLD),
            ]
        )
    )
    elements.append(hdr_table)
    elements.append(Spacer(1, 8 * mm))

    item_name = (
        (budget_item.custom_name_ar or (budget_item.category.name_ar if budget_item.category else "—"))
        if budget_item
        else "—"
    )

    rows = [
        [Paragraph(voucher.voucher_number, style_val), Paragraph(ar("رقم السند"), style_label)],
        [Paragraph(str(voucher.issue_date), style_val), Paragraph(ar("تاريخ الإصدار"), style_label)],
        [Paragraph(ar(VOUCHER_STATUS_AR.get(voucher.status, voucher.status)), style_val), Paragraph(ar("حالة السند"), style_label)],
        [Paragraph(ar(program.name if program else "—"), style_val), Paragraph(ar("البرنامج / المشروع"), style_label)],
        [Paragraph(ar(item_name), style_val), Paragraph(ar("بند الميزانية"), style_label)],
        [Paragraph(ar(voucher.beneficiary_name), style_val), Paragraph(ar("المستفيد / المستلم"), style_label)],
        [
            Paragraph(f"{voucher.amount:,.2f} {voucher.currency_code}", style_label),
            Paragraph(ar("المبلغ المصروف"), style_label),
        ],
        [
            Paragraph(f"{voucher.amount_base:,.2f} (سعر الصرف: {voucher.exchange_rate_used})", style_val),
            Paragraph(ar("المعادل بالعملة الأساسية"), style_label),
        ],
        [
            Paragraph(ar(PAYMENT_METHOD_AR.get(voucher.payment_method, voucher.payment_method)), style_val),
            Paragraph(ar("وسيلة الدفع"), style_label),
        ],
        [Paragraph(ar(voucher.purpose), style_val), Paragraph(ar("البيان / سبب الصرف"), style_label)],
    ]
    if voucher.status == "reversed" and voucher.reversal_reason:
        rows.append([Paragraph(ar(voucher.reversal_reason), style_val), Paragraph(ar("سبب العكس المحاسبي"), style_label)])

    detail_table = Table(rows, colWidths=[122 * mm, 56 * mm])
    detail_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (1, 0), (1, -1), COLOR_BG),
                ("BACKGROUND", (0, 6), (-1, 6), colors.HexColor("#FFF8E1")),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#D7E1EC")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    elements.append(detail_table)
    elements.append(Spacer(1, 16 * mm))

    # Signature Block
    sig_table = Table(
        [
            [
                Paragraph(ar("توقيع المستلم"), style_label),
                Paragraph(ar("الاعتماد المالي"), style_label),
                Paragraph(ar("إعداد المحاسب"), style_label),
            ],
            [
                Paragraph(ar(voucher.beneficiary_name), style_val),
                Paragraph(ar(approver.full_name if approver else "—"), style_val),
                Paragraph(ar(creator.full_name if creator else "—"), style_val),
            ],
            [
                Paragraph("________________________", style_foot),
                Paragraph("________________________", style_foot),
                Paragraph("________________________", style_foot),
            ],
        ],
        colWidths=[59 * mm, 59 * mm, 60 * mm],
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(sig_table)
    elements.append(Spacer(1, 8 * mm))

    # Official Cryptographic QR Verification Strip
    sig = compute_voucher_signature(voucher)
    qr_payload = f"AKKAD-VERIFY|{voucher.voucher_number}|{voucher.amount:.2f}|{voucher.currency_code}|{voucher.issue_date}|SIG:{sig}"
    qr_box = build_qr_drawing(qr_payload, size_mm=24.0)
    qr_table = Table(
        [
            [
                qr_box,
                Paragraph(
                    f"{ar('رمز التحقق الرقمي الرسمي (QR Verification)')}<br/>"
                    f"{ar(f'رقم السند: {voucher.voucher_number} — التوقيع الرقمي: {sig}')}<br/>"
                    f"{ar('رابط التحقق:')} /api/v1/vouchers/verify/{voucher.voucher_number}?sig={sig}",
                    style_val,
                ),
            ]
        ],
        colWidths=[30 * mm, 148 * mm],
    )
    qr_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG),
                ("BOX", (0, 0), (-1, -1), 0.8, COLOR_ROYAL),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(qr_table)
    elements.append(Spacer(1, 6 * mm))
    elements.append(
        Paragraph(
            ar(f"صدر آلياً من نظام العقاد المحاسبي بتاريخ {datetime.now().strftime('%Y-%m-%d %H:%M')} — مستند رسمي مرتبط بالحركة المالية وموثّق برمز تحقق QR"),
            style_foot,
        )
    )

    doc.build(elements)
    return buf.getvalue()


def render_advance_settlement_pdf(db: Session, adv) -> bytes:
    """Render an official Al Akkad Advance Settlement Report PDF with untouched official logo."""
    font_reg, font_bold = ensure_arabic_fonts()
    prog = db.get(Program, adv.program_id)

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"تقرير تسوية سلفة {adv.advance_number}",
    )

    style_title = ParagraphStyle("AdvTitle", fontName=font_bold, fontSize=14, alignment=2, textColor=COLOR_NAVY, leading=20)
    style_sub = ParagraphStyle("AdvSub", fontName=font_reg, fontSize=9.5, alignment=2, textColor=COLOR_ROYAL, leading=14)
    style_label = ParagraphStyle("AdvLbl", fontName=font_bold, fontSize=9.5, alignment=2, textColor=COLOR_NAVY, leading=14)
    style_val = ParagraphStyle("AdvVal", fontName=font_reg, fontSize=9.5, alignment=2, textColor=COLOR_INK, leading=14)
    style_th = ParagraphStyle("AdvTh", fontName=font_bold, fontSize=8.5, alignment=1, textColor=colors.white, leading=12)
    style_td = ParagraphStyle("AdvTd", fontName=font_reg, fontSize=8.5, alignment=1, textColor=COLOR_INK, leading=12)
    style_foot = ParagraphStyle("AdvFoot", fontName=font_reg, fontSize=8, alignment=1, textColor=colors.HexColor("#5B6B80"))

    elements = []
    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=24 * mm, height=24 * mm) if logo_path else ""
    header_table = Table(
        [
            [
                logo_cell,
                [
                    Paragraph(ar("شركة العقاد للإنتاج الإعلامي والفني"), style_title),
                    Paragraph(ar("العقاد – النظام المحاسبي | تقرير تسوية سلفة / عهدة مالية"), style_sub),
                    Paragraph(f"Advance Settlement Report — {adv.advance_number}", style_sub),
                ],
            ]
        ],
        colWidths=[28 * mm, 150 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 2, COLOR_GOLD),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 7 * mm))

    summary_rows = [
        [Paragraph(adv.advance_number, style_val), Paragraph(ar("رقم السلفة"), style_label)],
        [Paragraph(ar(prog.name if prog else f"#{adv.program_id}"), style_val), Paragraph(ar("البرنامج / المشروع"), style_label)],
        [Paragraph(ar(adv.beneficiary_name), style_val), Paragraph(ar("المستفيد / حامل العهدة"), style_label)],
        [Paragraph(str(adv.advance_date), style_val), Paragraph(ar("تاريخ السلفة"), style_label)],
        [Paragraph(f"{adv.amount:,.2f} {adv.currency_code}", style_val), Paragraph(ar("إجمالي مبلغ السلفة"), style_label)],
        [Paragraph(f"{adv.settled_expense_amount:,.2f} {adv.currency_code}", style_val), Paragraph(ar("إجمالي المصروف المسوّى بفواتير"), style_label)],
        [Paragraph(f"{adv.returned_cash_amount:,.2f} {adv.currency_code}", style_val), Paragraph(ar("إجمالي المرتجع النقدي للصندوق"), style_label)],
        [Paragraph(f"{adv.remaining_amount:,.2f} {adv.currency_code}", style_label), Paragraph(ar("المتبقي غير المسوّى"), style_label)],
        [Paragraph(ar(adv.purpose), style_val), Paragraph(ar("الغرض من السلفة"), style_label)],
    ]
    sum_table = Table(summary_rows, colWidths=[122 * mm, 56 * mm])
    sum_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (1, 0), (1, -1), COLOR_BG),
                ("BACKGROUND", (0, 7), (-1, 7), colors.HexColor("#FFF8E1")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D7E1EC")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(sum_table)
    elements.append(Spacer(1, 8 * mm))

    # Settlements breakdown table
    headers = [ar("البيان"), ar("رقم الإيصال"), ar("المبلغ"), ar("النوع"), ar("التاريخ")]
    t_rows = [[Paragraph(h, style_th) for h in headers]]
    for s in adv.settlements:
        st_label = "مصروف فعلي بفاتورة" if s.settlement_type == "expense" else "إرجاع نقدي للصندوق"
        t_rows.append(
            [
                Paragraph(ar(s.description), style_td),
                Paragraph(str(s.receipt_number or "—"), style_td),
                Paragraph(f"{s.amount:,.2f} {adv.currency_code}", style_td),
                Paragraph(ar(st_label), style_td),
                Paragraph(str(s.settlement_date), style_td),
            ]
        )
    if len(t_rows) == 1:
        t_rows.append([Paragraph(ar("لا توجد تسويات مسجلة بعد"), style_td)] + [Paragraph("—", style_td)] * 4)

    settle_tbl = Table(t_rows, colWidths=[66 * mm, 26 * mm, 30 * mm, 32 * mm, 24 * mm], repeatRows=1)
    settle_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7E1EC")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(settle_tbl)
    elements.append(Spacer(1, 14 * mm))
    elements.append(
        Paragraph(
            ar(f"صدر من نظام العقاد المحاسبي بتاريخ {datetime.now().strftime('%Y-%m-%d %H:%M')} — تقرير تسوية عهدة معتمد"),
            style_foot,
        )
    )
    doc.build(elements)
    return buf.getvalue()


def render_member_statement_pdf(statement_data: dict) -> bytes:
    """Render official Unified Cross-Program Team Member Financial Statement PDF."""
    font_reg, font_bold = ensure_arabic_fonts()
    member = statement_data["member"]
    summary = statement_data["summary_base"]

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"كشف مستحقات {member['full_name']}",
    )
    style_title = ParagraphStyle("MTitle", fontName=font_bold, fontSize=14, alignment=2, textColor=COLOR_NAVY, leading=20)
    style_sub = ParagraphStyle("MSub", fontName=font_reg, fontSize=9.5, alignment=2, textColor=COLOR_ROYAL, leading=14)
    style_th = ParagraphStyle("MTh", fontName=font_bold, fontSize=8.5, alignment=1, textColor=colors.white, leading=12)
    style_td = ParagraphStyle("MTd", fontName=font_reg, fontSize=8.5, alignment=1, textColor=COLOR_INK, leading=12)
    style_foot = ParagraphStyle("MFoot", fontName=font_reg, fontSize=8, alignment=1, textColor=colors.HexColor("#5B6B80"))

    elements = []
    logo_path = get_official_logo_path()
    logo_cell = RLImage(str(logo_path), width=24 * mm, height=24 * mm) if logo_path else ""
    header_table = Table(
        [
            [
                logo_cell,
                [
                    Paragraph(ar("شركة العقاد للإنتاج الإعلامي والفني"), style_title),
                    Paragraph(ar(f"الكشف المالي الموحّد لعضو الفريق: {member['full_name']} ({member['internal_code']})"), style_sub),
                    Paragraph(
                        ar(
                            f"إجمالي المستحقات: {summary['total_entitlements_base']} | "
                            f"المدفوع: {summary['total_paid_base']} | المتبقي: {summary['total_remaining_base']}"
                        ),
                        style_sub,
                    ),
                ],
            ]
        ],
        colWidths=[28 * mm, 154 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 2, COLOR_GOLD),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 7 * mm))

    headers = [ar("الحالة"), ar("المتبقي"), ar("المدفوع"), ar("الصافي"), ar("الدور"), ar("البرنامج")]
    rows = [[Paragraph(h, style_th) for h in headers]]
    for ent in statement_data.get("entitlements", []):
        rows.append(
            [
                Paragraph(ar(ent["status"]), style_td),
                Paragraph(f"{ent['remaining_amount']} {ent['currency_code']}", style_td),
                Paragraph(f"{ent['paid_amount']} {ent['currency_code']}", style_td),
                Paragraph(f"{ent['net_amount']} {ent['currency_code']}", style_td),
                Paragraph(ar(ent["job_role_name"]), style_td),
                Paragraph(ar(ent["program_name"]), style_td),
            ]
        )
    tbl = Table(rows, colWidths=[24 * mm, 28 * mm, 28 * mm, 28 * mm, 30 * mm, 44 * mm], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D7E1EC")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tbl)
    elements.append(Spacer(1, 12 * mm))
    elements.append(
        Paragraph(
            ar(f"صدر آلياً من نظام العقاد المحاسبي بتاريخ {datetime.now().strftime('%Y-%m-%d %H:%M')}"),
            style_foot,
        )
    )
    doc.build(elements)
    return buf.getvalue()

