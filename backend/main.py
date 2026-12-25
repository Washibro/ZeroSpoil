import json
import os
import random
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_docs_admin,
    require_roles,
    serialize_user,
    verify_google_credential,
    verify_password,
)
from backend.database import Base, engine, get_db
from backend.emissions import build_emissions_summary, calculate_diversion_impact
from backend.mcp_server import (
    MCP_TOOLS_MANIFEST,
    get_fefo_expiring_batches_data,
    get_leaderboard_standings_data,
    get_store_reconciliation_data,
    handle_mcp_jsonrpc,
)
from backend.models import (
    ActionProposal,
    AgentAuditLog,
    AlertNotificationLog,
    Batch,
    Delivery,
    Product,
    RecoveryDispatch,
    RecoveryPartner,
    SimulationRun,
    Supermarket,
    Transfer,
    User,
    VisionLog,
)
from backend.seed_db import seed_database
from backend.services.agents import (
    VISION_PRESETS,
    analyze_vision_scan,
    evaluate_pricing_markdowns,
    evaluate_rebalance_routes,
    generate_forecasts,
    run_langgraph_pipeline,
)
from backend.services.docs_content import (
    build_public_docs_payload,
    get_or_create_docs_config,
    is_docs_accessible,
)
from backend.services.exports import generate_dispatch_excel, generate_dispatch_pdf
from backend.services.rag_service import rag_engine
from backend.services.telegram import send_telegram_message
from backend.services.weather import get_dhaka_weather


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_database(force_reset=False)
    yield


app = FastAPI(
    title="ZeroSpoil v2.1 Supply-Chain & Circular Recovery API",
    description="B2B perishable inventory, FEFO monitoring, circular recovery, QR traceability, streaming Hybrid RAG, and FastMCP platform for Dhaka supermarkets.",
    version="2.1.0",
    lifespan=lifespan,
)

raw_origins = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
allowed_origins = list(
    dict.fromkeys(
        [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]
        + ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Admin-Key"],
)


# ---- Pydantic Schemas ----

class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=6)
    full_name: str
    role: str = "manager"  # manager or recovery_partner ONLY (never admin)
    partner_id: Optional[int] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class GoogleAuthRequest(BaseModel):
    credential: str


class DemoAuthRequest(BaseModel):
    role: str = "manager"  # manager or recovery_partner


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6)


class AdminUserUpdateRequest(BaseModel):
    role: Optional[str] = None
    supermarket_id: Optional[int] = None
    partner_id: Optional[int] = None


class DecisionRequest(BaseModel):
    decision: str  # APPROVED or REJECTED
    reason: Optional[str] = None


class BatchMarkdownRequest(BaseModel):
    discount_pct: int  # 20, 30, or 40


class RecoveryDispatchCreateRequest(BaseModel):
    batch_code: str
    partner_id: int
    notes: Optional[str] = None


class RecoveryApproveRequest(BaseModel):
    action: str  # approved, rejected, dispatched


class TelegramProposeRequest(BaseModel):
    recipient_label: str = "Dhaka Branch Operations"
    severity: str = "warning"
    message: str
    supermarket_id: Optional[int] = None
    batch_code: Optional[str] = None
    chat_id: Optional[str] = None


class TelegramDecideRequest(BaseModel):
    decision: str  # APPROVED or REJECTED


class DocsAdminUpdateRequest(BaseModel):
    is_public_enabled: Optional[bool] = None
    force_override: Optional[str] = None
    schedule_start_at: Optional[str] = None
    schedule_end_at: Optional[str] = None
    pitch_sections: Optional[List[Dict[str, Any]]] = None
    whitepaper_sections: Optional[List[Dict[str, Any]]] = None
    team_members: Optional[List[Dict[str, str]]] = None
    changelog: Optional[List[Dict[str, str]]] = None


class AskRequest(BaseModel):
    question: str


def _parse_iso_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    return datetime.fromisoformat(cleaned)


# ---- 1. Health ----

@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": "zerospoil-backend",
        "version": "2.1.0",
        "port": 8000,
        "mcp_server": "zerospoil-inventory",
        "alerts_channel": "telegram",
    }


# ---- 2. Unified Auth & 3-Role RBAC ----

@app.post("/api/auth/register", tags=["Authentication"])
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    role = payload.role.strip().lower()
    if role not in ("manager", "recovery_partner"):
        raise HTTPException(status_code=400, detail="Public signup allows 'manager' or 'recovery_partner' only.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    partner_id = None
    if role == "recovery_partner":
        if payload.partner_id:
            partner = db.query(RecoveryPartner).filter(RecoveryPartner.id == payload.partner_id).first()
            if not partner:
                raise HTTPException(status_code=400, detail="Selected recovery partner not found.")
            partner_id = partner.id
        else:
            first_p = db.query(RecoveryPartner).order_by(RecoveryPartner.id.asc()).first()
            partner_id = first_p.id if first_p else None

    user = User(
        email=email,
        full_name=payload.full_name.strip() or email.split("@")[0],
        password_hash=hash_password(payload.password),
        auth_provider="local",
        role=role,
        partner_id=partner_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": serialize_user(user, db)}


@app.post("/api/auth/login", tags=["Authentication"])
def login_user(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": serialize_user(user, db)}


@app.post("/api/auth/google", tags=["Authentication"])
def google_sign_in(payload: GoogleAuthRequest, db: Session = Depends(get_db)):
    id_info = verify_google_credential(payload.credential)
    email = str(id_info["email"]).strip().lower()
    google_sub = str(id_info["sub"])
    email_verified = bool(id_info.get("email_verified", False))
    full_name = str(id_info.get("name") or email.split("@")[0])
    avatar_url = id_info.get("picture")

    user = db.query(User).filter(User.google_sub == google_sub).first()
    if not user:
        existing_email_user = db.query(User).filter(User.email == email).first()
        if existing_email_user:
            if not email_verified:
                raise HTTPException(status_code=401, detail="Google email is not verified for account linking.")
            existing_email_user.google_sub = google_sub
            existing_email_user.auth_provider = "both" if existing_email_user.password_hash else "google"
            if avatar_url and not existing_email_user.avatar_url:
                existing_email_user.avatar_url = avatar_url
            user = existing_email_user
        else:
            user = User(
                email=email,
                full_name=full_name,
                avatar_url=avatar_url,
                password_hash=None,
                google_sub=google_sub,
                auth_provider="google",
                role="manager",
            )
            db.add(user)
        db.commit()
        db.refresh(user)

    return {"access_token": create_access_token(user), "token_type": "bearer", "user": serialize_user(user, db)}


@app.post("/api/auth/demo", tags=["Authentication"])
def demo_auth(payload: DemoAuthRequest = DemoAuthRequest(), db: Session = Depends(get_db)):
    target_role = payload.role if payload.role in ("manager", "recovery_partner") else "manager"
    user = db.query(User).filter(User.role == target_role, User.is_demo.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"Demo account for role '{target_role}' is not seeded.")
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": serialize_user(user, db)}


@app.post("/api/auth/demo-login", tags=["Authentication"])
def demo_login_alias(db: Session = Depends(get_db)):
    return demo_auth(DemoAuthRequest(role="manager"), db=db)


@app.get("/api/auth/me", tags=["Authentication"])
def auth_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"user": serialize_user(user, db)}


@app.post("/api/auth/change-password", tags=["Authentication"])
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not user.password_hash:
        raise HTTPException(status_code=400, detail="Google-only accounts do not have a local password.")
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "ok", "message": "Password updated."}


@app.get("/api/admin/users", tags=["Admin"])
def list_users(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id.asc()).all()
    return {"users": [serialize_user(u, db) for u in users]}


@app.patch("/api/admin/users/{user_id}", tags=["Admin"])
def update_user_role(
    user_id: int,
    payload: AdminUserUpdateRequest,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found.")
    if payload.role in ("admin", "manager", "recovery_partner"):
        u.role = payload.role
    if payload.supermarket_id is not None:
        u.supermarket_id = payload.supermarket_id
    if payload.partner_id is not None:
        u.partner_id = payload.partner_id
    db.commit()
    db.refresh(u)
    return {"user": serialize_user(u, db)}


# ---- 3. Weather, Overview & Batches ----

@app.get("/api/weather/dhaka", tags=["Telemetry"])
def weather_dhaka(refresh: bool = False):
    return get_dhaka_weather(force_refresh=refresh)


@app.get("/api/overview", tags=["Executive Overview"])
def executive_overview(
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    weather = get_dhaka_weather()
    recon = get_store_reconciliation_data()
    expiring = get_fefo_expiring_batches_data(max_hours=48.0)

    runs = {r.policy_name: r for r in db.query(SimulationRun).all()}
    pol_a = runs.get("POLICY_A_BASELINE")
    pol_b = runs.get("POLICY_B_ZEROSPOIL")
    pol_c = runs.get("POLICY_C_CIRCULAR")

    base_waste = pol_a.measured_waste_kg if pol_a else 5940.0
    b_waste = pol_b.measured_waste_kg if pol_b else 3630.0
    c_landfill = pol_c.measured_waste_kg if pol_c else 726.0
    saved_kg = round(base_waste - b_waste, 1)
    diverted_kg = round(b_waste - c_landfill, 1)
    reduction_pct = round((saved_kg / base_waste) * 100.0, 2) if base_waste else 38.89
    diversion_pct = round(((saved_kg + diverted_kg) / base_waste) * 100.0, 2) if base_waste else 87.78
    recovered_bdt = round((pol_a.financial_loss_bdt - pol_b.financial_loss_bdt), 0) if (pol_a and pol_b) else 1458600.0
    co2_avoided = round((pol_a.carbon_footprint_tonnes - pol_c.carbon_footprint_tonnes), 2) if (pol_a and pol_c) else 8.61

    critical_batches = [b for b in expiring["batches"] if 0 < b["remaining_hours"] <= 24.0]
    pending_proposals = db.query(ActionProposal).filter(ActionProposal.status == "PENDING").count()
    approved_proposals = db.query(ActionProposal).filter(ActionProposal.status == "APPROVED").count()

    ticker_alerts: List[Dict[str, Any]] = []
    for b in critical_batches[:3]:
        ticker_alerts.append(
            {
                "id": b["batch_code"],
                "severity": "CRITICAL",
                "tag": "CRITICAL EXPIRY",
                "message": f"{b['product']} ({b['batch_code']}) at {b['store']} — {b['remaining_hours']}h left ({b['current_qty_kg']} kg)",
                "target_tab": "fefo",
                "batch_code": b["batch_code"],
            }
        )
    ticker_alerts.append(
        {
            "id": "WEATHER-DHAKA",
            "severity": "INFO",
            "tag": "DHAKA WEATHER",
            "message": f"{weather['current']['temperature_c']} C, {weather['current']['humidity_pct']}% hum ({weather['current']['condition']}) · Demand {weather['demand_multiplier']}x",
            "target_tab": "allocation",
        }
    )
    for st in recon["stores"]:
        if st["status"] != "RECONCILED":
            ticker_alerts.append(
                {
                    "id": f"RECON-{st['store_code']}",
                    "severity": "CAUTION",
                    "tag": "AUDIT VARIANCE",
                    "message": f"{st['store_name']} discrepancy {st['discrepancy_kg']:+.1f} kg",
                    "target_tab": "overview",
                }
            )

    return {
        "kpis": {
            "waste_reduction_pct": reduction_pct,
            "landfill_diversion_pct": diversion_pct,
            "food_saved_kg": saved_kg,
            "diverted_kg": diverted_kg,
            "capital_recovered_bdt": recovered_bdt,
            "co2e_avoided_tonnes": co2_avoided,
            "critical_batches_count": len(critical_batches),
            "expiring_48h_count": expiring["count"],
            "value_at_risk_48h_bdt": expiring["total_at_risk_bdt"],
            "pending_approvals": pending_proposals,
            "approved_actions": approved_proposals,
            "branches_count": len(recon["stores"]),
        },
        "weather": weather,
        "ticker_alerts": ticker_alerts,
        "critical_banner": critical_batches[0] if critical_batches else None,
        "reconciliation": recon,
    }


@app.get("/api/batches", tags=["FEFO Batches"])
def list_batches(
    store_code: Optional[str] = None,
    status_filter: Optional[str] = None,
    status: Optional[str] = None,
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Batch, Product, Supermarket)
        .join(Product, Batch.product_id == Product.id)
        .join(Supermarket, Batch.supermarket_id == Supermarket.id)
        .order_by(Batch.remaining_hours.asc())
    )
    if store_code:
        q = q.filter(Supermarket.code == store_code)
    chosen_status = status_filter or status
    if chosen_status:
        q = q.filter(Batch.status == chosen_status)

    rows = q.all()
    stores = db.query(Supermarket).order_by(Supermarket.id.asc()).all()
    items = []
    for b, p, s in rows:
        items.append(
            {
                "id": b.id,
                "batch_code": b.batch_code,
                "qr_code": b.qr_code,
                "store_code": s.code,
                "store_name": s.name,
                "product_name": p.name,
                "category": p.category,
                "naturally_brown_skin": p.naturally_brown_skin,
                "unit_price_bdt": p.unit_price_bdt,
                "optimal_temp_c": p.optimal_temp_c,
                "foodkeeper_ref": p.foodkeeper_ref,
                "remaining_hours": round(b.remaining_hours, 1),
                "current_qty_kg": round(b.current_qty_kg, 1),
                "value_bdt": round(b.current_qty_kg * p.unit_price_bdt, 0),
                "ripeness_stage": b.ripeness_stage,
                "markdown_pct": b.markdown_pct,
                "status": b.status,
                "lifecycle_stage": b.lifecycle_stage,
            }
        )
    return {
        "count": len(items),
        "stores": [{"code": s.code, "name": s.name} for s in stores],
        "batches": items,
    }


@app.post("/api/batches/{batch_code}/markdown", tags=["FEFO Batches"])
def apply_batch_markdown(
    batch_code: str,
    payload: BatchMarkdownRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    if payload.discount_pct not in (20, 30, 40):
        raise HTTPException(status_code=400, detail="Allowed markdown tiers: 20, 30, or 40%.")
    batch = db.query(Batch).filter(Batch.batch_code == batch_code).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    batch.markdown_pct = payload.discount_pct
    batch.status = "MARKDOWN_ACTIVE"
    batch.lifecycle_stage = "markdown"
    db.add(
        AgentAuditLog(
            agent_name="Pricing Agent (M-09)",
            event_type="MARKDOWN_APPROVED",
            summary=f"{user.full_name} approved {payload.discount_pct}% markdown on {batch.batch_code}.",
            citation="[M-09 Human Sign-Off]",
            actor_email=user.email,
        )
    )
    db.commit()
    return {
        "batch_code": batch.batch_code,
        "markdown_pct": batch.markdown_pct,
        "status": batch.status,
        "approved_by_email": user.email,
    }


# ---- 4. QR Batch Traceability & Freshness Audit Detail ----

@app.get("/api/batches/qr/{token}", tags=["QR Traceability"])
def lookup_batch_qr(
    token: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cleaned = token.strip()
    row = (
        db.query(Batch, Product, Supermarket)
        .join(Product, Batch.product_id == Product.id)
        .join(Supermarket, Batch.supermarket_id == Supermarket.id)
        .filter((Batch.qr_code.ilike(cleaned)) | (Batch.batch_code.ilike(cleaned)))
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Batch QR token not found.")

    b, p, s = row
    vision_logs = (
        db.query(VisionLog)
        .filter((VisionLog.batch_id == b.id) | (VisionLog.batch_code == b.batch_code))
        .order_by(VisionLog.created_at.desc())
        .all()
    )
    transfers = db.query(Transfer).filter(Transfer.batch_code == b.batch_code).all()
    dispatches = (
        db.query(RecoveryDispatch, RecoveryPartner)
        .join(RecoveryPartner, RecoveryDispatch.partner_id == RecoveryPartner.id)
        .filter(RecoveryDispatch.batch_id == b.id)
        .order_by(RecoveryDispatch.created_at.desc())
        .all()
    )
    proposals = (
        db.query(ActionProposal)
        .filter(ActionProposal.batch_code == b.batch_code)
        .order_by(ActionProposal.created_at.desc())
        .all()
    )

    timeline = [
        {
            "stage": "Warehouse Intake",
            "timestamp": b.received_at.isoformat() if b.received_at else None,
            "detail": f"{b.intake_notes} ({b.initial_qty_kg} kg received)",
            "actor": "Hub Receiving",
        },
        {
            "stage": "FEFO Shelf Status",
            "timestamp": b.expires_at.isoformat() if b.expires_at else None,
            "detail": f"{b.status} · {b.remaining_hours:.1f}h left · {b.current_qty_kg} kg on hand",
            "actor": s.name,
        },
    ]
    for v in vision_logs:
        timeline.append(
            {
                "stage": "Vision Ripeness Log",
                "timestamp": v.created_at.isoformat() if v.created_at else None,
                "detail": f"Stage {v.ripeness_stage}/7 ({v.freshness_grade}) · {v.observed_defects}",
                "actor": v.scanned_by_email or v.engine,
            }
        )
    for pr in proposals:
        timeline.append(
            {
                "stage": f"Proposal ({pr.action_type})",
                "timestamp": (pr.decided_at or pr.created_at).isoformat() if (pr.decided_at or pr.created_at) else None,
                "detail": f"{pr.proposal_code} · {pr.status}",
                "actor": pr.approved_by_email or "Pending review",
            }
        )
    for t in transfers:
        timeline.append(
            {
                "stage": "Inter-Store Transfer",
                "timestamp": t.transfer_date.isoformat() if t.transfer_date else None,
                "detail": f"{t.quantity_kg} kg transferred (net +৳{t.net_gain_bdt:,.0f})",
                "actor": t.approved_by_email or "Ops",
            }
        )
    for d, rp in dispatches:
        timeline.append(
            {
                "stage": f"Recovery Pickup ({rp.partner_type})",
                "timestamp": (d.picked_up_at or d.dispatched_at or d.created_at).isoformat(),
                "detail": f"{rp.name} · {d.diverted_kg} kg · Status: {d.status}",
                "actor": d.picked_up_by_email or d.approved_by_email or "Pending",
            }
        )

    return {
        "batch": {
            "id": b.id,
            "batch_code": b.batch_code,
            "qr_code": b.qr_code,
            "store_name": s.name,
            "store_code": s.code,
            "product_name": p.name,
            "category": p.category,
            "naturally_brown_skin": p.naturally_brown_skin,
            "optimal_temp_c": p.optimal_temp_c,
            "foodkeeper_ref": p.foodkeeper_ref,
            "initial_qty_kg": b.initial_qty_kg,
            "current_qty_kg": b.current_qty_kg,
            "remaining_hours": round(b.remaining_hours, 1),
            "ripeness_stage": b.ripeness_stage,
            "markdown_pct": b.markdown_pct,
            "status": b.status,
            "lifecycle_stage": b.lifecycle_stage,
            "received_at": b.received_at.isoformat() if b.received_at else None,
        },
        "vision_history": [
            {
                "id": v.id,
                "engine": v.engine,
                "ripeness_stage": v.ripeness_stage,
                "freshness_grade": v.freshness_grade,
                "observed_defects": v.observed_defects,
                "confidence": v.confidence,
                "scanned_by_email": v.scanned_by_email,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in vision_logs
        ],
        "lifecycle_timeline": timeline,
    }


# ---- 5. Smart Allocation Hub & M-09 Proposals ----

@app.get("/api/proposals", tags=["Smart Allocation Hub"])
def list_proposals(
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ActionProposal, Supermarket, Product)
        .join(Supermarket, ActionProposal.supermarket_id == Supermarket.id)
        .join(Product, ActionProposal.product_id == Product.id)
        .order_by(ActionProposal.id.asc())
        .all()
    )
    stores_map = {s.id: s.name for s in db.query(Supermarket).all()}
    partners_map = {p.id: p.name for p in db.query(RecoveryPartner).all()}

    items = []
    for prop, store, prod in rows:
        items.append(
            {
                "id": prop.id,
                "proposal_code": prop.proposal_code,
                "agent_name": prop.agent_name,
                "action_type": prop.action_type,
                "store_name": store.name,
                "target_store_name": stores_map.get(prop.target_supermarket_id) if prop.target_supermarket_id else None,
                "partner_name": partners_map.get(prop.partner_id) if prop.partner_id else None,
                "product_name": prod.name,
                "category": prod.category,
                "batch_code": prop.batch_code,
                "recommended_qty_kg": prop.recommended_qty_kg,
                "discount_pct": prop.discount_pct,
                "projected_savings_bdt": prop.projected_savings_bdt,
                "projected_waste_avoided_kg": prop.projected_waste_avoided_kg,
                "net_profit_bdt": prop.net_profit_bdt or prop.projected_savings_bdt,
                "hauling_cost_saved_bdt": prop.hauling_cost_saved_bdt,
                "brokerage_fee_bdt": prop.brokerage_fee_bdt,
                "truck_id": prop.truck_id,
                "driver_name": prop.driver_name,
                "route_corridor": prop.route_corridor or store.route_corridor,
                "explanation": prop.explanation,
                "constraints_checked": prop.constraints_checked,
                "status": prop.status,
                "decided_by": prop.decided_by,
                "approved_by_email": prop.approved_by_email,
            }
        )

    pricing_recs = evaluate_pricing_markdowns(db)
    cash_recovered_today = round(sum(r["projected_salvage_bdt"] for r in pricing_recs[:10]), 0)
    unacted_risk_total = round(sum(r["unacted_writeoff_risk_bdt"] for r in pricing_recs[:10]), 0)

    return {
        "proposals": items,
        "rebalance_opportunities": evaluate_rebalance_routes(db)[:8],
        "pricing_summary": {
            "margin_floor": "20-40% Cap",
            "cash_recovered_bdt": cash_recovered_today,
            "unacted_writeoff_risk_bdt": unacted_risk_total,
        },
        "pricing_recommendations": pricing_recs[:8],
    }


@app.post("/api/proposals/{proposal_id}/decide", tags=["Smart Allocation Hub"])
def decide_proposal(
    proposal_id: int,
    payload: DecisionRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    decision = payload.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=400, detail="Decision must be APPROVED or REJECTED.")

    prop = db.query(ActionProposal).filter(ActionProposal.id == proposal_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    now = datetime.now(timezone.utc)
    prop.status = decision
    prop.decided_by = user.full_name
    prop.approved_by_email = user.email
    prop.rejected_reason = payload.reason if decision == "REJECTED" else None
    prop.decided_at = now

    if decision == "APPROVED":
        if prop.action_type == "MARKDOWN" and prop.batch_code:
            b = db.query(Batch).filter(Batch.batch_code == prop.batch_code).first()
            if b:
                b.markdown_pct = prop.discount_pct or 30
                b.status = "MARKDOWN_ACTIVE"
                b.lifecycle_stage = "markdown"
        elif prop.action_type == "DISPATCH":
            db.add(
                Delivery(
                    delivery_code=f"DLV-APR-{prop.id}-{int(now.timestamp()) % 10000}",
                    supermarket_id=prop.supermarket_id,
                    product_id=prop.product_id,
                    dispatched_date=now,
                    quantity_kg=prop.recommended_qty_kg,
                    truck_id=prop.truck_id or "DM-T-11-4021",
                    driver_name=prop.driver_name or "Rafiqul Islam",
                    route_corridor=prop.route_corridor or "Dhaka Cold Corridor",
                    dispatch_status="APPROVED",
                    approved_by_email=user.email,
                )
            )
        elif prop.action_type == "TRANSFER" and prop.target_supermarket_id:
            db.add(
                Transfer(
                    from_supermarket_id=prop.supermarket_id,
                    to_supermarket_id=prop.target_supermarket_id,
                    product_id=prop.product_id,
                    batch_code=prop.batch_code,
                    transfer_date=now,
                    quantity_kg=prop.recommended_qty_kg,
                    salvage_value_bdt=prop.projected_savings_bdt,
                    transit_cost_bdt=max(0.0, prop.projected_savings_bdt - (prop.net_profit_bdt or prop.projected_savings_bdt)),
                    net_gain_bdt=prop.net_profit_bdt or prop.projected_savings_bdt,
                    transit_minutes=30,
                    status="APPROVED",
                    approved_by_email=user.email,
                )
            )
        elif prop.action_type == "RECOVERY" and prop.partner_id and prop.batch_code:
            b = db.query(Batch).filter(Batch.batch_code == prop.batch_code).first()
            partner = db.query(RecoveryPartner).filter(RecoveryPartner.id == prop.partner_id).first()
            if b and partner:
                impact = calculate_diversion_impact(partner.partner_type, prop.recommended_qty_kg)
                db.add(
                    RecoveryDispatch(
                        dispatch_code=f"RCV-APR-{prop.id}-{int(now.timestamp()) % 10000}",
                        batch_id=b.id,
                        supermarket_id=b.supermarket_id,
                        partner_id=partner.id,
                        partner_type=partner.partner_type,
                        diverted_kg=prop.recommended_qty_kg,
                        bio_energy_kwh=impact["bio_energy_kwh"],
                        compost_kg=impact["compost_kg"],
                        co2e_avoided_kg=impact["co2e_avoided_kg"],
                        hauling_cost_saved_bdt=prop.hauling_cost_saved_bdt or round(prop.recommended_qty_kg * 5.0, 2),
                        brokerage_fee_bdt=prop.brokerage_fee_bdt or round(prop.recommended_qty_kg * partner.fee_bdt_per_kg, 2),
                        status="dispatched",
                        approved_by_email=user.email,
                        approved_at=now,
                        dispatched_at=now,
                        notes=prop.explanation,
                    )
                )
                b.lifecycle_stage = "dispatched"

    db.add(
        AgentAuditLog(
            agent_name=f"{prop.agent_name} (M-09)",
            event_type=f"PROPOSAL_{decision}",
            summary=f"{user.full_name} marked {prop.proposal_code} ({prop.action_type}) as {decision}.",
            citation="[M-09 Human Sign-Off]",
            actor_email=user.email,
        )
    )
    db.commit()
    return {
        "id": prop.id,
        "proposal_code": prop.proposal_code,
        "status": prop.status,
        "decided_by": prop.decided_by,
        "approved_by_email": prop.approved_by_email,
    }


# ---- 6. Circular Recovery & Partner Pickup Portal ----

@app.get("/api/recovery/partners", tags=["Circular Recovery"])
def list_recovery_partners(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    partners = db.query(RecoveryPartner).order_by(RecoveryPartner.id.asc()).all()
    return {
        "partners": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "partner_type": p.partner_type,
                "zone": p.zone,
                "address": p.address,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "capacity_kg_day": p.capacity_kg_day,
                "fee_bdt_per_kg": p.fee_bdt_per_kg,
                "contact_name": p.contact_name,
                "contact_phone": p.contact_phone,
            }
            for p in partners
        ]
    }


@app.get("/api/recovery/dispatches", tags=["Circular Recovery"])
def list_recovery_dispatches(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(RecoveryDispatch, Batch, Supermarket, RecoveryPartner, Product)
        .join(Batch, RecoveryDispatch.batch_id == Batch.id)
        .join(Supermarket, RecoveryDispatch.supermarket_id == Supermarket.id)
        .join(RecoveryPartner, RecoveryDispatch.partner_id == RecoveryPartner.id)
        .join(Product, Batch.product_id == Product.id)
        .order_by(RecoveryDispatch.created_at.desc())
    )
    if user.role == "recovery_partner" and user.partner_id:
        q = q.filter(RecoveryDispatch.partner_id == user.partner_id)

    rows = q.all()
    return {
        "dispatches": [
            {
                "id": d.id,
                "dispatch_code": d.dispatch_code,
                "batch_code": b.batch_code,
                "qr_code": b.qr_code,
                "product_name": pr.name,
                "store_name": st.name,
                "store_zone": st.zone,
                "partner_id": rp.id,
                "partner_name": rp.name,
                "partner_type": d.partner_type,
                "diverted_kg": d.diverted_kg,
                "bio_energy_kwh": d.bio_energy_kwh,
                "compost_kg": d.compost_kg,
                "co2e_avoided_kg": d.co2e_avoided_kg,
                "hauling_cost_saved_bdt": d.hauling_cost_saved_bdt,
                "brokerage_fee_bdt": d.brokerage_fee_bdt,
                "status": d.status,
                "approved_by_email": d.approved_by_email,
                "picked_up_by_email": d.picked_up_by_email,
                "picked_up_at": d.picked_up_at.isoformat() if d.picked_up_at else None,
                "notes": d.notes,
            }
            for d, b, st, rp, pr in rows
        ]
    }


@app.post("/api/recovery/dispatches", tags=["Circular Recovery"])
def propose_recovery_dispatch(
    payload: RecoveryDispatchCreateRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    batch = db.query(Batch).filter((Batch.batch_code == payload.batch_code) | (Batch.qr_code == payload.batch_code)).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    partner = db.query(RecoveryPartner).filter(RecoveryPartner.id == payload.partner_id).first()
    if not partner:
        raise HTTPException(status_code=404, detail="Recovery partner not found.")

    impact = calculate_diversion_impact(partner.partner_type, batch.current_qty_kg)
    now = datetime.now(timezone.utc)
    hauling_saved = round(batch.current_qty_kg * 5.0, 2)
    fee = round(batch.current_qty_kg * partner.fee_bdt_per_kg, 2)

    dispatch = RecoveryDispatch(
        dispatch_code=f"RCV-{int(now.timestamp()) % 100000}-{batch.id}",
        batch_id=batch.id,
        supermarket_id=batch.supermarket_id,
        partner_id=partner.id,
        partner_type=partner.partner_type,
        diverted_kg=batch.current_qty_kg,
        bio_energy_kwh=impact["bio_energy_kwh"],
        compost_kg=impact["compost_kg"],
        co2e_avoided_kg=impact["co2e_avoided_kg"],
        hauling_cost_saved_bdt=hauling_saved,
        brokerage_fee_bdt=fee,
        status="pending",
        notes=payload.notes or f"Queued for {partner.name}",
    )
    db.add(dispatch)
    db.add(
        AgentAuditLog(
            agent_name="Circular Recovery Agent",
            event_type="RECOVERY_PROPOSED",
            summary=f"{user.full_name} proposed routing {batch.batch_code} ({batch.current_qty_kg} kg) to {partner.name}.",
            citation="[M-09 Human Sign-Off]",
            actor_email=user.email,
        )
    )
    db.commit()
    db.refresh(dispatch)
    return {"id": dispatch.id, "dispatch_code": dispatch.dispatch_code, "status": dispatch.status}


@app.post("/api/recovery/dispatches/{dispatch_id}/approve", tags=["Circular Recovery"])
def approve_recovery_dispatch(
    dispatch_id: int,
    payload: RecoveryApproveRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    if payload.action not in ("approved", "rejected", "dispatched"):
        raise HTTPException(status_code=400, detail="Action must be approved, rejected, or dispatched.")
    dispatch = db.query(RecoveryDispatch).filter(RecoveryDispatch.id == dispatch_id).first()
    if not dispatch:
        raise HTTPException(status_code=404, detail="Recovery dispatch not found.")

    now = datetime.now(timezone.utc)
    dispatch.status = payload.action
    dispatch.approved_by_email = user.email
    dispatch.approved_at = now
    if payload.action == "dispatched":
        dispatch.dispatched_at = now
        b = db.query(Batch).filter(Batch.id == dispatch.batch_id).first()
        if b:
            b.lifecycle_stage = "dispatched"
    db.commit()
    return {"id": dispatch.id, "status": dispatch.status, "approved_by_email": user.email}


@app.post("/api/recovery/dispatches/{dispatch_id}/confirm-pickup", tags=["Circular Recovery"])
def confirm_recovery_pickup(
    dispatch_id: int,
    user: User = Depends(require_roles("recovery_partner", "admin")),
    db: Session = Depends(get_db),
):
    dispatch = db.query(RecoveryDispatch).filter(RecoveryDispatch.id == dispatch_id).first()
    if not dispatch:
        raise HTTPException(status_code=404, detail="Recovery dispatch not found.")
    if user.role == "recovery_partner" and user.partner_id and dispatch.partner_id != user.partner_id:
        raise HTTPException(status_code=403, detail="This dispatch belongs to a different recovery partner.")
    if dispatch.status not in ("dispatched", "approved"):
        raise HTTPException(status_code=400, detail=f"Cannot confirm pickup from status '{dispatch.status}'.")

    now = datetime.now(timezone.utc)
    dispatch.status = "picked_up"
    dispatch.picked_up_by_email = user.email
    dispatch.picked_up_at = now
    batch = db.query(Batch).filter(Batch.id == dispatch.batch_id).first()
    if batch:
        batch.status = "DIVERTED"
        batch.lifecycle_stage = "picked_up"
    db.add(
        AgentAuditLog(
            agent_name="Circular Recovery Portal",
            event_type="PICKUP_CONFIRMED",
            summary=f"{user.email} confirmed pickup of {dispatch.dispatch_code} ({dispatch.diverted_kg} kg).",
            citation="[QR Pickup Verification]",
            actor_email=user.email,
        )
    )
    db.commit()
    return {"id": dispatch.id, "status": dispatch.status, "picked_up_by_email": user.email}


# ---- 7. Geospatial Map & Dual Leaderboard ----

@app.get("/api/map/network", tags=["Map & Leaderboard"])
def map_network(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    standings = get_leaderboard_standings_data("all")
    stores_by_id = {s.id: s for s in db.query(Supermarket).all()}
    partners_by_id = {p.id: p for p in db.query(RecoveryPartner).all()}
    weather = get_dhaka_weather()

    transfers = db.query(Transfer).order_by(Transfer.transfer_date.desc()).limit(16).all()
    transfer_routes = []
    for t in transfers:
        src = stores_by_id.get(t.from_supermarket_id)
        dst = stores_by_id.get(t.to_supermarket_id)
        if not (src and dst):
            continue
        transfer_routes.append(
            {
                "id": t.id,
                "from_name": src.name,
                "to_name": dst.name,
                "from_coords": [src.latitude, src.longitude],
                "to_coords": [dst.latitude, dst.longitude],
                "quantity_kg": t.quantity_kg,
                "net_gain_bdt": t.net_gain_bdt,
                "transit_minutes": t.transit_minutes,
            }
        )

    dispatches = db.query(RecoveryDispatch).filter(RecoveryDispatch.status != "rejected").limit(20).all()
    recovery_routes = []
    for d in dispatches:
        src = stores_by_id.get(d.supermarket_id)
        rp = partners_by_id.get(d.partner_id)
        if not (src and rp):
            continue
        recovery_routes.append(
            {
                "id": d.id,
                "dispatch_code": d.dispatch_code,
                "from_name": src.name,
                "to_name": rp.name,
                "partner_type": d.partner_type,
                "from_coords": [src.latitude, src.longitude],
                "to_coords": [rp.latitude, rp.longitude],
                "diverted_kg": d.diverted_kg,
                "status": d.status,
            }
        )

    expiring = get_fefo_expiring_batches_data(max_hours=48.0)
    rebal_saved = float(db.query(func.coalesce(func.sum(Transfer.net_gain_bdt), 0.0)).scalar())
    diverted_total = float(
        db.query(func.coalesce(func.sum(RecoveryDispatch.diverted_kg), 0.0))
        .filter(RecoveryDispatch.status.in_(["approved", "dispatched", "picked_up"]))
        .scalar()
    )

    return {
        "center": [23.8103, 90.4125],
        "ticker": {
            "at_risk_48h_bdt": expiring["total_at_risk_bdt"],
            "saved_via_rebalancing_bdt": round(rebal_saved, 0),
            "diverted_kg": round(diverted_total, 1),
        },
        "supermarkets": [s for s in standings["supermarkets"] if s.get("latitude") and s.get("longitude")],
        "recovery_partners": [p for p in standings["recovery_partners"] if p.get("latitude") and p.get("longitude")],
        "transfer_routes": transfer_routes,
        "recovery_routes": recovery_routes,
        "weather_zones": [
            {
                "label": "Dhaka Heat / Humidity Risk Zone",
                "center": [23.7808, 90.4070],
                "radius_m": 4200,
                "temp_c": weather["current"]["temperature_c"],
                "humidity_pct": weather["current"]["humidity_pct"],
                "spoilage_mult": weather["spoilage_risk_multiplier"],
            }
        ],
    }


@app.get("/api/leaderboard", tags=["Map & Leaderboard"])
def leaderboard(
    entity_type: str = "all",
    _user: User = Depends(get_current_user),
):
    return get_leaderboard_standings_data(entity_type=entity_type)


# ---- 8. Telegram-Only Alert Queue (M-09) ----

@app.get("/api/alerts/telegram", tags=["Telegram Alerts"])
def list_telegram_alerts(
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    rows = db.query(AlertNotificationLog).order_by(AlertNotificationLog.created_at.desc()).limit(40).all()
    return {
        "channel": "telegram",
        "configured": bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID")),
        "alerts": [
            {
                "id": a.id,
                "alert_code": a.alert_code,
                "channel": a.channel,
                "recipient_label": a.recipient_label,
                "severity": a.severity,
                "message": a.message,
                "batch_code": a.batch_code,
                "status": a.status,
                "approved_by_email": a.approved_by_email,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "sent_at": a.sent_at.isoformat() if a.sent_at else None,
                "error_detail": a.error_detail,
            }
            for a in rows
        ],
    }


@app.post("/api/alerts/telegram/propose", tags=["Telegram Alerts"])
def propose_telegram_alert(
    payload: TelegramProposeRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    alert = AlertNotificationLog(
        alert_code=f"TG-{int(now.timestamp()) % 100000}",
        channel="telegram",
        recipient_label=payload.recipient_label.strip(),
        chat_id=(payload.chat_id or "").strip() or "configured_via_env",
        severity=payload.severity.lower() if payload.severity.lower() in ("info", "warning", "critical") else "warning",
        message=payload.message.strip(),
        supermarket_id=payload.supermarket_id,
        batch_code=payload.batch_code,
        status="pending",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return {"id": alert.id, "alert_code": alert.alert_code, "status": alert.status}


@app.post("/api/alerts/telegram/{alert_id}/decide", tags=["Telegram Alerts"])
def decide_telegram_alert(
    alert_id: int,
    payload: TelegramDecideRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    decision = payload.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=400, detail="Decision must be APPROVED or REJECTED.")
    alert = db.query(AlertNotificationLog).filter(AlertNotificationLog.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Telegram alert not found.")

    alert.approved_by_email = user.email
    if decision == "REJECTED":
        alert.status = "rejected"
        db.commit()
        return {"id": alert.id, "status": alert.status, "approved_by_email": user.email}

    chat_override = None if alert.chat_id in ("", "configured_via_env") else alert.chat_id
    res = send_telegram_message(alert.message, chat_id_override=chat_override, severity=alert.severity)
    alert.status = res["status"]
    alert.external_message_id = res["external_message_id"]
    alert.error_detail = res["error_detail"]
    alert.sent_at = res["sent_at"]
    db.add(
        AgentAuditLog(
            agent_name="Telegram Alert Bridge",
            event_type=f"TELEGRAM_{res['status'].upper()}",
            summary=f"{user.email} approved {alert.alert_code} ({res['status']}).",
            citation="[Telegram Bot API]",
            actor_email=user.email,
        )
    )
    db.commit()
    return {"id": alert.id, "status": alert.status, "approved_by_email": user.email, "preview": res["preview"]}


# ---- 9. Forecasts, Agents & Audit Log ----

@app.get("/api/forecasts", tags=["Agents"])
def get_forecasts(
    store_id: Optional[int] = None,
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    return generate_forecasts(db, store_id=store_id)


@app.post("/api/agents/run-pipeline", tags=["Agents"])
def trigger_langgraph_pipeline(
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    return run_langgraph_pipeline(db, actor_email=user.email)


@app.get("/api/agents/audit-log", tags=["Agents"])
def get_audit_log(
    limit: int = 30,
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    logs = db.query(AgentAuditLog).order_by(AgentAuditLog.timestamp.desc()).limit(limit).all()
    return {
        "count": len(logs),
        "logs": [
            {
                "id": l.id,
                "timestamp": l.timestamp.isoformat() if l.timestamp else "",
                "agent_name": l.agent_name,
                "event_type": l.event_type,
                "summary": l.summary,
                "citation": l.citation,
                "actor_email": l.actor_email,
            }
            for l in logs
        ],
    }


# ---- 10. 12-Store 3-Stage Circular Benchmark & Emissions ----

@app.get("/api/simulation/benchmark", tags=["30% Circular Benchmark"])
def simulation_benchmark(
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    runs = {r.policy_name: r for r in db.query(SimulationRun).all()}
    pol_a = runs.get("POLICY_A_BASELINE")
    pol_b = runs.get("POLICY_B_ZEROSPOIL")
    pol_c = runs.get("POLICY_C_CIRCULAR")

    base_waste = pol_a.measured_waste_kg if pol_a else 5940.0
    b_waste = pol_b.measured_waste_kg if pol_b else 3630.0
    c_landfill = pol_c.measured_waste_kg if pol_c else 726.0
    edible_saved = round(base_waste - b_waste, 1)
    diverted_kg = round(b_waste - c_landfill, 1)
    edible_reduction_pct = round((edible_saved / base_waste) * 100.0, 2)
    total_diversion_pct = round(((edible_saved + diverted_kg) / base_waste) * 100.0, 2)
    base_loss = pol_a.financial_loss_bdt if pol_a else 2376000.0
    b_loss = pol_b.financial_loss_bdt if pol_b else 917400.0
    capital_recovered = round(base_loss - b_loss, 0)

    # Realistic 30-day Dhaka weather spikes + Week 1 -> Week 4 learning curve, constrained to exact totals
    rng = random.Random(2026)
    a_weights = []
    b_weights = []
    for day in range(1, 31):
        wknd = 1.24 if day % 7 in (5, 6) else 0.94
        heat_spike = 1.18 if day in (4, 11, 18, 25) else (0.86 if day in (7, 15, 22) else 1.0)
        learn_factor = max(0.84, 1.14 - (day - 1) * 0.010)
        noise = rng.uniform(0.92, 1.08)
        a_weights.append(wknd * heat_spike * noise)
        b_weights.append(wknd * heat_spike * learn_factor * noise)

    a_sum, b_sum = sum(a_weights), sum(b_weights)
    a_days = [round(base_waste * (w / a_sum), 1) for w in a_weights]
    b_days = [round(b_waste * (w / b_sum), 1) for w in b_weights]
    a_days[-1] = round(a_days[-1] + (base_waste - sum(a_days)), 1)
    b_days[-1] = round(b_days[-1] + (b_waste - sum(b_days)), 1)

    daily_series = []
    for idx in range(30):
        div_day = round(b_days[idx] * 0.80, 1)
        daily_series.append(
            {
                "day": f"D{idx + 1}",
                "policy_a_waste_kg": a_days[idx],
                "policy_b_waste_kg": b_days[idx],
                "circular_diverted_kg": div_day,
                "target_30_line_kg": round(a_days[idx] * 0.70, 1),
                "food_saved_kg": round(a_days[idx] - b_days[idx], 1),
            }
        )

    stores = db.query(Supermarket).order_by(Supermarket.id.asc()).all()
    branch_comparison = [
        {
            "branch": s.zone,
            "baseline_kg": round(495.0 * (0.88 + (i % 5) * 0.06), 0),
            "optimized_kg": round(302.5 * (0.86 + (i % 5) * 0.05), 0),
            "diverted_kg": round(242.0 * (0.88 + (i % 4) * 0.06), 0),
        }
        for i, s in enumerate(stores)
    ]

    return {
        "requirement": "M-07: >= 30.0% Edible Waste Reduction Verified",
        "passed": edible_reduction_pct >= 30.0,
        "branches_count": len(stores) or 12,
        "waste_reduction_pct": edible_reduction_pct,
        "total_landfill_diversion_pct": total_diversion_pct,
        "net_food_saved_kg": edible_saved,
        "circular_diverted_kg": diverted_kg,
        "remaining_landfill_kg": c_landfill,
        "capital_recovered_bdt": capital_recovered,
        "edible_co2e_avoided_tonnes": 5.76,
        "methane_co2e_avoided_tonnes": 2.85,
        "co2e_avoided_tonnes": 8.61,
        "biogas_kwh": 384.0,
        "compost_kg": 405.0,
        "policy_a": {
            "name": "Policy A: Status Quo",
            "dispatched_kg": 30000.0,
            "measured_waste_kg": base_waste,
            "landfilled_kg": base_waste,
            "waste_rate_pct": 19.8,
            "financial_loss_bdt": base_loss,
            "carbon_footprint_tonnes": 14.46,
            "practices": ["Fixed daily push allocations", "Full price until spoiled", "Zero inter-store transfers", "100% landfill disposal"],
        },
        "policy_b": {
            "name": "Policy B: ZeroSpoil Retail AI",
            "dispatched_kg": 30000.0,
            "measured_waste_kg": b_waste,
            "landfilled_kg": b_waste,
            "waste_rate_pct": 12.1,
            "financial_loss_bdt": b_loss,
            "carbon_footprint_tonnes": 8.70,
            "practices": ["Ridge + EMA + Open-Meteo demand", "20–40% margin-floor markdowns", "FEFO rotation across 12 branches", "Profitable van-gated transfers"],
        },
        "policy_c": {
            "name": "Policy C: Circular v2.1 Active",
            "dispatched_kg": 30000.0,
            "measured_waste_kg": b_waste,
            "diverted_kg": diverted_kg,
            "landfilled_kg": c_landfill,
            "waste_rate_pct": 2.42,
            "financial_loss_bdt": b_loss,
            "carbon_footprint_tonnes": 5.85,
            "practices": ["80% spoiled routed to Biogas & Compost", "~384 kWh clean biogas generated", "~405 kg organic compost produced", "87.78% total landfill diversion"],
        },
        "daily_series": daily_series,
        "savings_attribution": [
            {"mechanism": "Smart Forecasting", "edible_kg": 920, "diverted_kg": 0},
            {"mechanism": "20-40% Markdowns", "edible_kg": 880, "diverted_kg": 0},
            {"mechanism": "Rebalancing", "edible_kg": 510, "diverted_kg": 0},
            {"mechanism": "Circular Recovery", "edible_kg": 0, "diverted_kg": 2904},
        ],
        "branch_comparison": branch_comparison,
        "mape_learning_curve": [
            {"week": "Week 1", "mape_pct": 18.4},
            {"week": "Week 2", "mape_pct": 14.1},
            {"week": "Week 3", "mape_pct": 11.2},
            {"week": "Week 4", "mape_pct": 9.3},
        ],
        "roi_defaults": {
            "branches": 12,
            "reduction_pct": edible_reduction_pct,
            "monthly_baseline_loss_per_branch_bdt": 198000,
            "saas_fee_per_branch_bdt": 15000,
            "rev_share_pct": 5.0,
        },
    }


@app.get("/api/emissions/summary", tags=["UN FAOSTAT Emissions"])
def emissions_summary(_user: User = Depends(require_roles("admin", "manager"))):
    # 12-store category split totaling 2,310 kg edible saved -> 5.76 t CO2e + 2.85 t methane avoided
    category_savings = {
        "Dairy": 660.0,
        "Vegetables": 630.0,
        "Fruits": 360.0,
        "Poultry": 345.0,
        "Fish": 195.0,
        "Eggs": 120.0,
    }
    return build_emissions_summary(category_savings, circular_diverted_kg=2904.0)


# ---- 11. Vision Ripeness Scanner ----

@app.get("/api/vision/presets", tags=["Vision Inspection Agent"])
def list_vision_presets(_user: User = Depends(require_roles("admin", "manager"))):
    return {"presets": list(VISION_PRESETS.values())}


@app.post("/api/vision/analyze", tags=["Vision Inspection Agent"])
async def vision_analyze(
    preset_id: Optional[str] = Form(default=None),
    batch_code: Optional[str] = Form(default=None),
    use_gemini: bool = Form(default=True),
    edge_telemetry_json: Optional[str] = Form(default=None),
    qr_product_name: Optional[str] = Form(default=None),
    naturally_brown_skin: Optional[bool] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    img_bytes = await file.read() if file is not None else None
    return analyze_vision_scan(
        db=db,
        preset_id=preset_id,
        img_bytes=img_bytes,
        batch_code=batch_code,
        use_gemini=use_gemini,
        edge_telemetry_json=edge_telemetry_json,
        qr_product_name=qr_product_name,
        naturally_brown_skin=naturally_brown_skin,
        scanned_by_email=user.email,
    )


# ---- 12. Ask ZeroSpoil (Groq -> Gemini SSE Streaming RAG) ----

@app.post("/api/ask/stream", tags=["Ask ZeroSpoil RAG"])
async def ask_zerospoil_stream(
    payload: AskRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    q = payload.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    db.add(
        AgentAuditLog(
            agent_name="Ask ZeroSpoil (SSE)",
            event_type="MCP_RAG_QUERY",
            summary=f"Query: '{q[:80]}'",
            citation="[Groq / Gemini Hybrid RAG]",
            actor_email=user.email,
        )
    )
    db.commit()
    return StreamingResponse(
        rag_engine.stream_answer(q),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/ask", tags=["Ask ZeroSpoil RAG"])
async def ask_zerospoil(
    payload: AskRequest,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    q = payload.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    res = await rag_engine.ask_async(q)
    db.add(
        AgentAuditLog(
            agent_name="Ask ZeroSpoil",
            event_type="MCP_RAG_QUERY",
            summary=f"Query: '{q[:80]}'",
            citation=" | ".join(res["citations"][:2]),
            actor_email=user.email,
        )
    )
    db.commit()
    return res


# ---- 13. Public Live /docs API (Outside Login Wall) ----

@app.get("/api/public-docs", tags=["Public Docs"])
def get_public_docs(db: Session = Depends(get_db)):
    cfg = get_or_create_docs_config(db)
    access = is_docs_accessible(cfg)
    if not access["accessible"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=access["reason"])
    return build_public_docs_payload(db, cfg)


@app.get("/api/public-docs/admin", tags=["Public Docs"])
def get_public_docs_admin(
    _admin_actor: str = Depends(require_docs_admin),
    db: Session = Depends(get_db),
):
    cfg = get_or_create_docs_config(db)
    return build_public_docs_payload(db, cfg)


@app.put("/api/public-docs/admin", tags=["Public Docs"])
def update_public_docs_admin(
    payload: DocsAdminUpdateRequest,
    admin_actor: str = Depends(require_docs_admin),
    db: Session = Depends(get_db),
):
    cfg = get_or_create_docs_config(db)
    if payload.is_public_enabled is not None:
        cfg.is_public_enabled = payload.is_public_enabled
    if payload.force_override in ("auto", "force_on", "force_off"):
        cfg.force_override = payload.force_override
    if payload.schedule_start_at is not None:
        cfg.schedule_start_at = _parse_iso_dt(payload.schedule_start_at)
    if payload.schedule_end_at is not None:
        cfg.schedule_end_at = _parse_iso_dt(payload.schedule_end_at)
    if payload.pitch_sections is not None:
        cfg.pitch_content_json = json.dumps(payload.pitch_sections)
    if payload.whitepaper_sections is not None:
        cfg.whitepaper_content_json = json.dumps(payload.whitepaper_sections)
    if payload.team_members is not None:
        cfg.team_members_json = json.dumps(payload.team_members)
    if payload.changelog is not None:
        cfg.changelog_json = json.dumps(payload.changelog)
    cfg.updated_by_email = admin_actor
    cfg.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(cfg)
    return build_public_docs_payload(db, cfg)


# ---- 14. Manifest Exports ----

@app.get("/api/dispatch/export/excel", tags=["Dispatch Manifests"])
def export_dispatch_excel(
    _user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    content = generate_dispatch_excel(db)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="ZeroSpoil_Dhaka_Dispatch_Manifest.xlsx"'},
    )


@app.get("/api/dispatch/export/pdf", tags=["Dispatch Manifests"])
def export_dispatch_pdf(
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    content = generate_dispatch_pdf(db, requested_by=user.email)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="ZeroSpoil_Dhaka_Driver_Manifest.pdf"'},
    )


# ---- 15. MCP Endpoint ----

@app.get("/api/mcp/info", tags=["MCP Governance"])
def mcp_info():
    return {
        "server_name": "zerospoil-inventory",
        "sdk": "Python FastMCP",
        "transports": ["stdio", "Streamable HTTP (/mcp)"],
        "tools": MCP_TOOLS_MANIFEST,
    }


@app.post("/mcp", tags=["MCP Governance"])
async def mcp_streamable_http(request: Request):
    payload = await request.json()
    return handle_mcp_jsonrpc(payload)
