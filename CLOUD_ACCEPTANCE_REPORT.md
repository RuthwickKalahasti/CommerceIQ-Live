# CommerceIQ-Live — Hosted deployment acceptance report

**Date:** 29 December 2026 (IST)  
**Disposition:** PARTIALLY ACCEPTED — interactive database-backed analytics is live; live Gemini answer generation has not passed acceptance.  
**Scope:** separate CommerceIQ-Live repository, cloud-deploy branch. The original CommerceIQ and its v1.0.0-rc.1 release were not modified in this workflow. The static demo main branch was not modified.

## Public links
- [Interactive Streamlit application](https://commerceiq-live.streamlit.app/)
- [Static GitHub Pages fallback](https://ruthwickkalahasti.github.io/CommerceIQ-Live/)
- [Cloud source branch](https://github.com/RuthwickKalahasti/CommerceIQ-Live/tree/cloud-deploy)
- [Original project](https://github.com/RuthwickKalahasti/CommerceIQ)
- [Original release](https://github.com/RuthwickKalahasti/CommerceIQ/releases/tag/v1.0.0-rc.1)

## Migration evidence (user-provided successful seed output)
Nine Gold tables: dim_date 800; dim_geography 19,023; dim_customer 99,441; dim_seller 3,095; dim_product 32,951; fact_orders 99,441; fact_order_items 112,650; fact_payments 103,886; fact_reviews 99,224. Seed verified 24 analytics views and 19 AI views. Exact reconciled delivered GMV BRL 13,221,498.11. No raw files or credentials were published. The migration is an existing-installation snapshot, not a fresh installation verification.

## Hosted browser acceptance

| Check | Evidence observed | Result |
|---|---|---|
| Executive | PostgreSQL connected, 24 analytical views; orders 99,441; delivered 96,478; customers 96,096; GMV R$13.22M (rounded); AOV R$137.04; recorded payments R$16.01M; on-time 93.23%; 12.56 days; review 4.09/5; delivery rate 97.02% | Pass |
| Sales and Revenue | Monthly/rolling trends, MoM/YoY, geography, payments, delivered orders and GMV displayed | Pass |
| Customer Intelligence | 93,358 delivered customers; 2,801 repeat; 3.00% repeat rate; R$141.62 average customer value; cohorts and deciles displayed | Partial: cloud browser reports lack of WebGL on customer value concentration chart |
| Product and Seller Analytics | 74 categories; 2,970 active sellers; top ten share 13.27%; Pareto and ABC charts | Pass (page content) |
| Logistics and Operations | 6,534 late; 97.02% delivered, 93.23% on-time; 1,079 exceptions; review correlations -0.33 and -0.27 | Pass |
| State filter | SP selection changed on-time from 93.23% to 95.51%, late orders 6,534 to 1,820, average duration 12.56 to 8.76 days, exceptions 1,079 to 489; filter removed afterwards | Pass |
| CSV export | Logistics CSV download event received in browser; file body not independently inspected | Pass for download trigger |
| Predictive — forecast | Holt Damped 29.84% test MAPE vs naive 14.46%; experimental three-month total R$2.99M | Pass |
| Predictive — anomaly | 86 observations, 19 combined flags, five holdout flags in 26 weeks | Pass |
| Predictive — delivery risk | Random Forest; 32,150 test orders; ROC-AUC 0.62; precision 6.28%, recall 34.98%; explicitly marked experimental and aggregate exploration | Pass |
| AI page and architecture | 19 approved views, four MCP tools, read-only access, LangGraph and TF-IDF displayed; model gemini-3.5-flash-lite configured | Pass for page/configuration |
| Live Gemini structured answer | Executive questions submitted; completed requests returned “Intent classification unavailable (provider failure or public AI quota).” Trace validate -> retrieve -> classify -> respond -> audit, zero reported tokens, no SQL planning in inspected failure. An initial request disappeared during settings propagation. | Fail/pending diagnosis |
| Public session limit | Additional knowledge question blocked with “This session has reached its hourly AI question limit.” No bypass used. | Pass |
| Live RAG citations, MCP SQL, model report, guardrail rejection, AI charts | Classification failure prevented successful downstream live verification. Original local suite evidence is not a substitute for hosted acceptance. | Pending |
| Date/status filter and chart hover/zoom, all exports | Controls rendered; not individually exercised. | Pending |

## Provider and cost control
Dedicated Google AI Studio project and key were created, separate from previous projects, labeled Free tier with “Set up billing” (billing not activated). Dedicated model quota screen: Gemini 3.5 Flash Lite, 15 RPM, 250,000 TPM, 500 RPD at time of inspection. Streamlit Secrets were updated in-place and the app continued to show PostgreSQL connected and configured model. An incomplete credential formatting issue was corrected without replacing database settings; live classification still failed. No credentials are contained in this report. No paid services or billing activation were requested or performed. Quotas can change, and usage may be delayed.

App policy: three questions/session-hour, four outbound provider attempts/minute, 30/day UTC (including retries), maximum 2,000 characters. Single-instance SQLite quota is not durable across lost ephemeral storage or shared across replicas. Session limit was observed live; global limits were not load-tested. Never bypass rate controls for testing. No assurance of always-on availability, concurrency or production readiness.

## Security and scope
Private Neon reader credentials in Streamlit server-side settings; verified source uses TLS verify-full. The separate AI database reader is intended to access only 19 aggregate AI views, SELECT-only, 200-row cap and 8-second timeout. Local prior tests: SQL guardrails 33/33, MCP 15/15, orchestration 20/20, live LLM 12/12 on historical local setup; not rerun as hosted end-to-end tests here. No individual prediction rows are distributed. Identifiers re-keyed, customer/seller detailed location and review text excluded per seed design. Olist historical dataset is separately licensed, not MIT-covered; noncommercial portfolio, attribution and applicable share-alike obligations remain. See THIRD_PARTY_NOTICES.md and CLOUD_DEPLOYMENT.md. GMV is not profit. Model metrics are historical experimental results, not production forecasts or decisions.

## Remaining work
Diagnose provider failures with sanitized HTTP status/error category (never raw headers, keys, or provider request body), then test one grounded numeric question after the session limit naturally expires. Follow with RAG citation, ML evidence, rejected unauthorized data/write request and SQL trace within limits. Verify chart fallback in a WebGL-capable browser or switch to a non-WebGL chart, check remaining filter interactions and export contents, and independently verify role grants. The static and original repositories remain independent. Do not represent AI as proven functional on the hosted instance until the above passes.
