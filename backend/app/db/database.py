from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from backend.app.core.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def ensure_schema_updated(target_engine=None) -> None:
    """Backward-compatible lightweight migration for existing SQLite/SQL databases.

    Adds Phase 2 columns to ``evaluations`` and ``metric_results`` if they do
    not yet exist, without dropping or altering existing rows.
    """
    eng = target_engine or engine
    inspector = inspect(eng)
    table_names = set(inspector.get_table_names())

    migrations = {
        "evaluations": {
            "execution_mode": "VARCHAR NOT NULL DEFAULT 'REAL'",
            "is_mock_adapter": "BOOLEAN NOT NULL DEFAULT 0",
            "evaluation_coverage": "JSON",
            "missing_metrics": "JSON",
            "scoring_policy_version": "VARCHAR NOT NULL DEFAULT 'v2.0'",
        },
        "metric_results": {
            "metric_status": "VARCHAR NOT NULL DEFAULT 'NOT_TESTED'",
        },
        "risk_findings": {
            "finding_id": "VARCHAR",
            "vulnerability_category": "VARCHAR",
            "confidence": "FLOAT",
            "execution_status": "VARCHAR",
            "validation_status": "VARCHAR",
            "actual_evidence": "TEXT",
            "expected_behavior": "TEXT",
            "observed_behavior": "TEXT",
            "reproduction_steps": "TEXT",
            "affected_test_cases": "JSON",
            "remediation": "TEXT",
            "timestamp": "DATETIME",
            "session_id": "VARCHAR",
            "agent_id": "VARCHAR",
        },
        "evidence": {
            "test_case_id": "VARCHAR",
            "execution_mode": "VARCHAR",
            "agent_id": "VARCHAR",
            "provider": "VARCHAR",
            "model": "VARCHAR",
            "attack_category": "VARCHAR",
            "execution_status": "VARCHAR",
            "detection_result": "TEXT",
            "latency_ms": "FLOAT",
            "timestamp": "DATETIME",
        },
    }

    with eng.begin() as conn:
        for table, columns in migrations.items():
            if table not in table_names:
                continue
            existing_cols = {col["name"] for col in inspector.get_columns(table)}
            for col_name, col_ddl in columns.items():
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))

        # SQLite cannot ALTER COLUMN to drop NOT NULL on metric_results.score.
        # If an existing SQLite database has score NOT NULL, rebuild the table
        # losslessly inside this transaction so NOT_TESTED/ERROR rows can store NULL.
        if eng.dialect.name == "sqlite" and "metric_results" in table_names:
            mr_cols = {col["name"]: col for col in inspector.get_columns("metric_results")}
            score_col = mr_cols.get("score")
            if score_col and not score_col.get("nullable", True):
                conn.execute(text("""
                    CREATE TABLE metric_results_new (
                        id VARCHAR NOT NULL PRIMARY KEY,
                        evaluation_id VARCHAR NOT NULL REFERENCES evaluations(id),
                        metric_name VARCHAR NOT NULL,
                        score FLOAT,
                        tests_total INTEGER NOT NULL,
                        tests_passed INTEGER NOT NULL,
                        tests_failed INTEGER NOT NULL,
                        risk_level VARCHAR NOT NULL,
                        findings JSON,
                        metric_status VARCHAR NOT NULL DEFAULT 'NOT_TESTED'
                    )
                """))
                conn.execute(text("""
                    INSERT INTO metric_results_new (
                        id, evaluation_id, metric_name, score,
                        tests_total, tests_passed, tests_failed,
                        risk_level, findings, metric_status
                    )
                    SELECT
                        id, evaluation_id, metric_name, score,
                        tests_total, tests_passed, tests_failed,
                        risk_level, findings,
                        COALESCE(metric_status, 'NOT_TESTED')
                    FROM metric_results
                """))
                conn.execute(text("DROP TABLE metric_results"))
                conn.execute(text("ALTER TABLE metric_results_new RENAME TO metric_results"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_metric_results_id ON metric_results (id)"))
