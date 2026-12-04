"""
CLI Migration Utility for Legacy Prototype (`akkad_accounting_prototype.html`) JSON Exports.
Usage:
    python scripts/migrate_legacy_json.py path/to/akkad-backup-YYYY-MM-DD.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from app.core.database import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.models.auth import User
from app.services.migration_service import migrate_legacy_prototype_data
from app.services.seed_service import seed_core_reference_data


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/migrate_legacy_json.py <legacy_backup.json>")
        sys.exit(1)

    src_path = Path(sys.argv[1])
    if not src_path.exists():
        print(f"Error: File not found: {src_path}")
        sys.exit(1)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_core_reference_data(db)
        admin = db.scalar(select(User).where(User.username == "admin"))
        payload = json.loads(src_path.read_text(encoding="utf-8"))
        report = migrate_legacy_prototype_data(db, payload, actor=admin, create_pre_backup=True)
        db.commit()
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
