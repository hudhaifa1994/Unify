from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.models.auth import User
from app.models.finance import Expense, Payment, PaymentVoucher
from app.models.program import BudgetItem, Program
from app.schemas.all_schemas import ReasonRequest
from app.services.entitlement_service import reverse_entitlement_payment
from app.services.expense_service import reverse_expense
from app.services.voucher_service import compute_voucher_signature, render_voucher_pdf, verify_voucher_signature

router = APIRouter(prefix="/vouchers", tags=["سندات الصرف | Payment Vouchers"])


def _serialize_voucher(db: Session, v: PaymentVoucher) -> dict:
    prog = db.get(Program, v.program_id)
    item = (
        db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == v.budget_item_id))
        if v.budget_item_id
        else None
    )
    return {
        "id": v.id,
        "voucher_number": v.voucher_number,
        "issue_date": str(v.issue_date),
        "program_id": v.program_id,
        "program_name": prog.name if prog else f"#{v.program_id}",
        "budget_item_id": v.budget_item_id,
        "budget_item_name": (item.custom_name_ar or (item.category.name_ar if item.category else None)) if item else None,
        "beneficiary_name": v.beneficiary_name,
        "voucher_type": v.voucher_type,
        "amount": str(v.amount),
        "currency_code": v.currency_code,
        "exchange_rate_used": str(v.exchange_rate_used),
        "amount_base": str(v.amount_base),
        "payment_method": v.payment_method,
        "purpose": v.purpose,
        "status": v.status,
        "reversal_reason": v.reversal_reason,
        "verification_signature": compute_voucher_signature(v),
        "created_at": v.created_at.isoformat(),
    }


@router.get("/verify/{voucher_number}")
def verify_voucher_qr(
    voucher_number: str,
    sig: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Official QR Code authenticity verification endpoint for printed Payment Vouchers."""
    v = db.scalar(select(PaymentVoucher).where(PaymentVoucher.voucher_number == voucher_number.strip()))
    if not v:
        return {
            "found": False,
            "authentic": False,
            "voucher_number": voucher_number,
            "message": "رقم السند غير مسجل في نظام العقاد المحاسبي.",
        }
    sig_ok = verify_voucher_signature(v, sig) if sig else False
    prog = db.get(Program, v.program_id)
    return {
        "found": True,
        "authentic": sig_ok,
        "signature_checked": sig is not None,
        "voucher_number": v.voucher_number,
        "status": v.status,
        "issue_date": str(v.issue_date),
        "program_name": prog.name if prog else f"#{v.program_id}",
        "beneficiary_name": v.beneficiary_name,
        "amount": str(v.amount),
        "currency_code": v.currency_code,
        "payment_method": v.payment_method,
        "reversal_reason": v.reversal_reason,
        "message": (
            "سند صرف رسمي صحيح ومعتمد في نظام العقاد المحاسبي."
            if (sig_ok and v.status == "issued")
            else (
                "تنبيه: هذا السند صحيح التوقيع لكنه معكوس / ملغى محاسبياً."
                if (sig_ok and v.status == "reversed")
                else "التوقيع الرقمي (QR Signature) غير مطابق أو مفقود."
            )
        ),
    }


@router.get("")
def list_vouchers(
    program_id: Optional[int] = Query(default=None),
    voucher_type: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("vouchers.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(PaymentVoucher).order_by(PaymentVoucher.issue_date.desc(), PaymentVoucher.id.desc())
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(PaymentVoucher.program_id.in_(allowed))
    if program_id is not None:
        stmt = stmt.where(PaymentVoucher.program_id == program_id)
    if voucher_type:
        stmt = stmt.where(PaymentVoucher.voucher_type == voucher_type)
    if status:
        stmt = stmt.where(PaymentVoucher.status == status)
    if search:
        stmt = stmt.where(
            PaymentVoucher.voucher_number.ilike(f"%{search}%")
            | PaymentVoucher.beneficiary_name.ilike(f"%{search}%")
            | PaymentVoucher.purpose.ilike(f"%{search}%")
        )
    return [_serialize_voucher(db, v) for v in db.scalars(stmt).all()]


@router.get("/{voucher_id}")
def get_voucher(
    voucher_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.get(PaymentVoucher, voucher_id)
    if not v:
        raise HTTPException(status_code=404, detail="سند الصرف غير موجود.")
    assert_permission(db, user, "vouchers.view", program_id=v.program_id)
    return _serialize_voucher(db, v)


@router.get("/{voucher_id}/pdf")
def download_voucher_pdf(
    voucher_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.get(PaymentVoucher, voucher_id)
    if not v:
        raise HTTPException(status_code=404, detail="سند الصرف غير موجود.")
    assert_permission(db, user, "vouchers.view", program_id=v.program_id)
    pdf_bytes = render_voucher_pdf(db, v)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{v.voucher_number}.pdf"'},
    )


@router.post("/{voucher_id}/reverse")
def reverse_voucher_endpoint(
    voucher_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reverse a voucher AND its linked underlying transaction atomically (Scenario 8)."""
    v = db.get(PaymentVoucher, voucher_id)
    if not v:
        raise HTTPException(status_code=404, detail="سند الصرف غير موجود.")
    assert_permission(db, user, "vouchers.reverse", program_id=v.program_id)
    if v.status == "reversed":
        raise HTTPException(status_code=409, detail="تم عكس سند الصرف مسبقاً.")

    if v.voucher_type == "entitlement_payment":
        pay = db.scalar(select(Payment).options(selectinload(Payment.voucher)).where(Payment.voucher_id == v.id))
        if pay:
            reverse_entitlement_payment(db, pay, user, reason=payload.reason)
    elif v.voucher_type == "expense":
        exp = db.scalar(select(Expense).options(selectinload(Expense.voucher)).where(Expense.voucher_id == v.id))
        if exp:
            reverse_expense(db, exp, user, reason=payload.reason)
    else:
        raise HTTPException(
            status_code=400,
            detail="سند صرف السلفة لا يُعكس مباشرة؛ يرجى تسوية السلفة أو استردادها نقداً من وحدة السلف.",
        )

    db.commit()
    db.refresh(v)
    return _serialize_voucher(db, v)
