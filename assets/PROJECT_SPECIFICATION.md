# ZeroSpoil v2.1 — Master Project Specification

**Status:** Implemented on `dev` (`main` untouched for v1 production)  
**Updated:** 25 December 2026  
**Team:** Team Lonewolves · Dhaka, Bangladesh  
**Scope:** B2B perishable supply-chain intelligence & circular food-waste diversion across **12 FreshMart Dhaka branches** and **8 Greater Dhaka recovery partners** (BDT `৳`).

---

## 1. Architecture Summary

- **Frontend:** React 18 + Vite 6 + Tailwind v4 + React Router v6 + Recharts + Leaflet (`react-leaflet@^4`) + `qrcode.react` + `@mediapipe/tasks-vision` + `@react-oauth/google` + Lucide icons. Deployed on Vercel with SPA rewrite (`frontend/vercel.json`, no `Cross-Origin-Opener-Policy: same-origin`).
- **Backend:** Python 3.11 + FastAPI + SQLAlchemy 2 + PostgreSQL 16 (local `127.0.0.1:5432` or Neon.tech) + `PyJWT` + `pwdlib[argon2]` + `google-auth` + `httpx` + `FastMCP` (`zerospoil-inventory`, 6 tools) + `LangGraph` + `ReportLab` + `openpyxl`. Deployed on Render.
- **Routing Split:** FastAPI Swagger remains at backend `/docs`. React serves the public YC-style Pitch Deck & Technical Whitepaper (B–O) at frontend `/docs` (backed by `/api/public-docs`, outside the login wall, controlled via PostgreSQL `docs_config`).

---

## 2. Database Schema (17 Tables)

`supermarkets` (12 Dhaka branches with `lat`/`lng` & `opening_stock_baseline_kg`), `products` (20 SKUs incl. 5 `naturally_brown_skin`), `batches` (108 active rows with unique `qr_code`), `deliveries` (1,440), `sales` (5,760 over 60d), `returns` (120), `waste_records` (240), `transfers` (48), `recovery_partners` (8: 2 biogas, 2 compost, 2 NGO donation, 2 animal feed), `recovery_dispatches` (12), `users` (`admin` | `manager` | `recovery_partner`), `vision_logs`, `alert_notification_logs` (Telegram-only), `simulation_runs` (Policy A/B/C), `action_proposals` (M-09 queue), `agent_audit_logs`, `docs_config`.

Zero `[SYNTHETIC]` tags or WhatsApp adapters exist anywhere in v2.1.

---

## 3. Core Capabilities

1. **Unified Auth & 3-Role RBAC (`backend/auth.py`):** Argon2id email/password, server-side Google ID token verification with verified-email linking, 1-Click Demo Manager & Recovery Partner preview, Change Password for local accounts, and single `PyJWT` Bearer session system.
2. **Circular Recovery & Partner Portal:** Spoiled lots route to Biogas/Compost; edible near-expiry surplus routes to NGO/Animal Feed. Tracks `bio_energy_kwh`, `compost_kg`, `co2e_avoided_kg`, hauling saved, and `৳2–৳4/kg` coordination fee. Partners confirm QR pickups (`dispatched → picked_up`).
3. **QR Batch Traceability:** Every batch mints a unique `qr_code`. Global lookup modal (`GET /api/batches/qr/{token}`) renders scannable QR and full Intake → FEFO → Vision → Markdown/Transfer → Partner Pickup audit trail.
4. **Dhaka Geospatial Map & Dual Leaderboard:** Leaflet map centered on Dhaka (`[23.8103, 90.4125]`), 12 color-coded branch pins, 8 partner pins, dashed transfer/recovery polylines, Open-Meteo heat/humidity risk zone, city-wide financial ticker, and synced `flyTo` Dual Leaderboard.
5. **Edge-First Brown-Produce-Aware Vision QA:** Dedicated ES Web Worker + `OffscreenCanvas` quality gate (Laplacian blur, glare/exposure, gray-world WB, 6-frame auto-snap), lazy MediaPipe `ObjectDetector`, `CIE L*a*b*` + GLCM texture rules protecting natural brown skin (*Deshi Potato, Local Ginger, Red Onion, Sapodilla/Sofeda, Button Mushroom*), optional Phase 2 ONNX plug-in hook, Gemini → Groq (`qwen/qwen3.8-27b`) → local fallback, and Financial Action Box.
6. **Sub-Second Streaming Hybrid RAG (`Ask ZeroSpoil`):** SSE streaming via Groq (`openai/gpt-oss-20b` → `120b`) with 6s-bounded Gemini failover and grounded SQL fallback, concurrent `asyncio.gather` SQL + in-memory indexed FoodKeeper, 45s TTL cache, 3 executive quick prompts, and English-only (`en-US`) Web Speech API voice input.
7. **FastMCP Server (`zerospoil-inventory`, 6 Tools):** `get_fefo_expiring_batches`, `query_usda_foodkeeper`, `get_store_reconciliation`, `get_leaderboard_standings`, `send_manager_alert` (Telegram-only, M-09 pending), and `route_to_recovery_partner` (M-09 pending).
8. **12-Store 30% Circular Benchmark & ROI Calculator:** Policy A (`5,940 kg` waste / `৳2,376,000` loss), Policy B (`3,630 kg` / `2,310 kg` saved = **`38.89%`** / `৳1,458,600/mo` recovered), Policy C (`2,904 kg` diverted / `726 kg` landfilled = **`87.78%` diversion**, `~384 kWh` biogas, `~405 kg` compost, `~8.61 t CO2e` avoided), realistic weather/learning chart, savings attribution, 12-branch bar, MAPE line, FAOSTAT equivalencies, A4 ESG PDF print export, and stress-testable ROI calculator (`~5.8×` ROI, `~5d` payback).
9. **Public `/docs` Module:** 12-section YC Pitch Deck (verified BBS Dec 2026 stats, Shwapno 975 outlets Aug 2026, Champions 12.3 `$14:$1`, `Team Lonewolves`) + 14-section Whitepaper (B–O) with inline SVG diagrams, live DB KPIs, Admin ON/OFF/schedule/editor (`admin` JWT or `X-Admin-Key`), `.md` and A4 PDF export.

---

## 4. Phase 2 Roadmap (Clearly Out of Current Scope)
- Flash-Rescue B2B surplus marketplace
- Custom trained INT8 ONNX edge freshness models (`/models/freshness.int8.onnx`)
- No Environmental Seminar section; no WhatsApp integration; English-only UI/voice.
