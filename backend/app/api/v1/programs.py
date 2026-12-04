from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.models.auth import User
from app.models.program import (
    PROGRAM_STATUSES,
    BudgetItem,
    ExpenseCategory,
    Program,
    ProgramBudget,
)
from app.schemas.all_schemas import ProgramCreateRequest, ProgramUpdateRequest
from app.services.accounting import compute_program_financials
from app.services.audit_service import log_audit
from app.services.currency_service import convert_to_base, quantize_money

router = APIRouter(prefix="/programs", tags=["البرامج والمشاريع | Programs"])


def _generate_program_code(db: Session) -> str:
    count = (db.scalar(select(func.count(Program.id))) or 0) + 1
    while True:
        code = f"PRG-{count:04d}"
        if not db.scalar(select(Program.id).where(Program.code == code)):
            return code
        count += 1


@router.get("")
def list_programs(
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("programs.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(Program).where(Program.is_deleted == False).order_by(Program.id.desc())  # noqa: E712
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Program.id.in_(allowed))
    if status:
        stmt = stmt.where(Program.status == status)
    if search:
        stmt = stmt.where(Program.name.ilike(f"%{search}%") | Program.channel.ilike(f"%{search}%"))

    results = []
    for p in db.scalars(stmt).all():
        fin = compute_program_financials(db, p)
        results.append(
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "description": p.description,
                "channel": p.channel,
                "episodes_count": p.episodes_count,
                "start_date": str(p.start_date) if p.start_date else None,
                "expected_end_date": str(p.expected_end_date) if p.expected_end_date else None,
                "manager_id": p.manager_id,
                "manager_name": p.manager_name,
                "status": p.status,
                "currency_code": p.currency_code,
                "budget_alert_threshold_pct": str(p.budget_alert_threshold_pct),
                "notes": p.notes,
                "financials": {
                    "approved_budget": str(fin["approved_budget"]),
                    "actual_spent": str(fin["actual_spent"]),
                    "committed_unpaid": str(fin["committed_unpaid"]),
                    "outstanding_advances": str(fin["outstanding_advances"]),
                    "remaining_cash_budget": str(fin["remaining_cash_budget"]),
                    "remaining_available_for_commitment": str(fin["remaining_available_for_commitment"]),
                    "actual_consumption_pct": fin["actual_consumption_pct"],
                    "total_utilization_pct": fin["total_utilization_pct"],
                    "alert_level": fin["alert_level"],
                },
            }
        )
    return results


@router.post("", status_code=201)
def create_program(
    payload: ProgramCreateRequest,
    user: User = Depends(require_permission("programs.create")),
    db: Session = Depends(get_db),
):
    if payload.status not in PROGRAM_STATUSES:
        raise HTTPException(status_code=400, detail=f"حالة البرنامج غير صالحة: {payload.status}")

    prog = Program(
        code=_generate_program_code(db),
        name=payload.name.strip(),
        description=payload.description,
        channel=payload.channel,
        episodes_count=payload.episodes_count,
        start_date=payload.start_date,
        expected_end_date=payload.expected_end_date,
        manager_id=payload.manager_id,
        manager_name=payload.manager_name,
        status=payload.status,
        currency_code=payload.currency_code,
        budget_alert_threshold_pct=payload.budget_alert_threshold_pct,
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(prog)
    db.flush()

    pbudget = ProgramBudget(
        program_id=prog.id,
        currency_code=payload.currency_code,
        status="draft",
    )
    db.add(pbudget)
    db.flush()

    # Always initialize the 7 default budget categories plus any custom amounts provided
    input_map = {bi.category_id: bi for bi in payload.budget_items}
    default_cats = list(
        db.scalars(select(ExpenseCategory).where(ExpenseCategory.is_default == True).order_by(ExpenseCategory.sort_order)).all()  # noqa: E712
    )
    created_cat_ids = set()
    for cat in default_cats:
        bi_in = input_map.get(cat.id)
        amt = quantize_money(bi_in.approved_amount) if bi_in else Decimal("0.00")
        amt_base, rate, _ = convert_to_base(db, amt, payload.currency_code)
        db.add(
            BudgetItem(
                program_budget_id=pbudget.id,
                program_id=prog.id,
                category_id=cat.id,
                custom_name_ar=bi_in.custom_name_ar if bi_in else None,
                approved_amount=amt,
                approved_amount_base=amt_base,
                exchange_rate_used=rate,
                notes=bi_in.notes if bi_in else None,
                sort_order=cat.sort_order,
            )
        )
        created_cat_ids.add(cat.id)

    for bi_in in payload.budget_items:
        if bi_in.category_id not in created_cat_ids:
            amt = quantize_money(bi_in.approved_amount)
            amt_base, rate, _ = convert_to_base(db, amt, payload.currency_code)
            db.add(
                BudgetItem(
                    program_budget_id=pbudget.id,
                    program_id=prog.id,
                    category_id=bi_in.category_id,
                    custom_name_ar=bi_in.custom_name_ar,
                    approved_amount=amt,
                    approved_amount_base=amt_base,
                    exchange_rate_used=rate,
                    notes=bi_in.notes,
                )
            )

    log_audit(
        db,
        action="program.create",
        entity_type="program",
        entity_id=prog.id,
        program_id=prog.id,
        summary=f"إنشاء برنامج إنتاجي جديد: {prog.name} ({prog.code})",
        after={"code": prog.code, "name": prog.name, "currency": prog.currency_code},
        actor=user,
    )
    db.commit()
    return get_program_detail(prog.id, user=user, db=db)


@router.get("/{program_id}")
def get_program_detail(
    program_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "programs.view", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    fin = compute_program_financials(db, prog)
    # Serialize Decimal fields cleanly
    fin_serialized = {
        k: (
            [
                {ik: (str(iv) if isinstance(iv, Decimal) else iv) for ik, iv in item.items()}
                for item in v
            ]
            if k == "items"
            else (str(v) if isinstance(v, Decimal) else v)
        )
        for k, v in fin.items()
    }
    return {
        "id": prog.id,
        "code": prog.code,
        "name": prog.name,
        "description": prog.description,
        "channel": prog.channel,
        "episodes_count": prog.episodes_count,
        "start_date": str(prog.start_date) if prog.start_date else None,
        "expected_end_date": str(prog.expected_end_date) if prog.expected_end_date else None,
        "manager_id": prog.manager_id,
        "manager_name": prog.manager_name,
        "status": prog.status,
        "currency_code": prog.currency_code,
        "budget_alert_threshold_pct": str(prog.budget_alert_threshold_pct),
        "notes": prog.notes,
        "financials": fin_serialized,
    }


@router.patch("/{program_id}")
def update_program(
    program_id: int,
    payload: ProgramUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "programs.edit", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    if payload.status is not None and payload.status not in PROGRAM_STATUSES:
        raise HTTPException(status_code=400, detail=f"حالة البرنامج غير صالحة: {payload.status}")

    before = {"name": prog.name, "status": prog.status, "episodes_count": prog.episodes_count}
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(prog, field, val)

    log_audit(
        db,
        action="program.update",
        entity_type="program",
        entity_id=prog.id,
        program_id=prog.id,
        summary=f"تحديث بيانات البرنامج {prog.name}",
        before=before,
        after={"name": prog.name, "status": prog.status, "episodes_count": prog.episodes_count},
        actor=user,
    )
    db.commit()
    return get_program_detail(prog.id, user=user, db=db)


@router.post("/{program_id}/archive")
def archive_program(
    program_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Archive a program safely (never hard-deletes financial history!)."""
    assert_permission(db, user, "programs.archive", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    before = {"status": prog.status}
    prog.status = "archived"
    log_audit(
        db,
        action="program.archive",
        entity_type="program",
        entity_id=prog.id,
        program_id=prog.id,
        summary=f"أرشفة البرنامج {prog.name} مع الحفاظ الكامل على السجل المالي",
        before=before,
        after={"status": "archived"},
        actor=user,
    )
    db.commit()
    return {"id": prog.id, "status": prog.status, "message": "تمت أرشفة البرنامج بنجاح."}
