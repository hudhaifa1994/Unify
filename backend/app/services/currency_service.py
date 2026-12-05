from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.system import Currency, ExchangeRate

TWO_PLACES = Decimal("0.01")
SIX_PLACES = Decimal("0.000001")


def quantize_money(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def quantize_rate(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(SIX_PLACES, rounding=ROUND_HALF_UP)


def get_base_currency(db: Session) -> Currency:
    base = db.scalar(select(Currency).where(Currency.is_base == True))  # noqa: E712
    if not base:
        base = db.scalar(select(Currency).where(Currency.code == "SAR"))
    if not base:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="لم يتم تهيئة العملة الأساسية للنظام.",
        )
    return base


def resolve_exchange_rate(
    db: Session,
    from_currency_code: str,
    to_currency_code: Optional[str] = None,
    on_date: Optional[date] = None,
    explicit_rate: Optional[Decimal] = None,
) -> tuple[Decimal, date]:
    """
    Resolve exchange rate from `from_currency_code` -> `to_currency_code` (defaults to system base currency).
    Never mutates historical transactions when future exchange rates are added.
    """
    target_code = to_currency_code or get_base_currency(db).code
    effective = on_date or date.today()

    if from_currency_code == target_code:
        return Decimal("1.000000"), effective

    if explicit_rate is not None:
        rate = quantize_rate(explicit_rate)
        if rate <= Decimal("0"):
            raise HTTPException(status_code=400, detail="يجب أن يكون سعر الصرف أكبر من صفر.")
        return rate, effective

    direct = db.scalar(
        select(ExchangeRate)
        .where(
            ExchangeRate.from_currency_code == from_currency_code,
            ExchangeRate.to_currency_code == target_code,
            ExchangeRate.effective_date <= effective,
        )
        .order_by(desc(ExchangeRate.effective_date), desc(ExchangeRate.id))
    )
    if direct:
        return quantize_rate(direct.rate), direct.effective_date

    # Check latest available rate if date precedes earliest configured rate
    latest_direct = db.scalar(
        select(ExchangeRate)
        .where(
            ExchangeRate.from_currency_code == from_currency_code,
            ExchangeRate.to_currency_code == target_code,
        )
        .order_by(desc(ExchangeRate.effective_date), desc(ExchangeRate.id))
    )
    if latest_direct:
        return quantize_rate(latest_direct.rate), latest_direct.effective_date

    # Try inverse pair
    inverse = db.scalar(
        select(ExchangeRate)
        .where(
            ExchangeRate.from_currency_code == target_code,
            ExchangeRate.to_currency_code == from_currency_code,
        )
        .order_by(desc(ExchangeRate.effective_date), desc(ExchangeRate.id))
    )
    if inverse and inverse.rate > Decimal("0"):
        return quantize_rate(Decimal("1") / Decimal(inverse.rate)), inverse.effective_date

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"لا يوجد سعر صرف معرّف للتحويل من {from_currency_code} إلى {target_code}.",
    )


def convert_to_base(
    db: Session,
    amount: Decimal,
    currency_code: str,
    on_date: Optional[date] = None,
    explicit_rate: Optional[Decimal] = None,
) -> tuple[Decimal, Decimal, date]:
    """Returns (amount_base, exchange_rate_used, rate_date)."""
    amt = quantize_money(amount)
    rate, rate_date = resolve_exchange_rate(db, currency_code, on_date=on_date, explicit_rate=explicit_rate)
    amount_base = quantize_money(amt * rate)
    return amount_base, rate, rate_date
