<p align="center">
  <img src="frontend/public/zerospoil-logo.png" alt="ZeroSpoil — Predict Smart. Stock Right. Waste Less." width="380">
</p>

<h3 align="center">B2B Perishable Supply-Chain Intelligence &amp; Circular Food-Waste Recovery for Dhaka Supermarkets</h3>

<p align="center">
  <strong>38.89%</strong> edible waste cut &nbsp;·&nbsp;
  <strong>87.78%</strong> total landfill diversion &nbsp;·&nbsp;
  <strong>12</strong> Dhaka branches (5 chains) &nbsp;·&nbsp;
  <strong>8</strong> circular recovery partners
</p>

<p align="center">
  <img src="SS1.png" width="46%" alt="ZeroSpoil dashboard screenshot 1">
  <img src="SS2.png" width="46%" alt="ZeroSpoil dashboard screenshot 2">
</p>
<p align="center">
  <img src="SS3.png" width="46%" alt="ZeroSpoil dashboard screenshot 3">
  <img src="SS4.png" width="46%" alt="ZeroSpoil dashboard screenshot 4">
</p>

---

## Overview

Every day, a huge amount of fresh food, from leafy greens and tropical fruits to dairy, poultry, and fish, is wasted before it ever reaches someone's table. In Bangladesh alone, **130.69 kg of food per person** is wasted every year (BBS survey, Dec 2026), with post-harvest losses reaching **22.29%** in onions, **19.81%** in chicken, **19.03%** in potatoes, and **18.63%** in mangoes. In many cases, the food is still perfectly usable. The problem is that suppliers and retailers often do not know which products are at risk, when to sell them, or when to offer discounts.

ZeroSpoil, developed for the Food Waste Zero challenge, aims to change that. **ZeroSpoil v2.1** connects food distributors, **12 Dhaka supermarket branches** across **5 chains** (**Shwapno**, **Agora**, **Meena Bazar**, **Unimart**, **Daily Shopping**), and **8 Greater Dhaka circular recovery partners** (biogas, compost, food-rescue NGOs, and animal feed) in BDT (`৳`). By tracking shelf life, prioritizing stock through FEFO (First-Expired, First-Out), recommending timely discounts and profitable transfers, using edge-first ripeness detection, and diverting spoiled stock away from landfills, ZeroSpoil moves food to the right place at the right time.

Our goal is simple: prevent food waste before it happens, beat the **30% preventable food-waste reduction target** (**38.89%** achieved across 12 branches), and push **total landfill diversion to 87.78%** through smarter, data-driven decisions.

## What It Does

**Inventory reconciliation.** Every day, ZeroSpoil checks opening stock, deliveries, transfers, sales, waste, and returns against the real closing count across all 12 Dhaka branches. If the numbers do not match, it flags shrinkage or overstock right away instead of hiding missing logs as zero waste.

**FEFO batch tracking, smart markdowns, and profitable transfers.** The platform watches all **108 QR-tracked batches** that will expire within 48 hours, shows the value at risk in BDT, and suggests margin-floor 20–40% discounts or store-to-store transfers only when recovered value beats Dhaka van transit costs.

**Circular recovery and partner pickup portal.** When stock cannot be sold, ZeroSpoil routes edible near-expiry surplus to food-rescue NGOs or animal feed farms and 100% spoiled batches to biogas or compost partners. Recovery partners log into a scoped portal to confirm QR pickups (`dispatched → picked_up`), updating biogas energy (`kWh`), compost (`kg`), avoided methane (`CO₂e`), and live leaderboards.

**QR batch traceability.** Every batch carries a unique scannable QR code (`qrcode.react`). Staff can scan crates live using the camera (fast native `BarcodeDetector` on Chrome/Edge/Android with a lazy `jsqr` fallback for Safari/Firefox) or type a code to inspect the full intake-to-pickup freshness audit trail.

**Live Dhaka map and dual sustainability leaderboard.** An interactive Leaflet map frames all 12 supermarket branches and 8 recovery partners with dashed transfer and recovery routes, Open-Meteo Dhaka weather risk zones, a city-wide financial ticker, and synced `flyTo` rankings.

**Edge-first, brown-skin-safe produce scanner.** Point a camera at a crate or upload a photo. A fast ES Web Worker checks blur, glare, and lighting, crops with lazy MediaPipe framing, and analyzes `CIE L*a*b*` color and texture—explicitly protecting naturally brown fresh staples (*Deshi Potato, Local Ginger, Red Onion, Sapodilla/Sofeda, Button Mushroom*) from false rot alerts. Borderline scans escalate to Gemini (`gemini-3.8-flash`) with Groq (`qwen/qwen3.8-27b`) backup, and the new shelf life saves straight to PostgreSQL.

**Ask ZeroSpoil (streaming + English voice).** Ask a question by typing or using English-only (`en-US`) voice input. Responses stream token by token from **Groq** (`openai/gpt-oss-20b` → `120b`) with automatic **Gemini** failover and grounded SQL fallback, pulling from USDA FoodKeeper rules and live PostgreSQL stock data with citations on every fact and `localStorage` chat history synced across tabs.

**Full audit trail, benchmark, and public `/docs`.** Every forecast, price suggestion, transfer proposal, vision check, Telegram alert, and pickup is logged in order. The **30% Circular Benchmark** tab pairs Recharts Policy A/B/C proof with an honest ROI calculator and A4 ESG PDF export, while a standalone live YC-style Pitch Deck & Technical Whitepaper lives at frontend `/docs` outside the login wall.

## Built-In Safeguards

**People stay in control (M-09).** The system never changes prices, sends trucks, dispatches recovery vans, or fires outbound Telegram alerts on its own. Every proposal requires an explicit **Approve** or **Reject** from a signed-in manager or admin, stamping `approved_by_email` in PostgreSQL.

**Scoped, read-first FastMCP tools.** The `zerospoil-inventory` FastMCP server exposes 6 tools: 4 are strictly read-only (`SELECT` queries and in-memory FoodKeeper lookups), and the other 2 (`send_manager_alert` and `route_to_recovery_partner`) can only draft **pending** proposals waiting for human sign-off. It cannot edit or delete live inventory directly.

**Role-based access and Telegram-only alerts.** Unified `PyJWT` Bearer auth with Argon2id passwords and Google OAuth 2.0 separates `admin`, `manager`, and `recovery_partner` access so partners only see their own incoming pickups. Outbound notifications use Telegram Bot API only (with safe dry-run logging when credentials are unset).

**No made-up numbers.** Answers keep inline citations such as `[PostgreSQL Store Query]` and `[USDA FoodKeeper Guideline ...]`. If external AI providers are unavailable or rate-limited, ZeroSpoil falls back cleanly to verified, rule-based database and guideline data.

---

## Impact Benchmark (12 Branches · 30 Days)

| Policy | Edible Waste | Diverted to Partners | Landfilled | Financial Loss | Carbon Footprint |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Policy A: Status Quo** | 5,940 kg (19.8%) | 0 kg | 5,940 kg | ৳ 2,376,000 | 14.46 t CO₂e |
| **Policy B: ZeroSpoil Retail AI** | 3,630 kg (12.1%) | 0 kg | 3,630 kg | ৳ 917,400 | 8.70 t CO₂e |
| **Policy C: Circular v2.1 Active** | 3,630 kg | **2,904 kg (80%)** | **726 kg (2.42%)** | ৳ 917,400 | **5.85 t CO₂e** |

- **Edible waste reduced:** **38.89%** (`2,310 kg` saved, beating the ≥30% target) · **৳ 1,458,600/mo** recovered (`৳ 121,550/branch/mo`)
- **Total landfill diversion:** **87.78%** (`5,214 / 5,940 kg`) · **~384 kWh** clean biogas · **~405 kg** organic compost · **~8.61 t CO₂e** combined avoided
- **Unit economics (default 12 branches):** `৳ 15,000/branch/mo` SaaS + `5%` recovered-revenue share = `৳ 252,930/mo` (`~৳ 30.35L ARR`) → **~5.8× customer ROI**, **~5-day payback**

---

## Architecture

```mermaid
flowchart LR
    UI["React 18 SPA (Vercel)<br/>Vite · Tailwind v4 · Leaflet<br/>Edge Worker · Public /docs"]
    API["FastAPI + FastMCP (Render)<br/>Python 3.11 · PyJWT · Argon2id<br/>6 MCP Tools (/mcp)"]
    DB[("PostgreSQL 16<br/>17 Tables (Local / Neon)")]
    LLM["Groq SSE Primary<br/>-> Gemini Failover"]
    EXT["Open-Meteo · Telegram Bot API<br/>Google OAuth 2.0"]

    UI <-->|"REST + SSE + Bearer JWT"| API
    API <--> DB
    API <--> LLM
    API <--> EXT
```

---

## Seeded Network (`backend/seed_db.py`)

| Dataset | Count | Details |
| :--- | ---: | :--- |
| **Supermarket Branches** | 12 | **Shwapno** (3), **Agora** (3), **Meena Bazar** (2), **Unimart** (2), **Daily Shopping** (2) across real Dhaka coords |
| **Recovery Partners** | 8 | 2 Biogas (Aminbazar, Savar), 2 Compost (Matuail, Keraniganj), 2 NGOs (Mirpur, Old Dhaka), 2 Animal Feed (Gazipur, Ashulia) |
| **Perishable SKUs** | 20 | USDA FoodKeeper-calibrated, including 5 `naturally_brown_skin` items |
| **QR-Tracked Batches** | 108 | 9 per branch across Healthy, Warning (24–48h), Critical (≤24h), and Spoiled |
| **Historical Telemetry** | 7,608+ | 5,760 POS sales (60d), 1,440 deliveries, 240 waste, 120 returns, 48 transfers |
| **Circular Dispatches** | 15 | Mix of `pending`, `approved`, `dispatched`, `picked_up` (5 scoped to demo partner Aminbazar Biogas Hub) |

---

## Project Structure

```text
ZeroSpoil/
├── README.md
├── backend/
│   ├── .env.example                 # Placeholder env template
│   ├── requirements.txt             # Python 3.11-compatible pins
│   ├── database.py                  # SQLAlchemy engine & dotenv loader
│   ├── models.py                    # 17 normalized ORM tables
│   ├── auth.py                      # Argon2id, PyJWT, Google ID token verifier, RBAC
│   ├── seed_db.py                   # Idempotent v2.1 seeder (--reset localhost guard)
│   ├── emissions.py                 # UN FAOSTAT + landfill methane/biogas math
│   ├── mcp_server.py                # FastMCP zerospoil-inventory (6 tools)
│   ├── main.py                      # FastAPI routes, CORS, lifespan, /mcp
│   ├── data/foodkeeper_seed.json    # 20 SKUs & Dhaka handling rules
│   └── services/
│       ├── agents.py                # Forecast, Pricing, Rebalance, LangGraph, Vision
│       ├── rag_service.py           # Concurrent Hybrid RAG + Groq/Gemini SSE stream
│       ├── telegram.py              # Telegram Bot API sender (dry-run when unset)
│       ├── weather.py               # Open-Meteo Dhaka live telemetry + fallback
│       ├── exports.py               # openpyxl Excel & ReportLab PDF manifests
│       └── docs_content.py          # /docs pitch deck, whitepaper & Team Lonewolves
├── frontend/
│   ├── .env.example                 # Placeholder VITE_* template
│   ├── vercel.json                  # SPA rewrite for /docs (OAuth popup safe)
│   ├── vite.config.js               # ES worker bundling & Tailwind v4
│   ├── public/
│   │   ├── zerospoil-logo.png       # Transparent light-mode logo
│   │   ├── zerospoil-logo-dark.png  # Crisp dark-mode logo variant
│   │   ├── gallery/                 # 3 editorial story illustrations
│   │   └── images/about/illustrations/ # 5 watercolor-and-ink workflow & cascade PNGs
│   └── src/
│       ├── main.jsx                 # BrowserRouter + conditional GoogleOAuthProvider
│       ├── index.css                # Fresh Harvest tokens, Leaflet dark mode, A4 print CSS
│       ├── App.jsx                  # Role-aware shell, 9 ops tabs + partner portal + /docs
│       ├── lib/{api.js,auth.jsx}    # JWT fetch/SSE client & Auth context
│       ├── workers/visionWorker.js  # OffscreenCanvas quality gate & CIE L*a*b*/GLCM
│       ├── data/glossary.js         # Plain-language glossary entries
│       └── components/              # Login, Map, Recovery, Benchmark, Vision, RAG, QR, About, /docs, Footer
├── assets/
│   ├── AGENTS.md                    # ZeroSpoil v2.1 domain & runtime guardrails
│   └── PROJECT_SPECIFICATION.md     # v2.1 technical specification
└── docs/
    ├── REVERSE_ENGINEERING_AUDIT.md # v1 -> v2.1 baseline audit
    └── FORWARD_ENGINEERING_PLAN.md  # v2.1 architecture plan
```

---

## Local Setup (Windows · Python 3.11)

### Prerequisites
- Python **3.11** virtual environment at `.\venv\`
- Node.js **18 LTS+**
- PostgreSQL **16+** running locally on port `5432` with database `zerospoil`

### 1. Backend (Port `8000`)
Copy `backend/.env.example` to `backend/.env`, set `DATABASE_URL` to your local Postgres instance, and add any optional API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `DOCS_ADMIN_KEY`).

```powershell
.\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\venv\Scripts\python.exe -m backend.seed_db --reset
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

- Health check: `http://localhost:8000/api/health`
- FastAPI Swagger UI: `http://localhost:8000/docs`
- Note: `seed_db.py --reset` refuses non-localhost hosts unless `--force-cloud` is passed explicitly.

### 2. Frontend (Port `5173`)
Copy `frontend/.env.example` to `frontend/.env` (optional—defaults `VITE_API_BASE_URL` to `http://localhost:8000`).

```powershell
cd frontend
npm install
npm run dev
```

- Protected Dashboard: `http://localhost:5173`
- Public Pitch & Whitepaper: `http://localhost:5173/docs`

### Demo Access
- **Manager (1-Click):** Click **Try Demo Account (No Signup)** on the login card (`manager@zerospoil.bd`).
- **Recovery Partner (1-Click):** Click **Preview as Recovery Partner** (`partner@zerospoil.bd`, scoped to **Aminbazar Biogas Hub** with 3 ready-to-confirm pickups).
- **Admin:** Configured via `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` in `backend/.env` (unlocks `/docs` Admin Control automatically; `X-Admin-Key` also supported).

---

## API & FastMCP Reference

| Group | Endpoints |
| :--- | :--- |
| **Auth & Admin** | `POST /api/auth/register`, `/login`, `/google`, `/demo`, `/change-password` · `GET /api/auth/me` · `GET/PATCH /api/admin/users` |
| **Core Ops** | `GET /api/overview`, `/api/batches`, `/api/proposals`, `/api/forecasts`, `/api/agents/audit-log` · `POST /api/batches/{code}/markdown`, `/api/proposals/{id}/decide`, `/api/agents/run-pipeline` |
| **QR & Recovery** | `GET /api/batches/qr/{token}` · `GET /api/recovery/partners` · `GET/POST /api/recovery/dispatches` · `POST /api/recovery/dispatches/{id}/approve`, `/confirm-pickup` |
| **Map & Ranks** | `GET /api/map/network` · `GET /api/leaderboard` |
| **Benchmark & Exports** | `GET /api/simulation/benchmark` · `GET /api/emissions/summary` · `GET /api/dispatch/export/excel`, `/pdf` |
| **AI & Alerts** | `POST /api/vision/analyze` · `GET /api/vision/presets` · `POST /api/ask/stream`, `/api/ask` · `GET /api/alerts/telegram` · `POST /api/alerts/telegram/propose`, `/{id}/decide` |
| **Public `/docs`** | `GET /api/public-docs` · `GET/PUT /api/public-docs/admin` |
| **FastMCP** | `GET /api/mcp/info` · `POST /mcp` |

### FastMCP Tools (`zerospoil-inventory`, `stdio` + Streamable HTTP `/mcp`)

| Tool | Access | Purpose |
| :--- | :--- | :--- |
| `get_fefo_expiring_batches` | Read-only `SELECT` | Batches expiring within `max_hours` (optional store filter) |
| `query_usda_foodkeeper` | Read-only JSON | Shelf-life limits, optimal temperatures, Dhaka handling rules |
| `get_store_reconciliation` | Read-only `SELECT` | Universal Inventory Reconciliation across all 12 branches |
| `get_leaderboard_standings` | Read-only `SELECT` | Live rankings for 12 supermarket branches and 8 partners |
| `send_manager_alert` | M-09 pending | Drafts a Telegram-only alert awaiting human sign-off |
| `route_to_recovery_partner` | M-09 pending | Proposes circular diversion awaiting human sign-off |

---

## Deployment

1. **PostgreSQL (Neon.tech):** Create a database and copy `postgresql://...?sslmode=require` into Render's `DATABASE_URL`.
2. **Backend (Render):** Build `pip install -r backend/requirements.txt` · Start `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL`, `JWT_SECRET`, `FRONTEND_ORIGIN` (your Vercel URL), `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `DOCS_ADMIN_KEY`, and optional `GROQ_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
3. **Frontend (Vercel):** Root `frontend` · Framework `Vite` · Build `npm run build` · Output `dist`. Set `VITE_API_BASE_URL` (no trailing slash) plus optional `VITE_GOOGLE_CLIENT_ID` and `VITE_CARTO_API_KEY`. `frontend/vercel.json` handles SPA routing for `/docs` without setting `Cross-Origin-Opener-Policy: same-origin` so Google Sign-In popups work cleanly.

---

## Troubleshooting

| Issue | Fix |
| :--- | :--- |
| Google Sign-In shows `401 invalid_client` (`no registered origin`) | Add `http://localhost:5173` and `http://127.0.0.1:5173` (no trailing slash) under **Authorized JavaScript origins** in Google Cloud Console, and match `GOOGLE_CLIENT_ID` / `VITE_GOOGLE_CLIENT_ID`. |
| Google button is hidden | Set `VITE_GOOGLE_CLIENT_ID` in `frontend/.env` and restart `npm run dev`. |
| Telegram alerts stay `logged_dry_run` | Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` to `backend/.env` and restart Uvicorn. |
| Ask ZeroSpoil uses Gemini fallback instead of Groq | Add `GROQ_API_KEY` to `backend/.env` and restart Uvicorn. |
| Live camera blocked on mobile LAN IP | Mobile browsers require HTTPS or `localhost`—use **Upload Photo** over HTTP or open your Vercel HTTPS URL. |

---

## Team Lonewolves

| Avatar | Member | Role | GitHub |
| :---: | :--- | :--- | :--- |
| <a href="https://github.com/Washibro"><img src="https://github.com/Washibro.png?size=100" width="48" height="48" alt="Abir Washi"></a> | **Abir Washi** | Leader · Product/UX Designer | [@Washibro](https://github.com/Washibro) |
| <a href="https://github.com/tajul242"><img src="https://github.com/tajul242.png?size=100" width="48" height="48" alt="Khandakar Tajul Islam"></a> | **Khandakar Tajul Islam** | AI/ML Engineer | [@tajul242](https://github.com/tajul242) |
| <a href="https://github.com/gaziatiqullah"><img src="https://github.com/gaziatiqullah.png?size=100" width="48" height="48" alt="Gazi Atiq Ullah Nabil"></a> | **Gazi Atiq Ullah Nabil** | Full-Stack Developer | [@gaziatiqullah](https://github.com/gaziatiqullah) |
| <a href="https://github.com/sheikhmahirfaisal"><img src="https://github.com/sheikhmahirfaisal.png?size=100" width="48" height="48" alt="Sheikh Mahir Faisal"></a> | **Sheikh Mahir Faisal** | Domain Expert | [@sheikhmahirfaisal](https://github.com/sheikhmahirfaisal) |
| <a href="https://github.com/shaidur-71"><img src="https://github.com/shaidur-71.png?size=100" width="48" height="48" alt="Shaidur Rahman Shanu"></a> | **Shaidur Rahman Shanu** | Team Lead | [@shaidur-71](https://github.com/shaidur-71) |

---

## Roadmap (Phase 2)

- Flash-Rescue B2B surplus marketplace
- Custom trained INT8 ONNX edge freshness models (`/models/freshness.int8.onnx`)

<p align="center">
  <sub>&copy; 2026 Team Lonewolves &middot; ZeroSpoil v2.1</sub>
</p>
