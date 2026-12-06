from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import assert_permission, get_current_user, require_permission
from app.core.security import utcnow
from app.models.auth import User
from app.models.program import BudgetItem, BudgetRevisionLog, ExpenseCategory, Program, ProgramBudget
from app.schemas.all_schemas import (
    BudgetItemAddRequest,
    BudgetItemUpdateRequest,
    BudgetTransferRequest,
    ExpenseCategoryCreateRequest,
)
from app.services.accounting import compute_budget_item_metrics, compute_program_financials
from app.services.audit_service import log_audit
from app.services.currency_service import convert_to_base, quantize_money

router = APIRouter(prefix="/budgets", tags=["الميزانيات وبنود التكاليف | Budgets"])


@router.get("/categories")
def list_expense_categories(
    user: User = Depends(require_permission("budgets.view")),
    db: Session = Depends(get_db),
):
    cats = db.scalars(select(ExpenseCategory).where(ExpenseCategory.is_active == True).order_by(ExpenseCategory.sort_order, ExpenseCategory.id)).all()  # noqa: E712
    return [
        {
            "id": c.id,
            "code": c.code,
            "name_ar": c.name_ar,
            "name_en": c.name_en,
            "is_wages": c.is_wages,
            "is_default": c.is_default,
            "sort_order": c.sort_order,
        }
        for c in cats
    ]


@router.post("/categories", status_code=201)
def create_expense_category(
    payload: ExpenseCategoryCreateRequest,
    user: User = Depends(require_permission("categories.manage")),
    db: Session = Depends(get_db),
):
    exists = db.scalar(
        select(ExpenseCategory).where(
            (ExpenseCategory.code == payload.code.strip()) | (ExpenseCategory.name_ar == payload.name_ar.strip())
        )
    )
    if exists:
        raise HTTPException(status_code=409, detail="يوجد بند ميزانية بنفس الرمز أو الاسم مسبقاً.")
    cat = ExpenseCategory(
        code=payload.code.strip(),
        name_ar=payload.name_ar.strip(),
        name_en=payload.name_en.strip(),
        is_wages=payload.is_wages,
        is_default=False,
    )
    db.add(cat)
    db.flush()
    log_audit(db, action="category.create", entity_type="expense_category", entity_id=cat.id, summary=f"إضافة بند ميزانية: {cat.name_ar}", actor=user)
    db.commit()
    return {"id": cat.id, "code": cat.code, "name_ar": cat.name_ar, "name_en": cat.name_en, "is_wages": cat.is_wages}


@router.get("/program/{program_id}")
def get_program_budget(
    program_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "budgets.view", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    fin = compute_program_financials(db, prog)
    revisions = list(
        db.scalars(
            select(BudgetRevisionLog)
            .where(BudgetRevisionLog.program_id == program_id)
            .order_by(BudgetRevisionLog.created_at.desc())
            .limit(50)
        ).all()
    )
    return {
        "program_id": prog.id,
        "program_name": prog.name,
        "currency_code": prog.currency_code,
        "budget_status": fin["budget_status"],
        "approved_budget": str(fin["approved_budget"]),
        "actual_spent": str(fin["actual_spent"]),
        "committed_unpaid": str(fin["committed_unpaid"]),
        "outstanding_advances": str(fin["outstanding_advances"]),
        "remaining_cash_budget": str(fin["remaining_cash_budget"]),
        "remaining_available_for_commitment": str(fin["remaining_available_for_commitment"]),
        "actual_consumption_pct": fin["actual_consumption_pct"],
        "total_utilization_pct": fin["total_utilization_pct"],
        "items": [
            {k: (str(v) if isinstance(v, Decimal) else v) for k, v in item.items()}
            for item in fin["items"]
        ],
        "revisions": [
            {
                "id": r.id,
                "budget_item_id": r.budget_item_id,
                "old_name": r.old_name,
                "new_name": r.new_name,
                "old_amount": str(r.old_amount),
                "new_amount": str(r.new_amount),
                "reason": r.reason,
                "changed_by_id": r.changed_by_id,
                "created_at": r.created_at.isoformat(),
            }
            for r in revisions
        ],
    }


@router.post("/program/{program_id}/items", status_code=201)
def add_budget_item(
    program_id: int,
    payload: BudgetItemAddRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "budgets.edit", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    pbudget = db.scalar(select(ProgramBudget).where(ProgramBudget.program_id == program_id))
    if not pbudget:
        raise HTTPException(status_code=404, detail="ميزانية البرنامج غير مهيأة.")

    dup = db.scalar(
        select(BudgetItem).where(BudgetItem.program_budget_id == pbudget.id, BudgetItem.category_id == payload.category_id)
    )
    if dup:
        raise HTTPException(status_code=409, detail="هذا البند موجود بالفعل في ميزانية البرنامج.")

    amt = quantize_money(payload.approved_amount)
    amt_base, rate, _ = convert_to_base(db, amt, prog.currency_code)
    item = BudgetItem(
        program_budget_id=pbudget.id,
        program_id=program_id,
        category_id=payload.category_id,
        custom_name_ar=payload.custom_name_ar,
        approved_amount=amt,
        approved_amount_base=amt_base,
        exchange_rate_used=rate,
        notes=payload.notes,
    )
    db.add(item)
    db.flush()

    db.add(
        BudgetRevisionLog(
            budget_item_id=item.id,
            program_id=program_id,
            old_name=None,
            new_name=payload.custom_name_ar,
            old_amount=Decimal("0.00"),
            new_amount=amt,
            reason=payload.reason,
            changed_by_id=user.id,
        )
    )
    log_audit(
        db,
        action="budget.item.add",
        entity_type="budget_item",
        entity_id=item.id,
        program_id=program_id,
        summary=f"إضافة بند ميزانية جديد بمبلغ {amt} {prog.currency_code}",
        actor=user,
    )
    db.commit()
    return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in compute_budget_item_metrics(db, item).items()}


@router.patch("/items/{item_id}")
def update_budget_item(
    item_id: int,
    payload: BudgetItemUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == item_id))
    if not item:
        raise HTTPException(status_code=404, detail="بند الميزانية غير موجود.")
    assert_permission(db, user, "budgets.edit", program_id=item.program_id)

    prog = db.get(Program, item.program_id)
    old_name = item.custom_name_ar or (item.category.name_ar if item.category else "")
    old_amount = quantize_money(item.approved_amount)

    new_name = payload.custom_name_ar if payload.custom_name_ar is not None else old_name
    new_amount = quantize_money(payload.approved_amount) if payload.approved_amount is not None else old_amount

    # Validate budget reduction does not go below already disbursed actual expenses (Scenario 9)
    metrics = compute_budget_item_metrics(db, item)
    if new_amount < metrics["actual_spent"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"لا يمكن تخفيض الميزانية المعتمدة للبند ({new_amount:,.2f}) إلى أقل من "
                f"المصروف الفعلي المنفذ ({metrics['actual_spent']:,.2f})."
            ),
        )

    if payload.custom_name_ar is not None:
        item.custom_name_ar = payload.custom_name_ar.strip() or None
    if payload.approved_amount is not None:
        amt_base, rate, _ = convert_to_base(db, new_amount, prog.currency_code)
        item.approved_amount = new_amount
        item.approved_amount_base = amt_base
        item.exchange_rate_used = rate
    if payload.notes is not None:
        item.notes = payload.notes

    db.add(
        BudgetRevisionLog(
            budget_item_id=item.id,
            program_id=item.program_id,
            old_name=old_name,
            new_name=new_name,
            old_amount=old_amount,
            new_amount=new_amount,
            reason=payload.reason.strip(),
            changed_by_id=user.id,
        )
    )
    log_audit(
        db,
        action="budget.item.update",
        entity_type="budget_item",
        entity_id=item.id,
        program_id=item.program_id,
        summary=f"تعديل بند الميزانية من {old_amount} إلى {new_amount}: {payload.reason.strip()}",
        before={"name": old_name, "approved_amount": str(old_amount)},
        after={"name": new_name, "approved_amount": str(new_amount)},
        actor=user,
    )
    db.commit()
    return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in compute_budget_item_metrics(db, item).items()}


@router.post("/program/{program_id}/approve")
def approve_program_budget(
    program_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "budgets.approve", program_id=program_id)
    pbudget = db.scalar(select(ProgramBudget).where(ProgramBudget.program_id == program_id))
    if not pbudget:
        raise HTTPException(status_code=404, detail="ميزانية البرنامج غير موجودة.")
    pbudget.status = "approved"
    pbudget.approved_by_id = user.id
    pbudget.approved_at = utcnow()
    prog = db.get(Program, program_id)
    if prog and prog.status in ("planning", "pending_approval"):
        prog.status = "approved"
    log_audit(
        db,
        action="budget.approve",
        entity_type="program_budget",
        entity_id=pbudget.id,
        program_id=program_id,
        summary="اعتماد ميزانية البرنامج",
        actor=user,
    )
    db.commit()
    return {"program_id": program_id, "budget_status": pbudget.status, "message": "تم اعتماد ميزانية البرنامج بنجاح."}


@router.post("/program/{program_id}/transfer")
def transfer_budget_between_items(
    program_id: int,
    payload: BudgetTransferRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Transfer approved budget between two items within the same program with full audit & revision log."""
    assert_permission(db, user, "budgets.edit", program_id=program_id)
    if payload.from_item_id == payload.to_item_id:
        raise HTTPException(status_code=400, detail="لا يمكن التحويل من وإلى نفس بند الميزانية.")

    src = db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == payload.from_item_id, BudgetItem.program_id == program_id))
    dst = db.scalar(select(BudgetItem).options(selectinload(BudgetItem.category)).where(BudgetItem.id == payload.to_item_id, BudgetItem.program_id == program_id))
    if not src or not dst:
        raise HTTPException(status_code=404, detail="أحد بنود الميزانية المحددة غير موجود في هذا البرنامج.")

    prog = db.get(Program, program_id)
    amt = quantize_money(payload.amount)
    src_metrics = compute_budget_item_metrics(db, src)
    if amt > src_metrics["remaining_available_for_commitment"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"الرصيد المتاح للتحويل في البند المصدر ({src_metrics['remaining_available_for_commitment']:,.2f}) "
                f"أقل من المبلغ المطلوب ({amt:,.2f})."
            ),
        )

    old_src, old_dst = quantize_money(src.approved_amount), quantize_money(dst.approved_amount)
    new_src, new_dst = quantize_money(old_src - amt), quantize_money(old_dst + amt)
    src_base, src_rate, _ = convert_to_base(db, new_src, prog.currency_code)
    dst_base, dst_rate, _ = convert_to_base(db, new_dst, prog.currency_code)

    src.approved_amount, src.approved_amount_base, src.exchange_rate_used = new_src, src_base, src_rate
    dst.approved_amount, dst.approved_amount_base, dst.exchange_rate_used = new_dst, dst_base, dst_rate

    src_name = src.custom_name_ar or (src.category.name_ar if src.category else f"#{src.id}")
    dst_name = dst.custom_name_ar or (dst.category.name_ar if dst.category else f"#{dst.id}")
    reason = f"مناقلة ميزانية ({src_name} ← {dst_name}): {payload.reason.strip()}"

    db.add(BudgetRevisionLog(budget_item_id=src.id, program_id=program_id, old_name=src_name, new_name=src_name, old_amount=old_src, new_amount=new_src, reason=reason, changed_by_id=user.id))
    db.add(BudgetRevisionLog(budget_item_id=dst.id, program_id=program_id, old_name=dst_name, new_name=dst_name, old_amount=old_dst, new_amount=new_dst, reason=reason, changed_by_id=user.id))
    log_audit(
        db,
        action="budget.transfer",
        entity_type="program",
        entity_id=program_id,
        program_id=program_id,
        summary=f"مناقلة {amt:,.2f} {prog.currency_code} من بند ({src_name}) إلى ({dst_name})",
        before={"from_item": str(old_src), "to_item": str(old_dst)},
        after={"from_item": str(new_src), "to_item": str(new_dst)},
        actor=user,
    )
    db.commit()
    return {
        "message": "تمت مناقلة الميزانية بنجاح وتوثيقها في سجل التعديلات.",
        "from_item": {k: (str(v) if isinstance(v, Decimal) else v) for k, v in compute_budget_item_metrics(db, src).items()},
        "to_item": {k: (str(v) if isinstance(v, Decimal) else v) for k, v in compute_budget_item_metrics(db, dst).items()},
    }

