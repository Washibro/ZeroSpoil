# ZeroSpoil v2.1

<p align="center">
  <img src="SS1.png" width="45%">
  <img src="SS2.png" width="45%">
</p>
<p align="center">
  <img src="SS3.png" width="45%">
  <img src="SS4.png" width="60%">
</p>

<h3 align="center">B2B perishable supply-chain intelligence &amp; circular food-waste recovery across 12 Dhaka supermarket branches and 8 recovery partners.</h3>

<p align="center">
  38.89% edible waste cut · 87.78% total landfill diversion · QR batch traceability · Edge-first Vision QA · Streaming Voice RAG
</p>

## What's New in v2.1

- **12-Branch & 8-Partner Dhaka Network:** Expanded to 12 FreshMart branches, 8 Greater Dhaka recovery partners (2 Biogas, 2 Compost, 2 Food Rescue NGOs, 2 Animal Feed), 20 perishable SKUs (including 5 `naturally_brown_skin` staples), 108 QR-tracked batches, and 60 days of POS history.
- **Unified Auth & 3-Role RBAC:** Argon2id (`pwdlib`) + `PyJWT` Bearer sessions + server-side Google ID token verification (`google-auth`) + 1-Click Demo Manager & Recovery Partner preview (`admin` | `manager` | `recovery_partner`).
- **Circular Recovery & QR Traceability:** Route spoiled stock to biogas/compost and near-expiry surplus to NGOs/animal feed. Scannable QR codes (`qrcode.react`) show full Intake → FEFO → Vision → Markdown/Transfer → Partner Pickup audit trails.
- **Leaflet Map & Dual Leaderboard:** Live Dhaka map (`react-leaflet@^4`) with color-coded store pins, recovery partner pins, dashed transfer/recovery routes, Open-Meteo weather zone, and synced `flyTo` rankings.
- **Edge-First Vision QA:** Dedicated ES Web Worker (`OffscreenCanvas` blur/glare/gray-world/6-frame auto-snap), lazy MediaPipe `ObjectDetector`, `CIE L*a*b*` + GLCM texture rules protecting naturally brown fresh produce (*Deshi Potato, Local Ginger, Red Onion, Sapodilla/Sofeda, Button Mushroom*), and Gemini → Groq (`qwen/qwen3.8-27b`) cloud audit escalation.
- **Streaming Hybrid RAG (`Ask ZeroSpoil`):** SSE token streaming via Groq (`openai/gpt-oss-20b` → `120b`) with Gemini failover, concurrent SQL + in-memory FoodKeeper retrieval, and English-only (`en-US`) Web Speech API voice input.
- **Telegram-Only M-09 MCP Bridge:** `zerospoil-inventory` FastMCP server exposes 6 tools over `stdio` and `/mcp` Streamable HTTP; outbound Telegram alerts and recovery dispatches require human sign-off stamping `approved_by_email`.
- **12-Store 30% Circular Benchmark & ROI Calculator:** Policy A/B/C proof (`38.89%` edible reduction / `87.78%` landfill diversion), realistic weather/learning curve, MAPE calibration chart, stress-testable ROI calculator, and A4 ESG PDF print export.
- **Public `/docs` Module:** Standalone YC-style Pitch Deck (12 sections + `Team Lonewolves`) and Technical Whitepaper (B–O) outside the login wall, live-synced with PostgreSQL, with Admin ON/OFF/schedule control, `.md` download, and A4 PDF export.

## Local Setup (Windows Python 3.11)

### 1. Database
Create a local PostgreSQL database named `zerospoil` on port `5432`.

### 2. Backend (Port 8000)
Copy `backend/.env.example` to `backend/.env` and fill in `DATABASE_URL` and any optional keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `DOCS_ADMIN_KEY`).

```powershell
.\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\venv\Scripts\python.exe -m backend.seed_db --reset
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

FastAPI Swagger UI runs at `http://localhost:8000/docs`.

### 3. Frontend (Port 5173)
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (dashboard behind login wall) or `http://localhost:5173/docs` (public pitch deck & whitepaper).

## Key API Routes

| Group | Endpoints |
| :--- | :--- |
| Auth | `POST /api/auth/register`, `/login`, `/google`, `/demo`, `/change-password`, `GET /api/auth/me` |
| Core Ops | `GET /api/overview`, `/api/batches`, `/api/proposals`, `/api/forecasts`, `POST /api/batches/{code}/markdown`, `POST /api/proposals/{id}/decide`, `POST /api/agents/run-pipeline` |
| QR & Recovery | `GET /api/batches/qr/{token}`, `GET /api/recovery/partners`, `GET/POST /api/recovery/dispatches`, `POST /api/recovery/dispatches/{id}/approve`, `/confirm-pickup` |
| Map & Ranks | `GET /api/map/network`, `GET /api/leaderboard` |
| Benchmark & Exports | `GET /api/simulation/benchmark`, `/api/emissions/summary`, `/api/dispatch/export/excel`, `/api/dispatch/export/pdf` |
| AI & Alerts | `POST /api/vision/analyze`, `POST /api/ask/stream`, `POST /api/ask`, `GET/POST /api/alerts/telegram*` |
| Public `/docs` | `GET /api/public-docs`, `GET/PUT /api/public-docs/admin` |
| FastMCP | `GET /api/mcp/info`, `POST /mcp` |

## Deployment

- **Database:** Neon.tech PostgreSQL 16 (`DATABASE_URL` with `?sslmode=require`).
- **Backend (Render):** Build `pip install -r backend/requirements.txt`, Start `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. Set `FRONTEND_ORIGIN` to your Vercel URL.
- **Frontend (Vercel):** Root `frontend`, Build `npm run build`, Output `dist`, env `VITE_API_BASE_URL` (plus optional `VITE_GOOGLE_CLIENT_ID` and `VITE_CARTO_API_KEY`). `frontend/vercel.json` handles SPA routing for `/docs` without setting `Cross-Origin-Opener-Policy: same-origin`.

---

Built by **Team Lonewolves**.
