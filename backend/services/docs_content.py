import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.models import (
    ActionProposal,
    AlertNotificationLog,
    Batch,
    DocsConfig,
    Product,
    RecoveryDispatch,
    RecoveryPartner,
    SimulationRun,
    Supermarket,
    Transfer,
    User,
    VisionLog,
)

DEFAULT_TEAM_MEMBERS: List[Dict[str, str]] = [
    {
        "name": "Abir Washi",
        "role": "Leader · Product/UX Designer",
        "email": "",
        "initials": "AW",
        "github": "https://github.com/Washibro",
        "avatar_url": "https://github.com/Washibro.png?size=160",
    },
    {
        "name": "Khandakar Tajul Islam",
        "role": "AI/ML Engineer",
        "email": "",
        "initials": "KT",
        "github": "https://github.com/tajul242",
        "avatar_url": "https://github.com/tajul242.png?size=160",
    },
    {
        "name": "Gazi Atiq Ullah Nabil",
        "role": "Full-Stack Developer",
        "email": "",
        "initials": "GN",
        "github": "https://github.com/gaziatiqullah",
        "avatar_url": "https://github.com/gaziatiqullah.png?size=160",
    },
    {
        "name": "Sheikh Mahir Faisal",
        "role": "Domain Expert",
        "email": "",
        "initials": "SM",
        "github": "https://github.com/sheikhmahirfaisal",
        "avatar_url": "https://github.com/sheikhmahirfaisal.png?size=160",
    },
    {
        "name": "Shaidur Rahman Shanu",
        "role": "Team Lead",
        "email": "",
        "initials": "SR",
        "github": "https://github.com/shaidur-71",
        "avatar_url": "https://github.com/shaidur-71.png?size=160",
    },
]

DEFAULT_PITCH_SECTIONS: List[Dict[str, Any]] = [
    {
        "id": "problem",
        "title": "Problem",
        "headline": "Bangladesh loses 130.69 kg of food per person every year",
        "body": "Per the December 2026 Bangladesh Bureau of Statistics (BBS) survey, post-harvest losses hit 22.29% in onions, 19.81% in chicken, 19.03% in potatoes, and 18.63% in mangoes. Dhaka supermarkets rely on flat push deliveries and late manual checks, turning recoverable perishables into write-offs.",
        "metrics": ["130.69 kg/capita/yr waste (BBS Dec 2026)", "22.29% onion · 19.81% chicken loss", "৳198,000/branch/mo baseline spoilage"],
    },
    {
        "id": "solution",
        "title": "Solution",
        "headline": "Predict, price, rebalance, and divert before spoilage hits landfill",
        "body": "ZeroSpoil connects Dhaka food distributors, 12 supermarket branches, and 8 biogas/compost/NGO/feed recovery partners. Human-approved proposals cut edible waste 38.89% and divert 80% of remaining spoiled stock away from landfill.",
        "metrics": ["38.89% edible waste reduced", "87.78% total landfill diversion", "Human sign-off (M-09) on every action"],
    },
    {
        "id": "why-now",
        "title": "Why Now",
        "headline": "Modern retail density plus sub-50ms edge vision just converged",
        "body": "Shwapno reached 975 outlets nationwide in August 2026 alongside Daily Shopping, Agora, Meena Bazar, and Unimart. Browser Web Workers, MediaPipe object detection, and ultra-fast Groq/Gemini inference make real-time cold-chain QA viable without expensive store hardware.",
        "metrics": ["975 Shwapno outlets (Aug 2026)", "Zero store hardware required", "<50ms on-device edge QA"],
    },
    {
        "id": "product-demo",
        "title": "Product Demo",
        "headline": "Live 12-branch command center with QR traceability and Telegram ops",
        "body": "Try the live demo directly at `/` using the 1-Click Manager or Recovery Partner login: inspect FEFO risk, approve profitable store-to-store transfers, run brown-produce-aware Vision scans, query Ask ZeroSpoil in English voice, and confirm QR pickups.",
        "metrics": ["12 Dhaka branches", "8 recovery partners", "Live QR lifecycle audit"],
    },
    {
        "id": "market",
        "title": "Market Opportunity",
        "headline": "High-margin retail recovery across Bangladesh modern trade",
        "body": "Champions 12.3 documents a $14 return per $1 invested in food waste reduction. Saving ৳121,550/branch/mo equals ৳24–৳60 Lakh in equivalent monthly store sales at typical 2–5% supermarket net margins.",
        "metrics": ["$14 : $1 ROI benchmark (Champions 12.3)", "৳24–৳60L equiv. monthly sales/branch", "Multi-chain expansion across Bangladesh"],
    },
    {
        "id": "business-model",
        "title": "Business Model",
        "headline": "SaaS floor + aligned recovery share + circular coordination fee",
        "body": "Recurring ৳15,000/branch/mo SaaS, 5% recovered-revenue share, ৳2–৳4/kg circular biomass coordination fee, and Enterprise ESG Audit Reporting. Edge-first CV and local Ridge/SQL keep SaaS gross margins above 80%.",
        "metrics": ["৳15,000/branch/mo + 5% share", "৳2–৳4/kg biomass fee", "80%+ gross margin target"],
    },
    {
        "id": "traction",
        "title": "Traction",
        "headline": "Verified 12-branch simulation model with live operational stack",
        "body": "Full-stack v2.1 running PostgreSQL 16, FastAPI, FastMCP, React 18, Leaflet geospatial routing, and real-time Open-Meteo Dhaka telemetry. 30-day calibrated 12-branch run delivers 2,310 kg edible saved and 2,904 kg circular diversion.",
        "metrics": ["2,310 kg edible saved / 30d", "2,904 kg diverted to partners / 30d", "৳1,458,600/mo recovered"],
    },
    {
        "id": "competition",
        "title": "Competition",
        "headline": "Built for Dhaka B2B cold-chain realities, not consumer coupons",
        "body": "Global ERP modules ignore local monsoon humidity, traffic-constrained van costs, and naturally brown South Asian staples (Deshi potato, ginger, sofeda, red onion). Consumer rescue apps skip upstream distributor over-ordering entirely.",
        "metrics": ["Brown-produce-aware CV", "Net van-profit transfer gating", "M-09 human audit trail"],
    },
    {
        "id": "advantage",
        "title": "Unique Advantage",
        "headline": "Closed-loop operational data from farm intake to biogas output",
        "body": "Every approved markdown, transfer, Vision scan, and partner QR pickup compounds a local perishability ledger covering Dhaka weather sensitivity and store-level price elasticity.",
        "metrics": ["QR intake-to-pickup chain", "Local CIE L*a*b* + GLCM telemetry", "Read-only + gated FastMCP tools"],
    },
    {
        "id": "gtm",
        "title": "Go-To-Market",
        "headline": "Land with distributor hubs, expand chain-by-chain",
        "body": "Phase 1: 12-branch Dhaka pilot with a core perishable distributor (5-day payback). Phase 2: 50+ multi-chain outlets plus Flash-Rescue B2B marketplace and custom INT8 ONNX edge models. Phase 3: National cold-chain & municipal biogas grid.",
        "metrics": ["~5-day branch payback", "5.8x net customer ROI", "Land-and-expand via distributors"],
    },
    {
        "id": "team",
        "title": "Team Lonewolves",
        "headline": "Full-stack engineers building practical cold-chain software for Dhaka",
        "body": "Focused execution across distributed backend systems, edge computer vision, FastMCP governance, and operational retail UX.",
        "metrics": ["Team Lonewolves", "Dhaka, Bangladesh"],
    },
    {
        "id": "vision",
        "title": "Vision",
        "headline": "Zero preventable landfill waste across South Asian fresh retail",
        "body": "Every perishable crate carries a live shelf-life clock, an optimal retail branch, and a guaranteed circular recovery route before it ever approaches a landfill truck.",
        "metrics": ["87.78% landfill diversion target", "Circular Dhaka food network"],
    },
]

DEFAULT_WHITEPAPER_SECTIONS: List[Dict[str, Any]] = [
    {"code": "B", "title": "Product Overview", "summary": "ZeroSpoil v2.1 is a B2B perishable supply-chain and circular recovery platform connecting Dhaka distributors, 12 supermarket branches (Shwapno, Agora, Meena Bazar, Unimart, Daily Shopping), and 8 biogas, compost, NGO, and animal-feed recovery partners in BDT."},
    {"code": "C", "title": "Live-Synced Feature Matrix", "summary": "Forecasting (Ridge + EMA + Open-Meteo), Pricing (20–40% margin-floor markdowns), Inter-store Rebalancing (net van-profit gated), Circular Diversion, QR Lifecycle Traceability, 12-Store/8-Partner Leaflet Map & Dual Leaderboard, Edge-First Vision CV, English Voice Streaming RAG, Telegram-only M-09 MCP alerts, and 3-role RBAC."},
    {"code": "D", "title": "Architecture Diagram", "summary": "React 18 SPA (Vercel) -> FastAPI + SQLAlchemy + FastMCP (Render Python 3.11) -> PostgreSQL 16 (Local / Neon). External feeds: Open-Meteo Dhaka weather, Groq SSE primary LLM, Gemini multimodal/fallback, Telegram Bot API, Google OAuth 2.0 ID verification."},
    {"code": "E", "title": "Data Flow Diagram", "summary": "Intake -> Batch QR mint -> Edge Web Worker quality gate & VisionLog -> Forecast/Pricing/Rebalance/Recovery Proposals -> M-09 Human Sign-Off (stamps approved_by_email) -> Execution (Delivery/Transfer/Markdown/Telegram/RecoveryDispatch) -> Partner QR Pickup Confirmation -> Live Leaderboard & Reconciliation."},
    {"code": "F", "title": "Technology Stack", "summary": "Frontend: React 18, Vite 6, Tailwind v4, React Router v6, Recharts, Leaflet + react-leaflet v4, qrcode.react, @mediapipe/tasks-vision, @react-oauth/google, Lucide. Backend: Python 3.11, FastAPI, SQLAlchemy 2, PostgreSQL 16, PyJWT, pwdlib[argon2], google-auth, LangGraph, FastMCP, httpx, ReportLab, openpyxl."},
    {"code": "G", "title": "API Documentation", "summary": "Auth (/api/auth/register|login|google|demo|me|change-password), Core (/api/overview, /api/batches, /api/proposals, /api/forecasts), QR (/api/batches/qr/{token}), Recovery (/api/recovery/partners|dispatches), Map & Ranks (/api/map/network, /api/leaderboard), Streaming RAG (/api/ask/stream), Vision (/api/vision/analyze), Telegram (/api/alerts/telegram), Public Docs (/api/public-docs). FastAPI Swagger remains at backend /docs."},
    {"code": "H", "title": "Data Layer", "summary": "Normalized 13-table PostgreSQL schema: supermarkets, products (with naturally_brown_skin), batches (with unique qr_code), deliveries, sales (60d POS), returns, waste_records, transfers, recovery_partners, recovery_dispatches, users, vision_logs, alert_notification_logs, simulation_runs, action_proposals, agent_audit_logs, docs_config."},
    {"code": "I", "title": "AI Layer", "summary": "Hybrid Ask ZeroSpoil streams Groq (openai/gpt-oss-20b -> 120b) over SSE with automatic Gemini fallback, concurrent SQL + in-memory indexed FoodKeeper retrieval, and TTL caching. Vision runs Web Worker + OffscreenCanvas (blur/glare/gray-world/6-frame auto-snap) + MediaPipe + CIE L*a*b*/GLCM brown-produce rules with optional Phase 2 INT8 ONNX plug-in hook and Gemini -> Groq (qwen/qwen3.8-27b) escalation."},
    {"code": "J", "title": "Product Roadmap", "summary": "v2.1 Live: 12 branches, 8 partners, circular diversion, QR audit, edge CV, Telegram alerts, public /docs. Phase 2 Roadmap: Flash-Rescue B2B surplus marketplace and custom trained INT8 ONNX edge freshness models."},
    {"code": "K", "title": "Performance & Scalability", "summary": "In-memory FoodKeeper index (<5ms lookup), asyncio.gather parallel retrieval, 45s RAG TTL cache, ~35KB Vision crop uploads, pooled SQLAlchemy connections (pool_pre_ping=True), and Vite ES worker bundling keep Render costs low and UI responsive."},
    {"code": "L", "title": "Security & RBAC", "summary": "Argon2id hashing (pwdlib), PyJWT Bearer sessions, server-side Google ID token verification with verified-email linking, strict 3-role matrix (admin, manager, recovery_partner), public signup locked against admin, M-09 human sign-off stamping approved_by_email, read-only/gated FastMCP tools, and constant-time X-Admin-Key fallback."},
    {"code": "M", "title": "Live Analytics & KPIs", "summary": "Directly queried from PostgreSQL at request time and merged below (active branches, partners, SKUs, batches, vision scans, recovery dispatches, verified Policy A/B/C waste metrics)."},
    {"code": "N", "title": "Team & Contributors", "summary": "Team Lonewolves — cross-functional engineering and operations team maintaining ZeroSpoil v2.1."},
    {"code": "O", "title": "Changelog", "summary": "Structured release notes tracked live inside PostgreSQL docs_config."},
]

DEFAULT_CHANGELOG: List[Dict[str, str]] = [
    {"version": "v2.1.0", "date": "2026-12-25", "notes": "12 Dhaka branches, 8 recovery partners, 20 SKUs (5 naturally brown), Argon2id/PyJWT/Google auth, 3-role RBAC, Circular Recovery, QR lifecycle, Leaflet map & dual leaderboard, Edge CV worker, Groq->Gemini SSE RAG + en-US voice, Telegram-only alerts, public /docs."},
    {"version": "v1.0.0", "date": "2026-11-20", "notes": "Initial 4-store Dhaka prototype with FEFO tracking, Ridge+EMA forecasting, basic colorimetry vision, and read-only FastMCP."},
]


def is_docs_accessible(cfg: DocsConfig) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    if cfg.force_override == "force_on":
        return {"accessible": True, "reason": "Force override enabled by admin."}
    if cfg.force_override == "force_off":
        return {"accessible": False, "reason": "Public documentation is temporarily disabled by admin."}
    if not cfg.is_public_enabled:
        return {"accessible": False, "reason": "Public documentation is currently switched OFF."}
    if cfg.schedule_start_at and now < cfg.schedule_start_at:
        return {"accessible": False, "reason": "Public documentation opens at the scheduled window."}
    if cfg.schedule_end_at and now > cfg.schedule_end_at:
        return {"accessible": False, "reason": "Public documentation schedule window has closed."}
    return {"accessible": True, "reason": "Live and publicly accessible."}


def get_or_create_docs_config(db: Session) -> DocsConfig:
    cfg = db.query(DocsConfig).filter(DocsConfig.id == 1).first()
    if cfg:
        return cfg
    cfg = DocsConfig(
        id=1,
        is_public_enabled=True,
        force_override="auto",
        pitch_content_json=json.dumps(DEFAULT_PITCH_SECTIONS),
        whitepaper_content_json=json.dumps(DEFAULT_WHITEPAPER_SECTIONS),
        team_members_json=json.dumps(DEFAULT_TEAM_MEMBERS),
        changelog_json=json.dumps(DEFAULT_CHANGELOG),
        updated_by_email="system@zerospoil.bd",
        updated_at=datetime.now(timezone.utc),
    )
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg


def build_public_docs_payload(db: Session, cfg: DocsConfig) -> Dict[str, Any]:
    runs = {r.policy_name: r for r in db.query(SimulationRun).all()}
    pol_a = runs.get("POLICY_A_BASELINE")
    pol_b = runs.get("POLICY_B_ZEROSPOIL")
    pol_c = runs.get("POLICY_C_CIRCULAR")

    base_waste = pol_a.measured_waste_kg if pol_a else 5940.0
    b_waste = pol_b.measured_waste_kg if pol_b else 3630.0
    c_landfill = pol_c.measured_waste_kg if pol_c else 726.0
    edible_saved = round(base_waste - b_waste, 1)
    diverted_kg = round(b_waste - c_landfill, 1)
    edible_pct = round((edible_saved / base_waste) * 100.0, 2) if base_waste else 0.0
    diversion_pct = round(((edible_saved + diverted_kg) / base_waste) * 100.0, 2) if base_waste else 0.0

    live_kpis = {
        "supermarket_branches": db.query(Supermarket).count(),
        "recovery_partners": db.query(RecoveryPartner).count(),
        "perishable_skus": db.query(Product).count(),
        "active_batches": db.query(Batch).count(),
        "vision_scans": db.query(VisionLog).count(),
        "inter_store_transfers": db.query(Transfer).count(),
        "recovery_dispatches": db.query(RecoveryDispatch).count(),
        "telegram_alerts": db.query(AlertNotificationLog).count(),
        "pending_proposals": db.query(ActionProposal).filter(ActionProposal.status == "PENDING").count(),
        "registered_users": db.query(User).count(),
        "edible_waste_reduction_pct": edible_pct,
        "total_landfill_diversion_pct": diversion_pct,
        "edible_saved_kg_30d": edible_saved,
        "circular_diverted_kg_30d": diverted_kg,
        "capital_recovered_bdt_30d": round((pol_a.financial_loss_bdt - pol_b.financial_loss_bdt), 0) if (pol_a and pol_b) else 1458600.0,
    }

    def _safe_json(raw: str, fallback: Any) -> Any:
        try:
            return json.loads(raw) if raw else fallback
        except Exception:
            return fallback

    return {
        "version": "2.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config": {
            "is_public_enabled": cfg.is_public_enabled,
            "force_override": cfg.force_override,
            "schedule_start_at": cfg.schedule_start_at.isoformat() if cfg.schedule_start_at else None,
            "schedule_end_at": cfg.schedule_end_at.isoformat() if cfg.schedule_end_at else None,
            "updated_by_email": cfg.updated_by_email,
            "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
        },
        "live_kpis": live_kpis,
        "pitch_sections": _safe_json(cfg.pitch_content_json, DEFAULT_PITCH_SECTIONS),
        "whitepaper_sections": _safe_json(cfg.whitepaper_content_json, DEFAULT_WHITEPAPER_SECTIONS),
        "team_members": _safe_json(cfg.team_members_json, DEFAULT_TEAM_MEMBERS),
        "changelog": _safe_json(cfg.changelog_json, DEFAULT_CHANGELOG),
    }
