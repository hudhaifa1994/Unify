from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import (
    assert_permission,
    get_current_user,
    get_user_accessible_program_ids,
    require_permission,
)
from app.models.auth import User
from app.models.operations import Attachment
from app.models.program import Program
from app.services.storage_service import read_attachment_bytes, save_upload_file

router = APIRouter(prefix="/attachments", tags=["الأرشيف والمرفقات | Attachments"])


@router.get("")
def list_attachments(
    program_id: Optional[int] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    entity_id: Optional[int] = Query(default=None),
    doc_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: User = Depends(require_permission("attachments.view")),
    db: Session = Depends(get_db),
):
    allowed = get_user_accessible_program_ids(db, user)
    stmt = select(Attachment).order_by(Attachment.created_at.desc())
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Attachment.program_id.in_(allowed))
    if program_id is not None:
        stmt = stmt.where(Attachment.program_id == program_id)
    if entity_type:
        stmt = stmt.where(Attachment.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(Attachment.entity_id == entity_id)
    if doc_type:
        stmt = stmt.where(Attachment.doc_type == doc_type)
    if search:
        stmt = stmt.where(Attachment.original_filename.ilike(f"%{search}%"))

    progs = {p.id: p.name for p in db.scalars(select(Program)).all()}
    return [
        {
            "id": a.id,
            "program_id": a.program_id,
            "program_name": progs.get(a.program_id, "عام") if a.program_id else "عام",
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "doc_type": a.doc_type,
            "original_filename": a.original_filename,
            "content_type": a.content_type,
            "size_bytes": a.size_bytes,
            "sha256": a.sha256,
            "created_at": a.created_at.isoformat(),
        }
        for a in db.scalars(stmt).all()
    ]


@router.post("/upload", status_code=201)
async def upload_attachment(
    file: UploadFile = File(...),
    entity_type: str = Form(...),
    entity_id: int = Form(...),
    doc_type: str = Form(default="general"),
    program_id: Optional[int] = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_permission(db, user, "attachments.upload", program_id=program_id)
    att = await save_upload_file(
        db,
        file=file,
        entity_type=entity_type,
        entity_id=entity_id,
        doc_type=doc_type,
        program_id=program_id,
        actor=user,
    )
    db.commit()
    return {
        "id": att.id,
        "original_filename": att.original_filename,
        "content_type": att.content_type,
        "size_bytes": att.size_bytes,
        "sha256": att.sha256,
        "entity_type": att.entity_type,
        "entity_id": att.entity_id,
        "program_id": att.program_id,
        "doc_type": att.doc_type,
    }


@router.get("/{attachment_id}/download")
def download_attachment(
    attachment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    att = db.get(Attachment, attachment_id)
    if not att:
        raise HTTPException(status_code=404, detail="المرفق غير موجود.")
    assert_permission(db, user, "attachments.view", program_id=att.program_id)
    data = read_attachment_bytes(att)
    return Response(
        content=data,
        media_type=att.content_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{att.original_filename}"'},
    )
