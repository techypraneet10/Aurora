"""
Bounded, Authorization-Scoped Local LRU+TTL Query Cache (Phase 6.3).
Cache keys bind workspace_id, authorized dataset scope, dataset/catalog versions,
dialect, semantic intent, normalized SQL, bound parameters, and model/prompt versions.
"""
import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, List, Optional


class SafeQueryCache:
    def __init__(self, max_entries: int = 128, ttl_seconds: int = 300) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._store: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._hits = 0
        self._misses = 0

    @staticmethod
    def build_key(
        *,
        workspace_id: str,
        authorized_dataset_ids: List[str],
        dataset_version: str,
        catalog_version: str,
        dialect: str,
        semantic_intent: Dict[str, Any],
        normalized_query: str,
        bound_params: Optional[Dict[str, Any]],
        model_id: str,
        prompt_version: str,
    ) -> str:
        payload = {
            "workspace_id": workspace_id,
            "authorized_dataset_ids": sorted(authorized_dataset_ids),
            "dataset_version": dataset_version,
            "catalog_version": catalog_version,
            "dialect": dialect,
            "semantic_intent": semantic_intent,
            "normalized_query": " ".join((normalized_query or "").split()),
            "bound_params": bound_params or {},
            "model_id": model_id,
            "prompt_version": prompt_version,
        }
        raw = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str, *, expected_workspace_id: str) -> Optional[Dict[str, Any]]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                self._misses += 1
                return None
            if now >= entry["expires_at"]:
                self._store.pop(key, None)
                self._misses += 1
                return None
            if entry["workspace_id"] != expected_workspace_id:
                self._misses += 1
                return None
            self._store.move_to_end(key)
            self._hits += 1
            return dict(entry["value"])

    def set(self, key: str, value: Dict[str, Any], *, workspace_id: str) -> None:
        # Never cache failed, unauthorized, or incomplete results
        if value.get("status") != "success":
            return
        now = time.monotonic()
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = {
                "workspace_id": workspace_id,
                "expires_at": now + self._ttl_seconds,
                "value": dict(value),
            }
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def invalidate_workspace(self, workspace_id: str) -> int:
        with self._lock:
            keys = [k for k, v in self._store.items() if v["workspace_id"] == workspace_id]
            for k in keys:
                self._store.pop(k, None)
            return len(keys)

    def invalidate_all(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "entries": len(self._store),
                "max_entries": self._max_entries,
                "ttl_seconds": self._ttl_seconds,
                "hits": self._hits,
                "misses": self._misses,
            }


safe_query_cache = SafeQueryCache()
