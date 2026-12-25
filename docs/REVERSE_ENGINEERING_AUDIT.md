# ZeroSpoil — Reverse Engineering Audit (v1 → v2.1 Baseline)

**Audit Date:** 2026-12-25  
**Git Branch:** `dev` (tracking `origin/dev`; HEAD `949e0e9`)  
**Scope:** Read-only ground-truth audit of the existing repository prior to v2.1 forward engineering.  
**Runtime Verified:** Project venv `.\venv\Scripts\python.exe` reports **Python 3.11.9**. `backend/.env` exists and configures `DATABASE_URL` (pointing to **localhost/127.0.0.1**, NOT Neon cloud), `JWT_SECRET`, `GEMINI_API_KEY`, and `FRONTEND_ORIGIN`.

> **Working-tree observations before edits:** `git status` shows `.gitignore` modified, `backend/.env.example` deleted (`D`), and root `AGENTS.md` untracked (contains Ponytail rules). ZeroSpoil's domain spec currently lives inside `assets/AGENTS.md` and `assets/PROJECT_SPECIFICATION.md`.

---

## 1. Repository & Runtime Map

### Folder Tree (Application & Spec Files)

```text
ZeroSpoil/
├── AGENTS.md                           # Active root rule file (Ponytail lazy dev rules)
├── README.md                           # Public docs (contains stale API endpoint names)
├── .gitignore                          # Ignores venv/, .env, backend/.env, frontend/.env, node_modules/, dist/, .agents
├── .vscode/settings.json               # python.terminal.useEnvFile = true
├── assets/
│   ├── AGENTS.md                       # Legacy ZeroSpoil v1 domain/UX agent spec
│   ├── PROJECT_SPECIFICATION.md        # Legacy ZeroSpoil v1 master blueprint (20 Nov 2026)
│   └── zerospoil_{logo.png,logo.jpg,favicon.png}
├── scripts/
│   └── prepare_assets.py               # Asset helper (README references missing verify_compliance.py)
├── backend/
│   ├── __init__.py
│   ├── .env                            # Local secrets (gitignored; localhost Postgres)
│   ├── requirements.txt                # 18 pinned packages (Python 3.11)
│   ├── database.py                     # SQLAlchemy engine, SessionLocal, Base, get_db, dotenv loader
│   ├── models.py                       # 11 SQLAlchemy ORM models
│   ├── seed_db.py                      # Idempotent v1 seed (4 stores, 16 SKUs, 192 batches, 30d history)
│   ├── emissions.py                    # UN FAOSTAT CO2e emission multipliers
│   ├── mcp_server.py                   # FastMCP "zerospoil-inventory-mcp" (3 read-only tools + JSON-RPC dispatcher)
│   ├── main.py                         # FastAPI app, CORS, lifespan create_all+seed, all REST routes + /mcp
│   ├── data/
│   │   └── foodkeeper_seed.json        # 16 USDA FoodKeeper items & Dhaka handling rules
│   └── services/
│       ├── __init__.py
│       ├── agents.py                   # Forecast, Pricing, Rebalance, LangGraph pipeline, Vision Inspection
│       ├── rag_service.py              # AskZeroSpoilEngine (TF-IDF + NetworkX + LangGraph + Gemini)
│       ├── weather.py                  # Open-Meteo Dhaka live telemetry + 15-min in-memory cache + fallback
│       └── exports.py                  # openpyxl Excel & ReportLab PDF manifest generators
└── frontend/
    ├── index.html                      # Loads Google Fonts (Fraunces + DM Sans) & cropped favicons
    ├── package.json                    # React 18.3.1, Vite 6.0.7, Tailwind v4.1.0, Recharts 2.15.0
    ├── vercel.json                     # SPA rewrite: {"source": "/(.*)", "destination": "/index.html"}
    ├── vite.config.js                  # @vitejs/plugin-react + @tailwindcss/vite; port 5173 strictPort
    ├── public/                         # zerospoil-logo.png, favicon.png, favicon.ico, apple-touch-icon.png
    └── src/
        ├── main.jsx                    # Mounts <App /> directly (no router provider)
        ├── index.css                   # Tailwind v4, CSS vars (light/dark), .glass-card, marquee & reticle CSS
        ├── App.jsx                     # Single 900-line shell with 6 tab views
        ├── lib/api.js                  # fetch wrapper reading VITE_API_BASE_URL (default http://localhost:8000)
        ├── data/glossary.js            # 9 plain-language glossary entries
        └── components/
            ├── StartupAndLogin.jsx     # 2s fake timer splash + 1-click demo login + stubbed Google button
            ├── VisionScannerTab.jsx    # Camera/upload/presets + main-thread RGB colorimetry
            ├── AskZeroSpoilTab.jsx     # Chat UI with quick prompts & citations
            ├── GlossaryModal.jsx       # InfoPill + GlossaryModal
            └── Icons.jsx               # 11 inline SVG icons (zero external icon package)
```

### Entry Points & Environment Loading

| Component | Entry Point | Start / Build Command |
| --- | --- | --- |
| Backend (Local Windows) | `backend/main.py` (`app`) | `.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000` |
| Backend (Render Prod) | `backend/main.py` (`app`) | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |
| MCP Server (stdio) | `backend/mcp_server.py` | `.\venv\Scripts\python.exe -m backend.mcp_server` |
| Frontend (Local) | `frontend/src/main.jsx` | `npm run dev` (port `5173`, `strictPort: true`) |
| Frontend (Vercel Prod) | `frontend/dist` | `npm run build` (`vite build`) |

- **`.env` loading:** `backend/database.py` calls `load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")`, so `backend/.env` is always loaded regardless of cwd when `backend.database` is imported first. `backend/main.py` imports `backend.database` at line 13 (after reading `os.getenv("JWT_SECRET")`? **Bug:** line 43 reads `JWT_SECRET` *after* importing `backend.database`, so `backend/.env` IS already loaded—safe, though `os.getenv` at module import time is order-sensitive).
- **Database URL normalization:** `backend/database.py` rewrites `postgres://` → `postgresql://` for SQLAlchemy 2.x, uses `pool_pre_ping=True, pool_size=5, max_overflow=10`.
- **Startup lifecycle (`main.py:48-52`):** Runs `Base.metadata.create_all(bind=engine)` and `seed_database(force_reset=False)` on every boot (only seeds if `supermarkets` count is `0`).

### Environment Variables Currently Referenced

| Variable | Where Read | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `backend/database.py` | PostgreSQL 16 DSN (defaults to `postgresql://postgres:postgres@localhost:5432/zerospoil`) |
| `JWT_SECRET` | `backend/main.py` | HS256 signing key (has hardcoded fallback string) |
| `FRONTEND_ORIGIN` | `backend/main.py` | Allowed CORS origin (default `http://localhost:5173`) |
| `GEMINI_API_KEY` | `backend/services/agents.py`, `rag_service.py` | Google GenAI SDK key (optional; falls back when missing/placeholder) |
| `GEMINI_MODEL` | `backend/services/rag_service.py` | Primary RAG model (default `gemini-3.8-flash`; ignored in `agents.py` Vision!) |
| `VITE_API_BASE_URL` | `frontend/src/lib/api.js` | Frontend API base (default `http://localhost:8000`) |

---

## 2. Database Schema Inventory (`backend/models.py`)

11 tables exist in v1. No Alembic migrations are configured; schema creation relies on `Base.metadata.create_all`.

| Table / Model | Key Columns & Types | Relationships / FKs | Legacy Notes |
| --- | --- | --- | --- |
| `supermarkets` (`Supermarket`) | `id`, `code` (uniq), `name`, `zone`, `route_corridor`, `latitude`, `longitude`, `daily_footfall_index`, `data_tag` | 1:N → `Batch` | `data_tag` defaults to `"[SYNTHETIC]"` |
| `products` (`Product`) | `id`, `sku` (uniq), `name`, `category`, `brand`, `packaging`, `unit`, `unit_price_bdt`, `shelf_life_hours`, `optimal_temp_c`, `foodkeeper_ref`, `co2e_factor_per_kg` | 1:N → `Batch` | Missing `naturally_brown_skin` flag |
| `batches` (`Batch`) | `id`, `batch_code` (uniq, idx), `product_id`, `supermarket_id`, `received_at`, `expires_at`, `remaining_hours`, `initial_qty_kg`, `current_qty_kg`, `ripeness_stage`, `markdown_pct`, `status`, `data_tag` | FK → `products`, `supermarkets` | Missing `qr_code` / `batch_token`; `data_tag="[SYNTHETIC]"` |
| `deliveries` (`Delivery`) | `id`, `delivery_code` (uniq), `supermarket_id`, `product_id`, `dispatched_date`, `quantity_kg`, `truck_id`, `driver_name`, `route_corridor`, `dispatch_status`, `data_tag` | FK → `supermarkets`, `products` | `data_tag="[SYNTHETIC]"` |
| `sales` (`Sale`) | `id`, `supermarket_id`, `product_id`, `sale_date`, `quantity_kg`, `revenue_bdt`, `discount_applied_pct`, `data_tag` | FK → `supermarkets`, `products` | `data_tag="[SYNTHETIC]"` |
| `returns` (`Return`) | `id`, `supermarket_id`, `product_id`, `return_date`, `quantity_kg`, `reason`, `data_tag` | FK → `supermarkets`, `products` | `data_tag="[SYNTHETIC]"` |
| `waste_records` (`WasteRecord`) | `id`, `supermarket_id`, `product_id`, `recorded_date`, `quantity_kg`, `financial_loss_bdt`, `co2e_kg`, `cause`, `data_tag` | FK → `supermarkets`, `products` | `data_tag="[SYNTHETIC]"` |
| `transfers` (`Transfer`) | `id`, `from_supermarket_id`, `to_supermarket_id`, `product_id`, `transfer_date`, `quantity_kg`, `salvage_value_bdt`, `transit_cost_bdt`, `net_gain_bdt`, `transit_minutes`, `status`, `data_tag` | FK → `supermarkets` (x2), `products` | `data_tag="[SYNTHETIC]"` |
| `simulation_runs` (`SimulationRun`) | `id`, `policy_name` (uniq), `horizon_days`, `total_dispatched_kg`, `measured_waste_kg`, `waste_rate_pct`, `financial_loss_bdt`, `carbon_footprint_tonnes`, `created_at` | None | Only `POLICY_A_BASELINE` & `POLICY_B_ZEROSPOIL` (4-store scale) |
| `action_proposals` (`ActionProposal`) | `id`, `proposal_code` (uniq), `agent_name`, `action_type`, `supermarket_id`, `target_supermarket_id`, `product_id`, `batch_code`, `recommended_qty_kg`, `discount_pct`, `projected_savings_bdt`, `projected_waste_avoided_kg`, `truck_id`, `driver_name`, `route_corridor`, `explanation`, `constraints_checked`, `status`, `decided_by`, `decided_at`, `created_at`, `data_tag` | FK → `supermarkets` (x2), `products` | Uses free-text `decided_by` instead of `approved_by_email` |
| `agent_audit_logs` (`AgentAuditLog`) | `id`, `timestamp` (idx), `agent_name`, `event_type`, `summary`, `citation` | None | No actor email / event category |

**Missing v2.1 tables:** `users`, `recovery_partners`, `recovery_dispatches`, `vision_logs` (or structured vision history for QR freshness audit trail), `alert_notification_logs`, `docs_config`.

### Current Seed Data (`backend/seed_db.py` + `foodkeeper_seed.json`)
- **4 Dhaka stores:** Shwapno Dhanmondi 27 (`SHW-DHN27`), Agora Gulshan 2 (`AGO-GUL2`), Meena Bazar Uttara (`MNB-UTT7`), Unimart Banani (`UNI-BAN11`).
- **16 SKUs** from `backend/data/foodkeeper_seed.json` (Dairy 3, Vegetables 5, Fruits 4, Poultry 2, Fish 1, Eggs 1). Missing the 5 naturally brown-but-fresh SKUs (Deshi Potato, Local Ginger, Red Onion, Sapodilla/Sofeda, Button Mushroom).
- **192 batches** (3 × 16 × 4), **480 deliveries**, **1,920 sales** (30 days), **160 waste records**, **80 returns**, **36 transfers**, **2 simulation runs** (`1,980 kg` vs `1,210 kg` = `38.89%`), **5 pending proposals**, **4 audit logs**.
- Seed uses individual `db.add(...)` calls in loops (not bulk insert).

---

## 3. Backend API, Agents, Weather & MCP Map

### FastAPI Endpoints (`backend/main.py`)

| Method | Path | Function | Auth Check? | Notes |
| --- | --- | --- | --- | --- |
| `GET` | `/api/health` | `health_check` | No | Returns static metadata |
| `POST` | `/api/auth/demo-login` | `demo_login` | No | Mints HS256 JWT for hardcoded `Kabir Hossain` |
| `GET` | `/api/weather/dhaka` | `weather_dhaka` | No | Live Open-Meteo (`refresh: bool`) |
| `GET` | `/api/overview` | `executive_overview` | No | Hardcoded 4-store KPIs (`38.89`, `770.0`, `486200.0`, `1.92`) + live recon/expiring |
| `GET` | `/api/batches` | `list_batches` | No | Filters `store_code`, `status`; **hard `.limit(80)`** |
| `POST` | `/api/batches/{batch_code}/markdown` | `apply_batch_markdown` | No | Only allows `20, 30, 40`; trusts `payload.approved_by` |
| `GET` | `/api/proposals` | `list_proposals` | No | Proposals + live rebalance opportunities + top 5 pricing recs |
| `POST` | `/api/proposals/{proposal_id}/decide` | `decide_proposal` | No | Approves `MARKDOWN`/`DISPATCH`; **ignores `TRANSFER` execution** |
| `GET` | `/api/forecasts` | `get_forecasts` | No | Ridge (65%) + EMA (35%) + Open-Meteo; **caps at 8 products** |
| `POST` | `/api/agents/run-pipeline` | `trigger_langgraph_pipeline` | No | Runs LangGraph Forecast → Pricing → Rebalance |
| `GET` | `/api/agents/audit-log` | `get_audit_log` | No | Chronological desc, default limit 30 |
| `GET` | `/api/simulation/benchmark` | `simulation_benchmark` | No | Reads `SimulationRun`; generates flat weekend-bumped 30-day series |
| `GET` | `/api/emissions/summary` | `emissions_summary` | No | Hardcoded 4-store `category_savings` dict (`770 kg`) |
| `GET` | `/api/vision/presets` | `list_vision_presets` | No | 3 banana presets |
| `POST` | `/api/vision/analyze` | `vision_analyze` | No | Form upload/preset/batch_code/use_gemini |
| `POST` | `/api/ask` | `ask_zerospoil` | No | Synchronous RAG query (no SSE) |
| `GET` | `/api/dispatch/export/excel` | `export_dispatch_excel` | No | openpyxl `.xlsx` manifest |
| `GET` | `/api/dispatch/export/pdf` | `export_dispatch_pdf` | No | ReportLab A4 `.pdf` manifest |
| `GET` | `/api/mcp/info` | `mcp_info` | No | Returns tool manifest |
| `POST` | `/mcp` | `mcp_streamable_http` | No | JSON-RPC 2.0 dispatcher (`initialize`, `tools/list`, `tools/call`) |

### 5-Agent Engine (`backend/services/agents.py` & `rag_service.py`)

1. **Forecast Agent (`agents.py:25-128`):** Chronological 80/20 Ridge regression (`alpha=2.0`) + EMA (`alpha=0.3`), blended `0.65/0.35`, multiplied by Dhaka Open-Meteo `demand_multiplier`. Queries only `Product.limit(8)`.
2. **Pricing Agent (`agents.py:135-169`):** Queries ≤48h batches (`.limit(12)`), recommends `40%` (≤16h), `30%` (≤28h), or `20%` (28–48h). No margin-floor guardrail metadata or unacted write-off comparison.
3. **Rebalance Agent (`agents.py:172-215`):** Scans `products[:6]`, picks highest vs. lowest stock store per SKU (18–60h remaining), flat `transit_cost = 450.0` BDT, `estimated_transit_min = 35`.
4. **Vision Inspection Agent (`agents.py:293-644`):**
   - Layer 1: Pillow + NumPy HSV colorimetry (160×160, 8% border trim, 85th-percentile brightness baseline). **Penalizes naturally brown produce** (no `naturally_brown_skin` bypass).
   - Layer 2: Optional `google-genai` structured JSON (`gemini-3.8-flash` → `gemini-3.5-flash-lite`; ignores `GEMINI_MODEL` env var; hardcodes `mime_type="image/jpeg"`).
   - Auto-links first expiring Fruits/Vegetables batch if `batch_code` omitted & stage ≥5; queues `PROP-VIS-{batch_code}` `ActionProposal`.
5. **Ask ZeroSpoil (`rag_service.py:51-328`):** LangGraph 4-node graph (`route` → `retrieve_vector_graph` → `query_mcp_sql` → `synthesize`). TF-IDF + NetworkX `DiGraph` over `foodkeeper_seed.json`. Calls `gemini-3.8-flash` → `gemini-3.5-flash-lite` synchronously with grounded template fallback. No Groq, no SSE streaming, no caching, no voice.

### Open-Meteo Weather (`backend/services/weather.py`)
- Calls `https://api.open-meteo.com/v1/forecast` for `23.8103, 90.4125` (`Asia/Dhaka`), 4.5s timeout, 900s in-memory cache, NOAA-style static fallback (`31.2 C, 82% hum, 1.4 mm`).

### FastMCP Server (`backend/mcp_server.py`)
- Server name: `zerospoil-inventory-mcp`.
- Transports: `stdio` (`__main__`) + Streamable HTTP JSON-RPC at `POST /mcp`.
- Tools (3 read-only): `get_fefo_expiring_batches`, `query_usda_foodkeeper`, `get_store_reconciliation`.
- Note: Prompt names the server `zerospoil-inventory`; we should preserve compatibility or document the canonical name clearly in Phase 2/3B.

---

## 4. Frontend Component & Routing Map

- **Routing:** **No `react-router-dom` installed.** Pure tab state (`activeTab` via `useState("overview")`) inside `App.jsx`. Unauthenticated state replaces the entire tree with `<StartupAndLogin />`. Cannot visit `/docs` directly.
- **Installed packages (`frontend/package.json`):** `react@^18.3.1`, `react-dom@^18.3.1`, `recharts@^2.15.0`, `@tailwindcss/vite@^4.1.0`, `tailwindcss@^4.1.0`, `vite@^6.0.7`.
- **6 Existing Tabs (`frontend/src/App.jsx`):**
  1. `overview` — Critical expiry banner, 4 KPI cards, 4-store reconciliation ledger, 6-row agent audit trail.
  2. `allocation` — Re-run pipeline, Excel/PDF download links, proposal cards with M-09 Approve/Reject.
  3. `benchmark` — 38.89% banner, Policy A vs B cards, 30-day Recharts `BarChart`, FAOSTAT table.
  4. `fefo` — Store/status dropdowns (hardcoded 4 stores), table capped at `.slice(0, 35)`, `-20%/-30%/-40%` buttons.
  5. `vision` (`VisionScannerTab.jsx`) — Camera/upload/3 presets, main-thread RGB loop, color bars, Gemini checkbox (defaults `false`).
  6. `ask` (`AskZeroSpoilTab.jsx`) — 4 starter prompts, chat feed with inline citation pills, text input (no voice, no streaming).
- **API client (`frontend/src/lib/api.js`):** Thin `fetch` wrapper with no `Authorization` header, no SSE streaming helper, no 401 handler, no `localStorage` token persistence.
- **State management:** Local `useState`/`useCallback` in `App.jsx`; `loadAllData()` fires 6 parallel requests on login and after mutations.

---

## 5. Technical Debt, Bugs & Fragility Points

### Critical Bugs Found in v1
1. **`NameError` crash in Vision colorimetry (`backend/services/agents.py:375-391`):** When `total < 80` (blank/low-saturation image), the early `return` references undefined local variables (`stage`, `grade`, `rem_h`, `markdown`, `rec`, `green_pct`, `yellow_pct`, `brown_pct`), crashing with HTTP 500.
2. **Zero server-side auth enforcement (`backend/main.py`):** `POST /api/auth/demo-login` mints a JWT, but **no endpoint validates it**. Approval endpoints trust arbitrary `decided_by` / `approved_by` strings from the client body.
3. **`TRANSFER` proposal approval is a no-op (`backend/main.py:350-372`):** Approving a `TRANSFER` proposal marks `status = "APPROVED"` without inserting a `Transfer` row or decrementing/moving batch stock.
4. **MIME type hardcoded in Vision VLM (`backend/services/agents.py:538`):** Sends `mime_type="image/jpeg"` even when the user uploads PNG or WebP bytes.
5. **Reconciliation discrepancy is artificially injected (`backend/mcp_server.py:165`):** `opening_stock` back-solves from physical stock plus `18.5 if idx == 2 else 4.0`, hardcoding store index `2` as flagged rather than reading an actual ledger opening balance.
6. **Excel column letter overflow (`backend/services/exports.py:86`):** `chr(64 + i)` breaks past column 26 (`Z`).
7. **Silent truncation limits:** `GET /api/batches` caps at `80` rows (would drop ~30 of ~110 v2.1 batches); `App.jsx` slices FEFO table at `35` rows; `generate_forecasts` caps at `8` products; `evaluate_rebalance_routes` caps at `6` products; `evaluate_pricing_markdowns` caps at `12` batches.

### Fragility & v2.1 Migration Blockers
1. **Hardcoded 4-store assumptions:** Found in `seed_db.py`, `main.py` (`overview`, `emissions_summary`, `simulation_benchmark`), `rag_service.py` (`_detect_store_filter`, greeting), `App.jsx` (dropdown options), `StartupAndLogin.jsx`, `AskZeroSpoilTab.jsx`, `glossary.js`, `foodkeeper_seed.json`.
2. **`[SYNTHETIC]` / "synthetic" tag pollution:** Verified across **13 code/data files** (61 matches total with legacy store names/Kabir): `backend/models.py` (8), `backend/seed_db.py` (20), `backend/main.py` (5), `backend/mcp_server.py` (3), `backend/services/agents.py` (2), `backend/services/exports.py` (2), `backend/services/rag_service.py` (3), `backend/data/foodkeeper_seed.json` (2), `frontend/src/App.jsx` (8), `AskZeroSpoilTab.jsx` (3), `StartupAndLogin.jsx` (3), `glossary.js` (4), `api.js` (2).
3. **Permissive CORS config (`backend/main.py:66-72`):** Uses `allow_origins=[..., "*"]` with `allow_credentials=True`. Must switch to explicit origins and explicitly include `Authorization`, `Content-Type`, and `X-Admin-Key` in `allow_headers`.
4. **Print / PDF alignment absent (`frontend/src/index.css`):** Zero `@page` or `@media print` rules. `html, body { width: 100vw; overflow-x: hidden; }`, `sticky` header, dark mode classes, `.glass-card` backdrop blur/shadows, and unconstrained Recharts wrappers will clip and misalign on A4 print.
5. **No frontend routing & Vercel SPA check:** `react-router-dom` must be added so `/docs` loads outside the auth wall. `frontend/vercel.json` already has `{"source": "/(.*)", "destination": "/index.html"}` and does **not** set `Cross-Origin-Opener-Policy: same-origin` (safe for Google OAuth popups; we will keep it unset or `same-origin-allow-popups`).
6. **Vite Web Worker & MediaPipe bundling (`frontend/vite.config.js`):** Missing `worker: { format: "es" }` and WASM asset handling needed for `@mediapipe/tasks-vision` + OffscreenCanvas worker.
7. **Dead/minor code & stale docs:**
   - `rag_service.py:165` runs `query_usda_foodkeeper_data()` and throws away the result (`_ = ...`).
   - `rag_service.py:160` reloads `foodkeeper_seed.json` from disk on every tool call.
   - `agents.py` imports `PIL.Image` twice and ignores `GEMINI_MODEL`.
   - `App.jsx` has no error handling (`catch`) on mutation handlers and doesn't clear prior toast timers.
   - `README.md` documents outdated route names (`/api/dashboard`, `/api/vision/inspect`, `/api/rag/ask`, `/api/proposals/{id}/decision`).
   - `backend/.env.example` is deleted in git working tree; should be restored (placeholders only, no secrets) during Phase 3A so deploy envs stay documented.
   - Root `AGENTS.md` holds Ponytail rules while ZeroSpoil's spec sits in `assets/AGENTS.md` — clarify in Phase 3D without breaking Ponytail auto-loading.
   - **WhatsApp / Environmental Seminar check:** Grep confirmed **0** WhatsApp or Environmental Seminar references exist in the current v1 codebase (clean baseline to keep out).

### Summary of Tag/Reference Scan Counts

| File | Matches (`SYNTHETIC` / legacy stores / `Kabir`) |
| --- | --- |
| `backend/seed_db.py` | 20 |
| `backend/models.py` | 8 |
| `frontend/src/App.jsx` | 8 |
| `backend/main.py` | 5 |
| `frontend/src/data/glossary.js` | 4 |
| `backend/mcp_server.py` | 3 |
| `backend/services/rag_service.py` | 3 |
| `frontend/src/components/AskZeroSpoilTab.jsx` | 3 |
| `frontend/src/components/StartupAndLogin.jsx` | 3 |
| `backend/services/agents.py` | 2 |
| `backend/services/exports.py` | 2 |
| `backend/data/foodkeeper_seed.json` | 2 |
| `frontend/src/lib/api.js` | 2 |
