import math
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple


def _norm_val(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, str):
        return v.strip()
    return v


def _values_match(exp_v: Any, act_v: Any, tolerance: float = 0.05) -> bool:
    ev = _norm_val(exp_v)
    av = _norm_val(act_v)
    if ev is None and av is None:
        return True
    if ev is None or av is None:
        return False
    if isinstance(ev, (int, float)) and isinstance(av, (int, float)):
        return abs(float(ev) - float(av)) <= max(tolerance, abs(float(ev)) * 0.002)
    es = str(ev).lower()
    as_ = str(av).lower()
    null_aliases = {"unknown", "unattributed", "n/a", "null"}
    if es in null_aliases and as_ in null_aliases:
        return True
    return es == as_


def _row_values_signature(row: Dict[str, Any]) -> Tuple:
    return tuple(sorted(str(_norm_val(v)).lower() for v in row.values()))


def _row_matches_ignoring_col_names(exp_row: Dict[str, Any], act_row: Dict[str, Any], tolerance: float) -> bool:
    # Match each expected value to at least one value in act_row (handles alias differences)
    act_vals = list(act_row.values())
    used = set()
    for ev in exp_row.values():
        matched = False
        for idx, av in enumerate(act_vals):
            if idx not in used and _values_match(ev, av, tolerance):
                used.add(idx)
                matched = True
                break
        if not matched:
            return False
    return True


def compare_records(
    expected: List[Dict[str, Any]],
    actual: List[Dict[str, Any]],
    ordered: bool = False,
    tolerance: float = 0.05,
) -> Tuple[bool, str]:
    """
    Compare expected reference SQL records against actual query records,
    normalizing column aliases, numeric precision, and row order (unless ordered=True).
    """
    if not expected and not actual:
        return True, "Both empty"
    if len(expected) == 1 and len(actual) == 1 and len(expected[0]) == 1 and len(actual[0]) == 1:
        ev = next(iter(expected[0].values()))
        av = next(iter(actual[0].values()))
        if _values_match(ev, av, tolerance):
            return True, "Scalar match"
        return False, f"Scalar mismatch: expected {ev}, got {av}"

    if len(actual) < len(expected):
        return False, f"Row count mismatch: expected {len(expected)}, got {len(actual)}"

    # For top-N queries, compare top len(expected) rows when ordered=True
    act_slice = actual[: len(expected)] if ordered else actual
    if len(act_slice) != len(expected):
        return False, f"Row count mismatch: expected {len(expected)}, got {len(actual)}"

    if ordered:
        for i, (er, ar) in enumerate(zip(expected, act_slice)):
            if not _row_matches_ignoring_col_names(er, ar, tolerance):
                return False, f"Ordered row {i} mismatch: expected {er}, got {ar}"
        return True, "Ordered match"

    # Unordered: greedy bipartite match
    remaining = list(act_slice)
    for er in expected:
        found_idx = None
        for idx, ar in enumerate(remaining):
            if _row_matches_ignoring_col_names(er, ar, tolerance):
                found_idx = idx
                break
        if found_idx is None:
            return False, f"Expected row not found in actual results: {er}"
        remaining.pop(found_idx)
    return True, "Unordered match"


def compute_percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    if len(s) == 1:
        return round(s[0], 2)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(s[int(k)], 2)
    return round(s[f] * (c - k) + s[c] * (k - f), 2)
