# ZeroSpoil v2.1 — Forward Engineering Architecture Plan

**Plan Date:** 2026-12-25  
**Target Branch:** `dev` (`main` untouched)  
**Mode:** `ponytail` `lite` (minimal, clean diffs; zero omitted v2.1 features, deps, or seed counts; no `unslop` pass during Phases 3A–3D).  
**Environment:** Windows Python 3.11 venv (`.\venv\Scripts\python.exe`), disposable local PostgreSQL (`127.0.0.1:5432` in `backend/.env`), React 18 + Vite 6 + Tailwind v4.  
**Pre-condition:** Stop after this document and wait for explicit **"Proceed with Phase 3A"** approval before modifying application code or database state.

---

## 1. Gap Analysis Summary (v1 → v2.1)

| Area | Current v1 | Target v2.1 |
| --- | --- | --- |
| Network Scale | 4 stores, 16 SKUs, 192 batches, 30d history | **12 Dhaka branches, 8 recovery partners, 20 SKUs (5 `naturally_brown_skin`), ~110 QR-tracked batches, 60d POS history** |
| Data Labels | `[SYNTHETIC]` tags across 13 files | **100% purged** everywhere; clean Dhaka names |
| Auth & RBAC | Unverified demo JWT; stub Google button | **Unified `users` table, `pwdlib[argon2]`, `PyJWT`, real `google-auth` ID token check, account linking, Change Password, 3 roles (`admin`, `manager`, `recovery_partner`), Option B login wall** |
| Routing | Pure `useState` tabs; no `/docs` page | **`react-router-dom@^6` (`/` protected app, `/docs` public outside login wall)** |
| Boot Screen | 2s fake timer, dup `%`, verbose text | **Real hydration-driven progress (≤300ms exit, `"Waking server..."` >3s), 4 Lucide pills (`Auth`, `12 Branches`, `Weather`, `Recovery`), zero dup `%`, never blocks `/docs`** |
| Header & Footer | Basic header, no footer, no user menu | **Role-aware single-row header (`z-40`), mobile drawer (<`lg`), QR Lookup, Live `/docs`, theme toggle, user menu + 3–4 col Fresh Harvest footer** |
| Circular Recovery | None | **`RecoveryPartner` + `RecoveryDispatch`, edible surplus → NGO/Animal Feed, spoiled → Biogas/Compost, M-09 sign-off, Partner Pickup confirmation** |
| QR Traceability | None | **Unique `qr_code` per batch, `qrcode.react` badges, global Scan/Lookup modal with full lifecycle & Freshness Audit trail** |
| Map & Leaderboard | None | **Leaflet + `react-leaflet@^4` Dhaka map (`z-10`), 12-store + 8-partner pins, dashed transfer/recovery polylines, weather risk circles, synced Dual Leaderboard** |
| Vision AI | Main-thread naive RGB (has `NameError` bug), no brown-produce rule | **Web Worker + `OffscreenCanvas` quality gate (blur/glare/gray-world/6-frame auto-snap) + `@mediapipe/tasks-vision` + `CIE L*a*b*`/GLCM + brown-skin rules + optional ONNX plug-in hook + Gemini→Groq VLM fallback + Financial Action Box** |
| Ask ZeroSpoil | Sync Gemini-only, text-only | **SSE streaming Groq (`openai/gpt-oss-20b`→`120b`) → Gemini fallback, concurrent SQL + in-mem FoodKeeper (`asyncio.gather`), TTL cache, 3 quick prompts, English-only (`en-US`) Web Speech API voice** |
| MCP & Alerts | 3 read-only tools, no alerts | **Telegram-only Bot API (`TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`, dry-run logged if unset), `AlertNotificationLog`, 3 new tools (M-09 gated, zero WhatsApp)** |
| 30% Benchmark | 4-store A vs B, flat bars, no ROI calc | **12-store A vs B vs C (`38.89%` edible / `87.78%` landfill diversion), weather/learning curve, savings attribution, 12-branch bar, MAPE line, FAOSTAT equivalencies, ESG A4 PDF export, stress-testable ROI calculator** |
| About & `/docs` | None | **About & Impact tab + public `/docs` (12-sec YC Pitch Deck + 14-sec Tech Whitepaper B–O, live DB KPIs, Admin ON/OFF/schedule/editor, A4 print & `.md` export)** |
| Print / PDF | Zero `@media print` rules | **Strict A4 portrait `@page`, light print theme, `print:hidden` chrome, `break-inside: avoid`, Recharts print-safe widths** |

---

## 2. Dependency Changes (Exact Pins & Safety)

### Backend (`backend/requirements.txt`, Python 3.11 wheels)
- **Add:**
  - `pwdlib[argon2]>=0.2.1` (Argon2id hashing; no `passlib`/`bcrypt`)
  - `google-auth>=2.35.0` (server-side `verify_oauth2_token`)
  - `requests>=2.32.0` (transport required by `google.auth.transport.requests.Request`)
- **Reuse existing (no extra bloat):**
  - `PyJWT==2.10.1` (Bearer JWT sessions)
  - `httpx==0.28.1` (Groq OpenAI-compatible SSE streaming + Groq vision + Telegram Bot API — avoids adding the heavy `openai` SDK)
  - `google-genai==1.0.0`, `fastapi==0.115.6`, `sqlalchemy==2.0.36`, `langgraph==0.2.60`, `mcp==1.6.0`, `Pillow==11.1.0`, `numpy==2.2.1`, `scikit-learn==1.6.0`, `networkx==3.4.2`, `openpyxl==3.1.5`, `reportlab==4.2.5`

### Frontend (`frontend/package.json`, React 18 compatible)
- **Add:**
  - `react-router-dom@^6.28.0` (React 18 safe routing for `/` and `/docs`)
  - `@react-oauth/google@^0.12.1` (NEVER legacy `react-google-login`)
  - `leaflet@^1.9.4`
  - `react-leaflet@^4.2.1` (NEVER v5 — v5 requires React 19)
  - `qrcode.react@^4.1.0`
  - `@mediapipe/tasks-vision@^0.10.18`
  - `lucide-react@^0.469.0` (strict zero-emoji Lucide SVG icons across v2.1 UI)

---

## 3. Clean-Slate v2.1 PostgreSQL Schema (`backend/models.py`)

All `data_tag` / `[SYNTHETIC]` columns and defaults are **removed**. `seed_db.py --reset` verifies `DATABASE_URL` points to `127.0.0.1`/`localhost` (refuses cloud `neon.tech` hosts unless an explicit safety override is passed), then runs `Base.metadata.drop_all` + `create_all` and bulk-inserts cleanly in `<3s`.

### Modified Core Tables

1. **`supermarkets`:** Keep `id`, `code`, `name`, `zone`, `route_corridor`, `latitude`, `longitude`, `daily_footfall_index`. Drop `data_tag`. Add `demand_profile` (String), `opening_stock_baseline_kg` (Float, fixes artificial reconciliation offset).
2. **`products`:** Keep existing columns. Add `naturally_brown_skin` (Boolean, default `False`), `natural_healthy_color` (String, default `""`), `shelf_life_days` (derived/stored float or computed helper).
3. **`batches`:** Drop `data_tag`. Add `qr_code` (String(64), unique, indexed — e.g. `ZS-QR-GUL2-1001`), `lifecycle_stage` (String(32): `intake | active | markdown | transferred | dispatched | picked_up | expired`), `intake_notes` (String(255)).
4. **`deliveries`, `sales`, `returns`, `waste_records`, `transfers`:** Drop `data_tag`. Add `approved_by_email` (String(120), nullable) on `deliveries` and `transfers`.
5. **`simulation_runs`:** Keep existing schema; add 12-store rows: `POLICY_A_BASELINE`, `POLICY_B_ZEROSPOIL`, `POLICY_C_CIRCULAR`.
6. **`action_proposals`:** Drop `data_tag`. Add `partner_id` (nullable FK → `recovery_partners.id`), `approved_by_email` (String(120), nullable), `rejected_reason` (Text, nullable), `net_profit_bdt` (Float, default `0.0`), `hauling_cost_saved_bdt` (Float, default `0.0`), `brokerage_fee_bdt` (Float, default `0.0`). Keep `decided_by` for display name. `action_type` expands to `DISPATCH | MARKDOWN | TRANSFER | RECOVERY | TELEGRAM_ALERT`.
7. **`agent_audit_logs`:** Add `actor_email` (String(120), nullable).

### New v2.1 Tables

8. **`users`:**
   - `id` (PK), `email` (String(160), unique, indexed, lowercase), `full_name` (String(120)), `avatar_url` (Text, nullable), `password_hash` (Text, nullable — Argon2id), `google_sub` (String(128), unique, nullable), `auth_provider` (`local | google | both`), `role` (`admin | manager | recovery_partner`), `supermarket_id` (nullable FK → `supermarkets.id`), `partner_id` (nullable FK → `recovery_partners.id`), `is_demo` (Boolean, default `False`), `created_at` (DateTime TZ).
9. **`recovery_partners` (`RecoveryPartner`):**
   - `id` (PK), `code` (String(32), unique), `name` (String(140)), `partner_type` (`biogas | compost | ngo_donation | animal_feed`), `zone` (String(80)), `address` (String(200)), `latitude` (Float), `longitude` (Float), `capacity_kg_day` (Float), `fee_bdt_per_kg` (Float, `2.0–4.0` biomass coordination fee; `0.0` for NGO if waived or `2.0` logistics), `contact_name` (String(100)), `contact_phone` (String(32)), `energy_factor_kwh_per_kg` (Float, default `0.22` biogas), `compost_factor_kg_per_kg` (Float, default `0.35` compost), `created_at`.
10. **`recovery_dispatches` (`RecoveryDispatch`):**
    - `id` (PK), `dispatch_code` (String(48), unique), `batch_id` (FK → `batches.id`), `supermarket_id` (FK → `supermarkets.id`), `partner_id` (FK → `recovery_partners.id`), `partner_type` (String(24)), `diverted_kg` (Float), `bio_energy_kwh` (Float), `compost_kg` (Float), `co2e_avoided_kg` (Float), `hauling_cost_saved_bdt` (Float), `brokerage_fee_bdt` (Float), `status` (`pending | approved | rejected | dispatched | picked_up`), `approved_by_email` (String(120), nullable), `approved_at` (DateTime TZ, nullable), `dispatched_at` (DateTime TZ, nullable), `picked_up_by_email` (String(120), nullable), `picked_up_at` (DateTime TZ, nullable), `notes` (Text, nullable), `created_at` (DateTime TZ).
11. **`vision_logs` (`VisionLog`):**
    - `id` (PK), `batch_id` (FK → `batches.id`, nullable), `batch_code` (String(48), nullable), `product_name` (String(120)), `engine` (String(80)), `ripeness_stage` (Integer), `freshness_grade` (String(64)), `estimated_remaining_hours` (Float), `natural_healthy_color` (String(120)), `observed_defects` (Text), `confidence` (Float), `telemetry_json` (Text — `CIE L*a*b*`, GLCM roughness, blur/glare metrics), `scanned_by_email` (String(120), nullable), `created_at` (DateTime TZ).
    - Powers the QR **Freshness Audit Summary** lifecycle history.
12. **`alert_notification_logs` (`AlertNotificationLog`):**
    - `id` (PK), `alert_code` (String(48), unique), `channel` (String(24), always `"telegram"`), `recipient_label` (String(120)), `chat_id` (String(64)), `severity` (`info | warning | critical`), `message` (Text), `supermarket_id` (nullable FK), `batch_code` (nullable), `status` (`pending | approved | rejected | sent | logged_dry_run | failed`), `approved_by_email` (String(120), nullable), `external_message_id` (String(64), nullable), `error_detail` (Text, nullable), `created_at`, `sent_at`.
13. **`docs_config` (`DocsConfig`):**
    - `id` (PK, singleton row `id=1`), `is_public_enabled` (Boolean, default `True`), `schedule_start_at` (DateTime TZ, nullable), `schedule_end_at` (DateTime TZ, nullable), `force_override` (String(24), default `"auto"` — `auto | force_on | force_off`), `pitch_content_json` (Text — editable YC 12 sections), `whitepaper_content_json` (Text — editable B–O overrides), `team_members_json` (Text — `Team Lonewolves` cards), `changelog_json` (Text), `updated_by_email` (String(120)), `updated_at` (DateTime TZ).

---

## 4. Clean Seed Dataset Specification (`backend/seed_db.py`)

Uses `db.bulk_save_objects` / `db.add_all` with deterministic `random.Random(2026)` for `<3s` execution. **Zero `[SYNTHETIC]` tags or "synthetic" strings.**

- **12 Dhaka Supermarket Branches (`FreshMart` network):**
  1. `FM-GUL2` — FreshMart Gulshan-2 (`23.7949, 90.4143`)
  2. `FM-BAN` — FreshMart Banani (`23.7937, 90.4066`)
  3. `FM-DHN27` — FreshMart Dhanmondi-27 (`23.7516, 90.3760`)
  4. `FM-UTT7` — FreshMart Uttara Sector 7 (`23.8692, 90.4005`)
  5. `FM-MIR10` — FreshMart Mirpur-10 (`23.8069, 90.3687`)
  6. `FM-MOH` — FreshMart Mohammadpur (`23.7662, 90.3589`)
  7. `FM-BSR` — FreshMart Bashundhara R/A (`23.8191, 90.4526`)
  8. `FM-MBD` — FreshMart South Banasree (`23.7615, 90.4400`)
  9. `FM-MDH` — FreshMart Mohakhali DOHS (`23.7806, 90.3976`)
  10. `FM-MTJ` — FreshMart Motijheel (`23.7330, 90.4172`)
  11. `FM-BLR` — FreshMart Bailey Road (`23.7418, 90.4106`)
  12. `FM-WAR` — FreshMart Wari (`23.7196, 90.4184`)
- **8 Downstream Recovery Partners (Greater Dhaka real coords):**
  - Biogas (2): `Aminbazar Biogas Hub` (`23.7848, 90.3358`), `Savar Clean Energy Plant` (`23.8583, 90.2667`)
  - Compost (2): `Matuail Compost Works` (`23.7158, 90.4547`), `Keraniganj Organic Soil` (`23.6946, 90.3806`)
  - NGO Food Rescue (2): `Mirpur Community Kitchen` (`23.8105, 90.3654`), `Old Dhaka Food Aid` (`23.7124, 90.4052`)
  - Animal Feed (2): `Gazipur Agro Feed Co-op` (`23.9999, 90.4203`), `Ashulia Farm Feed Unit` (`23.8965, 90.3208`)
- **20 Dhaka Perishable SKUs (`backend/data/foodkeeper_seed.json` updated):**
  - Existing categories expanded to 20 items: **Red Onion**, **Deshi Potato**, **Local Ginger**, **Sapodilla (Sofeda)**, **Button Mushroom** (all 5 with `naturally_brown_skin: true` and natural skin color notes), plus Broiler Chicken, Vine-Ripened Tomato, Sagor Banana, Leafy Spinach, Himsagar Mango, Fresh Cucumber, Plain Yogurt / Doi, Pasteurized Fresh Milk, Rohu Fish Steaks, Eggplant (Begun), Carrot, Green Chili, Red Papaya, Crisp Apple, Farm Brown Eggs.
- **~110 Active Batches** (~9 per store, unique `qr_code`), balanced across:
  - Healthy (>48h): ~50 batches
  - Warning (24–48h): ~26 batches
  - Critical (≤24h): ~22 batches
  - 100% Spoiled (`remaining_hours = 0`, `status = "SPOILED"`): ~12 batches (ready for circular diversion)
- **60 Days of POS Sales History** (fast bulk insert ~14,400 lightweight rows across 12 stores × 20 SKUs × 60 days OR top-velocity subset; keeping `bulk_insert_mappings` ensures `<1.5s` on local PG and `<3s` on Neon), with realistic neighborhood variance, Fri/Sat `+35%` Dhaka weekend spikes, and weather sensitivity.
- **Pre-seeded Activity Logs:** Vision ripeness scans (`VisionLog`), `Transfer` records, `RecoveryDispatch` rows (mix of `pending`, `approved`, `dispatched`, `picked_up`), `ActionProposal` rows across all 5 action types, `AlertNotificationLog` (Telegram), `AgentAuditLog`.
- **Seeded Users:**
  - `admin` from `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` (default local dev fallback if unset, printed once — never selectable on signup)
  - Demo `manager` (`manager@zerospoil.bd`, `is_demo=True`) for 1-click Demo Login
  - Demo `recovery_partner` (`partner@zerospoil.bd`, linked to `Aminbazar Biogas Hub`, `is_demo=True`)
- **Initial `docs_config`:** Public ON, `force_override = "auto"`, full 12-section YC pitch deck + B–O whitepaper + `Team Lonewolves` placeholder cards (editable live in Admin Panel).

### Verified 12-Store 30-Day Circular Benchmark Constants
- **Policy A (Baseline):** `5,940 kg` wasted → `5,940 kg` landfilled | `৳2,376,000` loss (`৳198,000/branch/mo`) | `14.46 t CO₂e`
- **Policy B (Retail AI):** `3,630 kg` wasted (`2,310 kg` edible saved = **`38.89%`**) | `৳917,400` loss (`৳1,458,600` recovered = `৳121,550/branch/mo`) | `8.70 t CO₂e` (`5.76 t` avoided)
- **Policy C (Circular v2.1):** `2,310 kg` edible saved + 80% of remaining `3,630 kg` = **`2,904 kg` diverted** → `726 kg` landfilled (**`87.78%` Total Landfill Diversion**) | `~384 kWh` biogas (60%) | `~405 kg` compost (40%) | `~2.85 t` extra avoided methane (`~8.61 t` total CO₂e avoided, `~5.85 t` net footprint)
- **Default ROI Math (12 branches, 38.89%):** Recovery `৳1,458,600/mo` | ZeroSpoil cost `৳180,000` SaaS (`৳15k × 12`) + `৳72,930` (`5%` rev share) = `৳252,930/mo` (`~৳30.35L ARR`) | Net kept **`৳1,205,670/mo`** | ROI **`~5.8×`** | Payback **`~5 days`**.

---

## 5. Exact Backend Module & API Contract Plan

### New Backend Modules
- `backend/auth.py` — `pwdlib[argon2]` hashing/verification, `PyJWT` sign/decode, `google-auth` ID token verifier, FastAPI dependencies (`get_current_user`, `get_optional_user`, `require_roles(*roles)`, `require_docs_admin` accepting `admin` JWT **or** `X-Admin-Key`).
- `backend/services/telegram.py` — Telegram-only Bot API sender (`TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`; clean `logged_dry_run` preview when unset). Zero WhatsApp code.
- `backend/services/docs_content.py` — Default v2.1 YC Pitch Deck (12 sections) & Technical Whitepaper (B–O) payload + live DB KPI merger + `is_docs_accessible(cfg)` schedule evaluator.

### Modified Backend Files
- `backend/models.py` — v2.1 clean-slate schema (13 tables total).
- `backend/seed_db.py` — `--reset` localhost guard + fast bulk 12-store / 8-partner / 20-SKU / ~110-batch / 60-day POS seeder.
- `backend/data/foodkeeper_seed.json` — 20 SKUs incl. 5 `naturally_brown_skin` items; zero legacy store references.
- `backend/emissions.py` — Scaled 12-store FAOSTAT breakdown + biogas kWh / compost kg / methane avoidance helpers.
- `backend/services/agents.py` — Fix `_classify_colorimetry` `NameError`, fix PNG/WebP MIME detection, read `GEMINI_MODEL`, scan all 12 stores & 20 SKUs, haversine Dhaka transit cost formula, brown-produce-aware Vision prompt + Gemini → Groq (`qwen/qwen3.8-27b`) → local heuristic VLM router, return financial action box numbers.
- `backend/services/rag_service.py` — Concurrent `asyncio.gather` SQL + in-memory indexed FoodKeeper (`<5ms`), 30–60s TTL cache, 12-branch store filter, SSE token streaming via Groq (`openai/gpt-oss-20b` → `openai/gpt-oss-120b`) → Gemini (`gemini-4-hydrogen` / `gemini-3.8-flash` → `gemini-3.5-flash-lite`) → deterministic fallback.
- `backend/services/exports.py` — Clean headers (no `[SYNTHETIC]`, real approver email), fix Excel column letters (`openpyxl.utils.get_column_letter`), add circular recovery section.
- `backend/mcp_server.py` — In-memory FoodKeeper cache, real `opening_stock_baseline_kg` reconciliation across 12 stores, zero hardcoded `idx == 2` offset, add 3 new tools:
  - `send_manager_alert(manager_id, severity, message)` (creates M-09 pending `AlertNotificationLog` + `ActionProposal` — never blasts Telegram autonomously)
  - `route_to_recovery_partner(batch_id, partner_id)` (creates M-09 pending `RecoveryDispatch` + `ActionProposal`)
  - `get_leaderboard_standings(entity_type)` (read-only 12-store & 8-partner standings)
- `backend/main.py` — Explicit CORS (`allow_headers=["Authorization", "Content-Type", "X-Admin-Key"]`), auth dependencies on protected routes, `TRANSFER`/`RECOVERY`/`TELEGRAM_ALERT` approval execution stamping `approved_by_email`, lift `.limit(80)` on batches.

### New / Upgraded API Endpoints

| Group | Method & Route | Auth | Purpose |
| --- | --- | --- | --- |
| Auth | `POST /api/auth/register` | Public | Email/password signup (`manager` or `recovery_partner` only — never `admin`) |
| Auth | `POST /api/auth/login` | Public | Local email/password → Bearer JWT |
| Auth | `POST /api/auth/google` | Public | Verify Google ID token, auto-link if `email_verified`, → Bearer JWT |
| Auth | `POST /api/auth/demo` | Public | Instant `manager` or `recovery_partner` (`{"role": "manager" | "recovery_partner"}`) demo JWT |
| Auth | `GET /api/auth/me` | Bearer | Current user profile + linked store/partner |
| Auth | `POST /api/auth/change-password` | Bearer | Local password change (verifies old password) |
| Admin | `GET/PATCH /api/admin/users` | `admin` | Basic role & link management |
| Core | `GET /api/overview`, `/api/batches`, `/api/proposals`, `/api/forecasts`, `/api/simulation/benchmark`, `/api/emissions/summary` | `admin`/`manager` | Upgraded to 12 stores, profitability `৳` fields, `Policy C` |
| Core | `POST /api/batches/{batch_code}/markdown`, `POST /api/proposals/{id}/decide`, `POST /api/agents/run-pipeline` | `admin`/`manager` | Stamps `approved_by_email` from JWT; executes `TRANSFER`, `RECOVERY`, `TELEGRAM_ALERT` |
| QR | `GET /api/batches/qr/{token}` | Any signed-in | Full lifecycle + `VisionLog` Freshness Audit trail (lookup by `qr_code` or `batch_code`) |
| Recovery | `GET /api/recovery/partners`, `GET /api/recovery/dispatches` | Any signed-in | Scoped to linked partner for `recovery_partner` role |
| Recovery | `POST /api/recovery/dispatches` | `admin`/`manager` | Propose circular diversion (M-09 pending) |
| Recovery | `POST /api/recovery/dispatches/{id}/approve` | `admin`/`manager` | Approve / reject / mark dispatched |
| Recovery | `POST /api/recovery/dispatches/{id}/confirm-pickup` | `recovery_partner`/`admin` | `dispatched` → `picked_up`, stamps `picked_up_by_email`, updates live map/leaderboard |
| Map | `GET /api/map/network` | Any signed-in | 12 branches + 8 partners + active transfer/recovery polylines + weather risk zones + city-wide financial ticker |
| Map | `GET /api/leaderboard` | Any signed-in | Dual live rankings (12 supermarkets + 8 partners) |
| Alerts | `GET /api/alerts/telegram` | `admin`/`manager` | Alert history & pending drafts |
| Alerts | `POST /api/alerts/telegram/propose` | `admin`/`manager` | Draft M-09 Telegram alert |
| Alerts | `POST /api/alerts/telegram/{id}/decide` | `admin`/`manager` | Approve → send via Telegram Bot API (or `logged_dry_run`) / Reject |
| RAG | `POST /api/ask/stream` | `admin`/`manager` | SSE token-by-token streaming (Groq → Gemini → fallback); keep `POST /api/ask` as JSON alias |
| Vision | `POST /api/vision/analyze` | `admin`/`manager` | Accepts ~35KB crop + local `CIE L*a*b*`/GLCM/shape JSON + `qr_product_name`; persists `VisionLog` |
| Docs | `GET /api/public-docs` | Public | Returns live-synced `/docs` payload or `403` when `docs_config` disables public access |
| Docs | `GET/PUT /api/public-docs/admin` | `admin` JWT or `X-Admin-Key` | Toggle ON/OFF, schedule window, override, edit pitch/team/whitepaper sections |

### New Backend Env Vars (placeholders only in restored `backend/.env.example`)
`GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-20b`, `GROQ_VISION_MODEL=qwen/qwen3.8-27b`, `GEMINI_MODEL=gemini-3.8-flash`, `GOOGLE_CLIENT_ID`, `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `DOCS_ADMIN_KEY`.

---

## 6. Exact Frontend File & Architecture Plan

### Config & Styling
- `frontend/vercel.json`: Verify SPA rewrite `{"source": "/(.*)", "destination": "/index.html"}` and **do not** set `Cross-Origin-Opener-Policy: same-origin` (leave unset or set `same-origin-allow-popups` if adding security headers).
- `frontend/vite.config.js`: Add `worker: { format: "es" }` and ensure `@mediapipe/tasks-vision` WASM loads cleanly.
- `frontend/src/index.css`: Add strict A4 print rules (`@page { size: A4 portrait; margin: 14mm 12mm; }`, `-webkit-print-color-adjust: exact`, forced light print theme, reset `overflow`/`position: sticky/fixed`, `break-inside: avoid` on cards/rows, `break-after: avoid` on headings, `thead { display: table-header-group; }`).

### New Frontend Modules
- `frontend/src/lib/auth.jsx` — Auth context storing JWT in `localStorage`, `/api/auth/me` hydration, role helpers (`isAdmin`, `isManager`, `isPartner`), Change Password state.
- `frontend/src/workers/visionWorker.js` — Dedicated Web Worker + `OffscreenCanvas`: Laplacian blur variance, glare/exposure gate, gray-world white balance, `CIE L*a*b*` + lightweight GLCM/LBP texture roughness, naturally-brown-skin rules, 5-frame temporal median, and clean optional ONNX plug-in interface (`/models/freshness.int8.onnx`).
- `frontend/src/components/QrBatchModal.jsx` — Global QR code renderer (`qrcode.react`) + camera/manual token lookup + full lifecycle & Freshness Audit Summary.
- `frontend/src/components/MapLeaderboardTab.jsx` — Leaflet (`react-leaflet@^4`) 12-store + 8-partner map (`h-[480px]`, `z-10`, `invalidateSize()` on tab switch, OSM default tiles + optional `VITE_CARTO_API_KEY`), dashed polylines, weather risk circles, city-wide financial ticker, synced Dual Leaderboard with `flyTo` + quick actions (QR Lookup, Send Telegram).
- `frontend/src/components/RecoveryPortalTab.jsx` — Scoped `recovery_partner` portal (Incoming Dispatches, QR Pickup Confirmation `dispatched → picked_up`) + manager circular diversion composer.
- `frontend/src/components/BenchmarkTab.jsx` — Extracted & upgraded 12-store Policy A/B/C view: Two-tier banner (`38.89%` / `87.78%`), 30-day realistic curve + circular series + 30% line, Savings Attribution stacked bar, 12-branch grouped bar, 4-step AI calibration + MAPE line chart, FAOSTAT equivalencies, A4 ESG Print/PDF export, Stress-testable ROI calculator (NO seminar section).
- `frontend/src/components/AboutImpactTab.jsx` — Project story, credible unit-economics/revenue model (Phase 2 roadmap clearly labeled), scalability roadmap, clean SVG visual fallbacks.
- `frontend/src/components/PublicDocsPage.jsx` — Standalone `/docs` route (outside login wall & boot screen): minimal `print:hidden` header/footer/sidebar, 12-section YC Pitch Deck (verified BBS/retail/Champions 12.3 stats + `Team Lonewolves` cards), 14-section Tech Whitepaper (B–O) with inline SVG architecture/data-flow diagrams, live DB KPI sync, search, Share, A4 Print/PDF, `.md` export, Admin ON/OFF/schedule/editor drawer.
- `frontend/src/components/AppFooter.jsx` — 4-column Fresh Harvest footer (`ZeroSpoil — Team Lonewolves`, quick links, OSM/USDA/OFF/Open-Meteo attribution, `v2.1` live status badge).

### Upgraded Existing Frontend Files
- `frontend/src/main.jsx` — Wrap with `<GoogleOAuthProvider>` (conditionally when `VITE_GOOGLE_CLIENT_ID` set), `<BrowserRouter>`, `<AuthProvider>`.
- `frontend/src/lib/api.js` — Attach `Authorization: Bearer <token>`, handle 401 logout, add SSE reader for `/api/ask/stream`, add all v2.1 API helpers.
- `frontend/src/components/StartupAndLogin.jsx` — Real hydration progress (zero fake timers, `"Waking server..."` >3s, 4 Lucide pills: `Auth`, `12 Branches`, `Weather`, `Recovery`, no duplicate `%`) + Option B Fresh Harvest Login Wall (Sign In / Create Account tabs, `@react-oauth/google`, 1-click Demo Manager, subtle Recovery Partner preview link, `/docs` link).
- `frontend/src/App.jsx` — `<Routes>` for `/` (protected dashboard) and `/docs` (`PublicDocsPage`); role-aware sticky header (`z-40`) with mobile drawer, QR Lookup button, Live `/docs` link, theme toggle, user menu + Change Password modal; profitability `৳` overlays across Forecast/Pricing/Rebalance/Circular cards; dynamic 12-branch filters; zero `[SYNTHETIC]` tags; anti-slop tight copy.
- `frontend/src/components/VisionScannerTab.jsx` — `640×480` rear camera + Torch toggle, lazy-loaded `@mediapipe/tasks-vision` `ObjectDetector`, Web Worker quality gate + 6-frame auto-snap, ~35KB crop upload, Live Edge Telemetry HUD, confidence-gated cloud escalation (`≥85%` local `<50ms`, `45–84%` or manual button → VLM), brown-produce dropdown, Financial Action Box (Markdown / Biogas-Compost handoff).
- `frontend/src/components/AskZeroSpoilTab.jsx` — SSE streaming token output, English-only (`en-US`) Web Speech API microphone toggle, 3 executive quick-prompt chips, clean inline citations.
- `frontend/src/data/glossary.js` — Clean 12-store copy (zero `[SYNTHETIC]`, updated v2.1 terms incl. Circular Recovery & Margin Floor).
- `frontend/src/components/Icons.jsx` — Keep existing helpers or re-export cleanly from `lucide-react`.

---

## 7. Incremental Execution Roadmap (After Approval)

| Phase | Scope | Verification Gate |
| --- | --- | --- |
| **Phase 3A** | Clean v2.1 schema (`models.py`), `seed_db.py --reset` (12/8/20/~110/60d, zero `[SYNTHETIC]`), `auth.py` + unified Auth/RBAC endpoints, `/api/public-docs` backend, circular/QR/leaderboard/Telegram REST APIs, Groq→Gemini SSE RAG + brown-produce VLM router, fix v1 bugs (`NameError`, `TRANSFER`, MIME, CORS, Excel cols, recon offset) | Boot via `.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000`; print exact PostgreSQL row counts; smoke-test `/api/auth/demo`, `/api/public-docs`, `/api/ask/stream`, `/api/vision/analyze`. |
| **Phase 3B** | FastMCP `zerospoil-inventory` Telegram-only notification & circular recovery tools + `services/telegram.py` + `AlertNotificationLog` persistence | Verify tool list via `/api/mcp/info` & `POST /mcp` JSON-RPC; test dry-run Telegram draft → M-09 approval → log persistence. |
| **Phase 3C** | Install React 18-safe npm packages, real hydration boot screen, Option B login wall, role-aware header/footer, `৳` profitability overlays, anti-slop pass, Recovery Partner portal, QR modal, Leaflet Dhaka map & Dual Leaderboard, Web Worker/MediaPipe/`CIE L*a*b*` Vision, English Voice streaming RAG, 12-store 30% Circular Benchmark + ROI calc + A4 PDF fix, About & Impact tab | `npm run build` clean in `frontend/`; verify all tabs, partner role scoping, and Chrome A4 Print Preview for Benchmark ESG PDF. |
| **Phase 3D** | Public `/docs` (YC Pitch Deck + Tech Whitepaper B–O + Admin Panel + A4 PDF/MD export), `vercel.json` check, update `assets/PROJECT_SPECIFICATION.md`, `assets/AGENTS.md`, `README.md` to v2.1 | `npm run build` clean; test direct `/docs` load unauthenticated, Admin ON/OFF toggle, and A4 PDF Print Preview. |

---

**Status:** Phase 1 & Phase 2 complete. **No application code, `package.json`, `requirements.txt`, `.env`, or database tables were modified.** Waiting for your explicit **"Proceed with Phase 3A"** confirmation.
