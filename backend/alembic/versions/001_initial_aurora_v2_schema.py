"""Initial AURORA V2 PostgreSQL schema (Olist 9 tables + audit & migration logs)

Revision ID: 001_initial_v2
Revises:
Create Date: 2026-12-16
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "001_initial_v2"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Product Category Name Translation
    op.create_table(
        "product_category_name_translation",
        sa.Column("product_category_name", sa.String(100), primary_key=True),
        sa.Column("product_category_name_english", sa.String(100), nullable=False),
    )

    # 2. Customers
    op.create_table(
        "customers",
        sa.Column("customer_id", sa.String(64), primary_key=True),
        sa.Column("customer_unique_id", sa.String(64), nullable=False),
        sa.Column("customer_zip_code_prefix", sa.String(16), nullable=False),
        sa.Column("customer_city", sa.String(100), nullable=False),
        sa.Column("customer_state", sa.String(2), nullable=False),
    )
    op.create_index("ix_customers_unique_id", "customers", ["customer_unique_id"])
    op.create_index("ix_customers_state", "customers", ["customer_state"])

    # 3. Sellers
    op.create_table(
        "sellers",
        sa.Column("seller_id", sa.String(64), primary_key=True),
        sa.Column("seller_zip_code_prefix", sa.String(16), nullable=False),
        sa.Column("seller_city", sa.String(100), nullable=False),
        sa.Column("seller_state", sa.String(2), nullable=False),
    )
    op.create_index("ix_sellers_state", "sellers", ["seller_state"])

    # 4. Products (no hard FK to translation because Olist has NULLs and 2 untranslated categories)
    op.create_table(
        "products",
        sa.Column("product_id", sa.String(64), primary_key=True),
        sa.Column("product_category_name", sa.String(100), nullable=True),
        sa.Column("product_name_lenght", sa.Integer(), nullable=True),
        sa.Column("product_description_lenght", sa.Integer(), nullable=True),
        sa.Column("product_photos_qty", sa.Integer(), nullable=True),
        sa.Column("product_weight_g", sa.Integer(), nullable=True),
        sa.Column("product_length_cm", sa.Integer(), nullable=True),
        sa.Column("product_height_cm", sa.Integer(), nullable=True),
        sa.Column("product_width_cm", sa.Integer(), nullable=True),
    )
    op.create_index("ix_products_category_name", "products", ["product_category_name"])

    # 5. Orders
    op.create_table(
        "orders",
        sa.Column("order_id", sa.String(64), primary_key=True),
        sa.Column("customer_id", sa.String(64), sa.ForeignKey("customers.customer_id"), nullable=False),
        sa.Column("order_status", sa.String(32), nullable=False),
        sa.Column("order_purchase_timestamp", sa.DateTime(), nullable=True),
        sa.Column("order_approved_at", sa.DateTime(), nullable=True),
        sa.Column("order_delivered_carrier_date", sa.DateTime(), nullable=True),
        sa.Column("order_delivered_customer_date", sa.DateTime(), nullable=True),
        sa.Column("order_estimated_delivery_date", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"])
    op.create_index("ix_orders_status", "orders", ["order_status"])
    op.create_index("ix_orders_purchase_ts", "orders", ["order_purchase_timestamp"])

    # 6. Order Items
    op.create_table(
        "order_items",
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.order_id"), nullable=False),
        sa.Column("order_item_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.String(64), sa.ForeignKey("products.product_id"), nullable=False),
        sa.Column("seller_id", sa.String(64), sa.ForeignKey("sellers.seller_id"), nullable=False),
        sa.Column("shipping_limit_date", sa.DateTime(), nullable=True),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("freight_value", sa.Numeric(12, 2), nullable=False),
        sa.PrimaryKeyConstraint("order_id", "order_item_id", name="pk_order_items"),
        sa.CheckConstraint("price >= 0", name="ck_order_items_price_nonneg"),
        sa.CheckConstraint("freight_value >= 0", name="ck_order_items_freight_nonneg"),
    )
    op.create_index("ix_order_items_product_id", "order_items", ["product_id"])
    op.create_index("ix_order_items_seller_id", "order_items", ["seller_id"])

    # 7. Order Payments
    op.create_table(
        "order_payments",
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.order_id"), nullable=False),
        sa.Column("payment_sequential", sa.Integer(), nullable=False),
        sa.Column("payment_type", sa.String(32), nullable=False),
        sa.Column("payment_installments", sa.Integer(), nullable=False),
        sa.Column("payment_value", sa.Numeric(12, 2), nullable=False),
        sa.PrimaryKeyConstraint("order_id", "payment_sequential", name="pk_order_payments"),
        sa.CheckConstraint("payment_sequential >= 1", name="ck_order_payments_seq_pos"),
        sa.CheckConstraint("payment_installments >= 0", name="ck_order_payments_inst_nonneg"),
        sa.CheckConstraint("payment_value >= 0", name="ck_order_payments_val_nonneg"),
    )
    op.create_index("ix_order_payments_type", "order_payments", ["payment_type"])

    # 8. Order Reviews (Composite PK (review_id, order_id) preserves all 99,224 rows)
    op.create_table(
        "order_reviews",
        sa.Column("review_id", sa.String(64), nullable=False),
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.order_id"), nullable=False),
        sa.Column("review_score", sa.Integer(), nullable=False),
        sa.Column("review_comment_title", sa.Text(), nullable=True),
        sa.Column("review_comment_message", sa.Text(), nullable=True),
        sa.Column("review_creation_date", sa.DateTime(), nullable=True),
        sa.Column("review_answer_timestamp", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("review_id", "order_id", name="pk_order_reviews"),
        sa.CheckConstraint("review_score BETWEEN 1 AND 5", name="ck_order_reviews_score_range"),
    )
    op.create_index("ix_order_reviews_order_id", "order_reviews", ["order_id"])
    op.create_index("ix_order_reviews_score", "order_reviews", ["review_score"])

    # 9. Geolocation (Non-unique postal prefixes; surrogate BigInteger PK)
    op.create_table(
        "geolocation",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("geolocation_zip_code_prefix", sa.String(16), nullable=False),
        sa.Column("geolocation_lat", sa.Float(), nullable=False),
        sa.Column("geolocation_lng", sa.Float(), nullable=False),
        sa.Column("geolocation_city", sa.String(100), nullable=False),
        sa.Column("geolocation_state", sa.String(2), nullable=False),
    )
    op.create_index("ix_geolocation_zip_prefix", "geolocation", ["geolocation_zip_code_prefix"])

    # 10. Application Audit & Registry Tables
    op.create_table(
        "analysis_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("dataset_name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("plan_json", sa.Text(), nullable=True),
        sa.Column("findings_json", sa.Text(), nullable=True),
        sa.Column("report_markdown", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("total_execution_time_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "agent_execution_traces",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("analysis_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("agent_role", sa.String(50), nullable=False),
        sa.Column("thought_process", sa.Text(), nullable=True),
        sa.Column("action_taken", sa.String(255), nullable=True),
        sa.Column("observation_data", sa.Text(), nullable=True),
        sa.Column("execution_time_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_execution_traces_session_id", "agent_execution_traces", ["session_id"])

    op.create_table(
        "dataset_registry",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(255), unique=True, nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("column_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_metadata", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "migration_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("migration_id", sa.String(64), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("table_name", sa.String(100), nullable=False),
        sa.Column("source_checksum", sa.String(64), nullable=True),
        sa.Column("rows_expected", sa.Integer(), nullable=False),
        sa.Column("rows_loaded", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("migration_audit_logs")
    op.drop_table("dataset_registry")
    op.drop_table("agent_execution_traces")
    op.drop_table("analysis_sessions")
    op.drop_table("geolocation")
    op.drop_table("order_reviews")
    op.drop_table("order_payments")
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("products")
    op.drop_table("sellers")
    op.drop_table("customers")
    op.drop_table("product_category_name_translation")
