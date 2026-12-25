import base64
import io
import json
import math
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, TypedDict

import httpx
import numpy as np
from langgraph.graph import END, StateGraph
from PIL import Image, ImageOps
from pydantic import BaseModel
from sklearn.linear_model import Ridge
from sqlalchemy.orm import Session

from backend.models import (
    ActionProposal,
    AgentAuditLog,
    Batch,
    Product,
    RecoveryPartner,
    Sale,
    Supermarket,
    VisionLog,
)
from backend.services.weather import get_dhaka_weather


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ==============================================================================
# 1. FORECAST AGENT (Chronological Ridge + EMA + Open-Meteo Dhaka)
# ==============================================================================

def generate_forecasts(db: Session, store_id: Optional[int] = None) -> Dict[str, Any]:
    weather = get_dhaka_weather()
    demand_mult = weather["demand_multiplier"]
    spoilage_mult = weather["spoilage_risk_multiplier"]

    stores_q = db.query(Supermarket).order_by(Supermarket.id.asc())
    if store_id:
        stores_q = stores_q.filter(Supermarket.id == store_id)
    stores = stores_q.all()
    products = db.query(Product).order_by(Product.id.asc()).all()

    forecast_rows: List[Dict[str, Any]] = []
    total_capital_saved_bdt = 0.0
    now = datetime.now(timezone.utc)

    for store in stores:
        for prod in products:
            sales = (
                db.query(Sale)
                .filter(Sale.supermarket_id == store.id, Sale.product_id == prod.id)
                .order_by(Sale.sale_date.asc())
                .all()
            )
            if len(sales) < 5:
                continue

            y = np.array([s.quantity_kg for s in sales], dtype=float)
            X = np.array(
                [
                    [i, 1.0 if s.sale_date.weekday() in (4, 5) else 0.0, 1.0 if s.discount_applied_pct > 0 else 0.0]
                    for i, s in enumerate(sales)
                ],
                dtype=float,
            )

            split = max(3, int(len(y) * 0.8))
            model = Ridge(alpha=2.0)
            model.fit(X[:split], y[:split])

            alpha = 0.3
            ema = float(y[0])
            for val in y[1:]:
                ema = alpha * float(val) + (1.0 - alpha) * ema

            horizon_total = 0.0
            daily_preds = []
            for d in range(1, 4):
                future_dt = now + timedelta(days=d)
                is_wknd = 1.0 if future_dt.weekday() in (4, 5) else 0.0
                ridge_pred = float(model.predict([[len(y) + d, is_wknd, 0.0]])[0])
                blended = max(2.0, (0.65 * ridge_pred + 0.35 * ema) * demand_mult)
                horizon_total += blended
                daily_preds.append({"day": future_dt.strftime("%a %d %b"), "predicted_kg": round(blended, 1)})

            usable_stock = float(
                sum(
                    b.current_qty_kg
                    for b in db.query(Batch)
                    .filter(
                        Batch.supermarket_id == store.id,
                        Batch.product_id == prod.id,
                        Batch.remaining_hours > 12.0,
                        Batch.status != "DIVERTED",
                    )
                    .all()
                )
            )
            safety_stock = round((horizon_total / 3.0) * 0.25, 1)
            suggested_dispatch = round(max(0.0, horizon_total + safety_stock - usable_stock), 1)
            naive_push = round(ema * 3.0 * 1.25, 1)
            over_order_trimmed = max(0.0, naive_push - suggested_dispatch)
            working_capital_saved = round(over_order_trimmed * prod.unit_price_bdt * 0.38, 0)
            total_capital_saved_bdt += working_capital_saved

            forecast_rows.append(
                {
                    "store_id": store.id,
                    "store_name": store.name,
                    "product_id": prod.id,
                    "product_name": prod.name,
                    "category": prod.category,
                    "ema_baseline_kg_day": round(ema, 1),
                    "three_day_demand_kg": round(horizon_total, 1),
                    "usable_fefo_stock_kg": round(usable_stock, 1),
                    "safety_stock_kg": safety_stock,
                    "suggested_dispatch_kg": suggested_dispatch,
                    "working_capital_saved_bdt": working_capital_saved,
                    "weather_demand_mult": demand_mult,
                    "weather_spoilage_mult": spoilage_mult,
                    "daily_forecast": daily_preds,
                }
            )

    return {
        "model": "Ridge Regression (65%) + EMA (35%) + Open-Meteo Dhaka",
        "weather_context": weather,
        "working_capital_saved_bdt": round(total_capital_saved_bdt, 0),
        "forecasts": forecast_rows,
    }


# ==============================================================================
# 2. PRICING AGENT & REBALANCE AGENT SCANNERS (with BDT Profitability Overlays)
# ==============================================================================

def evaluate_pricing_markdowns(db: Session) -> List[Dict[str, Any]]:
    batches = (
        db.query(Batch, Product, Supermarket)
        .join(Product, Batch.product_id == Product.id)
        .join(Supermarket, Batch.supermarket_id == Supermarket.id)
        .filter(Batch.remaining_hours > 0.0, Batch.remaining_hours <= 48.0, Batch.status != "DIVERTED")
        .order_by(Batch.remaining_hours.asc())
        .all()
    )
    recs = []
    for batch, prod, store in batches:
        if batch.remaining_hours <= 16.0:
            rec_disc = 40
        elif batch.remaining_hours <= 28.0:
            rec_disc = 30
        else:
            rec_disc = 20

        unacted_risk_bdt = round(batch.current_qty_kg * prod.unit_price_bdt, 0)
        salvage_rev = round(unacted_risk_bdt * (1.0 - rec_disc / 100.0) * 0.92, 0)
        recs.append(
            {
                "batch_code": batch.batch_code,
                "qr_code": batch.qr_code,
                "store_name": store.name,
                "product_name": prod.name,
                "remaining_hours": round(batch.remaining_hours, 1),
                "current_qty_kg": round(batch.current_qty_kg, 1),
                "recommended_discount_pct": rec_disc,
                "margin_floor_guardrail": "20-40% Cap",
                "projected_salvage_bdt": salvage_rev,
                "unacted_writeoff_risk_bdt": unacted_risk_bdt,
                "sell_through_lift": "30% -> 92%",
                "reason": (
                    f"{batch.remaining_hours:.1f}h remaining (<= 48h {prod.foodkeeper_ref}). "
                    f"{rec_disc}% markdown recovers ৳{salvage_rev:,.0f} vs ৳{unacted_risk_bdt:,.0f} risk."
                ),
            }
        )
    return recs


def evaluate_rebalance_routes(db: Session) -> List[Dict[str, Any]]:
    stores = db.query(Supermarket).all()
    if len(stores) < 2:
        return []
    products = db.query(Product).all()
    candidates = []

    for prod in products:
        store_totals = []
        for s in stores:
            qty = sum(
                b.current_qty_kg
                for b in db.query(Batch)
                .filter(
                    Batch.supermarket_id == s.id,
                    Batch.product_id == prod.id,
                    Batch.remaining_hours.between(14.0, 96.0),
                    Batch.status != "DIVERTED",
                )
                .all()
            )
            store_totals.append((s, qty))

        store_totals.sort(key=lambda x: x[1], reverse=True)
        src_store, src_qty = store_totals[0]
        dst_store, dst_qty = store_totals[-1]
        if src_qty - dst_qty >= 12.0:
            dist_km = _haversine_km(src_store.latitude, src_store.longitude, dst_store.latitude, dst_store.longitude)
            transit_min = max(18, int(round(dist_km * 6.5 + 12)))
            transit_cost = round(320.0 + dist_km * 28.0, 0)
            move_qty = round((src_qty - dst_qty) * 0.45, 1)
            salvage_value = round(move_qty * prod.unit_price_bdt * 0.85, 0)
            net_gain = round(salvage_value - transit_cost, 0)
            if net_gain > 0:
                candidates.append(
                    {
                        "from_store": src_store.name,
                        "from_store_id": src_store.id,
                        "to_store": dst_store.name,
                        "to_store_id": dst_store.id,
                        "product_name": prod.name,
                        "transfer_qty_kg": move_qty,
                        "distance_km": round(dist_km, 1),
                        "salvage_revenue_bdt": salvage_value,
                        "transit_cost_bdt": transit_cost,
                        "net_rebalance_gain_bdt": net_gain,
                        "estimated_transit_min": transit_min,
                        "profitable": True,
                    }
                )
    candidates.sort(key=lambda c: c["net_rebalance_gain_bdt"], reverse=True)
    return candidates


# ==============================================================================
# 3. LANGGRAPH MULTI-AGENT ORCHESTRATOR
# ==============================================================================

class PipelineState(TypedDict):
    weather_summary: str
    forecast_count: int
    markdown_count: int
    rebalance_count: int
    handoff_trace: List[Dict[str, str]]


def run_langgraph_pipeline(db: Session, actor_email: str = "system@zerospoil.bd") -> Dict[str, Any]:
    def forecast_node(state: PipelineState) -> PipelineState:
        fc = generate_forecasts(db)
        w = fc["weather_context"]
        state["weather_summary"] = f"{w['current']['temperature_c']} C, {w['current']['humidity_pct']}% humidity ({w['current']['condition']})"
        state["forecast_count"] = len(fc["forecasts"])
        msg = f"Calibrated {len(fc['forecasts'])} Product x Store horizons ({state['weather_summary']})."
        state["handoff_trace"].append({"agent": "Forecast Agent", "action": msg})
        db.add(AgentAuditLog(agent_name="Forecast Agent", event_type="LANGGRAPH_NODE_COMPLETE", summary=msg, citation="[Open-Meteo Dhaka Live]", actor_email=actor_email))
        return state

    def pricing_node(state: PipelineState) -> PipelineState:
        recs = evaluate_pricing_markdowns(db)
        state["markdown_count"] = len(recs)
        msg = f"Flagged {len(recs)} expiring batches (<=48h) within 20-40% margin floor."
        state["handoff_trace"].append({"agent": "Pricing Agent", "action": msg})
        db.add(AgentAuditLog(agent_name="Pricing Agent", event_type="LANGGRAPH_NODE_COMPLETE", summary=msg, citation="[USDA FoodKeeper Guideline]", actor_email=actor_email))
        return state

    def rebalance_node(state: PipelineState) -> PipelineState:
        routes = evaluate_rebalance_routes(db)
        state["rebalance_count"] = len(routes)
        msg = f"Validated {len(routes)} profitable cross-store transfers awaiting M-09 sign-off."
        state["handoff_trace"].append({"agent": "Rebalance Agent", "action": msg})
        db.add(AgentAuditLog(agent_name="Rebalance Agent", event_type="LANGGRAPH_NODE_COMPLETE", summary=msg, citation="[PostgreSQL Store Query]", actor_email=actor_email))
        return state

    graph = StateGraph(PipelineState)
    graph.add_node("forecast_agent", forecast_node)
    graph.add_node("pricing_agent", pricing_node)
    graph.add_node("rebalance_agent", rebalance_node)
    graph.set_entry_point("forecast_agent")
    graph.add_edge("forecast_agent", "pricing_agent")
    graph.add_edge("pricing_agent", "rebalance_agent")
    graph.add_edge("rebalance_agent", END)

    result = graph.compile().invoke(
        {"weather_summary": "", "forecast_count": 0, "markdown_count": 0, "rebalance_count": 0, "handoff_trace": []}
    )
    db.commit()
    return result


# ==============================================================================
# 4. BROWN-PRODUCE-AWARE VISION AGENT (Edge Telemetry + Gemini -> Groq VLM)
# ==============================================================================

VISION_PRESETS: Dict[str, Dict[str, Any]] = {
    "fresh_green": {
        "preset_id": "fresh_green",
        "label": "Fresh Green (Stage 2)",
        "product": "Sagor Bananas (Green-Ripe)",
        "detected_item": "Sagor Bananas",
        "natural_healthy_color": "Lime green firm peel",
        "observed_defects": "None",
        "ripeness_stage": 2,
        "grade": "PEAK FRESHNESS",
        "estimated_remaining_hours": 108.0,
        "estimated_remaining_days": 4.5,
        "recommended_markdown_pct": 0,
        "confidence": 0.94,
        "color_ratios": {"green_pct": 68.4, "yellow_pct": 27.1, "brown_pct": 4.5},
        "recommendation": "Optimal firmness. Hold at 13-15 C; standard FEFO dispatch.",
    },
    "deshi_potato_healthy": {
        "preset_id": "deshi_potato_healthy",
        "label": "Deshi Potato (Healthy Brown)",
        "product": "Deshi Potato (Alu)",
        "detected_item": "Deshi Potato",
        "natural_healthy_color": "Dry matte earthy brown peel",
        "observed_defects": "None — natural brown skin protected",
        "ripeness_stage": 2,
        "grade": "PEAK FRESHNESS",
        "estimated_remaining_hours": 360.0,
        "estimated_remaining_days": 15.0,
        "recommended_markdown_pct": 0,
        "confidence": 0.92,
        "color_ratios": {"green_pct": 1.2, "yellow_pct": 24.5, "brown_pct": 74.3},
        "recommendation": "Natural earthy brown skin verified healthy. Zero greening or wet rot detected.",
    },
    "overripe_spotted": {
        "preset_id": "overripe_spotted",
        "label": "Overripe Spotted (Stage 6)",
        "product": "Sagor Bananas (Green-Ripe)",
        "detected_item": "Sagor Bananas",
        "natural_healthy_color": "Yellow firm peel",
        "observed_defects": "Heavy brown spotting and soft dark bruising",
        "ripeness_stage": 6,
        "grade": "CRITICAL SPOILAGE RISK",
        "estimated_remaining_hours": 14.0,
        "estimated_remaining_days": 0.6,
        "recommended_markdown_pct": 35,
        "confidence": 0.91,
        "color_ratios": {"green_pct": 2.8, "yellow_pct": 46.5, "brown_pct": 50.7},
        "recommendation": "Propose 35% markdown immediately or divert unsold units to Aminbazar Biogas Hub.",
    },
}


def _detect_mime_type(img_bytes: bytes, fallback: str = "image/jpeg") -> str:
    if img_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if img_bytes.startswith(b"RIFF") and img_bytes[8:12] == b"WEBP":
        return "image/webp"
    if img_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return fallback


def _classify_colorimetry(img_bytes: bytes, naturally_brown_skin: bool = False) -> Dict[str, Any]:
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(img_bytes))).convert("RGB")
    except Exception:
        return {
            "engine": "On-Device / Local Colorimetry",
            "is_produce_detected": False,
            "detected_item": "Invalid Image",
            "natural_healthy_color": "",
            "observed_defects": "Unreadable image format",
            "ripeness_stage": 0,
            "grade": "NO PRODUCE DETECTED",
            "estimated_remaining_hours": 0.0,
            "estimated_remaining_days": 0.0,
            "recommended_markdown_pct": 0,
            "confidence": 0.0,
            "recommendation": "Upload a valid JPEG, PNG, or WebP photo.",
            "color_ratios": {"green_pct": 0.0, "yellow_pct": 0.0, "brown_pct": 0.0},
        }

    img = img.resize((160, 160))
    rgb = np.asarray(img, dtype=np.float32)[12:148, 12:148]
    hsv = np.asarray(img.convert("HSV"), dtype=np.float32)[12:148, 12:148]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    is_produce = ((s >= 38) & (v >= 28)) | ((r > b + 8) & (r >= 25) & (v < 145) & (s >= 20))
    total = int(is_produce.sum())

    # Bug fixed: return valid defaults instead of referencing undefined variables
    if total < 80:
        return {
            "engine": "Local Colorimetry Fallback",
            "is_produce_detected": False,
            "detected_item": "No Produce Detected",
            "natural_healthy_color": "",
            "observed_defects": "Insufficient foreground produce pixels",
            "ripeness_stage": 0,
            "grade": "NO PRODUCE DETECTED",
            "estimated_remaining_hours": 0.0,
            "estimated_remaining_days": 0.0,
            "recommended_markdown_pct": 0,
            "confidence": 0.35,
            "recommendation": "Center the produce item inside the frame with even lighting.",
            "color_ratios": {"green_pct": 0.0, "yellow_pct": 0.0, "brown_pct": 0.0},
        }

    v_ref = max(125.0, float(np.percentile(v[is_produce], 85)))
    green_mask = is_produce & (h >= 44) & (h <= 117) & (s >= 40) & (v >= 35)
    healthy_red_mask = is_produce & (~green_mask) & ((h < 12) | (h >= 240)) & (s >= 105) & (v >= 0.48 * v_ref)
    brown_mask = (
        is_produce
        & (~green_mask)
        & (~healthy_red_mask)
        & (
            ((h >= 10) & (h < 44) & (v < 0.70 * v_ref))
            | (((h < 10) | (h >= 240)) & (v < 0.48 * v_ref))
            | ((r >= g) & (g >= b) & (v < 0.55 * v_ref) & (s < 140))
        )
    )
    yellow_mask = is_produce & (~green_mask) & (~brown_mask) & (healthy_red_mask | ((h >= 10) & (h < 44) & (v >= 0.70 * v_ref)))

    green_pct = round(float(green_mask.sum()) / total * 100.0, 1)
    yellow_pct = round(float(yellow_mask.sum()) / total * 100.0, 1)
    brown_pct = round(float(brown_mask.sum()) / total * 100.0, 1)

    # Wet/glossy rot proxy (very dark low-chroma or extreme specular wet patches) + mold proxy
    dark_wet_pct = round(float((is_produce & (v < 45) & (s < 70)).sum()) / total * 100.0, 1)
    fuzzy_mold_pct = round(float((is_produce & (s < 28) & (v > 175)).sum()) / total * 100.0, 1)

    if naturally_brown_skin:
        # NEVER penalize baseline brown skin on potato, ginger, red onion, sofeda, mushroom
        if dark_wet_pct >= 12.0 or fuzzy_mold_pct >= 10.0:
            stage, grade, rem_h, markdown = 6, "CRITICAL SPOILAGE RISK", 12.0, 35
            defects = f"Wet dark rot ({dark_wet_pct}%) / surface mold ({fuzzy_mold_pct}%) detected"
            rec = "Defect detected on brown-skin produce. Route spoiled units to compost/biogas."
        elif green_pct >= 18.0:
            stage, grade, rem_h, markdown = 5, "CAUTION — GREENING / SPROUT RISK", 24.0, 30
            defects = f"Greening chlorophyll shift ({green_pct}%) on brown-skin item"
            rec = "Greening detected. Remove affected pieces and propose 30% markdown."
        else:
            stage, grade, rem_h, markdown = 2, "PEAK FRESHNESS", 192.0, 0
            defects = "None — natural brown peel protected"
            rec = "Healthy matte brown skin verified. Standard cool-dry FEFO storage."
        confidence = 0.80
    elif brown_pct >= 28.0:
        stage, grade, rem_h, markdown = 6, "CRITICAL SPOILAGE RISK", 16.0, 35
        defects = f"Heavy browning ({brown_pct}%)"
        rec = "Heavy browning detected. Propose 35% markdown or route to recovery partner."
        confidence = 0.78
    elif brown_pct >= 14.0:
        stage, grade, rem_h, markdown = 5, "CAUTION — BRUISING / SPOILAGE RISK", 24.0, 30
        defects = f"Visible bruising / dark spots ({brown_pct}%)"
        rec = "Prioritize FEFO clearance with 30% markdown."
        confidence = 0.74
    elif yellow_pct >= 35.0 and green_pct < 20.0:
        stage, grade, rem_h, markdown = 4, "CAUTION — RIPENING FAST", 44.0, 20
        defects = "Ripening rapidly"
        rec = "Move to front-of-shelf FEFO display with 20% markdown."
        confidence = 0.76
    elif green_pct >= 30.0:
        stage, grade, rem_h, markdown = 2, "PEAK FRESHNESS", 96.0, 0
        defects = "None"
        rec = "Fresh chlorophyll index verified. Standard FEFO dispatch."
        confidence = 0.82
    else:
        stage, grade, rem_h, markdown = 3, "MODERATE FRESHNESS — INSPECT", 60.0, 0
        defects = "Mixed surface color"
        rec = "Monitor shelf life under recommended cold-chain temperature."
        confidence = 0.65

    return {
        "engine": "Local Colorimetry Fallback",
        "is_produce_detected": True,
        "detected_item": "Produce Sample",
        "natural_healthy_color": "Natural brown skin" if naturally_brown_skin else "Species baseline",
        "observed_defects": defects,
        "ripeness_stage": stage,
        "grade": grade,
        "estimated_remaining_hours": rem_h,
        "estimated_remaining_days": round(rem_h / 24.0, 1),
        "recommended_markdown_pct": markdown,
        "confidence": confidence,
        "recommendation": rec,
        "color_ratios": {"green_pct": green_pct, "yellow_pct": yellow_pct, "brown_pct": brown_pct},
    }


def _call_groq_vision(img_bytes: bytes, mime_type: str, prompt: str) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key.startswith("your_"):
        return None
    model_id = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b").strip()
    b64 = base64.b64encode(img_bytes).decode("ascii")
    payload = {
        "model": model_id,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            }
        ],
    }
    try:
        with httpx.Client(timeout=18.0) as client:
            resp = client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
            if resp.status_code != 200:
                return None
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            parsed["_model"] = model_id
            return parsed
    except Exception:
        return None


def analyze_vision_scan(
    db: Session,
    preset_id: Optional[str] = None,
    img_bytes: Optional[bytes] = None,
    batch_code: Optional[str] = None,
    use_gemini: bool = True,
    edge_telemetry_json: Optional[str] = None,
    qr_product_name: Optional[str] = None,
    naturally_brown_skin: Optional[bool] = None,
    scanned_by_email: Optional[str] = None,
) -> Dict[str, Any]:
    target_batch = None
    linked_prod = None
    if batch_code:
        target_batch = db.query(Batch).filter((Batch.batch_code == batch_code) | (Batch.qr_code == batch_code)).first()
        if target_batch:
            linked_prod = db.query(Product).filter(Product.id == target_batch.product_id).first()

    brown_flag = (
        bool(naturally_brown_skin)
        if naturally_brown_skin is not None
        else bool(linked_prod.naturally_brown_skin if linked_prod else False)
    )
    hint_name = qr_product_name or (linked_prod.name if linked_prod else "")

    if preset_id and preset_id in VISION_PRESETS:
        result = dict(VISION_PRESETS[preset_id])
        result["engine"] = "Presentation Preset (Calibrated)"
        result["is_produce_detected"] = True
    elif img_bytes:
        result = _classify_colorimetry(img_bytes, naturally_brown_skin=brown_flag)
        if use_gemini:
            mime_type = _detect_mime_type(img_bytes)
            prompt = (
                "You are a Dhaka supermarket cold-chain QA inspector. Respond ONLY with strict JSON containing keys: "
                "is_produce_detected (bool), detected_item (str), natural_healthy_color (str), observed_defects (str), "
                "freshness_stage (int 1-7; 0 if no produce), grade (str: 'PEAK FRESHNESS', 'CAUTION — RIPENING FAST', "
                "'CRITICAL SPOILAGE RISK', '100% SPOILED — DIVERT', or 'NO PRODUCE DETECTED'), "
                "estimated_remaining_days (float), recommended_markdown_pct (int: 0, 20, 30, 35, or 40), "
                "confidence (float 0-1), recommendation (1 concise sentence, zero emojis). "
                "CRITICAL: Do NOT penalize naturally brown-skinned fresh produce (Deshi potato, ginger, red onion, sapodilla/sofeda, button mushroom). "
                "Only flag greening, fuzzy mold, wet sunken glossy rot, deep wrinkling, or squished contour. "
                f"Linked product hint: {hint_name or 'unknown'}. Local edge telemetry: {edge_telemetry_json or 'none'}."
            )

            parsed = None
            provider_label = ""
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            if api_key and not api_key.startswith("your_"):
                from google import genai
                from google.genai import types

                class VisionSchema(BaseModel):
                    is_produce_detected: bool
                    detected_item: str
                    natural_healthy_color: str
                    observed_defects: str
                    freshness_stage: int
                    grade: str
                    estimated_remaining_days: float
                    recommended_markdown_pct: int
                    confidence: float
                    recommendation: str

                client = genai.Client(api_key=api_key)
                primary_model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
                models_to_try = list(dict.fromkeys([primary_model, "gemini-3.8-flash", "gemini-4-hydrogen", "gemini-3.5-flash-lite"]))
                for model_id in models_to_try:
                    try:
                        resp = client.models.generate_content(
                            model=model_id,
                            contents=[types.Part.from_bytes(data=img_bytes, mime_type=mime_type), prompt],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                response_schema=VisionSchema,
                            ),
                        )
                        if resp and getattr(resp, "text", None):
                            parsed = json.loads(resp.text)
                            provider_label = f"Cloud Audit (Gemini {model_id})"
                            break
                    except Exception:
                        continue

            if not parsed:
                groq_parsed = _call_groq_vision(img_bytes, mime_type, prompt)
                if groq_parsed:
                    provider_label = f"Cloud Audit (Groq {groq_parsed.pop('_model', 'qwen/qwen3.8-27b')})"
                    parsed = groq_parsed

            if parsed:
                stage = int(parsed.get("freshness_stage", parsed.get("ripeness_stage", result["ripeness_stage"])))
                rem_days = float(parsed.get("estimated_remaining_days", result["estimated_remaining_days"]))
                result.update(
                    {
                        "engine": provider_label,
                        "is_produce_detected": bool(parsed.get("is_produce_detected", True)),
                        "detected_item": parsed.get("detected_item", hint_name or "Fresh Produce"),
                        "natural_healthy_color": parsed.get("natural_healthy_color", result["natural_healthy_color"]),
                        "observed_defects": parsed.get("observed_defects", "None"),
                        "ripeness_stage": stage,
                        "grade": parsed.get("grade", result["grade"]),
                        "estimated_remaining_days": round(rem_days, 1),
                        "estimated_remaining_hours": round(max(0.0, rem_days * 24.0), 1),
                        "recommended_markdown_pct": int(parsed.get("recommended_markdown_pct", result["recommended_markdown_pct"])),
                        "confidence": round(float(parsed.get("confidence", 0.85)), 2),
                        "recommendation": parsed.get("recommendation", result["recommendation"]),
                        "gemini_inspection_note": f"{parsed.get('detected_item', 'Produce')}: {parsed.get('observed_defects', 'Checked')}",
                    }
                )
    else:
        result = dict(VISION_PRESETS["deshi_potato_healthy"])
        result["engine"] = "Preset Default"
        result["is_produce_detected"] = True

    if result.get("is_produce_detected") is False:
        result["batch_updated_in_db"] = False
        result["financial_action"] = None
        return result

    # Link urgent produce batch if none selected and critical/spoiled
    if target_batch is None and result["ripeness_stage"] >= 5:
        target_batch = (
            db.query(Batch)
            .join(Product, Batch.product_id == Product.id)
            .filter(Product.category.in_(["Fruits", "Vegetables"]), Batch.status != "DIVERTED")
            .order_by(Batch.remaining_hours.asc())
            .first()
        )
        if target_batch:
            linked_prod = db.query(Product).filter(Product.id == target_batch.product_id).first()

    # Financial Action Box handoff payload
    financial_action = None
    batch_updated = False
    if target_batch and linked_prod:
        qty = target_batch.current_qty_kg
        full_value = round(qty * linked_prod.unit_price_bdt, 0)
        if result["ripeness_stage"] >= 7 or result["estimated_remaining_hours"] <= 0:
            partner = db.query(RecoveryPartner).filter(RecoveryPartner.partner_type.in_(["biogas", "compost"])).first()
            financial_action = {
                "type": "RECOVERY",
                "label": f"Route to {partner.name if partner else 'Biogas/Compost Partner'}",
                "partner_id": partner.id if partner else None,
                "partner_name": partner.name if partner else "Aminbazar Biogas Hub",
                "hauling_saved_bdt": round(qty * 5.0, 0),
                "batch_code": target_batch.batch_code,
            }
            target_batch.status = "SPOILED"
            target_batch.remaining_hours = 0.0
        elif result["ripeness_stage"] >= 5:
            disc = result["recommended_markdown_pct"] or 30
            recover_bdt = round(full_value * (1.0 - disc / 100.0) * 0.92, 0)
            financial_action = {
                "type": "MARKDOWN",
                "label": f"Propose {disc}% Markdown (Recover ৳{recover_bdt:,.0f} vs ৳0 Write-off)",
                "discount_pct": disc,
                "recover_bdt": recover_bdt,
                "writeoff_risk_bdt": full_value,
                "batch_code": target_batch.batch_code,
            }
            target_batch.status = "CRITICAL"
            target_batch.remaining_hours = min(target_batch.remaining_hours, result["estimated_remaining_hours"])

        target_batch.ripeness_stage = result["ripeness_stage"]
        result["linked_batch_code"] = target_batch.batch_code
        result["linked_qr_code"] = target_batch.qr_code
        batch_updated = True

        # Queue M-09 markdown proposal if Stage 5-6 and not already queued
        if 5 <= result["ripeness_stage"] <= 6:
            code = f"PROP-VIS-{target_batch.batch_code}"
            if not db.query(ActionProposal).filter(ActionProposal.proposal_code == code).first():
                db.add(
                    ActionProposal(
                        proposal_code=code,
                        agent_name="Vision Inspection Agent",
                        action_type="MARKDOWN",
                        supermarket_id=target_batch.supermarket_id,
                        product_id=target_batch.product_id,
                        batch_code=target_batch.batch_code,
                        recommended_qty_kg=qty,
                        discount_pct=result["recommended_markdown_pct"] or 30,
                        projected_savings_bdt=round(full_value * 0.65, 2),
                        projected_waste_avoided_kg=round(qty * 0.88, 1),
                        net_profit_bdt=round(full_value * 0.65, 2),
                        explanation=f"Vision flagged {target_batch.batch_code} at Stage {result['ripeness_stage']} ({result['grade']}).",
                        constraints_checked="M-09 human sign-off required.",
                        status="PENDING",
                    )
                )

    db.add(
        VisionLog(
            batch_id=target_batch.id if target_batch else None,
            batch_code=target_batch.batch_code if target_batch else None,
            product_name=result.get("detected_item", hint_name or "Produce Sample"),
            engine=result["engine"],
            ripeness_stage=result["ripeness_stage"],
            freshness_grade=result["grade"],
            estimated_remaining_hours=result["estimated_remaining_hours"],
            natural_healthy_color=result.get("natural_healthy_color", ""),
            observed_defects=result.get("observed_defects", "None"),
            confidence=float(result.get("confidence", 0.8)),
            telemetry_json=edge_telemetry_json or "{}",
            scanned_by_email=scanned_by_email,
        )
    )
    db.add(
        AgentAuditLog(
            agent_name="Vision Inspection Agent",
            event_type="SHELF_RIPENESS_SCAN",
            summary=f"{result.get('detected_item', 'Sample')} -> Stage {result['ripeness_stage']} ({result['grade']}).",
            citation=f"[{result['engine']}]",
            actor_email=scanned_by_email,
        )
    )
    db.commit()

    result["batch_updated_in_db"] = batch_updated
    result["financial_action"] = financial_action
    return result
