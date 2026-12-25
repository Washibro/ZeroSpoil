# AGENTS.md — ZeroSpoil v2.1 Domain & Runtime Guardrails

**Project:** ZeroSpoil v2.1 (*Team Lonewolves*)  
**Blueprint:** `assets/PROJECT_SPECIFICATION.md`  
**Note:** Root `AGENTS.md` contains Ponytail workflow rules; this file defines ZeroSpoil's domain boundaries.

## Mandatory Domain Guardrails
- **B2B Only:** Dhaka distributor → 12 supermarket branches → 8 circular recovery partners (BDT `৳`). No consumer grocery carts or restaurant trackers.
- **Human-in-the-Loop (M-09):** All agent-proposed dispatches, markdowns, transfers, recovery routes, and outbound Telegram alerts require explicit human Approve/Reject stamping `approved_by_email` in PostgreSQL.
- **Telegram-Only Alerts:** Use Telegram Bot API only (`TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`; dry-run logged when unset). Never add WhatsApp adapters or env vars.
- **No Environmental Seminar Section:** Keep out of dashboard and `/docs`.
- **Clean Copy & Zero Emojis:** Zero `[SYNTHETIC]` tags or "synthetic" strings. Strict Lucide SVG icons (`lucide-react`), Fresh Harvest palette (`#FAF8F5` light / `#0F0E0D` dark), `Fraunces` + `DM Sans`, `tabular-nums`.
- **English-Only Voice RAG:** Web Speech API strictly `lang = 'en-US'`.
- **No `/docs` Collision:** FastAPI Swagger lives on backend `/docs`. React serves public pitch + whitepaper at frontend `/docs` (backed by `/api/public-docs`, outside login wall).

## Runtime & Stack Constraints
- **Local Windows Python:** Always use `.\venv\Scripts\python.exe` (Python 3.11.9) — never global `python`/`uvicorn`.
- **Local DB Guard:** `seed_db.py --reset` refuses non-localhost hosts unless `--force-cloud` is explicitly passed.
- **React 18 & OAuth Safety:** Keep `react-leaflet@^4` (never v5) and `@react-oauth/google` (never `react-google-login`). Do not set `Cross-Origin-Opener-Policy: same-origin` in `frontend/vercel.json`.
- **Backend Auth:** `PyJWT` + `pwdlib[argon2]` + `google-auth` (never `passlib`/`bcrypt`).
- **A4 Print Alignment:** Preserve `@page` and `@media print` rules in `frontend/src/index.css` so both Benchmark ESG PDF and `/docs` PDF print cleanly in light mode with zero split cards or clipped Recharts.

## FastMCP Governance (`backend/mcp_server.py`)
- Server name: `zerospoil-inventory` (`stdio` + Streamable HTTP `/mcp`).
- 6 tools: `get_fefo_expiring_batches`, `query_usda_foodkeeper`, `get_store_reconciliation`, `get_leaderboard_standings`, `send_manager_alert` (M-09 pending), `route_to_recovery_partner` (M-09 pending).
