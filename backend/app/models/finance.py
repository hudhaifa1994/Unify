from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utcnow


PAYMENT_METHODS = ("cash", "bank_transfer", "check", "electronic_wallet", "other")


class Beneficiary(Base):
    """Unified beneficiary directory (vendors, crew, custodians) for Beneficiary Account Statement."""
    __tablename__ = "beneficiaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    beneficiary_type: Mapped[str] = mapped_column(String(32), default="individual", nullable=False)  # team_member, vendor, custodian, individual
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    bank_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PaymentVoucher(Base):
    """Unified payment voucher linked directly to the financial transaction that generated it."""
    __tablename__ = "payment_vouchers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    voucher_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), nullable=False, index=True)
    budget_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("budget_items.id", ondelete="SET NULL"), nullable=True, index=True)
    beneficiary_id: Mapped[Optional[int]] = mapped_column(ForeignKey("beneficiaries.id", ondelete="SET NULL"), nullable=True, index=True)
    beneficiary_name: Mapped[str] = mapped_column(String(200), nullable=False)

    voucher_type: Mapped[str] = mapped_column(String(32), nullable=False)  # expense, entitlement_payment, advance_disbursement
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    payment_method: Mapped[str] = mapped_column(String(32), default="cash", nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="issued", nullable=False, index=True)  # issued, reversed
    reversal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reversed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reversed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Expense(Base):
    """
    Canonical Expense ledger.
    - source_type = 'direct' | 'entitlement_payment' | 'advance_settlement'
    - Unique (source_type, source_ref_id) prevents double-counting of any payment or advance settlement.
    - Approved/disbursed expenses are NEVER hard-deleted; they are reversed via status='reversed'.
    """
    __tablename__ = "expenses"
    __table_args__ = (
        UniqueConstraint("source_type", "source_ref_id", name="uq_expense_source_ref"),
        Index("ix_expenses_program_status_date", "program_id", "status", "expense_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), nullable=False, index=True)
    budget_item_id: Mapped[int] = mapped_column(ForeignKey("budget_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    beneficiary_id: Mapped[Optional[int]] = mapped_column(ForeignKey("beneficiaries.id", ondelete="SET NULL"), nullable=True, index=True)
    vendor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vendors.id", ondelete="SET NULL"), nullable=True, index=True)
    receiver_name: Mapped[str] = mapped_column(String(200), nullable=False)

    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_method: Mapped[str] = mapped_column(String(32), default="cash", nullable=False)
    voucher_number: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True, index=True)
    voucher_id: Mapped[Optional[int]] = mapped_column(ForeignKey("payment_vouchers.id", ondelete="SET NULL"), nullable=True, index=True)
    episode_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    shooting_day: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    source_type: Mapped[str] = mapped_column(String(32), default="direct", nullable=False)  # direct, entitlement_payment, advance_settlement
    source_ref_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # payment.id or advance_settlement.id
    advance_id: Mapped[Optional[int]] = mapped_column(ForeignKey("advances.id", ondelete="SET NULL"), nullable=True, index=True)

    status: Mapped[str] = mapped_column(String(32), default="pending_approval", nullable=False, index=True)
    # draft, pending_approval, approved, disbursed, rejected, reversed
    budget_override_approved: Mapped[bool] = mapped_column(default=False, nullable=False)
    budget_override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reversal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reversed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reversed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    disbursed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    disbursed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    external_legacy_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True, index=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    voucher: Mapped[Optional["PaymentVoucher"]] = relationship("PaymentVoucher")


class Payment(Base):
    """
    Actual payment disbursement against a Team Member's Entitlement (partial or full).
    Created atomically together with a PaymentVoucher and an Expense (source_type='entitlement_payment').
    """
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entitlement_id: Mapped[int] = mapped_column(ForeignKey("entitlements.id", ondelete="RESTRICT"), nullable=False, index=True)
    installment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("entitlement_installments.id", ondelete="SET NULL"), nullable=True, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), nullable=False, index=True)
    team_member_id: Mapped[int] = mapped_column(ForeignKey("team_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("payment_vouchers.id", ondelete="RESTRICT"), nullable=False, index=True)

    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_method: Mapped[str] = mapped_column(String(32), default="bank_transfer", nullable=False)
    reference_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False, index=True)  # completed, reversed
    reversal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reversed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reversed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    executed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    voucher: Mapped["PaymentVoucher"] = relationship("PaymentVoucher")


class Advance(Base):
    """
    Custody / Cash Advance.
    ACCOUNTING RULE: Disbursing an advance is NOT an actual expense; it is a custody balance.
    Actual expenses are ONLY created via AdvanceSettlement(settlement_type='expense').
    """
    __tablename__ = "advances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advance_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), nullable=False, index=True)
    budget_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("budget_items.id", ondelete="SET NULL"), nullable=True, index=True)
    beneficiary_id: Mapped[Optional[int]] = mapped_column(ForeignKey("beneficiaries.id", ondelete="SET NULL"), nullable=True, index=True)
    beneficiary_name: Mapped[str] = mapped_column(String(200), nullable=False)

    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    settled_expense_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    returned_cash_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    remaining_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    remaining_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    advance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    due_settlement_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    voucher_id: Mapped[Optional[int]] = mapped_column(ForeignKey("payment_vouchers.id", ondelete="SET NULL"), nullable=True)

    status: Mapped[str] = mapped_column(String(32), default="new", nullable=False, index=True)
    # new, pending_approval, approved, disbursed, settling, partially_settled, fully_settled, cancelled
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    disbursed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    disbursed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    external_legacy_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True, index=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    settlements: Mapped[list["AdvanceSettlement"]] = relationship(
        "AdvanceSettlement", back_populates="advance", cascade="all, delete-orphan"
    )


class AdvanceSettlement(Base):
    """Records either verified expenses spent from an advance OR leftover cash returned to treasury."""
    __tablename__ = "advance_settlements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advance_id: Mapped[int] = mapped_column(ForeignKey("advances.id", ondelete="CASCADE"), nullable=False, index=True)
    settlement_type: Mapped[str] = mapped_column(String(32), nullable=False)  # expense, cash_return
    budget_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("budget_items.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    settlement_date: Mapped[date] = mapped_column(Date, nullable=False)
    receipt_number: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_expense_id: Mapped[Optional[int]] = mapped_column(ForeignKey("expenses.id", ondelete="SET NULL"), nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    advance: Mapped["Advance"] = relationship("Advance", back_populates="settlements")
