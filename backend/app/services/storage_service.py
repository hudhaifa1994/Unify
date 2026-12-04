import hashlib
import re
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.auth import User
from app.models.operations import Attachment
from app.services.audit_service import log_audit

ALLOWED_MIME_PREFIXES = ("image/", "application/pdf")


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9\u0600-\u06FF._-]", "_", base)
    return cleaned[:140] or "attachment.bin"


def save_bytes_attachment(
    db: Session,
    *,
    content: bytes,
    original_filename: str,
    content_type: str,
    entity_type: str,
    entity_id: int,
    doc_type: str = "general",
    program_id: Optional[int] = None,
    actor: Optional[User] = None,
) -> Attachment:
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="الملف المرفوع فارغ.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"حجم الملف يتجاوز الحد الأقصى المسموح ({settings.MAX_UPLOAD_SIZE_MB} ميغابايت).",
        )

    ext = Path(original_filename).suffix.lower()
    allowed_exts = {e.strip().lower() for e in settings.ALLOWED_UPLOAD_EXTENSIONS.split(",") if e.strip()}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"نوع الملف ({ext}) غير مسموح به. الأنواع المسموحة: {', '.join(sorted(allowed_exts))}",
        )

    if content_type and not any(content_type.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise HTTPException(status_code=400, detail="يُسمح فقط برفع ملفات PDF والصور.")

    # Organize by program / year / doc_type (Section 6)
    prog_folder = f"program_{program_id}" if program_id else "general"
    year_folder = str(date.today().year)
    safe_doc = re.sub(r"[^a-zA-Z0-9_-]", "", doc_type) or "general"
    unique_name = f"{uuid.uuid4().hex[:12]}_{_safe_filename(original_filename)}"

    rel_path = Path(prog_folder) / year_folder / safe_doc / unique_name
    if settings.STORAGE_BACKEND.lower() == "s3" and settings.S3_BUCKET_NAME:
        _put_s3_object(str(rel_path).replace("\\", "/"), content, content_type or "application/octet-stream")
    else:
        storage_root = Path(settings.STORAGE_ROOT)
        abs_path = storage_root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_bytes(content)

    digest = hashlib.sha256(content).hexdigest()
    att = Attachment(
        program_id=program_id,
        entity_type=entity_type,
        entity_id=entity_id,
        doc_type=safe_doc,
        original_filename=original_filename,
        stored_path=str(rel_path),
        content_type=content_type or "application/octet-stream",
        size_bytes=len(content),
        sha256=digest,
        uploaded_by_id=actor.id if actor else None,
    )
    db.add(att)
    db.flush()

    log_audit(
        db,
        action="attachment.upload",
        entity_type=entity_type,
        entity_id=entity_id,
        program_id=program_id,
        summary=f"رفع مرفق {original_filename} ({len(content)} بايت)",
        after={"attachment_id": att.id, "sha256": digest},
        actor=actor,
    )
    return att


async def save_upload_file(
    db: Session,
    *,
    file: UploadFile,
    entity_type: str,
    entity_id: int,
    doc_type: str = "general",
    program_id: Optional[int] = None,
    actor: Optional[User] = None,
) -> Attachment:
    content = await file.read()
    return save_bytes_attachment(
        db,
        content=content,
        original_filename=file.filename or "upload.pdf",
        content_type=file.content_type or "application/octet-stream",
        entity_type=entity_type,
        entity_id=entity_id,
        doc_type=doc_type,
        program_id=program_id,
        actor=actor,
    )


def resolve_attachment_path(att: Attachment) -> Path:
    return Path(settings.STORAGE_ROOT) / att.stored_path


def _s3_client():
    try:
        import boto3  # type: ignore
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="حزمة boto3 غير مثبتة لاستخدام تخزين S3.") from exc
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL or None,
        aws_access_key_id=settings.S3_ACCESS_KEY or None,
        aws_secret_access_key=settings.S3_SECRET_KEY or None,
    )


def _put_s3_object(key: str, data: bytes, content_type: str) -> None:
    client = _s3_client()
    client.put_object(Bucket=settings.S3_BUCKET_NAME, Key=key, Body=data, ContentType=content_type)


def read_attachment_bytes(att: Attachment) -> bytes:
    if settings.STORAGE_BACKEND.lower() == "s3" and settings.S3_BUCKET_NAME:
        client = _s3_client()
        obj = client.get_object(Bucket=settings.S3_BUCKET_NAME, Key=att.stored_path.replace("\\", "/"))
        return obj["Body"].read()
    path = resolve_attachment_path(att)
    if not path.exists():
        raise HTTPException(status_code=404, detail="ملف المرفق غير موجود على الخادم.")
    return path.read_bytes()

