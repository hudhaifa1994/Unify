from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import utcnow


class TreasuryAccount(Base):
    """
    Cashboxes and Bank Accounts (الخزائن النقدية والحسابات البنكية).
    Current balance = opening_balance + sum(inflow) - sum(outflow).
    """
    __tablename__ = "treasury_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name_ar: Mapped[str] = mapped_column(String(180), nullable=False)
    account_type: Mapped[str] = mapped_column(String(24), default="cashbox", nullable=False)  # cashbox | bank
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    bank_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    iban: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TreasuryTransaction(Base):
    """
    Immutable Cash/Bank Ledger Movements linked to PaymentVouchers, Advance Cash Returns,
    Program Revenues, or direct Treasury Deposits/Withdrawals/Transfers.
    """
    __tablename__ = "treasury_transactions"
    __table_args__ = (
        Index("ix_treasury_tx_account_date", "account_id", "tx_date"),
        Index("ix_treasury_tx_source", "source_type", "source_ref_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("treasury_accounts.id", ondelete="RESTRICT"), nullable=False, index=True)
    tx_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # inflow | outflow
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # manual_deposit | manual_withdrawal | transfer | voucher_disbursement | voucher_reversal | advance_cash_return | program_revenue
    source_ref_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    program_id: Mapped[Optional[int]] = mapped_column(ForeignKey("programs.id", ondelete="SET NULL"), nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Vendor(Base):
    """
    Unified Vendors & Production Suppliers Directory (شركات التأجير والموردون والاستوديوهات).
    """
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), default="general", nullable=False)
    # cameras | lighting | studio | catering | transport | post_production | general
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    tax_number: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    bank_account_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProgramRevenue(Base):
    """
    Program Broadcast Sales, Sponsorships & Production Revenues (إيرادات ورعايات البرامج)
    enabling automatic Program Profit & Loss (P&L) analysis.
    """
    __tablename__ = "program_revenues"
    __table_args__ = (Index("ix_program_revenues_program_status", "program_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), nullable=False, index=True)
    revenue_type: Mapped[str] = mapped_column(String(32), default="broadcast_sale", nullable=False)
    # broadcast_sale | sponsorship | grant | licensing | other
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    contract_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    expected_date: Mapped[date] = mapped_column(Date, nullable=False)
    received_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="expected", nullable=False, index=True)
    # expected | received | cancelled
    treasury_account_id: Mapped[Optional[int]] = mapped_column(ForeignKey("treasury_accounts.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FiscalPeriodLock(Base):
    """
    Fiscal Period Locking (إقفال الفترات المالية).
    Blocks financial postings, payments, settlements, and reversals dated within a locked range.
    """
    __tablename__ = "fiscal_period_locks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    period_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    locked_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    locked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ApprovalRule(Base):
    """
    Multi-Level Tiered Approval Matrix (مصفوفة الاعتمادات متعددة المستويات حسب المبلغ).
    """
    __tablename__ = "approval_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(32), default="expense", nullable=False, index=True)
    step_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    min_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    max_amount_base: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    required_role_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProgramDebt(Base):
    """Per-program debt/payable obligation (supplier credit, rental debt, crew obligation, etc.)."""
    __tablename__ = "program_debts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    budget_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("budget_items.id", ondelete="SET NULL"), nullable=True, index=True)
    vendor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vendors.id", ondelete="SET NULL"), nullable=True, index=True)
    creditor_name: Mapped[str] = mapped_column(String(200), nullable=False)
    debt_type: Mapped[str] = mapped_column(String(32), default="supplier", nullable=False)  # supplier, equipment, location, crew, other
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    remaining_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    debt_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)  # open, partially_paid, paid, cancelled
    description: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
