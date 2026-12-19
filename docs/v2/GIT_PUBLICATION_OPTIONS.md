# AURORA V2 — Git Repository History & Publication Options

## Current Repository State

- **Active branch:** `feature/aurora-v2` (local commits up to `v2.0.0-rc.2`).
- **Git object store size:** `50.68 MiB` (`608` loose objects).
- **Largest historical blobs (from `954dd09` / `dc8074d`):**
  - `backend/data/olist/olist_geolocation_dataset.csv`: `58.44 MB` (`61,273,883` bytes)
  - `backend/data/olist/olist_orders_dataset.csv`: `16.84 MB`
  - `backend/data/olist/olist_order_items_dataset.csv`: `14.72 MB`
  - `backend/data/olist/olist_order_reviews_dataset.csv`: `13.68 MB`
  - `backend/data/olist/olist_customers_dataset.csv`: `8.62 MB`
  - `backend/data/olist/olist_order_payments_dataset.csv`: `5.51 MB`
  - `backend/data/olist/olist_products_dataset.csv`: `2.27 MB`

## Publication Options

| Option | Repo Size | Commit Hashes & Tags | Collaborators | Dataset Licensing | GitHub Implications | Recovery |
|---|---|---|---|---|---|---|
| **A. Preserve existing history** | ~51 MiB | Unchanged | Zero disruption | Historical CSVs remain in `954dd09`/`dc8074d` (`CC BY-NC-SA 4.0` attribution required) | Triggers GitHub >50 MB soft warning (under 100 MB hard limit) | N/A |
| **B. Clean public snapshot repo** | <10 MiB | New single initial commit; loses phase history | Clean clone for new users | Zero dataset CSVs redistributed | Zero large-file warnings | Original repo preserved locally |
| **C. Rewrite history (`git filter-repo`)** | <10 MiB | **Rewrites all commit hashes & tags** | Requires force-push & re-clone | Removes CSV blobs from all commits | Clean push, zero warnings | Restore from local mirror backup |
| **D. External dataset provisioning** | N/A (combine w/ B or C) | Keeps code-only repo | Standardize via `DATASET_MANIFEST.json` + Kaggle download | Cleanest legal separation (`CC BY-NC-SA 4.0`) | Recommended for public open-source release | Documented in `DATASET_LICENSE_AND_ATTRIBUTION.md` |

**Recommendation:** Do not rewrite history without explicit authorization and a full local mirror backup. Option **C + D** (strip `backend/data/olist/*.csv` except `sample_orders.csv` after backup) or Option **B + D** provides the cleanest public GitHub repository.
