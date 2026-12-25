import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from backend.auth import hash_password
from backend.database import Base, DATABASE_URL, SessionLocal, engine
from backend.emissions import calculate_co2e_kg, calculate_diversion_impact, get_emission_factor
from backend.models import (
    ActionProposal,
    AgentAuditLog,
    AlertNotificationLog,
    Batch,
    Delivery,
    DocsConfig,
    Product,
    RecoveryDispatch,
    RecoveryPartner,
    Return,
    Sale,
    SimulationRun,
    Supermarket,
    Transfer,
    User,
    VisionLog,
    WasteRecord,
)
from backend.services.docs_content import (
    DEFAULT_CHANGELOG,
    DEFAULT_PITCH_SECTIONS,
    DEFAULT_TEAM_MEMBERS,
    DEFAULT_WHITEPAPER_SECTIONS,
)

DATA_FILE = Path(__file__).resolve().parent / "data" / "foodkeeper_seed.json"

DHAKA_STORES = [
    {"code": "FM-GUL2", "name": "Shwapno Gulshan-2", "zone": "Gulshan", "route_corridor": "Gulshan Avenue Express", "demand_profile": "High-Income Express", "latitude": 23.7949, "longitude": 90.4143, "daily_footfall_index": 1.32},
    {"code": "FM-BAN", "name": "Agora Banani", "zone": "Banani", "route_corridor": "Kemal Ataturk Hub", "demand_profile": "Corporate & Expat", "latitude": 23.7937, "longitude": 90.4066, "daily_footfall_index": 1.24},
    {"code": "FM-DHN27", "name": "Shwapno Dhanmondi-27", "zone": "Dhanmondi", "route_corridor": "Satmasjid Road Cold Corridor", "demand_profile": "Family Dense Urban", "latitude": 23.7516, "longitude": 90.3760, "daily_footfall_index": 1.28},
    {"code": "FM-UTT7", "name": "Shwapno Uttara Sector 7", "zone": "Uttara", "route_corridor": "Airport Road North Link", "demand_profile": "Suburban Family", "latitude": 23.8692, "longitude": 90.4005, "daily_footfall_index": 1.05},
    {"code": "FM-MIR10", "name": "Agora Mirpur-10", "zone": "Mirpur", "route_corridor": "Begum Rokeya Avenue", "demand_profile": "High-Volume Value", "latitude": 23.8069, "longitude": 90.3687, "daily_footfall_index": 1.18},
    {"code": "FM-MOH", "name": "Meena Bazar Mohammadpur", "zone": "Mohammadpur", "route_corridor": "Asad Avenue West Link", "demand_profile": "Neighborhood Staple", "latitude": 23.7662, "longitude": 90.3589, "daily_footfall_index": 1.08},
    {"code": "FM-BSR", "name": "Unimart Bashundhara R/A", "zone": "Bashundhara", "route_corridor": "Kuril-Pragati Sarani", "demand_profile": "Residential Premium", "latitude": 23.8191, "longitude": 90.4526, "daily_footfall_index": 1.20},
    {"code": "FM-MBD", "name": "Daily Shopping South Banasree", "zone": "Badda / Banasree", "route_corridor": "Rampura-Badda East Link", "demand_profile": "Growing Residential", "latitude": 23.7615, "longitude": 90.4400, "daily_footfall_index": 0.94},
    {"code": "FM-MDH", "name": "Unimart Mohakhali DOHS", "zone": "Mohakhali", "route_corridor": "Airport-Mohakhali Spine", "demand_profile": "Gated Residential", "latitude": 23.7806, "longitude": 90.3976, "daily_footfall_index": 0.92},
    {"code": "FM-MTJ", "name": "Daily Shopping Motijheel", "zone": "Motijheel", "route_corridor": "Dilkusha Commercial Loop", "demand_profile": "Weekday Office Peak", "latitude": 23.7330, "longitude": 90.4172, "daily_footfall_index": 0.98},
    {"code": "FM-BLR", "name": "Agora Bailey Road", "zone": "Shantinagar", "route_corridor": "Kakrail-Bailey Corridor", "demand_profile": "Evening Family Traffic", "latitude": 23.7418, "longitude": 90.4106, "daily_footfall_index": 1.06},
    {"code": "FM-WAR", "name": "Meena Bazar Wari", "zone": "Old Dhaka", "route_corridor": "Rankin Street Heritage Link", "demand_profile": "Traditional Bulk Basket", "latitude": 23.7196, "longitude": 90.4184, "daily_footfall_index": 1.02},
]

RECOVERY_PARTNERS = [
    {"code": "RP-BIO-01", "name": "Aminbazar Biogas Hub", "partner_type": "biogas", "zone": "Aminbazar", "address": "Gabtoli-Aminbazar Waste-to-Energy Zone, Dhaka", "latitude": 23.7848, "longitude": 90.3358, "capacity_kg_day": 1400.0, "fee_bdt_per_kg": 3.5, "contact_name": "Rafiqul Islam", "contact_phone": "+8801711-002101", "energy_factor_kwh_per_kg": 0.2204, "compost_factor_kg_per_kg": 0.0},
    {"code": "RP-BIO-02", "name": "Savar Clean Energy Plant", "partner_type": "biogas", "zone": "Savar", "address": "Hemayetpur Agro-Biogas Park, Savar", "latitude": 23.8583, "longitude": 90.2667, "capacity_kg_day": 1100.0, "fee_bdt_per_kg": 3.0, "contact_name": "Sajjad Karim", "contact_phone": "+8801711-002102", "energy_factor_kwh_per_kg": 0.2204, "compost_factor_kg_per_kg": 0.0},
    {"code": "RP-CMP-01", "name": "Matuail Compost Works", "partner_type": "compost", "zone": "Matuail", "address": "Matuail Organic Recovery Facility, Jatrabari", "latitude": 23.7158, "longitude": 90.4547, "capacity_kg_day": 1600.0, "fee_bdt_per_kg": 2.5, "contact_name": "Mahmud Hasan", "contact_phone": "+8801711-002201", "energy_factor_kwh_per_kg": 0.0, "compost_factor_kg_per_kg": 0.3487},
    {"code": "RP-CMP-02", "name": "Keraniganj Organic Soil", "partner_type": "compost", "zone": "Keraniganj", "address": "Zinzira Green Soil Depot, Keraniganj", "latitude": 23.6946, "longitude": 90.3806, "capacity_kg_day": 950.0, "fee_bdt_per_kg": 2.5, "contact_name": "Nasima Begum", "contact_phone": "+8801711-002202", "energy_factor_kwh_per_kg": 0.0, "compost_factor_kg_per_kg": 0.3487},
    {"code": "RP-NGO-01", "name": "Mirpur Community Kitchen", "partner_type": "ngo_donation", "zone": "Mirpur", "address": "Mirpur-10 Relief Food Bank, Dhaka", "latitude": 23.8105, "longitude": 90.3654, "capacity_kg_day": 600.0, "fee_bdt_per_kg": 2.0, "contact_name": "Sabina Yasmin", "contact_phone": "+8801711-002301", "energy_factor_kwh_per_kg": 0.0, "compost_factor_kg_per_kg": 0.0},
    {"code": "RP-NGO-02", "name": "Old Dhaka Food Aid", "partner_type": "ngo_donation", "zone": "Old Dhaka", "address": "Chawkbazar Shared Pantry, Dhaka", "latitude": 23.7124, "longitude": 90.4052, "capacity_kg_day": 550.0, "fee_bdt_per_kg": 2.0, "contact_name": "Tariqul Alam", "contact_phone": "+8801711-002302", "energy_factor_kwh_per_kg": 0.0, "compost_factor_kg_per_kg": 0.0},
    {"code": "RP-FED-01", "name": "Gazipur Agro Feed Co-op", "partner_type": "animal_feed", "zone": "Gazipur", "address": "Joydebpur Livestock Feed Mill, Gazipur", "latitude": 23.9999, "longitude": 90.4203, "capacity_kg_day": 1200.0, "fee_bdt_per_kg": 2.0, "contact_name": "Kamrul Islam", "contact_phone": "+8801711-002401", "energy_factor_kwh_per_kg": 0.0, "compost_factor_kg_per_kg": 0.0},
    {"code": "RP-FED-02", "name": "Ashulia Farm Feed Unit", "partner_type": "animal_feed", "zone": "Ashulia", "address": "Berulia Dairy Co-op Annex, Ashulia", "latitude": 23.8965, "longitude": 90.3208, "capacity_kg_day": 900.0, "fee_bdt_per_kg": 2.0, "contact_name": "Mizanur Rahman", "contact_phone": "+8801711-002402", "energy_factor_kwh_per_kg": 0.0, "compost_factor_kg_per_kg": 0.0},
]

DRIVERS = [
    ("DM-T-11-4021", "Rafiqul Islam"),
    ("DM-T-11-4088", "Kamrul Hasan"),
    ("DM-T-14-2190", "Mizanur Rahman"),
    ("DM-T-14-3315", "Tariqul Alam"),
    ("DM-T-16-5104", "Arif Hossain"),
    ("DM-T-18-6220", "Shahidul Islam"),
]


def _assert_safe_local_reset(force_cloud: bool = False) -> None:
    parsed = urlparse(DATABASE_URL)
    host = (parsed.hostname or "").lower()
    if host not in ("localhost", "127.0.0.1", "::1") and not force_cloud:
        raise RuntimeError(
            f"Refusing destructive --reset against non-local database host '{host}'. "
            "Configure local PostgreSQL in backend/.env."
        )


def seed_database(force_reset: bool = False, force_cloud: bool = False) -> None:
    if force_reset:
        _assert_safe_local_reset(force_cloud=force_cloud)
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        if db.query(Supermarket).count() > 0 and not force_reset:
            print("Database already seeded. Run with --reset to re-seed local DB.")
            return

        rng = random.Random(2026)
        now = datetime.now(timezone.utc)

        # 1. Seed 12 Dhaka Supermarkets
        stores = [Supermarket(**s) for s in DHAKA_STORES]
        db.add_all(stores)
        db.flush()

        # 2. Seed 8 Greater Dhaka Recovery Partners
        partners = [RecoveryPartner(**p) for p in RECOVERY_PARTNERS]
        db.add_all(partners)
        db.flush()

        # 3. Seed 20 Perishable SKUs (including 5 naturally_brown_skin items)
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            foodkeeper_items = json.load(f)

        products = []
        for item in foodkeeper_items:
            products.append(
                Product(
                    sku=item["sku"],
                    name=item["name"],
                    category=item["category"],
                    brand=item["brand"],
                    packaging=item["packaging"],
                    unit=item["unit"],
                    unit_price_bdt=item["unit_price_bdt"],
                    shelf_life_hours=item["refrigerated_hours"],
                    optimal_temp_c=item["optimal_temp_c"],
                    foodkeeper_ref=item["guideline_id"],
                    co2e_factor_per_kg=get_emission_factor(item["category"]),
                    naturally_brown_skin=bool(item.get("naturally_brown_skin", False)),
                    natural_healthy_color=item.get("natural_healthy_color", ""),
                )
            )
        db.add_all(products)
        db.flush()

        # 4. Seed 108 (~110) QR-Tracked Active Batches (9 per store across 12 stores)
        # Distribution per store: 4 healthy, 2 warning (24-48h), 2 critical (<=24h), 1 spoiled (0h)
        batch_counter = 1000
        batches: list[Batch] = []
        spoiled_batches: list[tuple[Batch, Supermarket, Product]] = []
        critical_batches: list[tuple[Batch, Supermarket, Product]] = []
        warning_batches: list[tuple[Batch, Supermarket, Product]] = []
        brown_product_indices = [i for i, p in enumerate(products) if p.naturally_brown_skin]

        for s_idx, store in enumerate(stores):
            # Ensure every store carries at least 2 naturally-brown-skin SKUs + balanced mix
            chosen_indices = [
                brown_product_indices[s_idx % len(brown_product_indices)],
                brown_product_indices[(s_idx + 2) % len(brown_product_indices)],
            ]
            pool = [i for i in range(len(products)) if i not in chosen_indices]
            rng.shuffle(pool)
            chosen_indices.extend(pool[:7])

            slots = [
                ("SPOILED", 0.0, 7, 0),
                ("CRITICAL", round(rng.uniform(5.0, 14.0), 1), 6, 30 if s_idx % 2 == 0 else 0),
                ("CRITICAL", round(rng.uniform(15.0, 23.0), 1), 5, 0),
                ("CAUTION", round(rng.uniform(26.0, 38.0), 1), 4, 20 if s_idx % 3 == 0 else 0),
                ("CAUTION", round(rng.uniform(39.0, 47.0), 1), 4, 0),
                ("OPTIMAL", round(rng.uniform(62.0, 120.0), 1), 2, 0),
                ("OPTIMAL", round(rng.uniform(72.0, 160.0), 1), 2, 0),
                ("OPTIMAL", round(rng.uniform(84.0, 190.0), 1), 1, 0),
                ("OPTIMAL", round(rng.uniform(96.0, 240.0), 1), 2, 0),
            ]

            for slot_idx, p_idx in enumerate(chosen_indices):
                batch_counter += 1
                prod = products[p_idx]
                base_status, rem_h, ripeness, markdown = slots[slot_idx]
                rem_clamped = min(rem_h, float(prod.shelf_life_hours))
                init_qty = round(rng.uniform(22.0, 56.0) * store.daily_footfall_index, 1)
                curr_qty = round(init_qty * rng.uniform(0.42, 0.90), 1)
                status = "MARKDOWN_ACTIVE" if markdown > 0 else base_status
                lifecycle = (
                    "expired"
                    if base_status == "SPOILED"
                    else ("markdown" if markdown > 0 else "active")
                )
                short_code = store.code.split("-")[1]
                batch_code = f"B-{short_code}-{batch_counter}"
                qr_code = f"ZS-QR-{short_code}-{batch_counter}"

                batch = Batch(
                    batch_code=batch_code,
                    qr_code=qr_code,
                    product_id=prod.id,
                    supermarket_id=store.id,
                    received_at=now - timedelta(hours=max(3.0, prod.shelf_life_hours - rem_clamped)),
                    expires_at=now + timedelta(hours=rem_clamped),
                    remaining_hours=rem_clamped,
                    initial_qty_kg=init_qty,
                    current_qty_kg=curr_qty,
                    ripeness_stage=ripeness,
                    markdown_pct=markdown,
                    status=status,
                    lifecycle_stage=lifecycle,
                    intake_notes=f"Received via {store.route_corridor} at {prod.optimal_temp_c}",
                )
                batches.append(batch)
                if base_status == "SPOILED":
                    spoiled_batches.append((batch, store, prod))
                elif base_status == "CRITICAL":
                    critical_batches.append((batch, store, prod))
                elif base_status == "CAUTION":
                    warning_batches.append((batch, store, prod))

        db.add_all(batches)
        db.flush()

        # 5. Fast bulk-insert 60 days of POS Sales, Deliveries, Waste, Returns, Transfers
        sales_rows = []
        deliv_rows = []
        waste_rows = []
        return_rows = []
        transfer_rows = []

        deliv_counter = 5000
        store_flows = {s.id: {"rec": 0.0, "sold": 0.0, "waste": 0.0, "ret": 0.0, "tin": 0.0, "tout": 0.0, "phys": 0.0} for s in stores}
        for b in batches:
            store_flows[b.supermarket_id]["phys"] += b.current_qty_kg

        for day_offset in range(60, 0, -1):
            day_dt = now - timedelta(days=day_offset)
            # Dhaka Fri (4) & Sat (5) weekend surge (+35%)
            wknd_mult = 1.35 if day_dt.weekday() in (4, 5) else 1.0
            # Mild seasonal weather wave
            weather_mult = 0.90 if day_offset % 11 in (0, 1) else 1.03

            for s_idx, store in enumerate(stores):
                truck_id, driver_name = DRIVERS[s_idx % len(DRIVERS)]

                # 2 deliveries per store per day -> 1,440 deliveries
                for wave_i in range(2):
                    deliv_counter += 1
                    prod = products[(day_offset + wave_i * 5 + s_idx) % len(products)]
                    qty = round(rng.uniform(28.0, 62.0) * store.daily_footfall_index * wknd_mult * weather_mult, 1)
                    store_flows[store.id]["rec"] += qty
                    deliv_rows.append(
                        {
                            "delivery_code": f"DLV-{deliv_counter}",
                            "supermarket_id": store.id,
                            "product_id": prod.id,
                            "dispatched_date": day_dt,
                            "quantity_kg": qty,
                            "truck_id": truck_id,
                            "driver_name": driver_name,
                            "route_corridor": store.route_corridor,
                            "dispatch_status": "DELIVERED",
                            "approved_by_email": "manager@zerospoil.bd",
                        }
                    )

                # Daily POS sales across 8 rotated SKUs/store/day -> 5,760 sales rows
                for slot_i in range(8):
                    prod = products[(slot_i * 2 + (day_offset % 2) + s_idx) % len(products)]
                    vel = rng.uniform(5.0, 16.0) * store.daily_footfall_index * wknd_mult * weather_mult
                    disc = 20 if rng.random() < 0.16 else 0
                    if disc > 0:
                        vel *= 1.34
                    qty_sold = round(vel, 1)
                    eff_price = prod.unit_price_bdt * (1.0 - disc / 100.0)
                    store_flows[store.id]["sold"] += qty_sold
                    sales_rows.append(
                        {
                            "supermarket_id": store.id,
                            "product_id": prod.id,
                            "sale_date": day_dt,
                            "quantity_kg": qty_sold,
                            "revenue_bdt": round(qty_sold * eff_price, 2),
                            "discount_applied_pct": disc,
                        }
                    )

        waste_causes = [
            "Ambient heat acceleration (>31 C)",
            "Late FEFO shelf rotation",
            "Weekend over-allocation",
            "Cold-chain door excursion",
        ]
        for i in range(240):
            store = stores[i % len(stores)]
            prod = products[(i * 3) % len(products)]
            w_qty = round(rng.uniform(3.5, 11.5), 1)
            store_flows[store.id]["waste"] += w_qty
            waste_rows.append(
                {
                    "supermarket_id": store.id,
                    "product_id": prod.id,
                    "recorded_date": now - timedelta(days=(i % 60) + 1),
                    "quantity_kg": w_qty,
                    "financial_loss_bdt": round(w_qty * prod.unit_price_bdt, 2),
                    "co2e_kg": calculate_co2e_kg(prod.category, w_qty),
                    "cause": waste_causes[i % len(waste_causes)],
                }
            )

        return_reasons = [
            "Bruised crate during transit",
            "Near <24h store acceptance limit",
            "Broken vacuum seal on chilled tray",
        ]
        for i in range(120):
            store = stores[i % len(stores)]
            prod = products[(i * 5) % len(products)]
            r_qty = round(rng.uniform(2.0, 6.5), 1)
            store_flows[store.id]["ret"] += r_qty
            return_rows.append(
                {
                    "supermarket_id": store.id,
                    "product_id": prod.id,
                    "return_date": now - timedelta(days=(i % 60) + 1),
                    "quantity_kg": r_qty,
                    "reason": return_reasons[i % len(return_reasons)],
                }
            )

        for i in range(48):
            src = stores[i % len(stores)]
            dst = stores[(i + 2) % len(stores)]
            prod = products[(i * 2) % len(products)]
            t_qty = round(rng.uniform(14.0, 32.0), 1)
            salvage = round(t_qty * prod.unit_price_bdt * 0.85, 2)
            transit_cost = round(rng.uniform(320.0, 680.0), 2)
            store_flows[src.id]["tout"] += t_qty
            store_flows[dst.id]["tin"] += t_qty
            transfer_rows.append(
                {
                    "from_supermarket_id": src.id,
                    "to_supermarket_id": dst.id,
                    "product_id": prod.id,
                    "batch_code": None,
                    "transfer_date": now - timedelta(days=(i % 45) + 1),
                    "quantity_kg": t_qty,
                    "salvage_value_bdt": salvage,
                    "transit_cost_bdt": transit_cost,
                    "net_gain_bdt": round(salvage - transit_cost, 2),
                    "transit_minutes": rng.randint(22, 55),
                    "status": "COMPLETED",
                    "approved_by_email": "manager@zerospoil.bd",
                }
            )

        # Calibrate honest opening_stock_baseline_kg per branch (small realistic audit drift on 2 branches)
        for idx, store in enumerate(stores):
            f = store_flows[store.id]
            net_out = f["sold"] + f["waste"] + f["ret"] + f["tout"]
            drift = -19.5 if idx == 4 else (-14.2 if idx == 9 else rng.uniform(-3.0, 3.0))
            store.opening_stock_baseline_kg = round(
                max(500.0, net_out + f["phys"] - f["rec"] - f["tin"] - drift), 1
            )

        db.bulk_insert_mappings(Delivery, deliv_rows)
        db.bulk_insert_mappings(Sale, sales_rows)
        db.bulk_insert_mappings(WasteRecord, waste_rows)
        db.bulk_insert_mappings(Return, return_rows)
        db.bulk_insert_mappings(Transfer, transfer_rows)

        # 6. Seed 3-Stage 12-Store 30-Day Circular Benchmark
        db.add_all(
            [
                SimulationRun(
                    policy_name="POLICY_A_BASELINE",
                    horizon_days=30,
                    total_dispatched_kg=30000.0,
                    measured_waste_kg=5940.0,
                    waste_rate_pct=19.8,
                    financial_loss_bdt=2376000.0,
                    carbon_footprint_tonnes=14.46,
                ),
                SimulationRun(
                    policy_name="POLICY_B_ZEROSPOIL",
                    horizon_days=30,
                    total_dispatched_kg=30000.0,
                    measured_waste_kg=3630.0,
                    waste_rate_pct=12.1,
                    financial_loss_bdt=917400.0,
                    carbon_footprint_tonnes=8.70,
                ),
                SimulationRun(
                    policy_name="POLICY_C_CIRCULAR",
                    horizon_days=30,
                    total_dispatched_kg=30000.0,
                    measured_waste_kg=726.0,  # remaining landfilled after 2,904 kg diverted
                    waste_rate_pct=2.42,
                    financial_loss_bdt=917400.0,
                    carbon_footprint_tonnes=5.85,
                ),
            ]
        )

        # 7. Seed Users (admin from env, demo manager, demo recovery_partner)
        admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@zerospoil.bd").strip().lower()
        admin_password = os.getenv("SEED_ADMIN_PASSWORD", "ZeroSpoilAdmin#2026")
        admin_user = User(
            email=admin_email,
            full_name="ZeroSpoil Admin",
            password_hash=hash_password(admin_password),
            auth_provider="local",
            role="admin",
            is_demo=False,
        )
        demo_manager = User(
            email="manager@zerospoil.bd",
            full_name="Kabir Hossain",
            password_hash=hash_password("DemoManager#2026"),
            auth_provider="local",
            role="manager",
            supermarket_id=stores[0].id,
            is_demo=True,
        )
        demo_partner = User(
            email="partner@zerospoil.bd",
            full_name="Rafiqul Islam (Aminbazar Biogas)",
            password_hash=hash_password("DemoPartner#2026"),
            auth_provider="local",
            role="recovery_partner",
            partner_id=partners[0].id,
            is_demo=True,
        )
        db.add_all([admin_user, demo_manager, demo_partner])
        db.flush()

        # 8. Seed Recovery Dispatches (mix of pending, approved, dispatched, picked_up)
        rd_statuses = ["picked_up", "picked_up", "dispatched", "dispatched", "approved", "pending", "pending", "pending"]
        dispatches = []
        for idx in range(min(12, len(spoiled_batches))):
            b, st, _prod = spoiled_batches[idx]
            partner = partners[idx % len(partners)]
            impact = calculate_diversion_impact(partner.partner_type, b.current_qty_kg)
            r_status = rd_statuses[idx % len(rd_statuses)]
            hauling_saved = round(b.current_qty_kg * 5.0, 2)
            fee = round(b.current_qty_kg * partner.fee_bdt_per_kg, 2)
            dispatches.append(
                RecoveryDispatch(
                    dispatch_code=f"RCV-{2001 + idx}",
                    batch_id=b.id,
                    supermarket_id=st.id,
                    partner_id=partner.id,
                    partner_type=partner.partner_type,
                    diverted_kg=b.current_qty_kg,
                    bio_energy_kwh=impact["bio_energy_kwh"],
                    compost_kg=impact["compost_kg"],
                    co2e_avoided_kg=impact["co2e_avoided_kg"],
                    hauling_cost_saved_bdt=hauling_saved,
                    brokerage_fee_bdt=fee,
                    status=r_status,
                    approved_by_email="manager@zerospoil.bd" if r_status != "pending" else None,
                    approved_at=now - timedelta(hours=idx * 3 + 2) if r_status != "pending" else None,
                    dispatched_at=now - timedelta(hours=idx * 2 + 1) if r_status in ("dispatched", "picked_up") else None,
                    picked_up_by_email="partner@zerospoil.bd" if r_status == "picked_up" else None,
                    picked_up_at=now - timedelta(minutes=30 + idx * 15) if r_status == "picked_up" else None,
                    notes=f"Auto-matched to {partner.name} ({partner.partner_type})",
                )
            )
            if r_status == "picked_up":
                b.status = "DIVERTED"
                b.lifecycle_stage = "picked_up"
            elif r_status == "dispatched":
                b.lifecycle_stage = "dispatched"

        # Seed 3 extra ready-to-confirm pickups for demo partner (Aminbazar Biogas Hub)
        demo_biogas = partners[0]
        for extra_i, (b, st, _prod) in enumerate(critical_batches[:3]):
            impact = calculate_diversion_impact(demo_biogas.partner_type, b.current_qty_kg)
            dispatches.append(
                RecoveryDispatch(
                    dispatch_code=f"RCV-{2013 + extra_i}",
                    batch_id=b.id,
                    supermarket_id=st.id,
                    partner_id=demo_biogas.id,
                    partner_type=demo_biogas.partner_type,
                    diverted_kg=b.current_qty_kg,
                    bio_energy_kwh=impact["bio_energy_kwh"],
                    compost_kg=impact["compost_kg"],
                    co2e_avoided_kg=impact["co2e_avoided_kg"],
                    hauling_cost_saved_bdt=round(b.current_qty_kg * 5.0, 2),
                    brokerage_fee_bdt=round(b.current_qty_kg * demo_biogas.fee_bdt_per_kg, 2),
                    status="dispatched",
                    approved_by_email="manager@zerospoil.bd",
                    approved_at=now - timedelta(hours=extra_i + 2),
                    dispatched_at=now - timedelta(hours=extra_i + 1),
                    notes=f"Ready for QR pickup confirmation by {demo_biogas.name}",
                )
            )
            b.lifecycle_stage = "dispatched"
        db.add_all(dispatches)

        # 9. Seed Vision Logs (for rich QR Freshness Audit history)
        vision_samples = spoiled_batches[:3] + critical_batches[:4] + warning_batches[:3]
        v_logs = []
        for idx, (b, _st, prod) in enumerate(vision_samples):
            grade = (
                "100% SPOILED — DIVERT"
                if b.ripeness_stage >= 7
                else ("CRITICAL SPOILAGE RISK" if b.ripeness_stage >= 5 else "CAUTION — RIPENING FAST")
            )
            v_logs.append(
                VisionLog(
                    batch_id=b.id,
                    batch_code=b.batch_code,
                    product_name=prod.name,
                    engine="On-Device Edge (CIE L*a*b* + GLCM)",
                    ripeness_stage=b.ripeness_stage,
                    freshness_grade=grade,
                    estimated_remaining_hours=b.remaining_hours,
                    natural_healthy_color=prod.natural_healthy_color,
                    observed_defects="Brown skin baseline protected" if prod.naturally_brown_skin else "Surface spotting / softening detected",
                    confidence=0.89 if idx % 2 == 0 else 0.84,
                    telemetry_json=json.dumps({"L": 54.2, "a": 6.1, "b": 22.4, "glcm_roughness": 0.34, "laplacian_var": 195.0}),
                    scanned_by_email="manager@zerospoil.bd",
                    created_at=now - timedelta(hours=idx + 1),
                )
            )
        db.add_all(v_logs)

        # 10. Seed Action Proposals across DISPATCH, MARKDOWN, TRANSFER, RECOVERY
        c0 = critical_batches[0] if critical_batches else (batches[0], stores[0], products[0])
        c1 = critical_batches[1] if len(critical_batches) > 1 else c0
        s0 = spoiled_batches[0] if spoiled_batches else c0
        proposals = [
            ActionProposal(
                proposal_code="PROP-DSP-001",
                agent_name="Forecast Agent",
                action_type="DISPATCH",
                supermarket_id=stores[0].id,
                product_id=products[0].id,
                recommended_qty_kg=145.0,
                projected_savings_bdt=18400.0,
                projected_waste_avoided_kg=24.0,
                net_profit_bdt=18400.0,
                truck_id=DRIVERS[0][0],
                driver_name=DRIVERS[0][1],
                route_corridor=stores[0].route_corridor,
                explanation="Weekend lift (+35%) balanced by Open-Meteo Dhaka rain adjustment. Demand 152 + safety 18 - usable FEFO 25 = 145 kg.",
                constraints_checked="USDA 1-4 C cold-chain verified; FEFO clearance confirmed.",
                status="PENDING",
            ),
            ActionProposal(
                proposal_code="PROP-DSP-002",
                agent_name="Forecast Agent",
                action_type="DISPATCH",
                supermarket_id=stores[2].id,
                product_id=products[2].id,
                recommended_qty_kg=92.0,
                projected_savings_bdt=14200.0,
                projected_waste_avoided_kg=19.5,
                net_profit_bdt=14200.0,
                truck_id=DRIVERS[1][0],
                driver_name=DRIVERS[1][1],
                route_corridor=stores[2].route_corridor,
                explanation="Trimmed dispatch 22% vs flat push because >80% Dhaka humidity speeds tomato softening.",
                constraints_checked="10-13 C cool-zone rule applied; reconciliation balanced.",
                status="PENDING",
            ),
            ActionProposal(
                proposal_code="PROP-PRC-003",
                agent_name="Pricing Agent",
                action_type="MARKDOWN",
                supermarket_id=c0[1].id,
                product_id=c0[2].id,
                batch_code=c0[0].batch_code,
                recommended_qty_kg=c0[0].current_qty_kg,
                discount_pct=30,
                projected_savings_bdt=round(c0[0].current_qty_kg * c0[2].unit_price_bdt * 0.70 * 0.92, 2),
                projected_waste_avoided_kg=round(c0[0].current_qty_kg * 0.90, 1),
                net_profit_bdt=round(c0[0].current_qty_kg * c0[2].unit_price_bdt * 0.64, 2),
                explanation=f"Batch {c0[0].batch_code} has {c0[0].remaining_hours}h remaining. 30% markdown stays within 20–40% margin floor and recovers cash vs write-off.",
                constraints_checked="Margin floor 20-40% enforced; M-09 human sign-off required.",
                status="PENDING",
            ),
            ActionProposal(
                proposal_code="PROP-REB-004",
                agent_name="Rebalance Agent",
                action_type="TRANSFER",
                supermarket_id=stores[3].id,
                target_supermarket_id=stores[1].id,
                product_id=products[13].id,
                recommended_qty_kg=42.0,
                projected_savings_bdt=5890.0,
                projected_waste_avoided_kg=38.0,
                net_profit_bdt=5410.0,
                truck_id=DRIVERS[3][0],
                driver_name=DRIVERS[3][1],
                route_corridor="Uttara Sector 7 -> Banani (28 min)",
                explanation="Uttara excess meets Banani weekend deficit. Recovered ৳5,890 - van cost ৳480 = Net +৳5,410.",
                constraints_checked="Net transfer profit > 0; 28 min transit inside shelf-life window.",
                status="PENDING",
            ),
            ActionProposal(
                proposal_code="PROP-RCV-005",
                agent_name="Circular Recovery Agent",
                action_type="RECOVERY",
                supermarket_id=s0[1].id,
                partner_id=partners[0].id,
                product_id=s0[2].id,
                batch_code=s0[0].batch_code,
                recommended_qty_kg=s0[0].current_qty_kg,
                projected_savings_bdt=round(s0[0].current_qty_kg * 5.0, 2),
                projected_waste_avoided_kg=s0[0].current_qty_kg,
                hauling_cost_saved_bdt=round(s0[0].current_qty_kg * 5.0, 2),
                brokerage_fee_bdt=round(s0[0].current_qty_kg * partners[0].fee_bdt_per_kg, 2),
                net_profit_bdt=round(s0[0].current_qty_kg * (5.0 - partners[0].fee_bdt_per_kg), 2),
                route_corridor=f"{s0[1].zone} -> {partners[0].zone}",
                explanation=f"100% spoiled batch {s0[0].batch_code} routed to {partners[0].name} for biogas conversion instead of landfill.",
                constraints_checked="Methane avoidance verified; partner capacity available.",
                status="PENDING",
            ),
        ]
        db.add_all(proposals)

        # 11. Seed Telegram Alert Logs (Telegram-only)
        db.add_all(
            [
                AlertNotificationLog(
                    alert_code="TG-1001",
                    channel="telegram",
                    recipient_label="Shwapno Gulshan-2 Branch Manager",
                    chat_id="configured_via_env",
                    severity="critical",
                    message=f"Critical batch {c0[0].batch_code} ({c0[2].name}) at {c0[1].name} has {c0[0].remaining_hours}h left. Review 30% markdown.",
                    supermarket_id=c0[1].id,
                    batch_code=c0[0].batch_code,
                    status="logged_dry_run",
                    approved_by_email="manager@zerospoil.bd",
                    sent_at=now - timedelta(minutes=25),
                ),
                AlertNotificationLog(
                    alert_code="TG-1002",
                    channel="telegram",
                    recipient_label="Shwapno Dhanmondi-27 Branch Manager",
                    chat_id="configured_via_env",
                    severity="warning",
                    message=f"Spoiled batch {s0[0].batch_code} queued for pickup by {partners[0].name}.",
                    supermarket_id=s0[1].id,
                    batch_code=s0[0].batch_code,
                    status="pending",
                ),
            ]
        )

        # 12. Seed Audit Trail
        db.add_all(
            [
                AgentAuditLog(
                    timestamp=now - timedelta(minutes=22),
                    agent_name="Forecast Agent",
                    event_type="WEATHER_CALIBRATION",
                    summary="Ingested Dhaka Open-Meteo telemetry and recalibrated 12-branch 3-day demand curves.",
                    citation="[Open-Meteo Dhaka Live]",
                    actor_email="system@zerospoil.bd",
                ),
                AgentAuditLog(
                    timestamp=now - timedelta(minutes=15),
                    agent_name="Pricing Agent",
                    event_type="MARKDOWN_PROPOSED",
                    summary=f"Queued 30% margin-floor markdown for {c0[0].batch_code} ({c0[1].name}).",
                    citation="[USDA FoodKeeper Guideline]",
                    actor_email="system@zerospoil.bd",
                ),
                AgentAuditLog(
                    timestamp=now - timedelta(minutes=9),
                    agent_name="Rebalance Agent",
                    event_type="TRANSFER_EVALUATED",
                    summary="Validated Uttara Sector 7 -> Banani transfer (+৳5,410 net profit after van cost).",
                    citation="[PostgreSQL Store Query]",
                    actor_email="system@zerospoil.bd",
                ),
                AgentAuditLog(
                    timestamp=now - timedelta(minutes=4),
                    agent_name="Circular Recovery Agent",
                    event_type="DIVERSION_QUEUED",
                    summary=f"Matched {s0[0].batch_code} to {partners[0].name} for biogas energy recovery.",
                    citation="[Recovery Partner Network]",
                    actor_email="system@zerospoil.bd",
                ),
            ]
        )

        # 13. Seed Public /docs Config
        db.add(
            DocsConfig(
                id=1,
                is_public_enabled=True,
                force_override="auto",
                pitch_content_json=json.dumps(DEFAULT_PITCH_SECTIONS),
                whitepaper_content_json=json.dumps(DEFAULT_WHITEPAPER_SECTIONS),
                team_members_json=json.dumps(DEFAULT_TEAM_MEMBERS),
                changelog_json=json.dumps(DEFAULT_CHANGELOG),
                updated_by_email=admin_email,
                updated_at=now,
            )
        )

        db.commit()
        print("ZeroSpoil v2.1 local PostgreSQL database seeded cleanly:")
        print(f"  Supermarkets:       {db.query(Supermarket).count()}")
        print(f"  RecoveryPartners:   {db.query(RecoveryPartner).count()}")
        print(f"  Products (SKUs):    {db.query(Product).count()} (naturally_brown_skin={db.query(Product).filter(Product.naturally_brown_skin.is_(True)).count()})")
        print(f"  Batches (QR):       {db.query(Batch).count()}")
        print(f"  Deliveries:         {db.query(Delivery).count()}")
        print(f"  Sales (60d):        {db.query(Sale).count()}")
        print(f"  WasteRecords:       {db.query(WasteRecord).count()}")
        print(f"  Returns:            {db.query(Return).count()}")
        print(f"  Transfers:          {db.query(Transfer).count()}")
        print(f"  RecoveryDispatches: {db.query(RecoveryDispatch).count()}")
        print(f"  VisionLogs:         {db.query(VisionLog).count()}")
        print(f"  TelegramAlerts:     {db.query(AlertNotificationLog).count()}")
        print(f"  Proposals:          {db.query(ActionProposal).count()}")
        print(f"  Users:              {db.query(User).count()}")
        print(f"  SimulationRuns:     {db.query(SimulationRun).count()}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(
        force_reset="--reset" in sys.argv,
        force_cloud="--force-cloud" in sys.argv,
    )
