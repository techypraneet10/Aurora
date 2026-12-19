# AURORA — Safe Query Cache Security Report

## Architecture (`app/services/query_cache.py`)
- **Bounded Local LRU+TTL Cache:** `max_entries = 128`, `ttl_seconds = 300` (no Redis added for single-worker deployment).
- **Authorization-Bound Keys:** SHA-256 over `workspace_id`, sorted `authorized_dataset_ids`, `dataset_version`, `catalog_version`, `dialect`, `semantic_intent`, normalized SQL, `bound_params`, `model_id`, and `prompt_version`.
- **Fail-Closed & Non-Eviction Isolation:**
  - `get(key, expected_workspace_id)` verifies `entry["workspace_id"] == expected_workspace_id` and returns `None` without evicting another workspace's entry on mismatch.
  - Failed, unauthorized, or incomplete responses (`status != "success"`) are never cached.
  - `governance.py` calls `safe_query_cache.invalidate_workspace(ctx.workspace_id)` immediately on dataset permission mutations.
- **Verification:** `test_phase6_3_safe_query_cache_isolation_and_invalidation` verified cross-workspace isolation, failed-query non-caching, and workspace invalidation.
