# AURORA V2 — Dataset Attribution & Licensing Guide

## 1. Separation of Intellectual Property & Licenses

1. **Original AURORA Source Code (`app/`, `frontend/src/`, `tests/`, `scripts/`):**
   - **Proposed License (Draft):** MIT License (subject to explicit confirmation by the project authors and internship/academic organization before adding a root `LICENSE` file).
2. **Third-Party Dependencies:**
   - Governed by their respective open-source licenses (BSD, MIT, Apache-2.0, PSF).
3. **Olist Brazilian E-Commerce Public Dataset:**
   - **Source:** Kaggle — `olistbr/brazilian-ecommerce` (`https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce`), published by Olist Store.
   - **Dataset License:** **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (`CC BY-NC-SA 4.0`)**.
   - **Implications:** Requires attribution to Olist, restricts dataset usage to **Non-Commercial** purposes, and requires ShareAlike for derivative dataset distributions. The proposed MIT source-code license for AURORA code **does not** override `CC BY-NC-SA 4.0` for the Olist dataset.
4. **Generated Analytical Outputs & Screenshots:**
   - Derived from Olist data; subject to `CC BY-NC-SA 4.0` non-commercial attribution when redistributing dataset-derived figures.

## 2. Draft MIT Source-Code License (Pending Rights-Holder Approval)

> *Draft only — do not publish as a binding `LICENSE` without author/organization sign-off:*
>
> MIT License — Copyright (c) 2026 AURORA Contributors. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files... (excluding the Olist Brazilian E-Commerce dataset, which remains under CC BY-NC-SA 4.0).

## 3. Dataset Provisioning Instructions

1. Download the 9 Olist CSV files from Kaggle (`olistbr/brazilian-ecommerce`) into `backend/data/olist/`.
2. Verify SHA-256 checksums against `docs/v2/DATASET_MANIFEST.json`.
3. Run `python backend/scripts/run_ingestion.py` (SQLite) or `docker compose --profile ingest run --rm ingest` (PostgreSQL).
