from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, URL
import streamlit as st
import pandas as pd
import os
import certifi

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


@st.cache_resource
def get_engine():

    url = URL.create(
        drivername="postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ["POSTGRES_HOST"],
        port=int(os.environ["POSTGRES_PORT"]),
        database=os.environ["POSTGRES_DB"]
    )

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=2,
        pool_recycle=1800,
        connect_args={
            "options": "-c statement_timeout=30000",
            "sslmode": os.getenv("POSTGRES_SSLMODE", "prefer"),
            "connect_timeout": 10,
            **({"sslrootcert": certifi.where()} if os.getenv("POSTGRES_SSLMODE") == "verify-full" else {})
        }
    )


@st.cache_data(ttl=300, max_entries=128, show_spinner=False)
def query_data(query, params=None):

    engine = get_engine()

    with engine.connect() as connection:

        connection.execute(
            text("SET TRANSACTION READ ONLY")
        )

        return pd.read_sql_query(
            text(query),
            connection,
            params=params or {}
        )


def database_health():

    try:
        result = query_data("""
            SELECT
                current_database() AS database,
                (
                    SELECT COUNT(*)
                    FROM information_schema.views
                    WHERE table_schema = 'analytics'
                ) AS analytical_views
        """)

        return {
            "connected": True,
            "database": result.iloc[0]["database"],
            "views": int(
                result.iloc[0]["analytical_views"]
            )
        }

    except Exception:
        return {
            "connected": False,
            "database": "Unavailable",
            "views": 0
        }
