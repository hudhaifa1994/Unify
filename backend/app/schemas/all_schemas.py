from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth & Users ----------
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=4, max_length=128)
    device_name: Optional[str] = "Web/Desktop Client"
    totp_code: Optional[str] = None


class TotpCodeRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=10)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=4, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict[str, Any]


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=180)
    phone: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=128)
    role_ids: list[int] = Field(default_factory=list)
    program_id: Optional[int] = None


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8)
    role_ids: Optional[list[int]] = None
    program_id: Optional[int] = None


class CustomRoleCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name_ar: str = Field(..., min_length=2, max_length=120)
    name_en: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    permission_codes: list[str] = Field(default_factory=list)


class RoleUpdatePermissionsRequest(BaseModel):
    name_ar: Optional[str] = None
    description: Optional[str] = None
    permission_codes: list[str]


# ---------- Programs & Budgets ----------
class BudgetItemInput(BaseModel):
    category_id: int
    custom_name_ar: Optional[str] = None
    approved_amount: Decimal = Field(..., ge=Decimal("0"))
    notes: Optional[str] = None


class ProgramCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    channel: Optional[str] = None
    episodes_count: int = Field(default=0, ge=0)
    start_date: Optional[date] = None
    expected_end_date: Optional[date] = None
    manager_id: Optional[int] = None
    manager_name: Optional[str] = None
    status: str = "planning"
    currency_code: str = "SAR"
    budget_alert_threshold_pct: Decimal = Field(default=Decimal("85.00"), ge=Decimal("1"), le=Decimal("100"))
    notes: Optional[str] = None
    budget_items: list[BudgetItemInput] = Field(default_factory=list)


class ProgramUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    channel: Optional[str] = None
    episodes_count: Optional[int] = Field(default=None, ge=0)
    start_date: Optional[date] = None
    expected_end_date: Optional[date] = None
    manager_id: Optional[int] = None
    manager_name: Optional[str] = None
    status: Optional[str] = None
    budget_alert_threshold_pct: Optional[Decimal] = None
    notes: Optional[str] = None


class BudgetItemUpdateRequest(BaseModel):
    custom_name_ar: Optional[str] = None
    approved_amount: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    notes: Optional[str] = None
    reason: str = Field(..., min_length=2)


class BudgetItemAddRequest(BaseModel):
    category_id: int
    custom_name_ar: Optional[str] = None
    approved_amount: Decimal = Field(..., ge=Decimal("0"))
    notes: Optional[str] = None
    reason: str = Field(default="إضافة بند ميزانية جديد")


class ExpenseCategoryCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name_ar: str = Field(..., min_length=2, max_length=120)
    name_en: str = Field(..., min_length=2, max_length=120)
    is_wages: bool = False


class BudgetTransferRequest(BaseModel):
    from_item_id: int
    to_item_id: int
    amount: Decimal = Field(..., gt=Decimal("0"))
    reason: str = Field(..., min_length=3)


# ---------- Expenses ----------
class ExpenseCreateRequest(BaseModel):
    program_id: int
    budget_item_id: int
    vendor_id: Optional[int] = None
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency_code: str = "SAR"
    expense_date: date = Field(default_factory=date.today)
    receiver_name: str = Field(default="", max_length=200)
    payment_method: str = "cash"
    voucher_number: Optional[str] = None
    episode_number: Optional[int] = Field(default=None, ge=1)
    shooting_day: Optional[int] = Field(default=None, ge=1)
    description: str = Field(..., min_length=2)
    explicit_rate: Optional[Decimal] = None
    allow_budget_override: bool = False
    budget_override_reason: Optional[str] = None
    submit_immediately: bool = True
    auto_approve_and_disburse: bool = False


class ExpenseUpdateRequest(BaseModel):
    budget_item_id: Optional[int] = None
    amount: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    expense_date: Optional[date] = None
    receiver_name: Optional[str] = None
    payment_method: Optional[str] = None
    description: Optional[str] = None


class ReasonRequest(BaseModel):
    reason: str = Field(..., min_length=2)


class NotesRequest(BaseModel):
    notes: Optional[str] = None
    allow_budget_override: bool = False
    override_reason: Optional[str] = None


# ---------- Team, Contracts, Entitlements & Payments ----------
class JobRoleCreateRequest(BaseModel):
    name_ar: str = Field(..., min_length=2, max_length=140)
    name_en: Optional[str] = None


class TeamMemberCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    internal_code: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None
    bank_account_info: Optional[str] = None
    default_job_role_id: Optional[int] = None
    notes: Optional[str] = None


class TeamMemberUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None
    bank_account_info: Optional[str] = None
    default_job_role_id: Optional[int] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class InstallmentInput(BaseModel):
    title: Optional[str] = None
    amount: Decimal = Field(..., gt=Decimal("0"))
    due_date: date
    notes: Optional[str] = None


class ProgramTeamAssignRequest(BaseModel):
    team_member_id: int
    job_role_id: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str = "active"
    notes: Optional[str] = None
    # Optional immediate contract + entitlement creation
    contract_type: Optional[str] = None  # fixed, per_episode, daily, monthly, per_task, installments
    currency_code: Optional[str] = None
    unit_rate: Optional[Decimal] = None
    quantity: Decimal = Field(default=Decimal("1"))
    agreed_total_override: Optional[Decimal] = None
    manual_override_reason: Optional[str] = None
    due_date: Optional[date] = None
    installments: Optional[list[InstallmentInput]] = None
    submit_for_approval: bool = True


class ContractCreateRequest(BaseModel):
    program_team_member_id: int
    contract_type: str
    currency_code: str = "SAR"
    unit_rate: Decimal = Field(..., ge=Decimal("0"))
    quantity: Decimal = Field(default=Decimal("1"), gt=Decimal("0"))
    agreed_total_override: Optional[Decimal] = None
    manual_override_reason: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    due_date: Optional[date] = None
    installments: Optional[list[InstallmentInput]] = None
    notes: Optional[str] = None
    submit_for_approval: bool = True


class EntitlementPayRequest(BaseModel):
    amount: Decimal = Field(..., gt=Decimal("0"))
    payment_date: date = Field(default_factory=date.today)
    payment_method: str = "bank_transfer"
    installment_id: Optional[int] = None
    reference_no: Optional[str] = None
    notes: Optional[str] = None
    explicit_rate: Optional[Decimal] = None


class EntitlementAdjustmentRequest(BaseModel):
    adjustment_type: str  # deduction, bonus, settlement_waiver
    amount: Decimal = Field(..., gt=Decimal("0"))
    reason: str = Field(..., min_length=2)


# ---------- Advances & Settlements ----------
class AdvanceCreateRequest(BaseModel):
    program_id: int
    budget_item_id: Optional[int] = None
    beneficiary_name: str = Field(..., min_length=2, max_length=200)
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency_code: str = "SAR"
    advance_date: date = Field(default_factory=date.today)
    due_settlement_date: Optional[date] = None
    purpose: str = Field(..., min_length=2)
    explicit_rate: Optional[Decimal] = None
    submit_for_approval: bool = True


class AdvanceDisburseRequest(BaseModel):
    payment_method: str = "cash"


class AdvanceSettleRequest(BaseModel):
    settlement_type: str  # expense, cash_return
    amount: Decimal = Field(..., gt=Decimal("0"))
    settlement_date: date = Field(default_factory=date.today)
    budget_item_id: Optional[int] = None
    receipt_number: Optional[str] = None
    description: str = Field(..., min_length=2)


# ---------- Settings & Currencies ----------
class ExchangeRateCreateRequest(BaseModel):
    from_currency_code: str
    to_currency_code: str
    rate: Decimal = Field(..., gt=Decimal("0"))
    effective_date: date = Field(default_factory=date.today)
    notes: Optional[str] = None


class BaseCurrencyUpdateRequest(BaseModel):
    currency_code: str


class SettingUpdateRequest(BaseModel):
    value: str
    description: Optional[str] = None


class BackupCreateRequest(BaseModel):
    notes: Optional[str] = None


# ---------- Phase 2: Treasury, Vendors, Revenues/P&L, Fiscal Locks & Approval Matrix ----------
class TreasuryAccountCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name_ar: str = Field(..., min_length=2, max_length=180)
    account_type: str = "cashbox"  # cashbox | bank
    currency_code: str = "SAR"
    bank_name: Optional[str] = None
    iban: Optional[str] = None
    opening_balance: Decimal = Field(default=Decimal("0.00"))
    is_default: bool = False
    notes: Optional[str] = None


class TreasuryMovementCreateRequest(BaseModel):
    account_id: int
    direction: str  # inflow | outflow
    amount: Decimal = Field(..., gt=Decimal("0"))
    tx_date: date = Field(default_factory=date.today)
    program_id: Optional[int] = None
    description: str = Field(..., min_length=2)


class TreasuryTransferRequest(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: Decimal = Field(..., gt=Decimal("0"))
    tx_date: date = Field(default_factory=date.today)
    description: str = Field(default="تحويل بين حسابات الخزينة")


class VendorCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    category: str = "general"
    phone: Optional[str] = None
    email: Optional[str] = None
    tax_number: Optional[str] = None
    bank_account_info: Optional[str] = None
    notes: Optional[str] = None


class VendorUpdateRequest(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    tax_number: Optional[str] = None
    bank_account_info: Optional[str] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class ProgramRevenueCreateRequest(BaseModel):
    program_id: int
    revenue_type: str = "broadcast_sale"
    client_name: str = Field(..., min_length=2, max_length=200)
    contract_ref: Optional[str] = None
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency_code: str = "SAR"
    expected_date: date = Field(default_factory=date.today)
    notes: Optional[str] = None


class ProgramRevenueCollectRequest(BaseModel):
    received_date: date = Field(default_factory=date.today)
    treasury_account_id: Optional[int] = None
    notes: Optional[str] = None


class FiscalPeriodLockCreateRequest(BaseModel):
    period_name: str = Field(..., min_length=2, max_length=120)
    start_date: date
    end_date: date
    reason: Optional[str] = None


class ApprovalRuleCreateRequest(BaseModel):
    entity_type: str = "expense"
    step_order: int = Field(..., ge=1, le=5)
    min_amount_base: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    max_amount_base: Optional[Decimal] = None
    required_role_code: str = Field(..., min_length=2, max_length=64)
    description_ar: str = Field(..., min_length=2, max_length=200)
