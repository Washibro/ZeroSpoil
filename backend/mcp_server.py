import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from mcp.server.fastmcp import FastMCP
from sqlalchemy import func

from backend.database import SessionLocal
from backend.emissions import calculate_diversion_impact
from backend.models import (
    ActionProposal,
    AgentAuditLog,
    AlertNotificationLog,
    Batch,
    Delivery,
    Product,
    RecoveryDispatch,
    RecoveryPartner,
    Return,
    Sale,
    Supermarket,
    Transfer,
    WasteRecord,
)

FOODKEEPER_PATH = Path(__file__).resolve().parent / "data" / "foodkeeper_seed.json"
_FOODKEEPER_CACHE: List[Dict[str, Any]] | None = None

mcp = FastMCP("zerospoil-inventory")


def load_foodkeeper() -> List[Dict[str, Any]]:
    global _FOODKEEPER_CACHE
    if _FOODKEEPER_CACHE is None:
        with open(FOODKEEPER_PATH, "r", encoding="utf-8") as f:
            _FOODKEEPER_CACHE = json.load(f)
    return _FOODKEEPER_CACHE


def get_fefo_expiring_batches_data(max_hours: float = 48.0, store_filter: str = "") -> Dict[str, Any]:
    """Read-only PostgreSQL SELECT query for perishable batches expiring within max_hours."""
    db = SessionLocal()
    try:
        query = (
            db.query(Batch, Product, Supermarket)
            .join(Product, Batch.product_id == Product.id)
            .join(Supermarket, Batch.supermarket_id == Supermarket.id)
            .filter(Batch.remaining_hours <= max_hours, Batch.status != "DIVERTED")
            .order_by(Batch.remaining_hours.asc())
        )
        if store_filter.strip():
            query = query.filter(
                (Supermarket.name.ilike(f"%{store_filter.strip()}%"))
                | (Supermarket.zone.ilike(f"%{store_filter.strip()}%"))
            )

        rows = query.limit(40).all()
        items = []
        total_at_risk_kg = 0.0
        total_at_risk_bdt = 0.0
        for batch, prod, store in rows:
            val_bdt = round(batch.current_qty_kg * prod.unit_price_bdt, 2)
            total_at_risk_kg += batch.current_qty_kg
            total_at_risk_bdt += val_bdt
            items.append(
                {
                    "batch_code": batch.batch_code,
                    "qr_code": batch.qr_code,
                    "store": store.name,
                    "store_code": store.code,
                    "product": prod.name,
                    "category": prod.category,
                    "naturally_brown_skin": prod.naturally_brown_skin,
                    "remaining_hours": round(batch.remaining_hours, 1),
                    "current_qty_kg": round(batch.current_qty_kg, 1),
                    "value_at_risk_bdt": val_bdt,
                    "ripeness_stage": batch.ripeness_stage,
                    "markdown_pct": batch.markdown_pct,
                    "status": batch.status,
                    "foodkeeper_ref": prod.foodkeeper_ref,
                }
            )

        return {
            "tool": "get_fefo_expiring_batches",
            "permissions": "READ_ONLY_SELECT",
            "citation": "[PostgreSQL Store Query]",
            "threshold_hours": max_hours,
            "store_filter": store_filter or "ALL_DHAKA_STORES",
            "count": len(items),
            "total_at_risk_kg": round(total_at_risk_kg, 1),
            "total_at_risk_bdt": round(total_at_risk_bdt, 2),
            "batches": items,
        }
    finally:
        db.close()


def query_usda_foodkeeper_data(query: str) -> Dict[str, Any]:
    """In-memory indexed read-only lookup across USDA FoodKeeper guidelines (<5ms)."""
    records = load_foodkeeper()
    q_tokens = [t.lower() for t in query.replace(",", " ").replace("?", " ").split() if len(t) > 1]

    scored = []
    for rec in records:
        haystack = " ".join(
            [
                rec["guideline_id"],
                rec["name"],
                rec["category"],
                rec["optimal_temp_c"],
                rec["spoilage_indicators"],
                rec["dhaka_handling_rule"],
            ]
        ).lower()
        score = sum(
            2 if tok in rec["name"].lower() or tok in rec["category"].lower() else 1
            for tok in q_tokens
            if tok in haystack
        )
        if score > 0 or not q_tokens:
            scored.append((score, rec))

    scored.sort(key=lambda x: x[0], reverse=True)
    matched = [r for _, r in scored[:5]] if scored else records[:3]

    return {
        "tool": "query_usda_foodkeeper",
        "permissions": "READ_ONLY_JSON",
        "citation": "[USDA FoodKeeper Guideline]",
        "query": query,
        "matches_count": len(matched),
        "guidelines": matched,
    }


def get_store_reconciliation_data(store_filter: str = "") -> Dict[str, Any]:
    """
    Universal Inventory Reconciliation across all 12 Dhaka branches using persisted opening baselines:
    Opening + Received + Transfers In - Sold - Recorded Waste - Returns - Transfers Out = Expected Closing
    """
    db = SessionLocal()
    try:
        store_q = db.query(Supermarket).order_by(Supermarket.id.asc())
        if store_filter.strip():
            store_q = store_q.filter(
                (Supermarket.name.ilike(f"%{store_filter.strip()}%"))
                | (Supermarket.zone.ilike(f"%{store_filter.strip()}%"))
            )
        stores = store_q.all()

        results = []
        for store in stores:
            received = float(
                db.query(func.coalesce(func.sum(Delivery.quantity_kg), 0.0))
                .filter(Delivery.supermarket_id == store.id)
                .scalar()
            )
            transfers_in = float(
                db.query(func.coalesce(func.sum(Transfer.quantity_kg), 0.0))
                .filter(Transfer.to_supermarket_id == store.id)
                .scalar()
            )
            sold = float(
                db.query(func.coalesce(func.sum(Sale.quantity_kg), 0.0))
                .filter(Sale.supermarket_id == store.id)
                .scalar()
            )
            recorded_waste = float(
                db.query(func.coalesce(func.sum(WasteRecord.quantity_kg), 0.0))
                .filter(WasteRecord.supermarket_id == store.id)
                .scalar()
            )
            returns = float(
                db.query(func.coalesce(func.sum(Return.quantity_kg), 0.0))
                .filter(Return.supermarket_id == store.id)
                .scalar()
            )
            transfers_out = float(
                db.query(func.coalesce(func.sum(Transfer.quantity_kg), 0.0))
                .filter(Transfer.from_supermarket_id == store.id)
                .scalar()
            )
            physical_closing = float(
                db.query(func.coalesce(func.sum(Batch.current_qty_kg), 0.0))
                .filter(Batch.supermarket_id == store.id)
                .scalar()
            )

            opening_stock = round(float(store.opening_stock_baseline_kg or 0.0), 1)
            expected_closing = round(
                opening_stock + received + transfers_in - sold - recorded_waste - returns - transfers_out,
                1,
            )
            discrepancy_kg = round(physical_closing - expected_closing, 1)
            abs_disc = abs(discrepancy_kg)

            if abs_disc > 12.0:
                status = "DISCREPANCY_FLAGGED"
            elif abs_disc > 5.0:
                status = "REVIEW_RECOMMENDED"
            else:
                status = "RECONCILED"

            results.append(
                {
                    "store_code": store.code,
                    "store_name": store.name,
                    "zone": store.zone,
                    "opening_stock_kg": opening_stock,
                    "received_kg": round(received, 1),
                    "transfers_in_kg": round(transfers_in, 1),
                    "sold_kg": round(sold, 1),
                    "recorded_waste_kg": round(recorded_waste, 1),
                    "returns_kg": round(returns, 1),
                    "transfers_out_kg": round(transfers_out, 1),
                    "expected_closing_kg": expected_closing,
                    "physical_closing_kg": round(physical_closing, 1),
                    "discrepancy_kg": discrepancy_kg,
                    "status": status,
                }
            )

        return {
            "tool": "get_store_reconciliation",
            "permissions": "READ_ONLY_SELECT",
            "citation": "[PostgreSQL Store Query]",
            "formula": "Opening + Received + Transfers In - Sold - Recorded Waste - Returns - Transfers Out = Closing",
            "stores": results,
        }
    finally:
        db.close()


def get_leaderboard_standings_data(entity_type: str = "all") -> Dict[str, Any]:
    """Live rankings across 12 Dhaka supermarket branches and 8 Greater Dhaka recovery partners."""
    db = SessionLocal()
    try:
        supermarkets_rank = []
        partners_rank = []

        if entity_type in ("all", "supermarket", "supermarkets"):
            stores = db.query(Supermarket).all()
            for s in stores:
                waste_kg = float(
                    db.query(func.coalesce(func.sum(WasteRecord.quantity_kg), 0.0))
                    .filter(WasteRecord.supermarket_id == s.id)
                    .scalar()
                )
                sold_kg = float(
                    db.query(func.coalesce(func.sum(Sale.quantity_kg), 0.0))
                    .filter(Sale.supermarket_id == s.id)
                    .scalar()
                )
                rebal_saved = float(
                    db.query(func.coalesce(func.sum(Transfer.net_gain_bdt), 0.0))
                    .filter(Transfer.from_supermarket_id == s.id)
                    .scalar()
                )
                diverted_kg = float(
                    db.query(func.coalesce(func.sum(RecoveryDispatch.diverted_kg), 0.0))
                    .filter(
                        RecoveryDispatch.supermarket_id == s.id,
                        RecoveryDispatch.status.in_(["approved", "dispatched", "picked_up"]),
                    )
                    .scalar()
                )
                total_batches = db.query(Batch).filter(Batch.supermarket_id == s.id).count()
                risk_batches = (
                    db.query(Batch)
                    .filter(
                        Batch.supermarket_id == s.id,
                        Batch.remaining_hours <= 48.0,
                        Batch.status != "DIVERTED",
                    )
                    .count()
                )
                at_risk_bdt = float(
                    db.query(func.coalesce(func.sum(Batch.current_qty_kg * Product.unit_price_bdt), 0.0))
                    .join(Product, Batch.product_id == Product.id)
                    .filter(
                        Batch.supermarket_id == s.id,
                        Batch.remaining_hours <= 48.0,
                        Batch.status != "DIVERTED",
                    )
                    .scalar()
                )
                total_flow = max(1.0, sold_kg + waste_kg)
                waste_rate = (waste_kg / total_flow) * 100.0
                fefo_compliance = round(max(62.0, min(99.0, 100.0 - (risk_batches / max(1, total_batches)) * 45.0)), 1)
                reduction_pct = round(max(18.0, min(46.0, 44.0 - waste_rate * 2.2)), 1)
                kg_saved = round(waste_kg * (reduction_pct / 100.0) + diverted_kg, 1)
                bdt_saved = round(rebal_saved + kg_saved * 145.0, 0)

                supermarkets_rank.append(
                    {
                        "id": s.id,
                        "code": s.code,
                        "name": s.name,
                        "zone": s.zone,
                        "latitude": s.latitude,
                        "longitude": s.longitude,
                        "waste_reduction_pct": reduction_pct,
                        "fefo_compliance_pct": fefo_compliance,
                        "kg_saved": kg_saved,
                        "bdt_saved": bdt_saved,
                        "at_risk_48h_bdt": round(at_risk_bdt, 0),
                        "risk_batches_48h": risk_batches,
                        "diverted_kg": round(diverted_kg, 1),
                        "score": round(reduction_pct * 0.5 + fefo_compliance * 0.5, 1),
                    }
                )
            supermarkets_rank.sort(key=lambda r: r["score"], reverse=True)
            for rank, row in enumerate(supermarkets_rank, start=1):
                row["rank"] = rank

        if entity_type in ("all", "partner", "partners", "recovery_partner"):
            partners = db.query(RecoveryPartner).all()
            for p in partners:
                q = db.query(RecoveryDispatch).filter(
                    RecoveryDispatch.partner_id == p.id,
                    RecoveryDispatch.status.in_(["approved", "dispatched", "picked_up"]),
                )
                rows = q.all()
                diverted = sum(r.diverted_kg for r in rows)
                kwh = sum(r.bio_energy_kwh for r in rows)
                compost = sum(r.compost_kg for r in rows)
                co2e = sum(r.co2e_avoided_kg for r in rows)
                picked_up = sum(1 for r in rows if r.status == "picked_up")
                partners_rank.append(
                    {
                        "id": p.id,
                        "code": p.code,
                        "name": p.name,
                        "partner_type": p.partner_type,
                        "zone": p.zone,
                        "latitude": p.latitude,
                        "longitude": p.longitude,
                        "diverted_kg": round(diverted, 1),
                        "bio_energy_kwh": round(kwh, 1),
                        "compost_kg": round(compost, 1),
                        "co2e_avoided_kg": round(co2e, 1),
                        "pickups_completed": picked_up,
                        "capacity_kg_day": p.capacity_kg_day,
                    }
                )
            partners_rank.sort(key=lambda r: (r["diverted_kg"], r["co2e_avoided_kg"]), reverse=True)
            for rank, row in enumerate(partners_rank, start=1):
                row["rank"] = rank

        return {
            "tool": "get_leaderboard_standings",
            "permissions": "READ_ONLY_SELECT",
            "supermarkets": supermarkets_rank,
            "recovery_partners": partners_rank,
        }
    finally:
        db.close()


def send_manager_alert_data(manager_id: str, severity: str, message: str) -> Dict[str, Any]:
    """Queues a Telegram-only manager alert draft requiring M-09 human sign-off before sending."""
    clean_msg = (message or "").strip()
    if not clean_msg:
        raise ValueError("Alert message cannot be empty.")
    sev = severity.strip().lower() if severity else "warning"
    if sev not in ("info", "warning", "critical"):
        sev = "warning"
    recipient = (manager_id or "Dhaka Branch Manager").strip()

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        alert_code = f"TG-MCP-{int(now.timestamp()) % 100000}"
        alert = AlertNotificationLog(
            alert_code=alert_code,
            channel="telegram",
            recipient_label=recipient,
            chat_id="configured_via_env",
            severity=sev,
            message=clean_msg,
            status="pending",
        )
        db.add(alert)
        db.add(
            AgentAuditLog(
                agent_name="zerospoil-inventory (MCP)",
                event_type="TELEGRAM_ALERT_PROPOSED",
                summary=f"Drafted {sev} Telegram alert {alert_code} for {recipient} (awaiting M-09 approval).",
                citation="[zerospoil-inventory:send_manager_alert]",
            )
        )
        db.commit()
        db.refresh(alert)
        return {
            "tool": "send_manager_alert",
            "permissions": "M09_APPROVAL_REQUIRED",
            "channel": "telegram",
            "alert_id": alert.id,
            "alert_code": alert.alert_code,
            "recipient_label": alert.recipient_label,
            "severity": alert.severity,
            "status": alert.status,
            "message": alert.message,
        }
    finally:
        db.close()


def route_to_recovery_partner_data(batch_id: str, partner_id: int) -> Dict[str, Any]:
    """Proposes routing a spoiled or surplus batch to a Dhaka recovery partner (M-09 gated)."""
    db = SessionLocal()
    try:
        raw_batch = str(batch_id).strip()
        q = db.query(Batch)
        if raw_batch.isdigit():
            batch = q.filter(Batch.id == int(raw_batch)).first()
        else:
            batch = q.filter((Batch.batch_code == raw_batch) | (Batch.qr_code == raw_batch)).first()
        if not batch:
            raise ValueError(f"Batch '{raw_batch}' not found.")

        partner = db.query(RecoveryPartner).filter(RecoveryPartner.id == int(partner_id)).first()
        if not partner:
            raise ValueError(f"Recovery partner id '{partner_id}' not found.")

        store = db.query(Supermarket).filter(Supermarket.id == batch.supermarket_id).first()
        prod = db.query(Product).filter(Product.id == batch.product_id).first()
        impact = calculate_diversion_impact(partner.partner_type, batch.current_qty_kg)
        hauling_saved = round(batch.current_qty_kg * 5.0, 2)
        fee = round(batch.current_qty_kg * partner.fee_bdt_per_kg, 2)
        now = datetime.now(timezone.utc)
        dispatch_code = f"RCV-MCP-{int(now.timestamp()) % 100000}-{batch.id}"

        dispatch = RecoveryDispatch(
            dispatch_code=dispatch_code,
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
            notes=f"MCP proposal: {batch.batch_code} -> {partner.name} ({partner.partner_type})",
        )
        db.add(dispatch)

        prop_code = f"PROP-RCV-{batch.batch_code}-{int(now.timestamp()) % 1000}"
        proposal = ActionProposal(
            proposal_code=prop_code,
            agent_name="Circular Recovery Agent (MCP)",
            action_type="RECOVERY",
            supermarket_id=batch.supermarket_id,
            partner_id=partner.id,
            product_id=batch.product_id,
            batch_code=batch.batch_code,
            recommended_qty_kg=batch.current_qty_kg,
            projected_savings_bdt=hauling_saved,
            projected_waste_avoided_kg=batch.current_qty_kg,
            hauling_cost_saved_bdt=hauling_saved,
            brokerage_fee_bdt=fee,
            net_profit_bdt=round(hauling_saved - fee, 2),
            route_corridor=f"{store.zone if store else 'Dhaka'} -> {partner.zone}",
            explanation=(
                f"Route {batch.current_qty_kg} kg of {prod.name if prod else batch.batch_code} "
                f"to {partner.name} ({partner.partner_type}). Hauling saved ৳{hauling_saved:,.0f}, "
                f"coordination fee ৳{fee:,.0f}."
            ),
            constraints_checked="M-09 human sign-off required before dispatch.",
            status="PENDING",
        )
        db.add(proposal)
        db.add(
            AgentAuditLog(
                agent_name="zerospoil-inventory (MCP)",
                event_type="RECOVERY_PROPOSED",
                summary=f"Proposed circular diversion {dispatch_code}: {batch.batch_code} -> {partner.name}.",
                citation="[zerospoil-inventory:route_to_recovery_partner]",
            )
        )
        db.commit()
        db.refresh(dispatch)
        db.refresh(proposal)
        return {
            "tool": "route_to_recovery_partner",
            "permissions": "M09_APPROVAL_REQUIRED",
            "dispatch_id": dispatch.id,
            "dispatch_code": dispatch.dispatch_code,
            "proposal_code": proposal.proposal_code,
            "batch_code": batch.batch_code,
            "partner_name": partner.name,
            "partner_type": partner.partner_type,
            "diverted_kg": dispatch.diverted_kg,
            "co2e_avoided_kg": dispatch.co2e_avoided_kg,
            "status": dispatch.status,
        }
    finally:
        db.close()


# ---- FastMCP Tools (3 Read-Only + 2 M-09 Gated Proposals + 1 Leaderboard) ----

@mcp.tool()
def get_fefo_expiring_batches(max_hours: float = 48.0, store_filter: str = "") -> Dict[str, Any]:
    """Queries PostgreSQL 16 (read-only) for Dhaka supermarket perishable batches expiring within max_hours."""
    return get_fefo_expiring_batches_data(max_hours=max_hours, store_filter=store_filter)


@mcp.tool()
def query_usda_foodkeeper(query: str) -> Dict[str, Any]:
    """Retrieves USDA FoodKeeper storage temperatures, shelf-life limits, and Dhaka cold-chain rules."""
    return query_usda_foodkeeper_data(query=query)


@mcp.tool()
def get_store_reconciliation(store_filter: str = "") -> Dict[str, Any]:
    """Runs Universal Inventory Reconciliation across all 12 Dhaka supermarket branches."""
    return get_store_reconciliation_data(store_filter=store_filter)


@mcp.tool()
def send_manager_alert(manager_id: str, severity: str, message: str) -> Dict[str, Any]:
    """Drafts a Telegram-only manager alert awaiting M-09 human approval before outbound send."""
    return send_manager_alert_data(manager_id=manager_id, severity=severity, message=message)


@mcp.tool()
def route_to_recovery_partner(batch_id: str, partner_id: int) -> Dict[str, Any]:
    """Proposes routing a spoiled or surplus batch to a Dhaka recovery partner (M-09 approval required)."""
    return route_to_recovery_partner_data(batch_id=batch_id, partner_id=partner_id)


@mcp.tool()
def get_leaderboard_standings(entity_type: str = "all") -> Dict[str, Any]:
    """Returns live sustainability rankings for all 12 Dhaka branches and 8 recovery partners."""
    return get_leaderboard_standings_data(entity_type=entity_type)


MCP_TOOLS_MANIFEST = [
    {
        "name": "get_fefo_expiring_batches",
        "description": "Read-only PostgreSQL 16 query returning Dhaka supermarket FEFO batches expiring within <= 48h.",
        "permissions": "READ_ONLY_SELECT",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_hours": {"type": "number", "default": 48.0},
                "store_filter": {"type": "string", "default": ""},
            },
        },
    },
    {
        "name": "query_usda_foodkeeper",
        "description": "Read-only in-memory lookup of USDA FoodKeeper shelf-life limits and spoilage guidelines.",
        "permissions": "READ_ONLY_JSON",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_store_reconciliation",
        "description": "Read-only Universal Inventory Reconciliation audit across all 12 Dhaka branches.",
        "permissions": "READ_ONLY_SELECT",
        "inputSchema": {
            "type": "object",
            "properties": {"store_filter": {"type": "string", "default": ""}},
        },
    },
    {
        "name": "send_manager_alert",
        "description": "Queues a Telegram-only manager alert draft in AlertNotificationLog (M-09 approval required before sending).",
        "permissions": "M09_APPROVAL_REQUIRED",
        "inputSchema": {
            "type": "object",
            "properties": {
                "manager_id": {"type": "string"},
                "severity": {"type": "string", "enum": ["info", "warning", "critical"]},
                "message": {"type": "string"},
            },
            "required": ["manager_id", "severity", "message"],
        },
    },
    {
        "name": "route_to_recovery_partner",
        "description": "Proposes circular diversion of a spoiled/surplus batch to a recovery partner (M-09 approval required).",
        "permissions": "M09_APPROVAL_REQUIRED",
        "inputSchema": {
            "type": "object",
            "properties": {
                "batch_id": {"type": "string"},
                "partner_id": {"type": "integer"},
            },
            "required": ["batch_id", "partner_id"],
        },
    },
    {
        "name": "get_leaderboard_standings",
        "description": "Read-only live rankings for 12 Dhaka supermarket branches and 8 recovery partners.",
        "permissions": "READ_ONLY_SELECT",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity_type": {"type": "string", "enum": ["all", "supermarkets", "recovery_partners"], "default": "all"},
            },
        },
    },
]


def handle_mcp_jsonrpc(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Handles MCP Streamable HTTP JSON-RPC 2.0 requests (initialize, tools/list, tools/call)."""
    req_id = payload.get("id", 1)
    method = payload.get("method", "")
    params = payload.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "zerospoil-inventory", "version": "2.1.0"},
                "capabilities": {"tools": {"listChanged": False}},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS_MANIFEST}}

    if method == "tools/call":
        tool_name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            if tool_name == "get_fefo_expiring_batches":
                data = get_fefo_expiring_batches_data(
                    max_hours=float(args.get("max_hours", 48.0)),
                    store_filter=str(args.get("store_filter", "")),
                )
            elif tool_name == "query_usda_foodkeeper":
                data = query_usda_foodkeeper_data(query=str(args.get("query", "")))
            elif tool_name == "get_store_reconciliation":
                data = get_store_reconciliation_data(store_filter=str(args.get("store_filter", "")))
            elif tool_name == "send_manager_alert":
                data = send_manager_alert_data(
                    manager_id=str(args.get("manager_id", "")),
                    severity=str(args.get("severity", "warning")),
                    message=str(args.get("message", "")),
                )
            elif tool_name == "route_to_recovery_partner":
                data = route_to_recovery_partner_data(
                    batch_id=str(args.get("batch_id", "")),
                    partner_id=int(args.get("partner_id")),
                )
            elif tool_name == "get_leaderboard_standings":
                data = get_leaderboard_standings_data(entity_type=str(args.get("entity_type", "all")))
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Tool execution error: {exc}"},
            }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(data)}],
                "isError": False,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Unsupported MCP method: {method}"},
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
