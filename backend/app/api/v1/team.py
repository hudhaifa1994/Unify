from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.idempotency import check_idempotency, save_idempotency
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.models.auth import User
from app.models.finance import Payment
from app.models.program import Program
from app.models.team import (
    Contract,
    Entitlement,
    JobRole,
    ProgramTeamMember,
    TeamMember,
)
from app.schemas.all_schemas import (
    ContractCreateRequest,
    EntitlementAdjustmentRequest,
    EntitlementPayRequest,
    JobRoleCreateRequest,
    NotesRequest,
    ProgramTeamAssignRequest,
    ReasonRequest,
    TeamMemberCreateRequest,
    TeamMemberUpdateRequest,
)
from app.services.accounting import compute_budget_item_metrics, get_program_wages_budget_item
from app.services.audit_service import log_audit
from app.services.currency_service import quantize_money
from app.services.entitlement_service import (
    adjust_entitlement,
    approve_entitlement,
    cancel_entitlement,
    create_contract_and_entitlement,
    disburse_entitlement_payment,
    generate_team_member_code,
    reverse_entitlement_payment,
)
from app.services.voucher_service import get_or_create_beneficiary, render_member_statement_pdf

router = APIRouter(prefix="/team", tags=["فريق العمل والمستحقات | Team & Entitlements"])
ZERO = Decimal("0.00")


def _serialize_entitlement(db: Session, ent: Entitlement) -> dict:
    prog = db.get(Program, ent.program_id)
    member = db.get(TeamMember, ent.team_member_id)
    ptm = db.scalar(
        select(ProgramTeamMember).options(selectinload(ProgramTeamMember.job_role)).where(ProgramTeamMember.id == ent.program_team_member_id)
    )
    contract = db.get(Contract, ent.contract_id) if ent.contract_id else None
    pays = list(
        db.scalars(
            select(Payment).options(selectinload(Payment.voucher)).where(Payment.entitlement_id == ent.id).order_by(Payment.payment_date.desc())
        ).all()
    )
    return {
        "id": ent.id,
        "code": ent.code,
        "program_id": ent.program_id,
        "program_name": prog.name if prog else f"#{ent.program_id}",
        "budget_item_id": ent.budget_item_id,
        "team_member_id": ent.team_member_id,
        "team_member_name": member.full_name if member else "—",
        "team_member_code": member.internal_code if member else "—",
        "job_role_name": ptm.job_role.name_ar if ptm and ptm.job_role else "—",
        "program_team_member_id": ent.program_team_member_id,
        "contract_id": ent.contract_id,
        "contract_type": contract.contract_type if contract else None,
        "unit_rate": str(contract.unit_rate) if contract else None,
        "quantity": str(contract.quantity) if contract else None,
        "currency_code": ent.currency_code,
        "gross_amount": str(ent.gross_amount),
        "adjustments_total": str(ent.adjustments_total),
        "net_amount": str(ent.net_amount),
        "paid_amount": str(ent.paid_amount),
        "remaining_amount": str(ent.remaining_amount),
        "net_amount_base": str(ent.net_amount_base),
        "paid_amount_base": str(ent.paid_amount_base),
        "remaining_amount_base": str(ent.remaining_amount_base),
        "status": ent.status,
        "due_date": str(ent.due_date) if ent.due_date else None,
        "last_payment_date": str(ent.last_payment_date) if ent.last_payment_date else None,
        "payments_count": len([p for p in pays if p.status == "completed"]),
        "notes": ent.notes,
        "installments": [
            {
                "id": i.id,
                "sequence_no": i.sequence_no,
                "title": i.title,
                "amount": str(i.amount),
                "paid_amount": str(i.paid_amount),
                "remaining_amount": str(quantize_money(i.amount - i.paid_amount)),
                "due_date": str(i.due_date),
                "status": i.status,
            }
            for i in ent.installments
        ],
        "adjustments": [
            {
                "id": a.id,
                "adjustment_type": a.adjustment_type,
                "amount": str(a.amount),
                "reason": a.reason,
                "created_at": a.created_at.isoformat(),
            }
            for a in ent.adjustments
        ],
        "payments": [
            {
                "id": p.id,
                "amount": str(p.amount),
                "currency_code": p.currency_code,
                "payment_date": str(p.payment_date),
                "payment_method": p.payment_method,
                "voucher_id": p.voucher_id,
                "voucher_number": p.voucher.voucher_number if p.voucher else None,
                "reference_no": p.reference_no,
                "status": p.status,
                "notes": p.notes,
            }
            for p in pays
        ],
    }


# ---------- Job Roles ----------
@router.get("/job-roles")
def list_job_roles(user: User = Depends(require_permission("team.view")), db: Session = Depends(get_db)):
    roles = db.scalars(select(JobRole).where(JobRole.is_active == True).order_by(JobRole.sort_order, JobRole.id)).all()  # noqa: E712
    return [{"id": r.id, "name_ar": r.name_ar, "name_en": r.name_en, "is_default": r.is_default} for r in roles]


@router.post("/job-roles", status_code=201)
def create_job_role(
    payload: JobRoleCreateRequest,
    user: User = Depends(require_permission("team.job_roles.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(JobRole).where(JobRole.name_ar == payload.name_ar.strip())):
        raise HTTPException(status_code=409, detail="هذا الدور الوظيفي موجود مسبقاً.")
    jr = JobRole(name_ar=payload.name_ar.strip(), name_en=payload.name_en, is_default=False, is_active=True)
    db.add(jr)
    db.flush()
    log_audit(db, action="job_role.create", entity_type="job_role", entity_id=jr.id, summary=f"إضافة دور وظيفي: {jr.name_ar}", actor=user)
    db.commit()
    return {"id": jr.id, "name_ar": jr.name_ar, "name_en": jr.name_en, "is_default": jr.is_default}


@router.delete("/job-roles/{role_id}")
def deactivate_job_role(
    role_id: int,
    user: User = Depends(require_permission("team.job_roles.manage")),
    db: Session = Depends(get_db),
):
    jr = db.get(JobRole, role_id)
    if not jr:
        raise HTTPException(status_code=404, detail="الدور الوظيفي غير موجود.")
    jr.is_active = False
    log_audit(db, action="job_role.deactivate", entity_type="job_role", entity_id=jr.id, summary=f"تعطيل دور وظيفي: {jr.name_ar}", actor=user)
    db.commit()
    return {"message": "تم تعطيل الدور الوظيفي بنجاح."}


# ---------- Unified People Directory ----------
@router.get("/members")
def list_team_members(
    search: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("team.view")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(TeamMember)
        .options(selectinload(TeamMember.default_job_role))
        .order_by(TeamMember.id.desc())
    )
    if search:
        stmt = stmt.where(TeamMember.full_name.ilike(f"%{search}%") | TeamMember.internal_code.ilike(f"%{search}%"))
    members = list(db.scalars(stmt).all())
    result = []
    for m in members:
        ents = list(db.scalars(select(Entitlement).where(Entitlement.team_member_id == m.id, Entitlement.status != "cancelled")).all())
        ptms = list(db.scalars(select(ProgramTeamMember).where(ProgramTeamMember.team_member_id == m.id)).all())
        result.append(
            {
                "id": m.id,
                "internal_code": m.internal_code,
                "full_name": m.full_name,
                "phone": m.phone,
                "email": m.email,
                "national_id": m.national_id,
                "bank_account_info": m.bank_account_info,
                "default_job_role_id": m.default_job_role_id,
                "default_job_role_name": m.default_job_role.name_ar if m.default_job_role else None,
                "is_active": m.is_active,
                "notes": m.notes,
                "programs_count": len({p.program_id for p in ptms}),
                "total_entitlements_base": str(quantize_money(sum((quantize_money(e.net_amount_base) for e in ents), ZERO))),
                "total_paid_base": str(quantize_money(sum((quantize_money(e.paid_amount_base) for e in ents), ZERO))),
                "total_remaining_base": str(quantize_money(sum((quantize_money(e.remaining_amount_base) for e in ents), ZERO))),
            }
        )
    return result


@router.post("/members", status_code=201)
def create_team_member(
    payload: TeamMemberCreateRequest,
    user: User = Depends(require_permission("team.manage")),
    db: Session = Depends(get_db),
):
    code = payload.internal_code.strip() if payload.internal_code and payload.internal_code.strip() else generate_team_member_code(db)
    if db.scalar(select(TeamMember).where(TeamMember.internal_code == code)):
        raise HTTPException(status_code=409, detail=f"المعرف الداخلي ({code}) مستخدم لعضو آخر.")

    ben = get_or_create_beneficiary(db, payload.full_name, beneficiary_type="team_member", phone=payload.phone)
    member = TeamMember(
        internal_code=code,
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        email=payload.email,
        national_id=payload.national_id,
        bank_account_info=payload.bank_account_info,
        default_job_role_id=payload.default_job_role_id,
        beneficiary_id=ben.id,
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(member)
    db.flush()
    log_audit(db, action="team_member.create", entity_type="team_member", entity_id=member.id, summary=f"إضافة ملف شخص موحد: {member.full_name} ({member.internal_code})", actor=user)
    db.commit()
    return {"id": member.id, "internal_code": member.internal_code, "full_name": member.full_name, "phone": member.phone}


@router.patch("/members/{member_id}")
def update_team_member(
    member_id: int,
    payload: TeamMemberUpdateRequest,
    user: User = Depends(require_permission("team.manage")),
    db: Session = Depends(get_db),
):
    m = db.get(TeamMember, member_id)
    if not m:
        raise HTTPException(status_code=404, detail="عضو الفريق غير موجود.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(m, field, val)
    log_audit(db, action="team_member.update", entity_type="team_member", entity_id=m.id, summary=f"تحديث ملف الشخص {m.full_name}", actor=user)
    db.commit()
    return {"id": m.id, "internal_code": m.internal_code, "full_name": m.full_name, "is_active": m.is_active}


@router.get("/members/{member_id}/statement")
def get_team_member_cross_program_statement(
    member_id: int,
    user: User = Depends(require_permission("team.view")),
    db: Session = Depends(get_db),
):
    """Unified cross-program statement for a single person across all programs they participated in (Section 7.5.و)."""
    member = db.get(TeamMember, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="عضو الفريق غير موجود.")
    allowed = get_user_accessible_program_ids(db, user)

    ptm_stmt = (
        select(ProgramTeamMember)
        .options(selectinload(ProgramTeamMember.job_role))
        .where(ProgramTeamMember.team_member_id == member_id)
    )
    if allowed is not None:
        ptm_stmt = ptm_stmt.where(ProgramTeamMember.program_id.in_(allowed))
    participations = list(db.scalars(ptm_stmt).all())

    ent_stmt = (
        select(Entitlement)
        .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
        .where(Entitlement.team_member_id == member_id)
        .order_by(Entitlement.id.desc())
    )
    if allowed is not None:
        ent_stmt = ent_stmt.where(Entitlement.program_id.in_(allowed))
    entitlements = list(db.scalars(ent_stmt).all())

    prog_map = {p.id: p for p in db.scalars(select(Program)).all()}
    total_net = quantize_money(sum((quantize_money(e.net_amount_base) for e in entitlements if e.status != "cancelled"), ZERO))
    total_paid = quantize_money(sum((quantize_money(e.paid_amount_base) for e in entitlements if e.status != "cancelled"), ZERO))
    total_rem = quantize_money(sum((quantize_money(e.remaining_amount_base) for e in entitlements if e.status != "cancelled"), ZERO))

    return {
        "member": {
            "id": member.id,
            "internal_code": member.internal_code,
            "full_name": member.full_name,
            "phone": member.phone,
            "email": member.email,
        },
        "summary_base": {
            "programs_count": len({p.program_id for p in participations}),
            "total_entitlements_base": str(total_net),
            "total_paid_base": str(total_paid),
            "total_remaining_base": str(total_rem),
        },
        "participations": [
            {
                "id": p.id,
                "program_id": p.program_id,
                "program_name": prog_map[p.program_id].name if p.program_id in prog_map else f"#{p.program_id}",
                "job_role_name": p.job_role.name_ar if p.job_role else "—",
                "start_date": str(p.start_date) if p.start_date else None,
                "end_date": str(p.end_date) if p.end_date else None,
                "status": p.status,
            }
            for p in participations
        ],
        "entitlements": [_serialize_entitlement(db, e) for e in entitlements],
    }


@router.get("/members/{member_id}/statement/pdf")
def download_member_statement_pdf(
    member_id: int,
    user: User = Depends(require_permission("team.view")),
    db: Session = Depends(get_db),
):
    statement = get_team_member_cross_program_statement(member_id=member_id, user=user, db=db)
    pdf_bytes = render_member_statement_pdf(statement)
    code = statement["member"]["internal_code"]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="statement_{code}.pdf"'},
    )


# ---------- Program Team & Entitlements ----------
@router.get("/program/{program_id}")
def get_program_team_and_entitlements(
    program_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "team.view", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")

    ptms = list(
        db.scalars(
            select(ProgramTeamMember)
            .options(selectinload(ProgramTeamMember.team_member), selectinload(ProgramTeamMember.job_role))
            .where(ProgramTeamMember.program_id == program_id)
            .order_by(ProgramTeamMember.id.desc())
        ).all()
    )
    ents = list(
        db.scalars(
            select(Entitlement)
            .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
            .where(Entitlement.program_id == program_id)
            .order_by(Entitlement.id.desc())
        ).all()
    )

    wages_item = get_program_wages_budget_item(db, program_id)
    wages_metrics = compute_budget_item_metrics(db, wages_item) if wages_item else None

    active_ents = [e for e in ents if e.status != "cancelled"]
    total_agreed = quantize_money(sum((quantize_money(e.net_amount) for e in active_ents), ZERO))
    total_paid = quantize_money(sum((quantize_money(e.paid_amount) for e in active_ents), ZERO))
    total_remaining = quantize_money(sum((quantize_money(e.remaining_amount) for e in active_ents), ZERO))

    return {
        "program_id": program_id,
        "program_name": prog.name,
        "currency_code": prog.currency_code,
        "wages_budget": {
            "budget_item_id": wages_metrics["budget_item_id"],
            "approved_amount": str(wages_metrics["approved_amount"]),
            "committed_unpaid": str(wages_metrics["committed_unpaid"]),
            "actual_spent": str(wages_metrics["actual_spent"]),
            "remaining_cash_budget": str(wages_metrics["remaining_cash_budget"]),
            "remaining_available_for_commitment": str(wages_metrics["remaining_available_for_commitment"]),
        }
        if wages_metrics
        else None,
        "summary": {
            "members_count": len(ptms),
            "total_entitlements": str(total_agreed),
            "total_paid": str(total_paid),
            "total_remaining": str(total_remaining),
            "overdue_count": len([e for e in active_ents if e.status == "overdue"]),
            "team_cost_per_episode": str(
                quantize_money(total_agreed / Decimal(prog.episodes_count)) if prog.episodes_count > 0 else ZERO
            ),
        },
        "members": [
            {
                "id": p.id,
                "team_member_id": p.team_member_id,
                "internal_code": p.team_member.internal_code if p.team_member else "—",
                "full_name": p.team_member.full_name if p.team_member else "—",
                "phone": p.team_member.phone if p.team_member else None,
                "job_role_id": p.job_role_id,
                "job_role_name": p.job_role.name_ar if p.job_role else "—",
                "start_date": str(p.start_date) if p.start_date else None,
                "end_date": str(p.end_date) if p.end_date else None,
                "status": p.status,
                "notes": p.notes,
            }
            for p in ptms
        ],
        "entitlements": [_serialize_entitlement(db, e) for e in ents],
    }


@router.post("/program/{program_id}/assign", status_code=201)
def assign_member_to_program(
    program_id: int,
    payload: ProgramTeamAssignRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "team.manage", program_id=program_id)
    prog = db.get(Program, program_id)
    if not prog or prog.is_deleted:
        raise HTTPException(status_code=404, detail="البرنامج غير موجود.")
    member = db.get(TeamMember, payload.team_member_id)
    if not member:
        raise HTTPException(status_code=404, detail="عضو الفريق غير موجود.")
    role = db.get(JobRole, payload.job_role_id)
    if not role:
        raise HTTPException(status_code=404, detail="الدور الوظيفي غير موجود.")

    existing = db.scalar(
        select(ProgramTeamMember).where(
            ProgramTeamMember.program_id == program_id,
            ProgramTeamMember.team_member_id == payload.team_member_id,
            ProgramTeamMember.job_role_id == payload.job_role_id,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="هذا الشخص مسجل مسبقاً بنفس الدور الوظيفي في هذا البرنامج.")

    ptm = ProgramTeamMember(
        program_id=program_id,
        team_member_id=payload.team_member_id,
        job_role_id=payload.job_role_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(ptm)
    db.flush()

    created_entitlement = None
    if payload.contract_type and payload.unit_rate is not None:
        assert_permission(db, user, "entitlements.create", program_id=program_id)
        _, ent = create_contract_and_entitlement(
            db,
            program_team_member=ptm,
            contract_type=payload.contract_type,
            currency_code=payload.currency_code or prog.currency_code,
            unit_rate=payload.unit_rate,
            quantity=payload.quantity,
            agreed_total_override=payload.agreed_total_override,
            manual_override_reason=payload.manual_override_reason,
            start_date=payload.start_date,
            end_date=payload.end_date,
            due_date=payload.due_date,
            installments=[i.model_dump() for i in payload.installments] if payload.installments else None,
            notes=payload.notes,
            actor=user,
            submit_for_approval=payload.submit_for_approval,
        )
        created_entitlement = _serialize_entitlement(db, ent)

    log_audit(
        db,
        action="program_team.assign",
        entity_type="program_team_member",
        entity_id=ptm.id,
        program_id=program_id,
        summary=f"إضافة {member.full_name} بدور {role.name_ar} إلى برنامج {prog.name}",
        actor=user,
    )
    db.commit()
    return {
        "program_team_member_id": ptm.id,
        "program_id": program_id,
        "team_member_id": member.id,
        "job_role_id": role.id,
        "entitlement": created_entitlement,
    }


@router.get("/entitlements")
def list_all_entitlements(
    program_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("team.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = (
        select(Entitlement)
        .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
        .order_by(Entitlement.id.desc())
    )
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Entitlement.program_id.in_(allowed))
    if program_id is not None:
        stmt = stmt.where(Entitlement.program_id == program_id)
    if status:
        stmt = stmt.where(Entitlement.status == status)
    return [_serialize_entitlement(db, e) for e in db.scalars(stmt).all()]


@router.post("/contracts", status_code=201)
def create_contract_endpoint(
    payload: ContractCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ptm = db.get(ProgramTeamMember, payload.program_team_member_id)
    if not ptm:
        raise HTTPException(status_code=404, detail="مشاركة عضو الفريق في البرنامج غير موجودة.")
    assert_permission(db, user, "entitlements.create", program_id=ptm.program_id)

    _, ent = create_contract_and_entitlement(
        db,
        program_team_member=ptm,
        contract_type=payload.contract_type,
        currency_code=payload.currency_code,
        unit_rate=payload.unit_rate,
        quantity=payload.quantity,
        agreed_total_override=payload.agreed_total_override,
        manual_override_reason=payload.manual_override_reason,
        start_date=payload.start_date,
        end_date=payload.end_date,
        due_date=payload.due_date,
        installments=[i.model_dump() for i in payload.installments] if payload.installments else None,
        notes=payload.notes,
        actor=user,
        submit_for_approval=payload.submit_for_approval,
    )
    db.commit()
    return _serialize_entitlement(db, ent)


@router.post("/entitlements/{entitlement_id}/approve")
def approve_entitlement_endpoint(
    entitlement_id: int,
    payload: NotesRequest = NotesRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ent = db.scalar(
        select(Entitlement)
        .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
        .where(Entitlement.id == entitlement_id)
    )
    if not ent:
        raise HTTPException(status_code=404, detail="المستحق المالي غير موجود.")
    assert_permission(db, user, "entitlements.approve", program_id=ent.program_id)
    approve_entitlement(
        db,
        ent,
        user,
        allow_budget_override=payload.allow_budget_override,
        override_reason=payload.override_reason,
        notes=payload.notes,
    )
    db.commit()
    return _serialize_entitlement(db, ent)


@router.post("/entitlements/{entitlement_id}/adjust")
def adjust_entitlement_endpoint(
    entitlement_id: int,
    payload: EntitlementAdjustmentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ent = db.scalar(
        select(Entitlement)
        .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
        .where(Entitlement.id == entitlement_id)
    )
    if not ent:
        raise HTTPException(status_code=404, detail="المستحق المالي غير موجود.")
    assert_permission(db, user, "entitlements.approve", program_id=ent.program_id)
    adjust_entitlement(
        db,
        ent,
        adjustment_type=payload.adjustment_type,
        amount=payload.amount,
        reason=payload.reason,
        actor=user,
    )
    db.commit()
    return _serialize_entitlement(db, ent)


@router.post("/entitlements/{entitlement_id}/cancel")
def cancel_entitlement_endpoint(
    entitlement_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ent = db.scalar(
        select(Entitlement)
        .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
        .where(Entitlement.id == entitlement_id)
    )
    if not ent:
        raise HTTPException(status_code=404, detail="المستحق المالي غير موجود.")
    assert_permission(db, user, "entitlements.cancel", program_id=ent.program_id)
    cancel_entitlement(db, ent, user, reason=payload.reason)
    db.commit()
    return _serialize_entitlement(db, ent)


@router.post("/entitlements/{entitlement_id}/pay", status_code=201)
def pay_entitlement_endpoint(
    entitlement_id: int,
    payload: EntitlementPayRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ent = db.scalar(
        select(Entitlement)
        .options(selectinload(Entitlement.installments), selectinload(Entitlement.adjustments))
        .where(Entitlement.id == entitlement_id)
    )
    if not ent:
        raise HTTPException(status_code=404, detail="المستحق المالي غير موجود.")
    assert_permission(db, user, "entitlements.pay", program_id=ent.program_id)

    ep = f"POST:/team/entitlements/{entitlement_id}/pay"
    cached = check_idempotency(db, idempotency_key, ep, user.id, payload.model_dump())
    if cached is not None:
        return cached

    payment = disburse_entitlement_payment(
        db,
        ent,
        amount=payload.amount,
        payment_date=payload.payment_date,
        payment_method=payload.payment_method,
        actor=user,
        installment_id=payload.installment_id,
        reference_no=payload.reference_no,
        notes=payload.notes,
        explicit_rate=payload.explicit_rate,
    )
    resp = {
        "payment_id": payment.id,
        "voucher_id": payment.voucher_id,
        "voucher_number": payment.voucher.voucher_number if payment.voucher else None,
        "amount": str(payment.amount),
        "currency_code": payment.currency_code,
        "entitlement": _serialize_entitlement(db, ent),
    }
    save_idempotency(db, idempotency_key, ep, user.id, payload.model_dump(), resp, 201)
    db.commit()
    return resp


@router.post("/payments/{payment_id}/reverse")
def reverse_payment_endpoint(
    payment_id: int,
    payload: ReasonRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = db.scalar(select(Payment).options(selectinload(Payment.voucher)).where(Payment.id == payment_id))
    if not payment:
        raise HTTPException(status_code=404, detail="الدفعة غير موجودة.")
    assert_permission(db, user, "entitlements.cancel", program_id=payment.program_id)
    reverse_entitlement_payment(db, payment, user, reason=payload.reason)
    db.commit()
    return {"payment_id": payment.id, "status": payment.status, "message": "تم عكس الدفعة والسند وتحديث أرصدة المستحق بنجاح."}
