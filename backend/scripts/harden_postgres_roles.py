"""
PostgreSQL least-privilege role hardening and rollback script for AURORA V2 Phase 3.
Run:
    python backend/scripts/harden_postgres_roles.py
    python backend/scripts/harden_postgres_roles.py --rollback
"""
import argparse
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import psycopg
from psycopg import sql

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

OLIST_TABLES = [
    "orders",
    "order_items",
    "customers",
    "order_payments",
    "order_reviews",
    "products",
    "sellers",
    "geolocation",
    "product_category_name_translation",
]

APP_METADATA_TABLES = [
    "users",
    "workspaces",
    "workspace_memberships",
    "dataset_permissions",
    "user_sessions",
    "validated_plans",
    "security_audit_events",
    "investigation_runs",
    "investigation_steps",
    "investigation_evidence",
    "analysis_sessions",
    "agent_execution_traces",
    "dataset_registry",
    "investigation_traces",
    "benchmark_runs",
    "synthetic_tenant_orders",
    "external_identities",
    "auth_action_tokens",
    "oauth_states",
    "workspace_invitations",
]


def _get_conn():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname=os.getenv("POSTGRES_DB", "aurora"),
        user=os.getenv("POSTGRES_USER", "aurora_owner"),
        password=os.getenv("POSTGRES_PASSWORD", "aurora_owner_dev"),
        autocommit=True,
    )


def apply_hardening() -> None:
    app_pass = os.getenv("POSTGRES_APP_PASSWORD", "aurora_app_dev")
    migrator_pass = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "aurora_migrator_dev")
    ingestor_pass = os.getenv("POSTGRES_INGESTOR_PASSWORD", "aurora_ingestor_dev")
    analytics_pass = os.getenv("POSTGRES_ANALYTICS_PASSWORD", "aurora_analytics_dev")

    with _get_conn() as conn:
        with conn.cursor() as cur:
            # 1. Create/align non-superuser migration, ingestor, analytics, and app roles
            role_specs = [
                ("aurora_migrator", migrator_pass),
                ("aurora_ingestor", ingestor_pass),
                ("aurora_analytics", analytics_pass),
                ("aurora_app", app_pass),
            ]
            for rname, rpass in role_specs:
                cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (rname,))
                if not cur.fetchone():
                    cur.execute(
                        sql.SQL(
                            "CREATE ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT PASSWORD {};"
                        ).format(sql.Identifier(rname), sql.Literal(rpass))
                    )
                else:
                    cur.execute(
                        sql.SQL(
                            "ALTER ROLE {} WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOINHERIT PASSWORD {};"
                        ).format(sql.Identifier(rname), sql.Literal(rpass))
                    )

            # 2. Harden schema public
            cur.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC;")
            cur.execute("GRANT USAGE ON SCHEMA public TO aurora_app, aurora_analytics, aurora_ingestor;")
            cur.execute("GRANT USAGE, CREATE ON SCHEMA public TO aurora_migrator;")
            cur.execute("GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO aurora_migrator;")
            cur.execute("GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO aurora_migrator;")

            # 3. Grant aurora_app restricted DML ONLY on existing app metadata tables (NO writes on Olist tables)
            for tbl in APP_METADATA_TABLES:
                cur.execute("SELECT to_regclass(%s);", (f"public.{tbl}",))
                if cur.fetchone()[0]:
                    cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {tbl} TO aurora_app;")
            cur.execute("SELECT to_regclass('public.alembic_version');")
            if cur.fetchone()[0]:
                cur.execute("GRANT SELECT ON TABLE alembic_version TO aurora_app;")
            cur.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aurora_app;")

            for tbl in OLIST_TABLES:
                cur.execute("SELECT to_regclass(%s);", (f"public.{tbl}",))
                if cur.fetchone()[0]:
                    cur.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON TABLE {tbl} FROM aurora_app, aurora_analytics;")
                    cur.execute(f"GRANT SELECT ON TABLE {tbl} TO aurora_analytics, aurora_ingestor;")
                    cur.execute(f"GRANT INSERT, UPDATE ON TABLE {tbl} TO aurora_ingestor;")

            for tbl in ("migration_audit_logs", "dataset_registry"):
                cur.execute("SELECT to_regclass(%s);", (f"public.{tbl}",))
                if cur.fetchone()[0]:
                    cur.execute(f"GRANT SELECT, INSERT, UPDATE ON TABLE {tbl} TO aurora_ingestor;")
                    cur.execute(f"GRANT SELECT ON TABLE {tbl} TO aurora_analytics;")
            cur.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aurora_ingestor;")

            # 4. Revoke sensitive auth/audit/telemetry tables from aurora_analytics
            for tbl in (
                "users",
                "user_sessions",
                "security_audit_events",
                "validated_plans",
                "workspace_memberships",
                "dataset_permissions",
                "investigation_traces",
                "benchmark_runs",
                "investigation_runs",
                "investigation_steps",
                "investigation_evidence",
                "analysis_sessions",
                "agent_execution_traces",
            ):
                cur.execute("SELECT to_regclass(%s);", (f"public.{tbl}",))
                if cur.fetchone()[0]:
                    cur.execute(f"REVOKE ALL ON TABLE {tbl} FROM aurora_analytics;")
            cur.execute("SELECT to_regclass('public.synthetic_tenant_orders');")
            if cur.fetchone()[0]:
                cur.execute("GRANT SELECT ON TABLE synthetic_tenant_orders TO aurora_analytics;")

            cur.execute(
                """
                SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolbypassrls, rolcanlogin
                FROM pg_roles
                WHERE rolname LIKE 'aurora%'
                ORDER BY rolname;
                """
            )
            print("Hardened roles:", cur.fetchall())


def rollback_hardening() -> None:
    bootstrap_user = os.getenv("POSTGRES_BOOTSTRAP_USER", "aurora_bootstrap")
    bootstrap_pass = os.getenv("POSTGRES_BOOTSTRAP_PASSWORD", os.getenv("POSTGRES_PASSWORD", "aurora_owner_dev"))
    with psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname=os.getenv("POSTGRES_DB", "aurora"),
        user=bootstrap_user,
        password=bootstrap_pass,
        autocommit=True,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("ALTER ROLE aurora_owner WITH SUPERUSER CREATEDB CREATEROLE BYPASSRLS;")
            print("Rolled back aurora_owner privileges.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if args.rollback:
        rollback_hardening()
    else:
        apply_hardening()
