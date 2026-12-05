from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_user_accessible_program_ids, require_permission
from app.models.auth import User
from app.models.finance import Expense
from app.models.program import Program
from app.models.team import ProgramTeamMember
from app.models.treasury import (
    ApprovalRule,
    FiscalPeriodLock,
    ProgramRevenue,
    TreasuryAccount,
    TreasuryTransaction,
    Vendor,
)
from app.schemas.all_schemas import (
    ApprovalRuleCreateRequest,
    FiscalPeriodLockCreateRequest,
    ProgramRevenueCollectRequest,
    ProgramRevenueCreateRequest,
    TreasuryAccountCreateRequest,
    TreasuryMovementCreateRequest,
    TreasuryTransferRequest,
    VendorCreateRequest,
    VendorUpdateRequest,
)
from app.services.audit_service import log_audit
from app.services.currency_service import convert_to_base, get_base_currency, quantize_money
from app.services.phase3_service import (
    compute_episode_costing,
    compute_general_ledger_and_trial_balance,
    render_team_contract_pdf,
    render_trial_balance_pdf,
)
from app.services.treasury_service import (
    assert_date_not_locked,
    compute_account_summary,
    compute_program_pnl,
    record_treasury_movement,
    render_vendor_statement_pdf,
)

router = APIRouter(tags=["الخزينة والموردون والإيرادات والحوكمة | Treasury, Vendors, P&L & Governance"])


# ==============================================================================
# 1. TREASURY & BANK ACCOUNTS
# ==============================================================================
@router.get("/treasury/accounts")
def list_treasury_accounts(
    user: User = Depends(require_permission("treasury.view")),
    db: Session = Depends(get_db),
):
    accounts = list(db.scalars(select(TreasuryAccount).order_by(TreasuryAccount.id.asc())).all())
    items = [compute_account_summary(db, a) for a in accounts]
    total_cash = sum(Decimal(i["current_balance"]) for i in items if i["account_type"] == "cashbox")
    total_bank = sum(Decimal(i["current_balance"]) for i in items if i["account_type"] == "bank")
    return {
        "accounts": items,
        "summary": {
            "total_cashboxes": str(quantize_money(total_cash)),
            "total_banks": str(quantize_money(total_bank)),
            "total_liquidity": str(quantize_money(total_cash + total_bank)),
            "base_currency": get_base_currency(db),
        },
    }


@router.post("/treasury/accounts", status_code=201)
def create_treasury_account(
    payload: TreasuryAccountCreateRequest,
    user: User = Depends(require_permission("treasury.manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.scalar(select(TreasuryAccount.id).where(TreasuryAccount.code == code)):
        raise HTTPException(status_code=409, detail="رمز حساب الخزينة مستخدم مسبقاً.")
    acc = TreasuryAccount(
        code=code,
        name_ar=payload.name_ar.strip(),
        account_type=payload.account_type,
        currency_code=payload.currency_code,
        bank_name=payload.bank_name,
        iban=payload.iban,
        opening_balance=quantize_money(payload.opening_balance),
        is_default=payload.is_default,
        is_active=True,
        notes=payload.notes,
    )
    db.add(acc)
    db.flush()
    log_audit(
        db,
        action="treasury.account.create",
        entity_type="treasury_account",
        entity_id=acc.id,
        summary=f"إنشاء حساب خزينة/بنك: {acc.name_ar} ({acc.code})",
        after={"code": acc.code, "opening_balance": str(acc.opening_balance)},
        actor=user,
    )
    db.commit()
    return compute_account_summary(db, acc)


@router.get("/treasury/accounts/{account_id}/ledger")
def get_treasury_ledger(
    account_id: int,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(require_permission("treasury.view")),
    db: Session = Depends(get_db),
):
    acc = db.get(TreasuryAccount, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="حساب الخزينة غير موجود.")
    txs = list(
        db.scalars(
            select(TreasuryTransaction)
            .where(TreasuryTransaction.account_id == account_id)
            .order_by(TreasuryTransaction.tx_date.desc(), TreasuryTransaction.id.desc())
            .limit(limit)
        ).all()
    )
    return {
        "account": compute_account_summary(db, acc),
        "transactions": [
            {
                "id": t.id,
                "tx_date": str(t.tx_date),
                "direction": t.direction,
                "amount": str(t.amount),
                "currency_code": t.currency_code,
                "amount_base": str(t.amount_base),
                "source_type": t.source_type,
                "source_ref_id": t.source_ref_id,
                "program_id": t.program_id,
                "description": t.description,
                "created_at": t.created_at.isoformat(),
            }
            for t in txs
        ],
    }


@router.post("/treasury/movements", status_code=201)
def create_treasury_movement(
    payload: TreasuryMovementCreateRequest,
    user: User = Depends(require_permission("treasury.manage")),
    db: Session = Depends(get_db),
):
    assert_date_not_locked(db, payload.tx_date)
    acc = db.get(TreasuryAccount, payload.account_id)
    if not acc or not acc.is_active:
        raise HTTPException(status_code=404, detail="حساب الخزينة غير موجود أو غير نشط.")
    if payload.direction not in ("inflow", "outflow"):
        raise HTTPException(status_code=400, detail="اتجاه الحركة يجب أن يكون inflow أو outflow.")
    source = "manual_deposit" if payload.direction == "inflow" else "manual_withdrawal"
    tx = record_treasury_movement(
        db,
        account_id=acc.id,
        tx_date=payload.tx_date,
        direction=payload.direction,
        amount=payload.amount,
        currency_code=acc.currency_code,
        source_type=source,
        program_id=payload.program_id,
        description=payload.description.strip(),
        created_by_id=user.id,
    )
    log_audit(
        db,
        action=f"treasury.{source}",
        entity_type="treasury_transaction",
        entity_id=tx.id if tx else None,
        summary=f"{'إيداع' if payload.direction == 'inflow' else 'سحب'} {payload.amount} {acc.currency_code} في {acc.name_ar}",
        actor=user,
    )
    db.commit()
    return compute_account_summary(db, acc)


@router.post("/treasury/transfer", status_code=201)
def transfer_between_accounts(
    payload: TreasuryTransferRequest,
    user: User = Depends(require_permission("treasury.manage")),
    db: Session = Depends(get_db),
):
    assert_date_not_locked(db, payload.tx_date)
    if payload.from_account_id == payload.to_account_id:
        raise HTTPException(status_code=400, detail="لا يمكن التحويل إلى نفس الحساب.")
    src = db.get(TreasuryAccount, payload.from_account_id)
    dst = db.get(TreasuryAccount, payload.to_account_id)
    if not src or not dst:
        raise HTTPException(status_code=404, detail="أحد حسابي التحويل غير موجود.")
    out_tx = record_treasury_movement(
        db,
        account_id=src.id,
        tx_date=payload.tx_date,
        direction="outflow",
        amount=payload.amount,
        currency_code=src.currency_code,
        source_type="transfer",
        description=f"تحويل صادر إلى {dst.name_ar}: {payload.description}",
        created_by_id=user.id,
    )
    record_treasury_movement(
        db,
        account_id=dst.id,
        tx_date=payload.tx_date,
        direction="inflow",
        amount=payload.amount,
        currency_code=dst.currency_code,
        source_type="transfer",
        source_ref_id=out_tx.id if out_tx else None,
        description=f"تحويل وارد من {src.name_ar}: {payload.description}",
        created_by_id=user.id,
    )
    log_audit(
        db,
        action="treasury.transfer",
        entity_type="treasury_account",
        entity_id=src.id,
        summary=f"تحويل {payload.amount} من {src.name_ar} إلى {dst.name_ar}",
        actor=user,
    )
    db.commit()
    return {"from_account": compute_account_summary(db, src), "to_account": compute_account_summary(db, dst)}


# ==============================================================================
# 2. VENDORS & EQUIPMENT RENTAL DIRECTORY
# ==============================================================================
def _serialize_vendor(db: Session, v: Vendor) -> dict:
    total_base = db.scalar(
        select(func.coalesce(func.sum(Expense.amount_base), Decimal("0.00"))).where(
            Expense.vendor_id == v.id,
            Expense.status == "disbursed",
        )
    ) or Decimal("0.00")
    tx_count = db.scalar(
        select(func.count(Expense.id)).where(
            Expense.vendor_id == v.id,
            Expense.status == "disbursed",
        )
    ) or 0
    return {
        "id": v.id,
        "code": v.code,
        "name": v.name,
        "category": v.category,
        "phone": v.phone,
        "email": v.email,
        "tax_number": v.tax_number,
        "bank_account_info": v.bank_account_info,
        "notes": v.notes,
        "is_active": v.is_active,
        "total_paid_base": str(quantize_money(total_base)),
        "transactions_count": int(tx_count),
    }


@router.get("/vendors")
def list_vendors(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("vendors.view")),
    db: Session = Depends(get_db),
):
    stmt = select(Vendor).order_by(Vendor.name.asc())
    if category:
        stmt = stmt.where(Vendor.category == category)
    if search:
        stmt = stmt.where(Vendor.name.ilike(f"%{search}%") | Vendor.code.ilike(f"%{search}%"))
    return [_serialize_vendor(db, v) for v in db.scalars(stmt).all()]


@router.post("/vendors", status_code=201)
def create_vendor(
    payload: VendorCreateRequest,
    user: User = Depends(require_permission("vendors.manage")),
    db: Session = Depends(get_db),
):
    count = (db.scalar(select(func.count(Vendor.id))) or 0) + 1
    code = f"VND-{count:04d}"
    while db.scalar(select(Vendor.id).where(Vendor.code == code)):
        count += 1
        code = f"VND-{count:04d}"
    v = Vendor(
        code=code,
        name=payload.name.strip(),
        category=payload.category,
        phone=payload.phone,
        email=payload.email,
        tax_number=payload.tax_number,
        bank_account_info=payload.bank_account_info,
        notes=payload.notes,
        is_active=True,
    )
    db.add(v)
    db.flush()
    log_audit(db, action="vendor.create", entity_type="vendor", entity_id=v.id, summary=f"إضافة مورد: {v.name}", actor=user)
    db.commit()
    return _serialize_vendor(db, v)


@router.patch("/vendors/{vendor_id}")
def update_vendor(
    vendor_id: int,
    payload: VendorUpdateRequest,
    user: User = Depends(require_permission("vendors.manage")),
    db: Session = Depends(get_db),
):
    v = db.get(Vendor, vendor_id)
    if not v:
        raise HTTPException(status_code=404, detail="المورد غير موجود.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(v, field, val)
    db.commit()
    return _serialize_vendor(db, v)


@router.get("/vendors/{vendor_id}/statement")
def get_vendor_statement(
    vendor_id: int,
    user: User = Depends(require_permission("vendors.view")),
    db: Session = Depends(get_db),
):
    v = db.get(Vendor, vendor_id)
    if not v:
        raise HTTPException(status_code=404, detail="المورد غير موجود.")
    exps = list(
        db.scalars(
            select(Expense)
            .where(Expense.vendor_id == vendor_id, Expense.status == "disbursed")
            .order_by(Expense.expense_date.desc(), Expense.id.desc())
        ).all()
    )
    return {
        "vendor": _serialize_vendor(db, v),
        "base_currency": get_base_currency(db),
        "transactions": [
            {
                "id": e.id,
                "expense_date": str(e.expense_date),
                "program_id": e.program_id,
                "program_name": (db.get(Program, e.program_id).name if db.get(Program, e.program_id) else "—"),
                "voucher_number": e.voucher_number,
                "amount": str(e.amount),
                "currency_code": e.currency_code,
                "amount_base": str(e.amount_base),
                "description": e.description,
            }
            for e in exps
        ],
    }


@router.get("/vendors/{vendor_id}/statement/pdf")
def export_vendor_statement_pdf(
    vendor_id: int,
    user: User = Depends(require_permission("vendors.view")),
    db: Session = Depends(get_db),
):
    v = db.get(Vendor, vendor_id)
    if not v:
        raise HTTPException(status_code=404, detail="المورد غير موجود.")
    pdf_bytes = render_vendor_statement_pdf(db, v)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="vendor_statement_{v.code}.pdf"'},
    )


# ==============================================================================
# 3. PROGRAM REVENUES, SPONSORSHIPS & P&L
# ==============================================================================
def _serialize_revenue(db: Session, r: ProgramRevenue) -> dict:
    prog = db.get(Program, r.program_id)
    return {
        "id": r.id,
        "program_id": r.program_id,
        "program_name": prog.name if prog else f"#{r.program_id}",
        "revenue_type": r.revenue_type,
        "client_name": r.client_name,
        "contract_ref": r.contract_ref,
        "amount": str(r.amount),
        "currency_code": r.currency_code,
        "exchange_rate_used": str(r.exchange_rate_used),
        "amount_base": str(r.amount_base),
        "expected_date": str(r.expected_date),
        "received_date": str(r.received_date) if r.received_date else None,
        "status": r.status,
        "treasury_account_id": r.treasury_account_id,
        "notes": r.notes,
    }


@router.get("/revenues")
def list_revenues(
    program_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("revenues.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(ProgramRevenue).order_by(ProgramRevenue.expected_date.desc(), ProgramRevenue.id.desc())
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(ProgramRevenue.program_id.in_(allowed))
    if program_id is not None:
        stmt = stmt.where(ProgramRevenue.program_id == program_id)
    if status:
        stmt = stmt.where(ProgramRevenue.status == status)
    return [_serialize_revenue(db, r) for r in db.scalars(stmt).all()]


@router.post("/revenues", status_code=201)
def create_revenue(
    payload: ProgramRevenueCreateRequest,
    user: User = Depends(require_permission("revenues.manage")),
    db: Session = Depends(get_db),
):
    prog = db.get(Program, payload.program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    amt = quantize_money(payload.amount)
    amt_base, rate, r_date = convert_to_base(db, amt, payload.currency_code, on_date=payload.expected_date)
    rev = ProgramRevenue(
        program_id=payload.program_id,
        revenue_type=payload.revenue_type,
        client_name=payload.client_name.strip(),
        contract_ref=payload.contract_ref,
        amount=amt,
        currency_code=payload.currency_code,
        exchange_rate_used=rate,
        rate_date=r_date,
        amount_base=amt_base,
        expected_date=payload.expected_date,
        status="expected",
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(rev)
    db.flush()
    log_audit(
        db,
        action="revenue.create",
        entity_type="program_revenue",
        entity_id=rev.id,
        program_id=prog.id,
        summary=f"تسجيل إيراد/رعاية لبرنامج {prog.name}: {amt} {payload.currency_code} من {rev.client_name}",
        actor=user,
    )
    db.commit()
    return _serialize_revenue(db, rev)


@router.post("/revenues/{revenue_id}/collect")
def collect_revenue(
    revenue_id: int,
    payload: ProgramRevenueCollectRequest,
    user: User = Depends(require_permission("revenues.manage")),
    db: Session = Depends(get_db),
):
    assert_date_not_locked(db, payload.received_date)
    rev = db.get(ProgramRevenue, revenue_id)
    if not rev:
        raise HTTPException(status_code=404, detail="سجل الإيراد غير موجود.")
    if rev.status == "received":
        raise HTTPException(status_code=409, detail="تم تحصيل هذا الإيراد مسبقاً.")
    if rev.status == "cancelled":
        raise HTTPException(status_code=400, detail="لا يمكن تحصيل إيراد ملغى.")

    tx = record_treasury_movement(
        db,
        account_id=payload.treasury_account_id,
        payment_method="bank_transfer",
        tx_date=payload.received_date,
        direction="inflow",
        amount=rev.amount,
        currency_code=rev.currency_code,
        source_type="program_revenue",
        source_ref_id=rev.id,
        program_id=rev.program_id,
        description=f"تحصيل إيراد/رعاية ({rev.client_name}) — عقد {rev.contract_ref or '#'}",
        created_by_id=user.id,
    )
    rev.status = "received"
    rev.received_date = payload.received_date
    rev.treasury_account_id = tx.account_id if tx else payload.treasury_account_id
    if payload.notes:
        rev.notes = payload.notes
    log_audit(
        db,
        action="revenue.collect",
        entity_type="program_revenue",
        entity_id=rev.id,
        program_id=rev.program_id,
        summary=f"تحصيل إيراد {rev.amount} {rev.currency_code} من {rev.client_name}",
        actor=user,
    )
    db.commit()
    return _serialize_revenue(db, rev)


@router.post("/revenues/{revenue_id}/cancel")
def cancel_revenue(
    revenue_id: int,
    user: User = Depends(require_permission("revenues.manage")),
    db: Session = Depends(get_db),
):
    rev = db.get(ProgramRevenue, revenue_id)
    if not rev:
        raise HTTPException(status_code=404, detail="سجل الإيراد غير موجود.")
    if rev.status == "received":
        raise HTTPException(status_code=400, detail="لا يمكن إلغاء إيراد تم تحصيله وإيداعه في الخزينة.")
    rev.status = "cancelled"
    db.commit()
    return _serialize_revenue(db, rev)


@router.get("/revenues/pnl")
def get_all_programs_pnl(
    user: User = Depends(require_permission("revenues.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(Program).where(Program.is_deleted.is_(False)).order_by(Program.id.desc())
    if allowed is not None:
        if not allowed:
            return {"programs": [], "totals": {}}
        stmt = stmt.where(Program.id.in_(allowed))
    progs = list(db.scalars(stmt).all())
    rows = [compute_program_pnl(db, p) for p in progs]
    totals = {
        "base_currency": get_base_currency(db),
        "total_contracted_revenue": str(quantize_money(sum((Decimal(r["contracted_revenue_base"]) for r in rows), Decimal("0.00")))),
        "total_received_revenue": str(quantize_money(sum((Decimal(r["received_revenue_base"]) for r in rows), Decimal("0.00")))),
        "total_actual_spent": str(quantize_money(sum((Decimal(r["actual_spent_base"]) for r in rows), Decimal("0.00")))),
        "total_projected_cost": str(quantize_money(sum((Decimal(r["total_projected_cost_base"]) for r in rows), Decimal("0.00")))),
        "total_realized_profit": str(quantize_money(sum((Decimal(r["realized_net_profit_base"]) for r in rows), Decimal("0.00")))),
        "total_projected_profit": str(quantize_money(sum((Decimal(r["projected_net_profit_base"]) for r in rows), Decimal("0.00")))),
    }
    return {"programs": rows, "totals": totals}


@router.get("/revenues/pnl/{program_id}")
def get_single_program_pnl(
    program_id: int,
    user: User = Depends(require_permission("revenues.view")),
    db: Session = Depends(get_db),
):
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    return compute_program_pnl(db, prog)


# ==============================================================================
# 4. GOVERNANCE: FISCAL PERIOD LOCKS & TIERED APPROVAL MATRIX
# ==============================================================================
@router.get("/governance/period-locks")
def list_period_locks(
    user: User = Depends(require_permission("settings.view")),
    db: Session = Depends(get_db),
):
    locks = list(db.scalars(select(FiscalPeriodLock).order_by(FiscalPeriodLock.start_date.desc())).all())
    return [
        {
            "id": l.id,
            "period_name": l.period_name,
            "start_date": str(l.start_date),
            "end_date": str(l.end_date),
            "is_locked": l.is_locked,
            "reason": l.reason,
            "locked_at": l.locked_at.isoformat(),
        }
        for l in locks
    ]


@router.post("/governance/period-locks", status_code=201)
def create_period_lock(
    payload: FiscalPeriodLockCreateRequest,
    user: User = Depends(require_permission("governance.manage")),
    db: Session = Depends(get_db),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="تاريخ نهاية الفترة يجب أن يكون بعد أو يساوي تاريخ البداية.")
    if db.scalar(select(FiscalPeriodLock.id).where(FiscalPeriodLock.period_name == payload.period_name.strip())):
        raise HTTPException(status_code=409, detail="اسم الفترة المالية مستخدم مسبقاً.")
    lock = FiscalPeriodLock(
        period_name=payload.period_name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_locked=True,
        reason=payload.reason,
        locked_by_id=user.id,
    )
    db.add(lock)
    db.flush()
    log_audit(
        db,
        action="governance.period_lock.create",
        entity_type="fiscal_period_lock",
        entity_id=lock.id,
        summary=f"إقفال الفترة المالية {lock.period_name} ({lock.start_date} - {lock.end_date})",
        actor=user,
    )
    db.commit()
    return {
        "id": lock.id,
        "period_name": lock.period_name,
        "start_date": str(lock.start_date),
        "end_date": str(lock.end_date),
        "is_locked": lock.is_locked,
        "reason": lock.reason,
    }


@router.post("/governance/period-locks/{lock_id}/toggle")
def toggle_period_lock(
    lock_id: int,
    user: User = Depends(require_permission("governance.manage")),
    db: Session = Depends(get_db),
):
    lock = db.get(FiscalPeriodLock, lock_id)
    if not lock:
        raise HTTPException(status_code=404, detail="الفترة المالية غير موجودة.")
    lock.is_locked = not lock.is_locked
    log_audit(
        db,
        action="governance.period_lock.toggle",
        entity_type="fiscal_period_lock",
        entity_id=lock.id,
        summary=f"{'إقفال' if lock.is_locked else 'إعادة فتح'} الفترة المالية {lock.period_name}",
        actor=user,
    )
    db.commit()
    return {"id": lock.id, "period_name": lock.period_name, "is_locked": lock.is_locked}


@router.get("/governance/approval-rules")
def list_approval_rules(
    user: User = Depends(require_permission("settings.view")),
    db: Session = Depends(get_db),
):
    rules = list(
        db.scalars(select(ApprovalRule).order_by(ApprovalRule.entity_type.asc(), ApprovalRule.step_order.asc())).all()
    )
    return [
        {
            "id": r.id,
            "entity_type": r.entity_type,
            "step_order": r.step_order,
            "min_amount_base": str(r.min_amount_base),
            "max_amount_base": str(r.max_amount_base) if r.max_amount_base is not None else None,
            "required_role_code": r.required_role_code,
            "description_ar": r.description_ar,
            "is_active": r.is_active,
        }
        for r in rules
    ]


@router.post("/governance/approval-rules", status_code=201)
def create_approval_rule(
    payload: ApprovalRuleCreateRequest,
    user: User = Depends(require_permission("governance.manage")),
    db: Session = Depends(get_db),
):
    rule = ApprovalRule(
        entity_type=payload.entity_type,
        step_order=payload.step_order,
        min_amount_base=quantize_money(payload.min_amount_base),
        max_amount_base=quantize_money(payload.max_amount_base) if payload.max_amount_base is not None else None,
        required_role_code=payload.required_role_code.strip(),
        description_ar=payload.description_ar.strip(),
        is_active=True,
    )
    db.add(rule)
    db.flush()
    log_audit(
        db,
        action="governance.approval_rule.create",
        entity_type="approval_rule",
        entity_id=rule.id,
        summary=f"إضافة قاعدة اعتماد متعددة المستويات: {rule.description_ar}",
        actor=user,
    )
    db.commit()
    return {
        "id": rule.id,
        "entity_type": rule.entity_type,
        "step_order": rule.step_order,
        "min_amount_base": str(rule.min_amount_base),
        "max_amount_base": str(rule.max_amount_base) if rule.max_amount_base is not None else None,
        "required_role_code": rule.required_role_code,
        "description_ar": rule.description_ar,
        "is_active": rule.is_active,
    }


@router.delete("/governance/approval-rules/{rule_id}")
def delete_approval_rule(
    rule_id: int,
    user: User = Depends(require_permission("governance.manage")),
    db: Session = Depends(get_db),
):
    rule = db.get(ApprovalRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="قاعدة الاعتماد غير موجودة.")
    db.delete(rule)
    db.commit()
    return {"deleted": True, "id": rule_id}


# ==============================================================================
# 5. PHASE 3: EPISODE COSTING, TEAM CONTRACT PDF & DOUBLE-ENTRY TRIAL BALANCE
# ==============================================================================
@router.get("/programs/{program_id}/episode-costing")
def get_program_episode_costing(
    program_id: int,
    user: User = Depends(require_permission("programs.view")),
    db: Session = Depends(get_db),
):
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    return compute_episode_costing(db, prog)


@router.get("/team/assignments/{assignment_id}/contract/pdf")
def export_team_contract_pdf(
    assignment_id: int,
    user: User = Depends(require_permission("team.view")),
    db: Session = Depends(get_db),
):
    assignment = db.get(ProgramTeamMember, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="تكليف عضو الفريق غير موجود.")
    pdf_bytes = render_team_contract_pdf(db, assignment)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="team_contract_{assignment_id}.pdf"'},
    )


@router.get("/gl/trial-balance")
def get_trial_balance(
    user: User = Depends(require_permission("reports.view")),
    db: Session = Depends(get_db),
):
    return compute_general_ledger_and_trial_balance(db)


@router.get("/gl/trial-balance/pdf")
def export_trial_balance_pdf(
    user: User = Depends(require_permission("reports.export")),
    db: Session = Depends(get_db),
):
    pdf_bytes = render_trial_balance_pdf(db)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="al_akkad_trial_balance.pdf"'},
    )
