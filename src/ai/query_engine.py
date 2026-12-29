from pathlib import Path
from datetime import datetime, date, timezone
from decimal import Decimal
import hashlib
import os
import json
import logging
import time
import uuid

import psycopg
import certifi
from dotenv import dotenv_values
from psycopg.rows import dict_row

from src.ai.sql_guardrails import SQLGuardrails

ROOT = Path(__file__).resolve().parents[2]

LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logger = logging.getLogger("commerceiq.ai.sql")

if not logger.handlers:

    handler = logging.FileHandler(
        LOG_DIR / "ai_query_audit.log",
        encoding="utf-8"
    )

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(message)s"
        )
    )

    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def serialize(value):

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    raise TypeError(
        f"Unsupported result type: {type(value).__name__}"
    )


class SecureQueryEngine:

    def __init__(self):

        self.guardrails = SQLGuardrails()

        self.database_config = dotenv_values(
            ROOT / ".env"
        )

        self.ai_config = dotenv_values(
            ROOT / ".env.ai"
        )

        for config, keys in (
            (self.database_config, ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_SSLMODE")),
            (self.ai_config, ("AI_DB_USER", "AI_DB_PASSWORD"))
        ):
            for key in keys:
                if key in os.environ:
                    config[key] = os.environ[key]

    def connect(self):

        return psycopg.connect(
            host=self.database_config["POSTGRES_HOST"],
            port=int(
                self.database_config["POSTGRES_PORT"]
            ),
            dbname=self.database_config["POSTGRES_DB"],
            user=self.ai_config["AI_DB_USER"],
            password=self.ai_config["AI_DB_PASSWORD"],
            connect_timeout=10,
            sslmode=self.database_config.get("POSTGRES_SSLMODE", "prefer"),
            **({"sslrootcert": certifi.where()} if self.database_config.get("POSTGRES_SSLMODE") == "verify-full" else {}),
            row_factory=dict_row
        )

    def execute(self, sql):

        query_id = str(uuid.uuid4())
        start = time.perf_counter()

        audit = {
            "query_id": query_id,
            "executed_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "sql_hash": hashlib.sha256(
                str(sql).encode("utf-8")
            ).hexdigest()
        }

        try:

            approved = self.guardrails.validate(sql)

            audit["view"] = approved["view"]

            with self.connect() as connection:

                with connection.cursor() as cursor:

                    cursor.execute(
                        "SET TRANSACTION READ ONLY"
                    )

                    cursor.execute(
                        "SET LOCAL statement_timeout = '8s'"
                    )

                    cursor.execute(
                        "SET LOCAL lock_timeout = '2s'"
                    )

                    cursor.execute(
                        "SET LOCAL search_path = pg_catalog"
                    )

                    cursor.execute(
                        "SELECT current_user AS username, "
                        "current_setting("
                        "'transaction_read_only'"
                        ") AS read_only"
                    )

                    identity = cursor.fetchone()

                    if (
                        identity["username"]
                        != self.ai_config["AI_DB_USER"]
                        or identity["read_only"] != "on"
                    ):
                        raise RuntimeError(
                            "Database security check failed."
                        )

                    cursor.execute(approved["sql"])

                    columns = [
                        column.name
                        for column in cursor.description
                    ]

                    if len(columns) != len(set(columns)):
                        raise RuntimeError(
                            "Duplicate database result columns."
                        )

                    rows = cursor.fetchmany(
                        approved["row_limit"]
                    )

                    connection.rollback()

            rows = json.loads(
                json.dumps(
                    rows,
                    default=serialize,
                    allow_nan=False
                )
            )

            elapsed = round(
                time.perf_counter() - start,
                4
            )

            audit.update({
                "status": "success",
                "row_count": len(rows),
                "execution_seconds": elapsed
            })

            return {
                "status": "success",
                "query_id": query_id,
                "sql": approved["sql"],
                "source_view": approved["view"],
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "row_limit": approved["row_limit"],
                "possibly_truncated": (
                    len(rows) == approved["row_limit"]
                ),
                "execution_seconds": elapsed
            }

        except Exception as error:

            audit.update({
                "status": "rejected_or_failed",
                "error_type": type(error).__name__,
                "execution_seconds": round(
                    time.perf_counter() - start,
                    4
                )
            })

            raise

        finally:

            logger.info(
                json.dumps(audit)
            )
