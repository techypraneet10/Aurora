from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from app.config import get_settings
from app.schemas.analytics import (
    AnalyticsOverview,
    ColumnSummary,
    DatasetSummaryResponse,
    NumericSummary,
    OrderRecord,
)
from app.utils.logger import logger

settings = get_settings()


class DatasetService:
    """
    Business intelligence service for Olist dataset ingestion,
    exploratory data analysis (Pandas), and statistical modeling (Scikit-Learn).
    """

    def __init__(self) -> None:
        self.data_dir: Path = settings.DATA_DIR
        self._df_cache: Dict[str, pd.DataFrame] = {}

    def get_dataset_path(self, filename: str = "sample_orders.csv") -> Path:
        """Resolve full filesystem path for an Olist dataset file."""
        return self.data_dir / filename

    def load_dataset(self, filename: str = "sample_orders.csv") -> pd.DataFrame:
        """
        Loads CSV dataset into a Pandas DataFrame with caching.
        """
        if filename in self._df_cache:
            return self._df_cache[filename]

        file_path = self.get_dataset_path(filename)
        if not file_path.exists():
            raise FileNotFoundError(f"Dataset file not found at {file_path}")

        logger.info(f"Loading dataset from: {file_path}")
        df = pd.read_csv(file_path)
        self._df_cache[filename] = df
        return df

    def get_summary(self, filename: str = "sample_orders.csv") -> DatasetSummaryResponse:
        """
        Calculates comprehensive statistical profile and data dictionary.
        """
        df = self.load_dataset(filename)

        # 1. Column Metadata
        columns: List[ColumnSummary] = []
        for col in df.columns:
            non_null = int(df[col].count())
            unique_cnt = int(df[col].nunique())
            sample_vals = [
                str(v) if not pd.isna(v) else None
                for v in df[col].dropna().head(3).tolist()
            ]
            columns.append(
                ColumnSummary(
                    name=col,
                    dtype=str(df[col].dtype),
                    non_null_count=non_null,
                    unique_count=unique_cnt,
                    sample_values=sample_vals,
                )
            )

        # 2. Numeric Summaries
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        numeric_summaries: Dict[str, NumericSummary] = {}
        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) > 0:
                numeric_summaries[col] = NumericSummary(
                    mean=round(float(series.mean()), 2),
                    std=round(float(series.std()), 2) if len(series) > 1 else 0.0,
                    min=round(float(series.min()), 2),
                    q25=round(float(series.quantile(0.25)), 2),
                    median=round(float(series.median()), 2),
                    q75=round(float(series.quantile(0.75)), 2),
                    max=round(float(series.max()), 2),
                )

        # 3. Categorical Distributions
        category_counts: Dict[str, Dict[str, int]] = {}
        cat_candidates = ["customer_state", "payment_type", "order_status", "product_category_name"]
        for cat in cat_candidates:
            if cat in df.columns:
                counts = df[cat].value_counts().head(8).to_dict()
                category_counts[cat] = {str(k): int(v) for k, v in counts.items()}

        # 4. Correlation Matrix (Numeric)
        correlations: Dict[str, Dict[str, float]] = {}
        if len(numeric_cols) > 1:
            corr_matrix = df[numeric_cols].corr().fillna(0.0)
            for row_col in corr_matrix.index:
                correlations[str(row_col)] = {
                    str(c): round(float(corr_matrix.loc[row_col, c]), 3)
                    for c in corr_matrix.columns
                }

        # 5. Sample Records
        sample_records = df.head(10).replace({np.nan: None}).to_dict(orient="records")

        return DatasetSummaryResponse(
            dataset_name=filename,
            total_rows=len(df),
            total_columns=len(df.columns),
            columns=columns,
            numeric_summaries=numeric_summaries,
            category_counts=category_counts,
            correlations=correlations,
            sample_records=sample_records,
        )

    def get_analytics_overview(self, filename: str = "sample_orders.csv") -> AnalyticsOverview:
        """
        Calculates high-level business intelligence KPIs and distribution charts.
        Directly queries the real Olist SQLite database when available.
        """
        import sqlite3
        from app.services.olist_ingestion import get_sqlite_path
        db_path = get_sqlite_path()

        if db_path.exists():
            try:
                conn = sqlite3.connect(db_path)
                c = conn.cursor()
                tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]

                if "orders" in tables and "order_payments" in tables:
                    total_orders = int(c.execute("SELECT count(*) FROM orders").fetchone()[0])
                    total_revenue = float(c.execute("SELECT coalesce(sum(payment_value), 0.0) FROM order_payments").fetchone()[0])
                    avg_order_value = total_revenue / total_orders if total_orders > 0 else 0.0
                    
                    avg_delivery_res = c.execute(
                        "SELECT avg(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp)) "
                        "FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL"
                    ).fetchone()[0]
                    avg_delivery_days = float(avg_delivery_res) if avg_delivery_res is not None else 0.0

                    avg_rev_res = c.execute("SELECT avg(review_score) FROM order_reviews").fetchone()[0] if "order_reviews" in tables else 0.0
                    avg_review_score = float(avg_rev_res) if avg_rev_res is not None else 0.0

                    # Top categories from order_items + products + translation
                    top_categories = []
                    if "order_items" in tables and "products" in tables:
                        cat_query = """
                            SELECT coalesce(t.product_category_name_english, p.product_category_name, 'other') AS cat,
                                   count(oi.order_id) AS orders_cnt,
                                   sum(oi.price) AS revenue
                            FROM order_items oi
                            JOIN products p ON oi.product_id = p.product_id
                            LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
                            GROUP BY cat
                            ORDER BY revenue DESC
                            LIMIT 5
                        """
                        for row in c.execute(cat_query).fetchall():
                            top_categories.append({
                                "category": str(row[0]),
                                "orders": int(row[1]),
                                "revenue": round(float(row[2]), 2),
                            })

                    # State distribution from customers
                    state_distribution = []
                    if "customers" in tables:
                        for row in c.execute("SELECT customer_state, count(*) FROM customers GROUP BY customer_state ORDER BY count(*) DESC LIMIT 6").fetchall():
                            state_distribution.append({"state": str(row[0]), "count": int(row[1])})

                    # Payment distribution from order_payments
                    payment_distribution = []
                    for row in c.execute("SELECT payment_type, count(*) FROM order_payments GROUP BY payment_type ORDER BY count(*) DESC").fetchall():
                        payment_distribution.append({"type": str(row[0]), "count": int(row[1])})

                    conn.close()
                    return AnalyticsOverview(
                        total_orders=total_orders,
                        total_revenue=round(total_revenue, 2),
                        average_order_value=round(avg_order_value, 2),
                        average_delivery_days=round(avg_delivery_days, 1),
                        average_review_score=round(avg_review_score, 2),
                        top_categories=top_categories,
                        state_distribution=state_distribution,
                        payment_distribution=payment_distribution,
                    )
            except Exception as e:
                logger.warning(f"Falling back to CSV calculation: {e}")

        # Fallback to local CSV file
        df = self.load_dataset(filename)

        total_orders = len(df)
        total_revenue = float(df["payment_value"].sum()) if "payment_value" in df.columns else 0.0
        avg_order_value = float(df["payment_value"].mean()) if "payment_value" in df.columns else 0.0
        avg_delivery_days = float(df["delivery_days"].mean()) if "delivery_days" in df.columns else 0.0
        avg_review_score = float(df["review_score"].mean()) if "review_score" in df.columns else 0.0

        top_categories = []
        if "product_category_name" in df.columns:
            cat_counts = df["product_category_name"].value_counts().head(5)
            for cat, count in cat_counts.items():
                cat_rev = float(df[df["product_category_name"] == cat]["payment_value"].sum()) if "payment_value" in df.columns else 0.0
                top_categories.append({"category": cat, "orders": int(count), "revenue": round(cat_rev, 2)})

        state_distribution = []
        if "customer_state" in df.columns:
            for state, count in df["customer_state"].value_counts().head(6).items():
                state_distribution.append({"state": state, "count": int(count)})

        payment_distribution = []
        if "payment_type" in df.columns:
            for p_type, count in df["payment_type"].value_counts().items():
                payment_distribution.append({"type": p_type, "count": int(count)})

        return AnalyticsOverview(
            total_orders=total_orders,
            total_revenue=round(total_revenue, 2),
            average_order_value=round(avg_order_value, 2),
            average_delivery_days=round(avg_delivery_days, 1),
            average_review_score=round(avg_review_score, 2),
            top_categories=top_categories,
            state_distribution=state_distribution,
            payment_distribution=payment_distribution,
        )

    def perform_cluster_segmentation(self, filename: str = "sample_orders.csv", n_clusters: int = 3) -> Dict[str, Any]:
        """
        Uses Scikit-Learn KMeans clustering on orders to segment purchasing behaviors.
        """
        df = self.load_dataset(filename)
        features = ["payment_value", "freight_value", "delivery_days"]
        available_features = [f for f in features if f in df.columns]

        if len(available_features) < 2 or len(df) < n_clusters:
            return {"status": "insufficient_data"}

        clean_data = df[available_features].dropna()
        scaler = StandardScaler()
        scaled_features = scaler.fit_transform(clean_data)

        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        clean_data["cluster"] = kmeans.fit_predict(scaled_features)

        segments = []
        for cluster_id in range(n_clusters):
            cluster_subset = clean_data[clean_data["cluster"] == cluster_id]
            segments.append({
                "cluster_id": cluster_id,
                "size": int(len(cluster_subset)),
                "avg_payment_value": round(float(cluster_subset["payment_value"].mean()), 2),
                "avg_delivery_days": round(float(cluster_subset["delivery_days"].mean()), 1),
            })

        return {
            "status": "success",
            "clusters_count": n_clusters,
            "segments": segments,
        }


dataset_service = DatasetService()
