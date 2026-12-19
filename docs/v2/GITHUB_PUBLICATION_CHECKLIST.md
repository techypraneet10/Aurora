# GitHub Publication Checklist

## 1. Completed Checks
- [x] `README.md` modernized to reflect frozen AURORA architecture, screenshots, setup, and exact benchmark denominators.
- [x] Environment templates (`.env.example`, `backend/.env.example`) verified to contain placeholders only.
- [x] Secret scan across `v1.0-baseline..HEAD` verified `0` real credentials.
- [x] Clean code-only export prepared at `AURORA-Public-Export` (`384` files, `8.02 MB`, zero CSVs/DBs/secrets).
- [x] Personal email addresses, tokens, and private account details excluded from public screenshots and docs.

## 2. Remaining Publication Blockers (Action Required Before Push)
- [ ] **Rights-Holder License Approval:** Review `docs/v2/PROPOSED_MIT_LICENSE_DRAFT.md` and place an approved `LICENSE` file at the repository root.
- [ ] **Dataset Attribution & Redistribution:** Confirm `CC BY-NC-SA 4.0` compliance for Olist dataset instructions (do not bundle raw Olist CSVs in a public code repo).
- [ ] **Historical CSV Blobs in Local Git:** Original local Git history retains historical Olist CSVs (`~58.44 MiB` max blob). Publish from the clean `AURORA-Public-Export` snapshot (or obtain explicit approval before any history rewrite).
- [ ] **Authorization to Publish:** Obtain explicit user authorization before creating/pushing to a public remote repository.
