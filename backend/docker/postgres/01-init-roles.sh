#!/bin/bash
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    -- 1. Dataset Ingestion Role (DML on tables, no table ownership or admin privileges)
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${POSTGRES_INGESTOR_USER:-aurora_ingestor}') THEN
            CREATE ROLE ${POSTGRES_INGESTOR_USER:-aurora_ingestor} WITH LOGIN PASSWORD '${POSTGRES_INGESTOR_PASSWORD:-aurora_ingestor_dev}' NOSUPERUSER NOCREATEDB NOCREATEROLE;
        END IF;
    END
    \$\$;

    -- 2. Restricted Analytics Role (strictly read-only SELECT + 15s statement_timeout)
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${POSTGRES_ANALYTICS_USER:-aurora_analytics}') THEN
            CREATE ROLE ${POSTGRES_ANALYTICS_USER:-aurora_analytics} WITH LOGIN PASSWORD '${POSTGRES_ANALYTICS_PASSWORD:-aurora_analytics_dev}' NOSUPERUSER NOCREATEDB NOCREATEROLE;
        END IF;
    END
    \$\$;

    ALTER ROLE ${POSTGRES_ANALYTICS_USER:-aurora_analytics} SET statement_timeout = '15000';
    ALTER ROLE ${POSTGRES_ANALYTICS_USER:-aurora_analytics} SET default_transaction_read_only = on;

    GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO ${POSTGRES_INGESTOR_USER:-aurora_ingestor};
    GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO ${POSTGRES_ANALYTICS_USER:-aurora_analytics};

    GRANT USAGE ON SCHEMA public TO ${POSTGRES_INGESTOR_USER:-aurora_ingestor};
    GRANT USAGE ON SCHEMA public TO ${POSTGRES_ANALYTICS_USER:-aurora_analytics};

    GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public TO ${POSTGRES_INGESTOR_USER:-aurora_ingestor};
    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ${POSTGRES_INGESTOR_USER:-aurora_ingestor};
    GRANT SELECT ON ALL TABLES IN SCHEMA public TO ${POSTGRES_ANALYTICS_USER:-aurora_analytics};

    ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
        GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON TABLES TO ${POSTGRES_INGESTOR_USER:-aurora_ingestor};
    ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
        GRANT USAGE, SELECT ON SEQUENCES TO ${POSTGRES_INGESTOR_USER:-aurora_ingestor};
    ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
        GRANT SELECT ON TABLES TO ${POSTGRES_ANALYTICS_USER:-aurora_analytics};
EOSQL
