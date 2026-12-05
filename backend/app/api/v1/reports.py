from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_user_accessible_program_ids, require_permission
from app.models.auth import User
from app.services.audit_service import log_audit
from app.services.report_service import (
    REPORT_TITLES,
    build_report_data,
    export_report_csv,
    export_report_excel,
    export_report_pdf,
)

router = APIRouter(prefix="/reports", tags=["التقارير والتحليلات المالية | Reports"])


@router.get("/catalog")
def get_report_catalog(user: User = Depends(require_permission("reports.view"))):
    return [{"key": k, "title_ar": v} for k, v in REPORT_TITLES.items()]


@router.get("/{report_key}")
def get_report(
    report_key: str,
    program_id: Optional[int] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    beneficiary_id: Optional[int] = Query(default=None),
    beneficiary_name: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    user: User = Depends(require_permission("reports.view")),
    db: Session = Depends(get_db),
):
    if report_key not in REPORT_TITLES:
        raise HTTPException(status_code=404, detail=f"نوع التقرير غير معروف: {report_key}")
    allowed = get_user_accessible_program_ids(db, user)
    return build_report_data(
        db,
        report_key,
        program_id=program_id,
        category_id=category_id,
        beneficiary_id=beneficiary_id,
        beneficiary_name=beneficiary_name,
        status_filter=status,
        date_from=date_from,
        date_to=date_to,
        allowed_program_ids=allowed,
    )


@router.get("/{report_key}/export/{fmt}")
def export_report(
    report_key: str,
    fmt: str,
    program_id: Optional[int] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    beneficiary_id: Optional[int] = Query(default=None),
    beneficiary_name: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    user: User = Depends(require_permission("reports.export")),
    db: Session = Depends(get_db),
):
    if report_key not in REPORT_TITLES:
        raise HTTPException(status_code=404, detail=f"نوع التقرير غير معروف: {report_key}")
    if fmt not in ("pdf", "xlsx", "csv"):
        raise HTTPException(status_code=400, detail="صيغة التصدير يجب أن تكون pdf أو xlsx أو csv.")

    allowed = get_user_accessible_program_ids(db, user)
    data = build_report_data(
        db,
        report_key,
        program_id=program_id,
        category_id=category_id,
        beneficiary_id=beneficiary_id,
        beneficiary_name=beneficiary_name,
        status_filter=status,
        date_from=date_from,
        date_to=date_to,
        allowed_program_ids=allowed,
    )
    log_audit(
        db,
        action=f"report.export.{fmt}",
        entity_type="report",
        entity_id=report_key,
        program_id=program_id,
        summary=f"تصدير تقرير {REPORT_TITLES[report_key]} بصيغة {fmt.upper()}",
        actor=user,
    )
    db.commit()

    if fmt == "pdf":
        content = export_report_pdf(data)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="al_akkad_{report_key}.pdf"'},
        )
    if fmt == "xlsx":
        content = export_report_excel(data)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="al_akkad_{report_key}.xlsx"'},
        )
    content = export_report_csv(data)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="al_akkad_{report_key}.csv"'},
    )
