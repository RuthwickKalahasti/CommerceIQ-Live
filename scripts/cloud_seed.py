"""One-time PRIVATE seed from a verified local CommerceIQ installation to an empty Neon DB.

No uploads to GitHub; no raw CSV, Silver tables, or original order/customer IDs transferred.
Run only after approving dataset-derived private cloud transfer. Admin DSN is prompted,
never logged or persisted. Target must be a new dedicated database and direct Neon endpoint.
"""
import argparse
import getpass
import json
import secrets
from pathlib import Path
import sys
import os
from decimal import Decimal

import pandas as pd
import numpy as np
import psycopg
import certifi
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.database.cloud_artifacts import ARTIFACTS, MAX_ARTIFACT_BYTES

TABLES = ("dim_date", "dim_geography", "dim_customer", "dim_seller", "dim_product",
          "fact_orders", "fact_order_items", "fact_payments", "fact_reviews")
ID_COLUMNS = {"customer_id", "customer_unique_id", "order_id", "product_id", "seller_id", "review_id"}
VIEW_SCHEMAS = ("analytics", "ai_mart")
EXPECTED_COUNTS = dict(zip(TABLES, (800,19023,99441,3095,32951,99441,112650,103886,99224)))

def prepare_artifacts(source):
    # Report names are fixed, and files are read locally only.
    artifacts = {}
    for name in ARTIFACTS:
        p = source / "reports" / name
        if name == "ml/delivery_test_predictions.csv":
            df = pd.read_csv(p, usecols=["customer_state", "actual_late", "predicted_late", "risk_score"])
            if len(df) != 32150 or df.isna().any().any() or not df["risk_score"].between(0, 1).all():
                raise RuntimeError("Unexpected delivery-risk holdout.")
            if not df["customer_state"].str.fullmatch(r"[A-Z]{2}").all():
                raise RuntimeError("Invalid state values.")
            if not df["actual_late"].isin([0,1]).all() or not df["predicted_late"].isin([0,1]).all():
                raise RuntimeError("Invalid classification values.")
            # No individual predictions. Preserve exact counts and unrounded score sums.
            df["score_sum"] = df["risk_score"]
            df["risk_score"] = (np.minimum((df["risk_score"]*35).astype(int),34)+0.5)/35
            grouped = df.groupby(["customer_state","actual_late","predicted_late","risk_score"], as_index=False).agg(
                observation_count=("score_sum","size"), score_sum=("score_sum","sum"))
            content = grouped.to_csv(index=False).encode()
        else:
            content = p.read_bytes()
        if not content or len(content) > MAX_ARTIFACT_BYTES:
            raise RuntimeError(f"Invalid artifact size: {name}")
        artifacts[name] = content
    catalog = json.loads(artifacts["ai/ai_schema_catalog.json"])
    if catalog["view_count"] != 19 or catalog["column_count"] != 155:
        raise RuntimeError("Unexpected AI catalog.")
    return artifacts, catalog

def qname(schema, name):
    return sql.Identifier(schema, name)

def copy_table(src, dst, table, salt):
    with src.cursor() as cur:
        cur.execute("""SELECT a.attname, pg_catalog.format_type(a.atttypid,a.atttypmod)
                       FROM pg_attribute a JOIN pg_class c ON a.attrelid=c.oid
                       JOIN pg_namespace n ON c.relnamespace=n.oid
                       WHERE n.nspname='gold' AND c.relname=%s AND a.attnum>0 AND NOT a.attisdropped
                       ORDER BY a.attnum""", (table,))
        cols = cur.fetchall()
    if not cols:
        raise RuntimeError(f"Source table missing: {table}")
    if any("comment_message" in name or "comment_title" in name for name,_ in cols):
        raise RuntimeError("Free-text source columns are not permitted.")
    defs = [sql.SQL("{} {}").format(sql.Identifier(name), sql.SQL(typ)) for name,typ in cols]
    dst.execute(sql.SQL("CREATE TABLE {} ({})").format(qname("gold",table), sql.SQL(",").join(defs)))
    expressions = []
    for name, typ in cols:
        ident = sql.Identifier(name)
        if name in ID_COLUMNS:
            expressions.append(sql.SQL("md5({} || {}::text)::{}").format(sql.Literal(salt),ident,sql.SQL(typ)))
        elif table in ("dim_customer","dim_seller") and name in ("city","zip_code_prefix","latitude","longitude"):
            expressions.append(sql.SQL("NULL::{}").format(sql.SQL(typ)))
        else:
            expressions.append(ident)
    query = sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(sql.SQL(",").join(expressions), qname("gold",table))
    with src.cursor().copy(query) as out, dst.cursor().copy(
            sql.SQL("COPY {} FROM STDIN").format(qname("gold",table))) as into:
        for chunk in out:
            into.write(chunk)
    count = dst.execute(sql.SQL("SELECT count(*) FROM {}").format(qname("gold",table))).fetchone()[0]
    if count != EXPECTED_COUNTS[table]:
        raise RuntimeError(f"Count mismatch: {table}")
    # Preserve the original indexing and uniqueness; target is a read-only snapshot.
    indexes = src.execute("""SELECT indexdef FROM pg_indexes WHERE schemaname='gold' AND tablename=%s""",(table,)).fetchall()
    for (definition,) in indexes:
        dst.execute(definition)
    dst.execute(sql.SQL("ANALYZE {}").format(qname("gold",table)))
    print(f"[PASS] {table}: {count:,}", flush=True)

def seed(source, output):
    artifacts, catalog = prepare_artifacts(source)
    source_env = dotenv_values(source / ".env")
    dsn = getpass.getpass("Paste the NEW dedicated Neon database connection string (hidden): ").strip()
    settings = conninfo_to_dict(dsn)
    host = settings.get("host","")
    if not host.endswith(".neon.tech") or "-pooler" in host or "," in host:
        raise RuntimeError("Use a direct Neon endpoint, not pooled or local.")
    # Avoid untrusted connection-string overrides (e.g. options, service, hostaddr).
    target = dict(host=host, port=settings.get("port","5432"), dbname=settings["dbname"],
                  user=settings["user"],password=settings["password"],sslmode="verify-full",sslrootcert=certifi.where(),connect_timeout=15)
    if output.exists():
        raise RuntimeError("Secrets output already exists; choose a new private path.")
    users = {"commerceiq_dashboard_reader": secrets.token_urlsafe(32),
             "commerceiq_ai_reader": secrets.token_urlsafe(32)}
    source_args = dict(host=source_env["POSTGRES_HOST"],port=source_env["POSTGRES_PORT"],
                       dbname=source_env["POSTGRES_DB"],user=source_env["POSTGRES_USER"],
                       password=source_env["POSTGRES_PASSWORD"],connect_timeout=10)
    salt = secrets.token_hex(32)
    with psycopg.connect(**source_args) as src, psycopg.connect(**target) as dst:
        src.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        existing = dst.execute("SELECT nspname FROM pg_namespace WHERE nspname IN ('gold','silver','analytics','ai_mart','cloud_runtime')").fetchall()
        if existing:
            raise RuntimeError("Target is not empty. Refusing any overwrite.")
        if dst.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)",(list(users),)).fetchall():
            raise RuntimeError("Reader role names already exist. Use a dedicated new project.")
        dst.execute("CREATE SCHEMA gold")
        for table in TABLES:
            copy_table(src,dst,table,salt)
        for script in ("02_analytics_views.sql","03_advanced_analytics.sql"):
            dst.execute((source/"sql"/script).read_text(encoding="utf-8-sig"))
        dst.execute("CREATE SCHEMA ai_mart")
        for full_name in sorted(catalog["views"]):
            schema,name=full_name.split(".")
            if schema != "ai_mart":
                raise RuntimeError("Unexpected AI schema")
            definition=src.execute("SELECT pg_get_viewdef(%s::regclass,true)",(full_name,)).fetchone()[0]
            dst.execute(sql.SQL("CREATE VIEW {} AS {}").format(qname(schema,name), sql.SQL(definition)))
        # Roles created by SQL, not Neon console: no inherited neon_superuser membership.
        for user,pw in users.items():
            role=sql.Identifier(user)
            dst.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD {}").format(role,sql.Literal(pw)))
            dst.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(role))
            dst.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = '30s'").format(role))
            dst.execute(sql.SQL("REVOKE ALL ON SCHEMA public FROM {}").format(role))
        dst.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        dst.execute(sql.SQL("REVOKE TEMPORARY ON DATABASE {} FROM PUBLIC").format(sql.Identifier(target["dbname"])))
        dst.execute("REVOKE ALL ON SCHEMA gold,analytics,ai_mart FROM PUBLIC")
        dst.execute("GRANT USAGE ON SCHEMA analytics,gold TO commerceiq_dashboard_reader")
        dst.execute("GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO commerceiq_dashboard_reader")
        dst.execute("GRANT SELECT ON gold.fact_payments TO commerceiq_dashboard_reader")
        dst.execute("GRANT USAGE ON SCHEMA ai_mart TO commerceiq_ai_reader")
        dst.execute("GRANT SELECT ON ALL TABLES IN SCHEMA ai_mart TO commerceiq_ai_reader")
        dst.execute("ALTER ROLE commerceiq_ai_reader SET statement_timeout = '8s'")
        dst.execute("CREATE SCHEMA cloud_runtime")
        dst.execute("REVOKE ALL ON SCHEMA cloud_runtime FROM PUBLIC")
        dst.execute("CREATE TABLE cloud_runtime.artifacts (name text PRIMARY KEY, content bytea NOT NULL)")
        for name,content in artifacts.items():
            dst.execute("INSERT INTO cloud_runtime.artifacts VALUES (%s,%s)",(name,content))
        dst.execute("GRANT USAGE ON SCHEMA cloud_runtime TO commerceiq_dashboard_reader")
        dst.execute("GRANT SELECT ON cloud_runtime.artifacts TO commerceiq_dashboard_reader")
        metrics=dst.execute("SELECT total_orders,delivered_orders,delivered_gmv FROM analytics.v_executive_kpis").fetchone()
        if metrics != (99441,96478,Decimal("13221498.11")):
            raise RuntimeError("Executive KPI reconciliation failed.")
        counts=dst.execute("SELECT table_schema,count(*) FROM information_schema.views WHERE table_schema IN ('analytics','ai_mart') GROUP BY 1").fetchall()
        if dict(counts)!={"analytics":24,"ai_mart":19}:
            raise RuntimeError("View count mismatch")
        # Test permissions before commit with SET ROLE.
        if not dst.execute("SELECT has_table_privilege('commerceiq_ai_reader','ai_mart.v_executive_kpis','SELECT')").fetchone()[0]:
            raise RuntimeError("AI SELECT permission missing")
        if dst.execute("SELECT has_schema_privilege('commerceiq_ai_reader','gold','USAGE') OR has_schema_privilege('commerceiq_ai_reader','analytics','USAGE') OR has_schema_privilege('commerceiq_ai_reader','cloud_runtime','USAGE')").fetchone()[0]:
            raise RuntimeError("AI role privilege leak")
        # Prepare a new private secrets file BEFORE committing. Only reader credentials.
        config={"POSTGRES_HOST":host,"POSTGRES_PORT":str(target["port"]),"POSTGRES_DB":target["dbname"],
                "POSTGRES_USER":"commerceiq_dashboard_reader","POSTGRES_PASSWORD":users["commerceiq_dashboard_reader"],
                "AI_DB_USER":"commerceiq_ai_reader","AI_DB_PASSWORD":users["commerceiq_ai_reader"]}
        output.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(output,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            for k,v in config.items():
                f.write(k+" = "+json.dumps(v)+"\n")
        try:
            dst.commit()
        except Exception:
            output.unlink(missing_ok=True)
            raise
    print("[PASS] Nine Gold tables, 24 analytical views, 19 AI views, executive KPI reconciliation.")
    print("[PASS] Private reader secrets written to:",output)
    print("Keep the file private. Enter its contents directly into Streamlit Advanced settings; do not send to chat.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--secrets-output",required=True,type=Path)
    args=parser.parse_args()
    src=args.source.resolve(); out=args.secrets_output.resolve()
    if out.is_relative_to(src) or out.is_relative_to(ROOT):
        raise SystemExit("The secrets file must be outside both repositories.")
    try:
        seed(src,out)
    except Exception as e:
        # Never print DSNs, server response bodies, or passwords.
        print("Cloud seed failed:",type(e).__name__)
        if type(e) is RuntimeError:
            print(str(e))
        raise SystemExit(1)
