import re
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from app.utils.logger import logger


class PandasAnalysisService:
    """
    Empirical statistical analysis engine for SQL query results.
    Computes summary metrics, group rankings, concentration/Pareto distributions,
    period-over-period time series trends, and statistical anomaly detection.
    """

    PERIOD_COLUMN_PATTERNS = [
        re.compile(r"^(order_)?(purchase_)?(year|month|date|day|period|timestamp|time)$", re.IGNORECASE),
        re.compile(r".*(date|month|year|period|quarter).*", re.IGNORECASE),
    ]

    DATE_STRING_PATTERN = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")

    @classmethod
    def analyze_query_results(
        cls,
        records: List[Dict[str, Any]],
        columns: List[str],
    ) -> Dict[str, Any]:
        """
        Analyzes a list of records from SQL query execution using Pandas.
        """
        if not records:
            return {
                "status": "empty",
                "row_count": 0,
                "column_count": len(columns),
                "numeric_summaries": {},
                "group_comparisons": None,
                "trend_analysis": None,
                "anomalies": [],
                "missing_values": {c: {"null_count": 0, "null_pct": 0.0} for c in columns},
            }

        df = pd.DataFrame(records)

        # 1. Missing Value Analysis
        missing_values = {}
        for col in df.columns:
            null_count = int(df[col].isna().sum())
            null_pct = round(float((null_count / len(df)) * 100), 2)
            missing_values[col] = {
                "null_count": null_count,
                "null_pct": null_pct,
            }

        # 2. Identify Column Data Types
        numeric_cols = []
        for col in df.columns:
            # Try converting to numeric if object dtype contains numbers
            if pd.api.types.is_numeric_dtype(df[col]):
                numeric_cols.append(col)
            else:
                try:
                    converted = pd.to_numeric(df[col].dropna(), errors="coerce")
                    if not converted.isna().all() and converted.notna().sum() > (0.8 * len(df)):
                        df[col] = pd.to_numeric(df[col], errors="coerce")
                        numeric_cols.append(col)
                except Exception:
                    pass

        # 3. Numeric Summaries & Outliers
        numeric_summaries: Dict[str, Any] = {}
        anomalies: List[Dict[str, Any]] = []

        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) == 0:
                continue

            count = int(series.count())
            total = float(series.sum())
            mean = float(series.mean())
            std = float(series.std()) if len(series) > 1 else 0.0
            median = float(series.median())
            q25 = float(series.quantile(0.25))
            q75 = float(series.quantile(0.75))
            iqr = q75 - q25
            col_min = float(series.min())
            col_max = float(series.max())

            # Skewness
            skew = float(series.skew()) if len(series) > 2 else 0.0

            numeric_summaries[col] = {
                "count": count,
                "sum": round(total, 2),
                "mean": round(mean, 2),
                "median": round(median, 2),
                "std": round(std, 2),
                "min": round(col_min, 2),
                "max": round(col_max, 2),
                "q25": round(q25, 2),
                "q75": round(q75, 2),
                "iqr": round(iqr, 2),
                "skewness": round(skew, 2),
            }

            # Anomaly Detection using IQR rule (Upper and Lower bounds)
            if iqr > 0 and len(series) >= 5:
                upper_bound = q75 + (1.5 * iqr)
                lower_bound = q25 - (1.5 * iqr)

                for idx, val in series.items():
                    label_val = str(df.iloc[idx].get(df.columns[0], f"Row {idx+1}"))
                    if val > upper_bound:
                        anomalies.append({
                            "column": col,
                            "value": round(float(val), 2),
                            "label": label_val,
                            "type": "high_outlier",
                            "description": f"Value {round(float(val), 2)} in '{col}' exceeds upper bound ({round(upper_bound, 2)}).",
                        })
                    elif val < lower_bound:
                        anomalies.append({
                            "column": col,
                            "value": round(float(val), 2),
                            "label": label_val,
                            "type": "low_outlier",
                            "description": f"Value {round(float(val), 2)} in '{col}' is below lower bound ({round(lower_bound, 2)}).",
                        })

        # 4. Group Comparisons / Concentration (if categorical + numeric)
        group_comparisons = None
        categorical_cols = [c for c in df.columns if c not in numeric_cols]

        if categorical_cols and numeric_cols:
            cat_col = categorical_cols[0]
            num_col = numeric_cols[0]

            # Look for metric columns like revenue, price, sales, orders, count
            preferred_metrics = [c for c in numeric_cols if any(k in c.lower() for k in ["revenue", "price", "sales", "order", "total", "count"])]
            if preferred_metrics:
                num_col = preferred_metrics[0]

            total_val = float(df[num_col].sum())
            if total_val > 0:
                rankings = []
                for _, row in df.iterrows():
                    val = float(row[num_col]) if pd.notna(row[num_col]) else 0.0
                    pct_share = round((val / total_val) * 100, 2)
                    rankings.append({
                        "category": str(row[cat_col]),
                        "value": round(val, 2),
                        "share_pct": pct_share,
                    })

                # Sort descending
                rankings.sort(key=lambda x: x["value"], reverse=True)

                # Pareto concentration: share of top 3
                top_3_share = sum(r["share_pct"] for r in rankings[:3]) if len(rankings) >= 3 else 100.0
                ratio_top_to_second = (
                    round(rankings[0]["value"] / rankings[1]["value"], 2)
                    if len(rankings) >= 2 and rankings[1]["value"] > 0
                    else 1.0
                )

                group_comparisons = {
                    "category_column": cat_col,
                    "metric_column": num_col,
                    "total_sum": round(total_val, 2),
                    "top_contributor": rankings[0] if rankings else None,
                    "bottom_contributor": rankings[-1] if rankings else None,
                    "top_3_share_pct": round(top_3_share, 2),
                    "top_to_second_ratio": ratio_top_to_second,
                    "rankings": rankings[:10],
                }

        # 5. Trend & Time Series Analysis
        trend_analysis = None
        period_col = cls._find_period_column(df)

        if period_col and numeric_cols:
            metric_col = [c for c in numeric_cols if c != period_col][0] if len(numeric_cols) > 1 else numeric_cols[0]

            try:
                # Sort dataframe by period
                ts_df = df.copy()
                ts_df = ts_df.sort_values(by=period_col)

                periods = ts_df[period_col].astype(str).tolist()
                values = ts_df[metric_col].fillna(0.0).tolist()

                if len(periods) >= 3:
                    # Period changes
                    period_series = pd.Series(values, index=periods)
                    pct_changes = period_series.pct_change() * 100

                    period_metrics = []
                    for p, val, chg in zip(periods, values, pct_changes):
                        period_metrics.append({
                            "period": str(p),
                            "value": round(float(val), 2),
                            "pct_change": round(float(chg), 2) if pd.notna(chg) else 0.0,
                        })

                    # Trend classification
                    peak_idx = int(np.argmax(values))
                    trough_idx = int(np.argmin(values))

                    first_val = values[0]
                    last_val = values[-1]
                    growth_rate = round(((last_val - first_val) / first_val * 100), 2) if first_val > 0 else 0.0

                    if growth_rate > 50:
                        direction = "strong_growth"
                    elif growth_rate > 5:
                        direction = "steady_growth"
                    elif growth_rate < -50:
                        direction = "sharp_decline"
                    elif growth_rate < -5:
                        direction = "declining"
                    else:
                        direction = "stable"

                    trend_analysis = {
                        "has_trend": True,
                        "period_column": period_col,
                        "metric_column": metric_col,
                        "trend_direction": direction,
                        "total_periods": len(periods),
                        "overall_growth_pct": growth_rate,
                        "peak_period": periods[peak_idx],
                        "peak_value": round(float(values[peak_idx]), 2),
                        "trough_period": periods[trough_idx],
                        "trough_value": round(float(values[trough_idx]), 2),
                        "period_metrics": period_metrics,
                    }
            except Exception as e:
                logger.warning(f"Error computing time series trend: {e}")

        return {
            "status": "success",
            "row_count": len(df),
            "column_count": len(df.columns),
            "numeric_summaries": numeric_summaries,
            "group_comparisons": group_comparisons,
            "trend_analysis": trend_analysis,
            "anomalies": anomalies[:8],  # limit top anomalies
            "missing_values": missing_values,
        }

    @classmethod
    def _find_period_column(cls, df: pd.DataFrame) -> Optional[str]:
        """
        Determines whether any column represents dates, months, or years.
        """
        # Check column names against patterns
        for col in df.columns:
            for pattern in cls.PERIOD_COLUMN_PATTERNS:
                if pattern.match(str(col)):
                    return col

        # Check values in first few rows
        for col in df.columns:
            sample_vals = df[col].dropna().head(3).astype(str).tolist()
            if sample_vals and all(cls.DATE_STRING_PATTERN.match(v) for v in sample_vals):
                return col

        return None


pandas_analysis_service = PandasAnalysisService()

