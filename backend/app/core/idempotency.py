import hashlib
import json
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.operations import IdempotencyRecord


def compute_request_hash(payload: Any) -> str:
    normalized = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def check_idempotency(
    db: Session,
    idempotency_key: Optional[str],
    endpoint: str,
    user_id: int,
    request_payload: Any,
) -> Optional[dict[str, Any]]:
    """
    If `idempotency_key` was already processed for this endpoint & user:
    - If payload hash matches -> return cached response dict (prevents duplicate financial transactions).
    - If payload hash differs -> raise 409 Conflict (key reuse with different payload).
    """
    if not idempotency_key:
        return None
    req_hash = compute_request_hash(request_payload)
    existing = db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.key == idempotency_key,
            IdempotencyRecord.endpoint == endpoint,
            IdempotencyRecord.user_id == user_id,
        )
    )
    if existing:
        if existing.request_hash != req_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="تم استخدام مفتاح منع التكرار (Idempotency-Key) مسبقاً لبيانات مختلفة.",
            )
        return json.loads(existing.response_json)
    return None


def save_idempotency(
    db: Session,
    idempotency_key: Optional[str],
    endpoint: str,
    user_id: int,
    request_payload: Any,
    response_payload: Any,
    status_code: int = 200,
) -> None:
    if not idempotency_key:
        return
    record = IdempotencyRecord(
        key=idempotency_key,
        endpoint=endpoint,
        user_id=user_id,
        request_hash=compute_request_hash(request_payload),
        response_status=status_code,
        response_json=json.dumps(response_payload, default=str, ensure_ascii=False),
    )
    db.add(record)
