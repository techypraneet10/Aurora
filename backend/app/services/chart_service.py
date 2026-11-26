from typing import Any, Dict, List, Optional
import pandas as pd
from app.utils.logger import logger


class ChartService:
    """
    Determines optimal chart visualization configuration based on query results,
    column semantics, and statistical structure.
    """

    @classmethod
    def generate_chart_config(
        cls,
        records: List[Dict[str, Any]],
        columns: List[str],
        question: str,
        analysis: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Infers the best chart type and constructs structured chart configuration.
        Supported types: 'bar', 'line', 'area', 'pie', 'kpi', 'none'.
        """
        if not records or not columns:
            return {
                "chart_type": "none",
                "title": "No Data to Visualize",
                "x_axis": None,
                "y_axis": None,
                "labels": [],
                "series": [],
                "data": [],
                "available_chart_types": [],
                "summary_kpi": None,
            }

        df = pd.DataFrame(records)

        # 1. Single scalar KPI metric (1 row, 1 numeric column or count)
        if len(df) == 1:
            first_val = df.iloc[0, 0]
            col_name = str(columns[0])
            try:
                num_val = float(first_val)
            except (ValueError, TypeError):
                num_val = None

            if pd.api.types.is_numeric_dtype(df[col_name]) or num_val is not None:
                return {
                    "chart_type": "kpi",
                    "title": question,
                    "x_axis": None,
                    "y_axis": None,
                    "labels": [col_name],
                    "series": [{"key": col_name, "name": col_name.replace("_", " ").title()}],
                    "data": records,
                    "available_chart_types": ["kpi"],
                    "summary_kpi": {
                        "label": col_name.replace("_", " ").title(),
                        "value": num_val if num_val is not None else str(first_val),
                    },
                }

        # Identify numeric and non-numeric columns
        numeric_cols = []
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                numeric_cols.append(col)
            else:
                try:
                    converted = pd.to_numeric(df[col].dropna(), errors="coerce")
                    if not converted.isna().all() and converted.notna().sum() > (0.8 * len(df)):
                        numeric_cols.append(col)
                except Exception:
                    pass

        categorical_cols = [c for c in df.columns if c not in numeric_cols]

        # 2. Time Series Data (e.g. monthly order trends, date periods)
        trend_analysis = (analysis or {}).get("trend_analysis")
        period_col = trend_analysis.get("period_column") if trend_analysis else None

        if not period_col:
            # Check for column names with month, date, year, timestamp
            for col in df.columns:
                lower = str(col).lower()
                if any(k in lower for k in ["month", "date", "year", "period", "timestamp", "day"]):
                    period_col = col
                    break

        if period_col and numeric_cols:
            y_col = [c for c in numeric_cols if c != period_col][0] if len(numeric_cols) > 1 else numeric_cols[0]
            chart_data = records[:50]  # Cap points for crisp rendering

            return {
                "chart_type": "line",
                "title": f"Trend: {y_col.replace('_', ' ').title()} by {period_col.replace('_', ' ').title()}",
                "x_axis": period_col,
                "y_axis": y_col,
                "labels": [period_col, y_col],
                "series": [
                    {
                        "key": y_col,
                        "name": y_col.replace("_", " ").title(),
                        "color": "var(--aurora-cyan)",
                    }
                ],
                "data": chart_data,
                "available_chart_types": ["line", "area", "bar"],
                "summary_kpi": None,
            }

        # 3. Categorical Comparisons (e.g. product categories, customer states)
        if categorical_cols and numeric_cols:
            cat_col = categorical_cols[0]
            # Select the primary metric column (prefer revenue, sales, count, orders, score, price)
            preferred = [c for c in numeric_cols if any(k in c.lower() for k in ["revenue", "sales", "order", "total", "count", "score", "price"])]
            metric_col = preferred[0] if preferred else numeric_cols[0]

            chart_data = records[:15]  # Top categories for clean bar / donut display

            available = ["bar"]
            if len(chart_data) <= 10:
                available.append("pie")

            return {
                "chart_type": "bar",
                "title": f"{metric_col.replace('_', ' ').title()} by {cat_col.replace('_', ' ').title()}",
                "x_axis": cat_col,
                "y_axis": metric_col,
                "labels": [cat_col, metric_col],
                "series": [
                    {
                        "key": metric_col,
                        "name": metric_col.replace("_", " ").title(),
                        "color": "var(--aurora-cyan)",
                    }
                ],
                "data": chart_data,
                "available_chart_types": available,
                "summary_kpi": None,
            }

        # 4. Pure numeric comparisons
        if len(numeric_cols) >= 2:
            x_col = numeric_cols[0]
            y_col = numeric_cols[1]
            return {
                "chart_type": "bar",
                "title": f"{y_col.replace('_', ' ').title()} vs {x_col.replace('_', ' ').title()}",
                "x_axis": x_col,
                "y_axis": y_col,
                "labels": [x_col, y_col],
                "series": [{"key": y_col, "name": y_col.replace("_", " ").title()}],
                "data": records[:25],
                "available_chart_types": ["bar", "line"],
                "summary_kpi": None,
            }

        return {
            "chart_type": "none",
            "title": "Tabular Data (No Optimal Chart Match)",
            "x_axis": None,
            "y_axis": None,
            "labels": columns,
            "series": [],
            "data": [],
            "available_chart_types": [],
            "summary_kpi": None,
        }


chart_service = ChartService()
