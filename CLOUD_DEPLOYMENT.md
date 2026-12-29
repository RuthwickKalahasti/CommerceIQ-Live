# Full Streamlit deployment (cloud-deploy branch)
 
**Status:** deployment candidate, not a verified hosted application. The free GitHub Pages demo is still independent on main. The original CommerceIQ repository and release are unchanged.

## Architecture
```mermaid
flowchart LR
    A[Public recruiter browser] --> B[Streamlit Community Cloud]
    B --> C[Dashboard reader over TLS]
    C --> D[(Private Neon PostgreSQL: Gold and Analytics)]
    B --> E[Private runtime artifacts]
    B --> F[LangGraph + TF-IDF]
    F --> G[Gemini free API]
    F --> H[MCP stdio]
    H --> I[SQL guardrails]
    I --> J[AI reader: 19 approved views]
    J --> D
    K[Local verified CommerceIQ installation] -->|One-time minimized transfer| D
```

## Prerequisites and cost control
- Use Streamlit Community Cloud (free) and a dedicated Neon **Free** project. Do not add billing or a payment method. Free quotas and service availability can change; sleep/wake delays or exhausted quotas may interrupt access.
- Use a separate Gemini API project with billing disabled. Select a currently available, free-tier structured-output model after checking Google AI Studio and a live connectivity test; do not assume any model ID will remain available.
- Never store database passwords, admin connection strings, or API keys in git, the public app, ZIPs or chat.
- Olist is licensed CC BY-NC-SA 4.0; use for a noncommercial educational portfolio with attribution and applicable share-alike obligations. Source: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce ; license https://creativecommons.org/licenses/by-nc-sa/4.0/. Original code remains MIT. See THIRD_PARTY_NOTICES.md. Obtain dataset separately. Only transfer to a private database with owner approval.
- Source warehouse and ML reports must exist locally. This is an existing-installation transfer, not verified fresh installation.

## 1. Seed a dedicated private database from the existing laptop
Create a new empty Neon Free project (direct endpoint, not pooler), and obtain its connection string. Run these commands in PowerShell, using the existing CommerceIQ virtual environment:

```powershell
Set-Location D:\Projects
git clone --branch cloud-deploy --single-branch https://github.com/RuthwickKalahasti/CommerceIQ-Live.git CommerceIQ-Live-cloud
Set-Location D:\Projects\CommerceIQ-Live-cloud
D:\Projects\CommerceIQ\.venv\Scripts\python.exe scripts/cloud_seed.py --source D:\Projects\CommerceIQ --secrets-output "$env:LOCALAPPDATA\CommerceIQ\cloud-secrets.toml"
```

Paste the Neon admin connection string only into the local hidden prompt. A new secrets file outside both repositories contains only the two dedicated reader credentials, not the Neon administrator password. The clone and cloud seed do not modify the original project. The seed refuses a nonempty destination, checks all nine Gold table counts, recreates 24 analytics and 19 AI views, preserves indexes (not original foreign keys, because the target is a read-only analytical snapshot), and verifies 99,441 orders, 96,478 delivered orders and BRL 13,221,498.11 delivered GMV. Source customer/order/seller/product/review identifiers are re-keyed consistently; customer and seller city, ZIP and precise coordinates are nulled. The general geography dimension is retained privately. Silver/raw CSVs and free review text are never transferred. All historical record counts are intended to be preserved. The ML holdout is binned by score, state and outcome, preserving counts and aggregated score sums, omitting raw order predictions. Only the allowlisted reports are transferred; no model pickles, raw audit logs or training rows.

## 2. Streamlit deployment
Go to https://share.streamlit.io/. Sign in with GitHub and grant only the access needed for CommerceIQ-Live. Create app:
- Repository: `RuthwickKalahasti/CommerceIQ-Live`
- Branch: `cloud-deploy`
- Main file path: `cloud_app.py`
- Python: 3.13 if offered (original Linux/Windows validation used 3.13.2).
- Advanced settings → Secrets: paste the private TOML produced by the script directly in the private Streamlit secrets editor. Add server-side `GEMINI_API_KEY` and `AI_MODEL` from a dedicated free-only Gemini project. Do not paste a secret in chat or email. Keep administrator credentials out of hosting.

Run the app, check logs without exposing secrets, and record the assigned public URL only after the app renders. App startup pulls only allowlisted runtime artifacts from the private database. The dashboard and AI database roles are distinct. Connections use TLS certificate/hostname verification. The AI role has no Gold/Analytics/Cloud Runtime schema access; the SQL guardrail restricts queries to one approved aggregate view, SELECT only, 200 rows, 8-second timeout. The dashboard role has read-only view access and limited payment table access. Never expose the user-supplied credentials in logs or error messages.

## Public AI safeguards
- 3 user questions per session-hour, 2,000 characters max, no raw conversation in logs.
- Shared single-instance SQLite counter reserves every outbound Gemini attempt, including retries: 4/minute and 30/UTC day. This budget is not a billing guarantee; it resets if ephemeral disk is lost and is not shared between replicas. Provider billing must remain disabled; quotas may be lower. Anonymous sessions are not identities.
- Visitors should not enter confidential or personal information; questions and approved context may be sent to Gemini.
- Public risk exports contain aggregates, not individual observations. Product and seller labels are newly pseudonymized. Historical forecasts are not predictions of current market outcomes.

## Acceptance checklist (pending hosted runtime)
1. Confirm app renders all seven pages (Executive, Sales, Customers, Products/Sellers, Logistics, Predictive, AI).
2. Reconcile unfiltered metrics and date/state/status filters, verify chart tooltips and aggregate CSV exports.
3. Check three predictive model sections, their original evaluation metrics and limitations. Verify delivery risk count and state filtering against original aggregates.
4. Test live Gemini numerical question, knowledge/RAG, ML report, out-of-scope question, forbidden SQL/write request and chart rendering. Confirm source, SQL, execution trace and CSV export. Verify public limits under concurrency and after app restart.
5. Check private reader grants, no writes, no direct AI warehouse access, no secrets in browser or repository. Inspect free usage, and confirm the static demo and original release unchanged.
6. If any test fails, retain a candid pending status; do not market a functional public app until verified.
