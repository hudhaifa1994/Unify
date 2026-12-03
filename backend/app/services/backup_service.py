"""
Full Backup & Verified Restore Service (Database + Attachments + SHA-256 Manifest).
"""
import hashlib
import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, engine
from app.core.security import utcnow
from app.models.auth import User
from app.models.system import BackupRecord
from app.services.audit_service import log_audit


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _export_logical_json(db: Session) -> dict:
    """Export all tables in topological order as portable JSON (works for both PostgreSQL and SQLite)."""
    tables_dump = {}
    for table in Base.metadata.sorted_tables:
        rows = db.execute(table.select()).mappings().all()
        tables_dump[table.name] = [
            {k: (v.isoformat() if hasattr(v, "isoformat") else (str(v) if not isinstance(v, (int, float, bool, str, type(None))) else v)) for k, v in row.items()}
            for row in rows
        ]
    return tables_dump


def create_full_backup(
    db: Session,
    *,
    backup_type: str = "manual",
    notes: Optional[str] = None,
    actor: Optional[User] = None,
) -> BackupRecord:
    backup_dir = Path(settings.BACKUP_ROOT)
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    filename = f"akkad_backup_{backup_type}_{ts}.zip"
    zip_path = backup_dir / filename

    storage_root = Path(settings.STORAGE_ROOT)
    manifest: dict = {
        "system": "AL AKKAD - ACCOUNTING SYSTEM",
        "version": settings.APP_VERSION,
        "created_at": ts,
        "backup_type": backup_type,
        "database_dialect": engine.dialect.name,
        "files": {},
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        # 1. Portable logical JSON snapshot (works on PostgreSQL & SQLite)
        logical_data = _export_logical_json(db)
        logical_path = tmp / "database_logical.json"
        logical_path.write_text(json.dumps(logical_data, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest["files"]["database_logical.json"] = _sha256_file(logical_path)

        # 2. If SQLite file DB, include a consistent hot-backup SQLite binary copy
        sqlite_backup_path = None
        if settings.DATABASE_URL.startswith("sqlite:///"):
            src_db = Path(settings.DATABASE_URL.replace("sqlite:///", ""))
            if src_db.exists():
                sqlite_backup_path = tmp / "database.sqlite"
                src_conn = sqlite3.connect(str(src_db))
                dst_conn = sqlite3.connect(str(sqlite_backup_path))
                src_conn.backup(dst_conn)
                dst_conn.close()
                src_conn.close()
                manifest["files"]["database.sqlite"] = _sha256_file(sqlite_backup_path)

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(logical_path, arcname="database_logical.json")
            if sqlite_backup_path and sqlite_backup_path.exists():
                zf.write(sqlite_backup_path, arcname="database.sqlite")

            # 3. Package all stored attachments
            if storage_root.exists():
                for file_path in storage_root.rglob("*"):
                    if file_path.is_file():
                        rel = f"attachments/{file_path.relative_to(storage_root).as_posix()}"
                        manifest["files"][rel] = _sha256_file(file_path)
                        zf.write(file_path, arcname=rel)

            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    checksum = _sha256_file(zip_path)
    record = BackupRecord(
        filename=filename,
        file_path=str(zip_path),
        size_bytes=zip_path.stat().st_size,
        sha256_checksum=checksum,
        backup_type=backup_type,
        status="completed",
        includes_attachments=True,
        notes=notes,
        created_by_id=actor.id if actor else None,
        verified_at=utcnow(),
    )
    db.add(record)
    db.flush()

    log_audit(
        db,
        action="backup.create",
        entity_type="backup",
        entity_id=record.id,
        summary=f"إنشاء نسخة احتياطية كاملة ({filename})",
        after={"sha256": checksum, "size_bytes": record.size_bytes},
        actor=actor,
    )
    return record


def verify_backup_archive(zip_path: Path) -> dict:
    if not zip_path.exists():
        raise HTTPException(status_code=404, detail="ملف النسخة الاحتياطية غير موجود.")
    if not zipfile.is_zipfile(zip_path):
        raise HTTPException(status_code=400, detail="ملف النسخة الاحتياطية تالف أو ليس بصيغة ZIP صالحة.")

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        if "manifest.json" not in names or "database_logical.json" not in names:
            raise HTTPException(status_code=400, detail="النسخة الاحتياطية تفتقر إلى manifest.json أو بيانات قاعدة البيانات.")
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        mismatches = []
        for fname, expected_hash in manifest.get("files", {}).items():
            if fname not in names:
                mismatches.append(f"missing:{fname}")
                continue
            actual_hash = hashlib.sha256(zf.read(fname)).hexdigest()
            if actual_hash != expected_hash:
                mismatches.append(f"corrupted:{fname}")
        if mismatches:
            raise HTTPException(
                status_code=400,
                detail=f"فشل التحقق من سلامة النسخة الاحتياطية: {', '.join(mismatches[:5])}",
            )
        return {
            "valid": True,
            "files_verified": len(manifest.get("files", {})),
            "created_at": manifest.get("created_at"),
            "version": manifest.get("version"),
        }


def restore_from_backup(db: Session, backup_record: BackupRecord, actor: User) -> dict:
    """Verify backup integrity, take a safety pre-restore snapshot, and restore DB + attachments."""
    zip_path = Path(backup_record.file_path)
    verification = verify_backup_archive(zip_path)

    # 1. Safety pre-restore backup
    pre_backup = create_full_backup(
        db,
        backup_type="pre_restore",
        notes=f"نسخة أمان تلقائية قبل استعادة {backup_record.filename}",
        actor=actor,
    )
    db.commit()

    # 2. Restore attachments & database
    storage_root = Path(settings.STORAGE_ROOT)
    storage_root.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        # Restore attachments
        for member in zf.namelist():
            if member.startswith("attachments/") and not member.endswith("/"):
                rel = member[len("attachments/"):]
                dest = storage_root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(member))

        # Restore database
        if settings.DATABASE_URL.startswith("sqlite:///") and "database.sqlite" in zf.namelist():
            bind = db.get_bind()
            db.close()
            bind.dispose()
            engine.dispose()
            target_db = Path(settings.DATABASE_URL.replace("sqlite:///", ""))
            with tempfile.NamedTemporaryFile(delete=False, suffix=".sqlite") as tf:
                tf.write(zf.read("database.sqlite"))
                tmp_sqlite = Path(tf.name)
            try:
                src_conn = sqlite3.connect(str(tmp_sqlite))
                dst_conn = sqlite3.connect(str(target_db))
                src_conn.backup(dst_conn)
                dst_conn.commit()
                dst_conn.close()
                src_conn.close()
            finally:
                tmp_sqlite.unlink(missing_ok=True)
        else:
            # Logical table restore for PostgreSQL or in-memory SQLite
            logical = json.loads(zf.read("database_logical.json").decode("utf-8"))
            for table in reversed(Base.metadata.sorted_tables):
                db.execute(table.delete())
            for table in Base.metadata.sorted_tables:
                rows = logical.get(table.name, [])
                if rows:
                    db.execute(table.insert(), rows)
            db.commit()

    return {
        "restored_from": backup_record.filename,
        "pre_restore_backup": pre_backup.filename,
        "verification": verification,
    }
