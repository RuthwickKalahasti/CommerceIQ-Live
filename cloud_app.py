"""Community Cloud entrypoint. Never deploy administrator credentials."""
from pathlib import Path
import os
import runpy
import streamlit as st
import psycopg
import certifi

from src.database.cloud_artifacts import restore_artifacts

ROOT = Path(__file__).resolve().parent
os.environ["COMMERCEIQ_PUBLIC"] = "1"
os.environ["COMMERCEIQ_DEBUG"] = "0"
required = ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER",
            "POSTGRES_PASSWORD", "AI_DB_USER", "AI_DB_PASSWORD")
try:
    for key in required:
        os.environ[key] = str(st.secrets[key])
    for key in ("GEMINI_API_KEY", "AI_MODEL"):
        if key in st.secrets:
            os.environ[key] = str(st.secrets[key])
    os.environ["POSTGRES_SSLMODE"] = "verify-full"
except Exception:
    st.error("The private cloud database has not been configured.")
    st.stop()

@st.cache_resource(show_spinner="Loading private historical analytics reports...")
def load_reports():
    with psycopg.connect(host=os.environ["POSTGRES_HOST"],
                         port=os.environ["POSTGRES_PORT"],
                         dbname=os.environ["POSTGRES_DB"],
                         user=os.environ["POSTGRES_USER"],
                         password=os.environ["POSTGRES_PASSWORD"],
                         sslmode="verify-full", sslrootcert=certifi.where(), connect_timeout=15,
                         options="-c statement_timeout=30000") as conn:
        restore_artifacts(conn, ROOT)
    return True

try:
    load_reports()
except Exception:
    st.error("The private analytics reports are not available. Cloud seeding is required.")
    st.stop()

runpy.run_path(str(ROOT / "dashboard/app.py"), run_name="__main__")
