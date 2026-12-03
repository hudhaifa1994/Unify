from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utcnow


CONTRACT_TYPES = (
    "fixed",         # مبلغ ثابت للبرنامج
    "per_episode",   # مبلغ لكل حلقة
    "daily",         # مبلغ يومي
    "monthly",       # راتب شهري
    "per_task",      # مبلغ لكل مهمة
    "installments",  # تعاقد بمبلغ إجمالي قابل للتجزئة إلى دفعات
)

ENTITLEMENT_STATUSES = (
    "unapproved",        # غير معتمد
    "pending_approval",  # بانتظار الاعتماد
    "approved",          # معتمد وغير مدفوع
    "partially_paid",    # مدفوع جزئياً
    "paid",              # مدفوع بالكامل
    "overdue",           # متأخر
    "cancelled",         # ملغى وفق إجراء موثق
)


class JobRole(Base):
    """Customizable production job roles (17 defaults + user-defined)."""
    __tablename__ = "job_roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name_ar: Mapped[str] = mapped_column(String(140), unique=True, nullable=False, index=True)
    name_en: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TeamMember(Base):
    """Unified central person profile — NEVER duplicated across programs."""
    __tablename__ = "team_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    internal_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    national_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    bank_account_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    default_job_role_id: Mapped[Optional[int]] = mapped_column(ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True)
    beneficiary_id: Mapped[Optional[int]] = mapped_column(ForeignKey("beneficiaries.id", ondelete="SET NULL"), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    default_job_role: Mapped[Optional["JobRole"]] = relationship("JobRole")
    participations: Mapped[list["ProgramTeamMember"]] = relationship("ProgramTeamMember", back_populates="team_member")


class ProgramTeamMember(Base):
    """A person's specific participation in a specific program."""
    __tablename__ = "program_team_members"
    __table_args__ = (
        UniqueConstraint("program_id", "team_member_id", "job_role_id", name="uq_program_member_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    team_member_id: Mapped[int] = mapped_column(ForeignKey("team_members.id", ondelete="CASCADE"), nullable=False, index=True)
    job_role_id: Mapped[int] = mapped_column(ForeignKey("job_roles.id"), nullable=False, index=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active, completed, suspended, terminated
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    team_member: Mapped["TeamMember"] = relationship("TeamMember", back_populates="participations")
    job_role: Mapped["JobRole"] = relationship("JobRole")
    contracts: Mapped[list["Contract"]] = relationship("Contract", back_populates="program_team_member", cascade="all, delete-orphan")


class Contract(Base):
    """Contract terms & automatic entitlement calculation formula for a program team member."""
    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    program_team_member_id: Mapped[int] = mapped_column(ForeignKey("program_team_members.id", ondelete="CASCADE"), nullable=False, index=True)
    contract_type: Mapped[str] = mapped_column(String(32), nullable=False)  # fixed, per_episode, daily, monthly, per_task, installments
    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    unit_rate: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("1.00"), nullable=False)
    calculated_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    agreed_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    manual_override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    agreed_total_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    program_team_member: Mapped["ProgramTeamMember"] = relationship("ProgramTeamMember", back_populates="contracts")
    entitlements: Mapped[list["Entitlement"]] = relationship("Entitlement", back_populates="contract", cascade="all, delete-orphan")


class Entitlement(Base):
    """
    Financial obligation owed to a team member for a program (linked to Wages budget item).
    ACCOUNTING RULE: Approved entitlement is a COMMITMENT, NOT an actual cash expense until paid!
    """
    __tablename__ = "entitlements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    budget_item_id: Mapped[int] = mapped_column(ForeignKey("budget_items.id"), nullable=False, index=True)
    team_member_id: Mapped[int] = mapped_column(ForeignKey("team_members.id"), nullable=False, index=True)
    program_team_member_id: Mapped[int] = mapped_column(ForeignKey("program_team_members.id", ondelete="CASCADE"), nullable=False, index=True)
    contract_id: Mapped[Optional[int]] = mapped_column(ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True, index=True)

    currency_code: Mapped[str] = mapped_column(String(10), ForeignKey("currencies.code"), default="SAR", nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    adjustments_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)  # negative = deduction, positive = bonus
    net_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)  # gross + adjustments
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    remaining_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)  # net - paid

    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1.000000"), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    net_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    paid_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    remaining_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    status: Mapped[str] = mapped_column(String(32), default="unapproved", nullable=False, index=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    last_payment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    contract: Mapped[Optional["Contract"]] = relationship("Contract", back_populates="entitlements")
    team_member: Mapped["TeamMember"] = relationship("TeamMember")
    installments: Mapped[list["EntitlementInstallment"]] = relationship(
        "EntitlementInstallment", back_populates="entitlement", cascade="all, delete-orphan", order_by="EntitlementInstallment.sequence_no"
    )
    adjustments: Mapped[list["EntitlementAdjustment"]] = relationship(
        "EntitlementAdjustment", back_populates="entitlement", cascade="all, delete-orphan"
    )


class EntitlementInstallment(Base):
    __tablename__ = "entitlement_installments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entitlement_id: Mapped[int] = mapped_column(ForeignKey("entitlements.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending, partially_paid, paid, overdue, cancelled
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    entitlement: Mapped["Entitlement"] = relationship("Entitlement", back_populates="installments")


class EntitlementAdjustment(Base):
    """Documented deduction or bonus/settlement adjustment on an entitlement."""
    __tablename__ = "entitlement_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entitlement_id: Mapped[int] = mapped_column(ForeignKey("entitlements.id", ondelete="CASCADE"), nullable=False, index=True)
    adjustment_type: Mapped[str] = mapped_column(String(32), nullable=False)  # deduction, bonus, settlement_waiver
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)  # signed: negative for deduction, positive for bonus
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    entitlement: Mapped["Entitlement"] = relationship("Entitlement", back_populates="adjustments")
