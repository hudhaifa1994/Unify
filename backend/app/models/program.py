from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utcnow


PROGRAM_STATUSES = (
    "planning",
    "pending_approval",
    "approved",
    "in_progress",
    "on_hold",
    "completed",
    "archived",
)


class ExpenseCategory(Base):
    """Master catalog of budget items / expense categories (7 defaults + customizable)."""
    __tablename__ = "expense_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name_ar: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    is_wages: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    channel: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    episodes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expected_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    manager_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    manager_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="planning", nullable=False, index=True)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    budget_alert_threshold_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("85.00"), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    external_legacy_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    budget: Mapped[Optional["ProgramBudget"]] = relationship(
        "ProgramBudget", back_populates="program", uselist=False, cascade="all, delete-orphan"
    )


class ProgramBudget(Base):
    __tablename__ = "program_budgets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft, pending_approval, approved, locked
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    program: Mapped["Program"] = relationship("Program", back_populates="budget")
    items: Mapped[list["BudgetItem"]] = relationship(
        "BudgetItem", back_populates="program_budget", cascade="all, delete-orphan", order_by="BudgetItem.sort_order"
    )


class BudgetItem(Base):
    __tablename__ = "budget_items"
    __table_args__ = (
        UniqueConstraint("program_budget_id", "category_id", name="uq_budget_item_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    program_budget_id: Mapped[int] = mapped_column(ForeignKey("program_budgets.id", ondelete="CASCADE"), nullable=False, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("expense_categories.id"), nullable=False, index=True)
    custom_name_ar: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    approved_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    approved_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    program_budget: Mapped["ProgramBudget"] = relationship("ProgramBudget", back_populates="items")
    category: Mapped["ExpenseCategory"] = relationship("ExpenseCategory")


class BudgetRevisionLog(Base):
    __tablename__ = "budget_revision_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    budget_item_id: Mapped[int] = mapped_column(ForeignKey("budget_items.id", ondelete="CASCADE"), nullable=False, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    old_name: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    new_name: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    old_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    new_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
