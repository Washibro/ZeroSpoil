from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from backend.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Supermarket(Base):
    __tablename__ = "supermarkets"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    zone = Column(String(64), nullable=False)
    route_corridor = Column(String(120), nullable=False)
    demand_profile = Column(String(64), default="Residential Balanced")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    daily_footfall_index = Column(Float, default=1.0)
    opening_stock_baseline_kg = Column(Float, default=0.0)

    batches = relationship("Batch", back_populates="supermarket")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    category = Column(String(48), nullable=False)  # Dairy, Vegetables, Fruits, Poultry, Fish, Eggs
    brand = Column(String(64), nullable=False)
    packaging = Column(String(64), nullable=False)
    unit = Column(String(24), default="kg")
    unit_price_bdt = Column(Float, nullable=False)
    shelf_life_hours = Column(Integer, nullable=False)
    optimal_temp_c = Column(String(32), nullable=False)
    foodkeeper_ref = Column(String(64), nullable=False)
    co2e_factor_per_kg = Column(Float, nullable=False)
    naturally_brown_skin = Column(Boolean, default=False, nullable=False)
    natural_healthy_color = Column(String(120), default="")

    batches = relationship("Batch", back_populates="product")


class Batch(Base):
    __tablename__ = "batches"

    id = Column(Integer, primary_key=True, index=True)
    batch_code = Column(String(48), unique=True, nullable=False, index=True)
    qr_code = Column(String(64), unique=True, nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    received_at = Column(DateTime(timezone=True), default=utc_now)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    remaining_hours = Column(Float, nullable=False)
    initial_qty_kg = Column(Float, nullable=False)
    current_qty_kg = Column(Float, nullable=False)
    ripeness_stage = Column(Integer, default=2)  # 1 (Fresh Green) to 7 (Spoiled)
    markdown_pct = Column(Integer, default=0)  # 0, 20, 30, 40
    status = Column(String(32), default="OPTIMAL")  # OPTIMAL, CAUTION, CRITICAL, MARKDOWN_ACTIVE, SPOILED, DIVERTED
    lifecycle_stage = Column(String(32), default="active")  # intake, active, markdown, transferred, dispatched, picked_up, expired
    intake_notes = Column(String(255), default="Cold-chain intake verified")

    product = relationship("Product", back_populates="batches")
    supermarket = relationship("Supermarket", back_populates="batches")


class Delivery(Base):
    __tablename__ = "deliveries"

    id = Column(Integer, primary_key=True, index=True)
    delivery_code = Column(String(48), unique=True, nullable=False)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    dispatched_date = Column(DateTime(timezone=True), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    truck_id = Column(String(32), nullable=False)
    driver_name = Column(String(80), nullable=False)
    route_corridor = Column(String(120), nullable=False)
    dispatch_status = Column(String(32), default="DELIVERED")  # PENDING, APPROVED, REJECTED, DELIVERED
    approved_by_email = Column(String(160), nullable=True)


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    sale_date = Column(DateTime(timezone=True), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    revenue_bdt = Column(Float, nullable=False)
    discount_applied_pct = Column(Integer, default=0)


class Return(Base):
    __tablename__ = "returns"

    id = Column(Integer, primary_key=True, index=True)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    return_date = Column(DateTime(timezone=True), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    reason = Column(String(120), nullable=False)


class WasteRecord(Base):
    __tablename__ = "waste_records"

    id = Column(Integer, primary_key=True, index=True)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    recorded_date = Column(DateTime(timezone=True), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    financial_loss_bdt = Column(Float, nullable=False)
    co2e_kg = Column(Float, nullable=False)
    cause = Column(String(120), nullable=False)


class Transfer(Base):
    __tablename__ = "transfers"

    id = Column(Integer, primary_key=True, index=True)
    from_supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    to_supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    batch_code = Column(String(48), nullable=True)
    transfer_date = Column(DateTime(timezone=True), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    salvage_value_bdt = Column(Float, nullable=False)
    transit_cost_bdt = Column(Float, nullable=False)
    net_gain_bdt = Column(Float, nullable=False)
    transit_minutes = Column(Integer, nullable=False)
    status = Column(String(32), default="COMPLETED")
    approved_by_email = Column(String(160), nullable=True)


class RecoveryPartner(Base):
    __tablename__ = "recovery_partners"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(140), nullable=False)
    partner_type = Column(String(32), nullable=False)  # biogas, compost, ngo_donation, animal_feed
    zone = Column(String(80), nullable=False)
    address = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    capacity_kg_day = Column(Float, default=500.0)
    fee_bdt_per_kg = Column(Float, default=3.0)
    contact_name = Column(String(100), nullable=False)
    contact_phone = Column(String(32), nullable=False)
    energy_factor_kwh_per_kg = Column(Float, default=0.0)
    compost_factor_kg_per_kg = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class RecoveryDispatch(Base):
    __tablename__ = "recovery_dispatches"

    id = Column(Integer, primary_key=True, index=True)
    dispatch_code = Column(String(48), unique=True, nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=False)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    partner_id = Column(Integer, ForeignKey("recovery_partners.id"), nullable=False)
    partner_type = Column(String(32), nullable=False)  # biogas, compost, ngo_donation, animal_feed
    diverted_kg = Column(Float, nullable=False)
    bio_energy_kwh = Column(Float, default=0.0)
    compost_kg = Column(Float, default=0.0)
    co2e_avoided_kg = Column(Float, default=0.0)
    hauling_cost_saved_bdt = Column(Float, default=0.0)
    brokerage_fee_bdt = Column(Float, default=0.0)
    status = Column(String(24), default="pending")  # pending, approved, rejected, dispatched, picked_up
    approved_by_email = Column(String(160), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    dispatched_at = Column(DateTime(timezone=True), nullable=True)
    picked_up_by_email = Column(String(160), nullable=True)
    picked_up_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(160), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    avatar_url = Column(Text, nullable=True)
    password_hash = Column(Text, nullable=True)
    google_sub = Column(String(128), unique=True, nullable=True)
    auth_provider = Column(String(16), default="local", nullable=False)  # local, google, both
    role = Column(String(24), default="manager", nullable=False)  # admin, manager, recovery_partner
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=True)
    partner_id = Column(Integer, ForeignKey("recovery_partners.id"), nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class VisionLog(Base):
    __tablename__ = "vision_logs"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id"), nullable=True)
    batch_code = Column(String(48), nullable=True, index=True)
    product_name = Column(String(120), nullable=False)
    engine = Column(String(100), nullable=False)
    ripeness_stage = Column(Integer, nullable=False)
    freshness_grade = Column(String(64), nullable=False)
    estimated_remaining_hours = Column(Float, nullable=False)
    natural_healthy_color = Column(String(120), default="")
    observed_defects = Column(Text, default="None")
    confidence = Column(Float, default=0.85)
    telemetry_json = Column(Text, default="{}")
    scanned_by_email = Column(String(160), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)


class AlertNotificationLog(Base):
    __tablename__ = "alert_notification_logs"

    id = Column(Integer, primary_key=True, index=True)
    alert_code = Column(String(48), unique=True, nullable=False, index=True)
    channel = Column(String(24), default="telegram", nullable=False)
    recipient_label = Column(String(120), nullable=False)
    chat_id = Column(String(64), default="")
    severity = Column(String(24), default="warning", nullable=False)  # info, warning, critical
    message = Column(Text, nullable=False)
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=True)
    batch_code = Column(String(48), nullable=True)
    status = Column(String(24), default="pending", nullable=False)  # pending, approved, rejected, sent, logged_dry_run, failed
    approved_by_email = Column(String(160), nullable=True)
    external_message_id = Column(String(64), nullable=True)
    error_detail = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)


class DocsConfig(Base):
    __tablename__ = "docs_config"

    id = Column(Integer, primary_key=True)
    is_public_enabled = Column(Boolean, default=True, nullable=False)
    schedule_start_at = Column(DateTime(timezone=True), nullable=True)
    schedule_end_at = Column(DateTime(timezone=True), nullable=True)
    force_override = Column(String(24), default="auto", nullable=False)  # auto, force_on, force_off
    pitch_content_json = Column(Text, default="{}")
    whitepaper_content_json = Column(Text, default="{}")
    team_members_json = Column(Text, default="[]")
    changelog_json = Column(Text, default="[]")
    updated_by_email = Column(String(160), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True, index=True)
    policy_name = Column(String(64), unique=True, nullable=False)
    horizon_days = Column(Integer, default=30)
    total_dispatched_kg = Column(Float, nullable=False)
    measured_waste_kg = Column(Float, nullable=False)
    waste_rate_pct = Column(Float, nullable=False)
    financial_loss_bdt = Column(Float, nullable=False)
    carbon_footprint_tonnes = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class ActionProposal(Base):
    """Human-in-the-Loop (M-09) approval queue for AI agent recommendations."""
    __tablename__ = "action_proposals"

    id = Column(Integer, primary_key=True, index=True)
    proposal_code = Column(String(48), unique=True, nullable=False, index=True)
    agent_name = Column(String(64), nullable=False)
    action_type = Column(String(40), nullable=False)  # DISPATCH, MARKDOWN, TRANSFER, RECOVERY, TELEGRAM_ALERT
    supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=False)
    target_supermarket_id = Column(Integer, ForeignKey("supermarkets.id"), nullable=True)
    partner_id = Column(Integer, ForeignKey("recovery_partners.id"), nullable=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    batch_code = Column(String(48), nullable=True)
    recommended_qty_kg = Column(Float, default=0.0)
    discount_pct = Column(Integer, default=0)
    projected_savings_bdt = Column(Float, default=0.0)
    projected_waste_avoided_kg = Column(Float, default=0.0)
    net_profit_bdt = Column(Float, default=0.0)
    hauling_cost_saved_bdt = Column(Float, default=0.0)
    brokerage_fee_bdt = Column(Float, default=0.0)
    truck_id = Column(String(32), nullable=True)
    driver_name = Column(String(80), nullable=True)
    route_corridor = Column(String(120), nullable=True)
    explanation = Column(Text, nullable=False)
    constraints_checked = Column(Text, nullable=False)
    status = Column(String(24), default="PENDING")  # PENDING, APPROVED, REJECTED
    decided_by = Column(String(120), nullable=True)
    approved_by_email = Column(String(160), nullable=True)
    rejected_reason = Column(Text, nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class AgentAuditLog(Base):
    """Chronological multi-agent coordination and MCP tool invocation trace."""
    __tablename__ = "agent_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, index=True)
    agent_name = Column(String(64), nullable=False)
    event_type = Column(String(48), nullable=False)
    summary = Column(Text, nullable=False)
    citation = Column(String(120), nullable=True)
    actor_email = Column(String(160), nullable=True)
