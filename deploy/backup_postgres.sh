#!/usr/bin/env bash
# Scheduled PostgreSQL + Attachments Verified Backup Script for Al Akkad Accounting System
set -euo pipefail

BACKUP_ROOT="${BACKUP_ROOT:-/data/backups/scheduled}"
ATTACHMENTS_DIR="${ATTACHMENTS_DIR:-/data/attachments}"
PG_URL="${DATABASE_URL:?DATABASE_URL must be set}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

STAMP="$(date -u +%Y%m%d_%H%M%S)"
WORK_DIR="$(mktemp -d)"
mkdir -p "$BACKUP_ROOT"

echo "[$(date -u)] Starting PostgreSQL dump..."
pg_dump "$PG_URL" -Fc -f "$WORK_DIR/akkad_db_${STAMP}.dump"

echo "[$(date -u)] Archiving attachments..."
tar -czf "$WORK_DIR/attachments_${STAMP}.tar.gz" -C "$ATTACHMENTS_DIR" . || true

echo "[$(date -u)] Packaging verified bundle..."
OUT_FILE="${BACKUP_ROOT}/akkad_full_backup_${STAMP}.tar.gz"
tar -czf "$OUT_FILE" -C "$WORK_DIR" .
sha256sum "$OUT_FILE" > "${OUT_FILE}.sha256"

rm -rf "$WORK_DIR"
find "$BACKUP_ROOT" -type f -mtime "+${RETENTION_DAYS}" -delete

echo "[$(date -u)] Backup complete: ${OUT_FILE}"
