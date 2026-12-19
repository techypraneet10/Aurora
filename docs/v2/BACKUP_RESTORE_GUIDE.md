# AURORA V2 — PostgreSQL Backup & Restore Guide

## 1. Automated Verification Script (`backend/scripts/backup_and_verify_restore.py`)
Verified against live `aurora-postgres`:
- **Backup (`pg_dump -Fc`):** `16,954.9 ms` (`46,690,168` bytes / `~44.5 MB` custom-format dump)
- **Isolated Restore (`pg_restore` into `aurora_restore_verify`):** `21,930.68 ms`
- **Restored Verification:**
  - All 9 Olist tables match (`1,550,922` total records)
  - Merchandise Revenue: `R$ 13,591,643.70`
  - Gross Payment Volume: `R$ 16,008,872.12`
  - Alembic Revision: `004_llmops_telemetry`

## 2. Recommended Schedule & Security
- **Schedule:** Daily automated `pg_dump -Fc` cron + weekly isolated restore drill.
- **Retention:** 7 daily, 4 weekly backups; encrypt at rest (AWS S3 SSE-KMS or encrypted EBS).
- **Limitation:** Never commit `.dump` files to Git; verified local container restore does not replace multi-region DR.
