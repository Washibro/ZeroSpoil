import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Circle, MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import { MapPin, QrCode, Recycle, Send, Store, Trophy } from "lucide-react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";

function fmtBDT(n) {
  return `৳ ${Number(n || 0).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

function makeStoreIcon(riskBdt, rank) {
  const color = riskBdt >= 25000 ? "#E11D48" : riskBdt >= 12000 ? "#D97706" : "#16A34A";
  return L.divIcon({
    className: "",
    html: `<div style="width:28px;height:28px;border-radius:9999px;background:${color};border:2px solid #fff;color:#fff;font-size:11px;font-weight:700;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(0,0,0,0.3);">${rank}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
}

function makePartnerIcon(partnerType) {
  const bg = partnerType === "biogas" ? "#0F766E" : partnerType === "compost" ? "#4D7C0F" : partnerType === "ngo_donation" ? "#0369A1" : "#B45309";
  const letter = partnerType === "biogas" ? "B" : partnerType === "compost" ? "C" : partnerType === "ngo_donation" ? "N" : "F";
  return L.divIcon({
    className: "",
    html: `<div style="width:26px;height:26px;border-radius:7px;background:${bg};border:2px solid #fff;color:#fff;font-size:11px;font-weight:700;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(0,0,0,0.28);">${letter}</div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

function MapController({ focusTarget, active }) {
  const map = useMap();
  useEffect(() => {
    if (active) {
      setTimeout(() => map.invalidateSize(), 120);
    }
  }, [active, map]);

  useEffect(() => {
    if (focusTarget?.coords) {
      map.flyTo(focusTarget.coords, 14, { duration: 0.7 });
    }
  }, [focusTarget, map]);
  return null;
}

export function MapLeaderboardTab({ onOpenQr, onNotify, onDataMutated, active = true }) {
  const { isOps } = useAuth();
  const [net, setNet] = useState(null);
  const [showTransfers, setShowTransfers] = useState(true);
  const [showRecovery, setShowRecovery] = useState(true);
  const [showWeather, setShowWeather] = useState(true);
  const [rankTab, setRankTab] = useState("supermarkets");
  const [focusTarget, setFocusTarget] = useState(null);
  const markerRefs = useRef({});

  const load = useCallback(async () => {
    try {
      const data = await api.getMapNetwork();
      setNet(data);
    } catch (err) {
      if (onNotify) onNotify(err.message || "Failed to load Dhaka network map.");
    }
  }, [onNotify]);

  useEffect(() => {
    load();
  }, [load]);

  const cartoKey = import.meta.env.VITE_CARTO_API_KEY;
  const tileUrl = cartoKey
    ? `https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=${cartoKey}`
    : "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

  const handleFlyTo = (key, coords) => {
    setFocusTarget({ key, coords, ts: Date.now() });
    setTimeout(() => {
      const m = markerRefs.current[key];
      if (m?.openPopup) m.openPopup();
    }, 650);
  };

  const handleSendTelegram = async (store) => {
    try {
      await api.proposeTelegramAlert({
        recipient_label: `${store.name} Branch Manager`,
        severity: store.at_risk_48h_bdt >= 25000 ? "critical" : "warning",
        message: `48h expiry risk at ${store.name}: ${fmtBDT(store.at_risk_48h_bdt)} (${store.risk_batches_48h} batches). Review FEFO markdowns.`,
        supermarket_id: store.id,
      });
      if (onNotify) onNotify(`Telegram alert drafted for ${store.name} (M-09 pending).`);
      if (onDataMutated) onDataMutated();
    } catch (err) {
      if (onNotify) onNotify(err.message);
    }
  };

  const validStores = useMemo(
    () => (net?.supermarkets || []).filter((s) => Number.isFinite(s.latitude) && Number.isFinite(s.longitude)),
    [net]
  );
  const validPartners = useMemo(
    () => (net?.recovery_partners || []).filter((p) => Number.isFinite(p.latitude) && Number.isFinite(p.longitude)),
    [net]
  );

  return (
    <div className="space-y-5">
      {/* City-Wide Financial Ticker */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 tabular-nums">
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[0.75rem] text-stone-500">At Risk (48h)</p>
          <p className="font-display text-[1.5rem] font-semibold text-rose-600">
            {fmtBDT(net?.ticker?.at_risk_48h_bdt || 0)}
          </p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[0.75rem] text-stone-500">Saved via Rebalancing</p>
          <p className="font-display text-[1.5rem] font-semibold text-emerald-700 dark:text-emerald-400">
            {fmtBDT(net?.ticker?.saved_via_rebalancing_bdt || 0)}
          </p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[0.75rem] text-stone-500">Diverted to Recovery</p>
          <p className="font-display text-[1.5rem] font-semibold text-teal-700 dark:text-teal-400">
            {Number(net?.ticker?.diverted_kg || 0).toFixed(1)} kg
          </p>
        </div>
      </div>

      {/* Layer Toggles */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: "t", label: "Transfer Routes", on: showTransfers, toggle: () => setShowTransfers((v) => !v) },
          { key: "r", label: "Recovery Routes", on: showRecovery, toggle: () => setShowRecovery((v) => !v) },
          { key: "w", label: "Weather Risk Zone", on: showWeather, toggle: () => setShowWeather((v) => !v) },
        ].map((btn) => (
          <button
            key={btn.key}
            type="button"
            onClick={btn.toggle}
            className={`px-3 py-1.5 rounded-lg border text-[0.75rem] font-semibold cursor-pointer transition-colors ${
              btn.on
                ? "bg-emerald-700 text-white border-emerald-700"
                : "border-stone-300 dark:border-stone-700 text-stone-600 dark:text-stone-300"
            }`}
          >
            {btn.label}
          </button>
        ))}
      </div>

      {/* Map + Dual Leaderboard Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 glass-card rounded-2xl p-3">
          <div className="relative z-10 w-full h-[480px] rounded-xl overflow-hidden border border-stone-200 dark:border-stone-800">
            <MapContainer
              center={net?.center || [23.8103, 90.4125]}
              zoom={11}
              className="h-[480px] w-full rounded-xl"
              scrollWheelZoom
            >
              <TileLayer
                url={tileUrl}
                attribution="&copy; OpenStreetMap contributors"
              />
              <MapController focusTarget={focusTarget} active={active} />

              {showWeather &&
                (net?.weather_zones || []).map((z, idx) => (
                  <Circle
                    key={idx}
                    center={z.center}
                    radius={z.radius_m}
                    pathOptions={{ color: "#EA580C", fillColor: "#EA580C", fillOpacity: 0.09, weight: 1 }}
                  >
                    <Popup>
                      <strong>{z.label}</strong>
                      <br />
                      {z.temp_c} C · {z.humidity_pct}% humidity · Spoilage {z.spoilage_mult}x
                    </Popup>
                  </Circle>
                ))}

              {showTransfers &&
                (net?.transfer_routes || []).map((r) => (
                  <Polyline
                    key={`tr-${r.id}`}
                    positions={[r.from_coords, r.to_coords]}
                    pathOptions={{ color: "#16A34A", weight: 2, dashArray: "6 6", opacity: 0.7 }}
                  >
                    <Popup>
                      <strong>Transfer</strong>: {r.from_name} → {r.to_name}
                      <br />
                      {r.quantity_kg} kg · Net +{fmtBDT(r.net_gain_bdt)} ({r.transit_minutes}m)
                    </Popup>
                  </Polyline>
                ))}

              {showRecovery &&
                (net?.recovery_routes || []).map((r) => (
                  <Polyline
                    key={`rc-${r.id}`}
                    positions={[r.from_coords, r.to_coords]}
                    pathOptions={{ color: "#0F766E", weight: 2, dashArray: "4 6", opacity: 0.75 }}
                  >
                    <Popup>
                      <strong>Recovery ({r.partner_type})</strong>: {r.from_name} → {r.to_name}
                      <br />
                      {r.diverted_kg} kg · {r.status}
                    </Popup>
                  </Polyline>
                ))}

              {validStores.map((s) => (
                <Marker
                  key={`s-${s.id}`}
                  position={[s.latitude, s.longitude]}
                  icon={makeStoreIcon(s.at_risk_48h_bdt, s.rank)}
                  ref={(el) => {
                    markerRefs.current[`s-${s.id}`] = el;
                  }}
                >
                  <Popup>
                    <div className="space-y-1.5 min-w-[170px] text-[12px]">
                      <p className="font-semibold">
                        #{s.rank} {s.name}
                      </p>
                      <p className="tabular-nums">
                        48h Risk: <strong>{fmtBDT(s.at_risk_48h_bdt)}</strong>
                        <br />
                        Waste Cut: <strong>{s.waste_reduction_pct}%</strong> · FEFO: {s.fefo_compliance_pct}%
                      </p>
                      <div className="flex gap-1.5 pt-1">
                        {onOpenQr && (
                          <button
                            type="button"
                            onClick={() => onOpenQr("")}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-stone-900 text-white text-[11px] cursor-pointer"
                          >
                            <QrCode className="w-3 h-3" /> QR
                          </button>
                        )}
                        {isOps && (
                          <button
                            type="button"
                            onClick={() => handleSendTelegram(s)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-700 text-white text-[11px] cursor-pointer"
                          >
                            <Send className="w-3 h-3" /> Send Telegram
                          </button>
                        )}
                      </div>
                    </div>
                  </Popup>
                </Marker>
              ))}

              {validPartners.map((p) => (
                <Marker
                  key={`p-${p.id}`}
                  position={[p.latitude, p.longitude]}
                  icon={makePartnerIcon(p.partner_type)}
                  ref={(el) => {
                    markerRefs.current[`p-${p.id}`] = el;
                  }}
                >
                  <Popup>
                    <div className="space-y-1 text-[12px] tabular-nums">
                      <p className="font-semibold">{p.name}</p>
                      <p className="text-stone-600">{p.partner_type.replace("_", " ")} · {p.zone}</p>
                      <p>
                        Diverted: <strong>{p.diverted_kg} kg</strong>
                        <br />
                        CO2e Avoided: <strong>{p.co2e_avoided_kg} kg</strong>
                      </p>
                    </div>
                  </Popup>
                </Marker>
              ))}
            </MapContainer>
          </div>
        </div>

        {/* Dual Sustainability Leaderboard */}
        <div className="lg:col-span-5 glass-card rounded-2xl p-4 flex flex-col max-h-[504px]">
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-stone-200 dark:border-stone-800">
            <div className="flex items-center gap-2 font-display font-semibold">
              <Trophy className="w-4 h-4 text-amber-600" />
              <span>Dual Leaderboard</span>
            </div>
            <div className="flex gap-1">
              <button
                type="button"
                onClick={() => setRankTab("supermarkets")}
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[0.75rem] font-semibold cursor-pointer ${
                  rankTab === "supermarkets" ? "bg-emerald-700 text-white" : "text-stone-500 border border-stone-200 dark:border-stone-700"
                }`}
              >
                <Store className="w-3.5 h-3.5" /> 12 Branches
              </button>
              <button
                type="button"
                onClick={() => setRankTab("partners")}
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[0.75rem] font-semibold cursor-pointer ${
                  rankTab === "partners" ? "bg-teal-700 text-white" : "text-stone-500 border border-stone-200 dark:border-stone-700"
                }`}
              >
                <Recycle className="w-3.5 h-3.5" /> 8 Partners
              </button>
            </div>
          </div>

          <div className="mt-3 flex-1 overflow-y-auto space-y-2 pr-1">
            {rankTab === "supermarkets"
              ? validStores.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => handleFlyTo(`s-${s.id}`, [s.latitude, s.longitude])}
                    className="w-full text-left rounded-xl border border-stone-200 dark:border-stone-800 hover:border-emerald-600 p-3 flex items-center justify-between gap-2 transition-colors cursor-pointer"
                  >
                    <div className="min-w-0">
                      <p className="text-[0.8125rem] font-semibold truncate">
                        #{s.rank} {s.name}
                      </p>
                      <p className="text-[0.75rem] text-stone-500 flex items-center gap-1">
                        <MapPin className="w-3 h-3 shrink-0" />
                        <span>{s.zone} · FEFO {s.fefo_compliance_pct}%</span>
                      </p>
                    </div>
                    <div className="text-right tabular-nums shrink-0">
                      <p className="text-[0.8125rem] font-semibold text-emerald-700 dark:text-emerald-400">
                        -{s.waste_reduction_pct}%
                      </p>
                      <p className="text-[0.75rem] text-stone-500">{fmtBDT(s.bdt_saved)}</p>
                    </div>
                  </button>
                ))
              : validPartners.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => handleFlyTo(`p-${p.id}`, [p.latitude, p.longitude])}
                    className="w-full text-left rounded-xl border border-stone-200 dark:border-stone-800 hover:border-teal-600 p-3 flex items-center justify-between gap-2 transition-colors cursor-pointer"
                  >
                    <div className="min-w-0">
                      <p className="text-[0.8125rem] font-semibold truncate">
                        #{p.rank} {p.name}
                      </p>
                      <p className="text-[0.75rem] text-stone-500">
                        {p.partner_type.replace("_", " ")} · {p.zone}
                      </p>
                    </div>
                    <div className="text-right tabular-nums shrink-0">
                      <p className="text-[0.8125rem] font-semibold text-teal-700 dark:text-teal-400">
                        {p.diverted_kg} kg
                      </p>
                      <p className="text-[0.75rem] text-stone-500">{p.co2e_avoided_kg} kg CO2e</p>
                    </div>
                  </button>
                ))}
          </div>
        </div>
      </div>
    </div>
  );
}
