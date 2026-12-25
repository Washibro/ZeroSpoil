import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, QrCode, Recycle, Send, Truck } from "lucide-react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { InfoPill } from "./GlossaryModal";

const PARTNER_BADGE = {
  biogas: "bg-teal-50 dark:bg-teal-950/50 border-teal-300 dark:border-teal-800 text-teal-800 dark:text-teal-300",
  compost: "bg-lime-50 dark:bg-lime-950/50 border-lime-300 dark:border-lime-800 text-lime-800 dark:text-lime-300",
  ngo_donation: "bg-sky-50 dark:bg-sky-950/50 border-sky-300 dark:border-sky-800 text-sky-800 dark:text-sky-300",
  animal_feed: "bg-amber-50 dark:bg-amber-950/50 border-amber-300 dark:border-amber-800 text-amber-800 dark:text-amber-300",
};

function fmtBDT(n) {
  return `৳ ${Number(n || 0).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

export function RecoveryPortalTab({ batches = [], onOpenQr, onOpenGlossary, onNotify, onDataMutated }) {
  const { user, isOps, isPartner, isAdmin } = useAuth();
  const [dispatches, setDispatches] = useState([]);
  const [partners, setPartners] = useState([]);
  const [selectedBatch, setSelectedBatch] = useState("");
  const [selectedPartner, setSelectedPartner] = useState("");
  const [busyId, setBusyId] = useState("");

  const load = useCallback(async () => {
    try {
      const [dRes, pRes] = await Promise.all([api.getRecoveryDispatches(), api.getRecoveryPartners()]);
      setDispatches(dRes.dispatches || []);
      setPartners(pRes.partners || []);
      if (!selectedPartner && pRes.partners?.length) setSelectedPartner(String(pRes.partners[0].id));
    } catch (err) {
      if (onNotify) onNotify(err.message || "Failed to load recovery dispatches.");
    }
  }, [onNotify, selectedPartner]);

  useEffect(() => {
    load();
  }, [load]);

  const spoiledOrUrgent = (batches || []).filter(
    (b) => b.status === "SPOILED" || b.remaining_hours <= 24
  );

  const handlePropose = async (e) => {
    e.preventDefault();
    if (!selectedBatch || !selectedPartner) return;
    setBusyId("propose");
    try {
      await api.proposeRecoveryDispatch(selectedBatch, Number(selectedPartner));
      if (onNotify) onNotify(`Proposed diversion for ${selectedBatch} (M-09 pending).`);
      setSelectedBatch("");
      await load();
      if (onDataMutated) onDataMutated();
    } catch (err) {
      if (onNotify) onNotify(err.message);
    } finally {
      setBusyId("");
    }
  };

  const handleApprove = async (id, action) => {
    setBusyId(`disp-${id}`);
    try {
      await api.approveRecoveryDispatch(id, action);
      if (onNotify) onNotify(`Dispatch marked ${action}.`);
      await load();
      if (onDataMutated) onDataMutated();
    } catch (err) {
      if (onNotify) onNotify(err.message);
    } finally {
      setBusyId("");
    }
  };

  const handlePickup = async (id, code) => {
    setBusyId(`pick-${id}`);
    try {
      await api.confirmRecoveryPickup(id);
      if (onNotify) onNotify(`Pickup confirmed for ${code}. Map & leaderboard updated.`);
      await load();
      if (onDataMutated) onDataMutated();
    } catch (err) {
      if (onNotify) onNotify(err.message);
    } finally {
      setBusyId("");
    }
  };

  const totalDiverted = dispatches
    .filter((d) => d.status !== "rejected")
    .reduce((acc, d) => acc + Number(d.diverted_kg || 0), 0);
  const totalKwh = dispatches.reduce((acc, d) => acc + Number(d.bio_energy_kwh || 0), 0);
  const totalCompost = dispatches.reduce((acc, d) => acc + Number(d.compost_kg || 0), 0);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Recycle className="w-5 h-5 text-teal-700 dark:text-teal-400" />
          <h2 className="font-display text-[1.25rem] font-semibold">
            {isPartner ? "Incoming Pickups" : "Circular Recovery Hub"}
          </h2>
          {onOpenGlossary && <InfoPill termKey="circular" onOpen={onOpenGlossary} label="Circular Recovery" />}
        </div>
        {user?.partner_name && (
          <span className="text-[0.75rem] font-semibold px-3 py-1 rounded-full bg-teal-50 dark:bg-teal-950/50 border border-teal-200 dark:border-teal-800 text-teal-800 dark:text-teal-300">
            {user.partner_name}
          </span>
        )}
      </div>

      {/* Compact 3-KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 tabular-nums">
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[0.75rem] text-stone-500">Diverted Volume</p>
          <p className="font-display text-[1.625rem] font-semibold text-teal-700 dark:text-teal-400">
            {totalDiverted.toFixed(1)} kg
          </p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[0.75rem] text-stone-500">Biogas Yield</p>
          <p className="font-display text-[1.625rem] font-semibold">{totalKwh.toFixed(1)} kWh</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[0.75rem] text-stone-500">Organic Compost</p>
          <p className="font-display text-[1.625rem] font-semibold">{totalCompost.toFixed(1)} kg</p>
        </div>
      </div>

      {/* Manager Proposal Composer */}
      {isOps && (
        <form onSubmit={handlePropose} className="glass-card rounded-2xl p-4 flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[14rem]">
            <label className="block text-[0.75rem] text-stone-500 mb-1">Spoiled / Critical Batch</label>
            <select
              required
              value={selectedBatch}
              onChange={(e) => setSelectedBatch(e.target.value)}
              className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-2 text-[0.8125rem]"
            >
              <option value="">Select batch</option>
              {spoiledOrUrgent.map((b) => (
                <option key={b.batch_code} value={b.batch_code}>
                  {b.batch_code} · {b.product_name} ({b.current_qty_kg} kg · {b.status})
                </option>
              ))}
            </select>
          </div>
          <div className="flex-1 min-w-[14rem]">
            <label className="block text-[0.75rem] text-stone-500 mb-1">Recovery Partner</label>
            <select
              required
              value={selectedPartner}
              onChange={(e) => setSelectedPartner(e.target.value)}
              className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-2 text-[0.8125rem]"
            >
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.partner_type} · ৳{p.fee_bdt_per_kg}/kg)
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            disabled={busyId === "propose" || !selectedBatch}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-teal-700 hover:bg-teal-800 disabled:opacity-50 text-white text-[0.8125rem] font-semibold cursor-pointer"
          >
            <Send className="w-4 h-4" />
            <span>Route to Partner</span>
          </button>
        </form>
      )}

      {/* Dispatch Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {dispatches.map((d) => (
          <div key={d.id} className="glass-card rounded-2xl p-5 flex flex-col justify-between gap-3">
            <div className="space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`px-2 py-0.5 rounded-md border text-xs font-semibold ${PARTNER_BADGE[d.partner_type] || ""}`}>
                      {d.partner_type.replace("_", " ")}
                    </span>
                    <span className="font-mono text-[0.75rem] text-stone-500">{d.dispatch_code}</span>
                  </div>
                  <h3 className="font-display text-[1.0625rem] font-semibold mt-1">
                    {d.product_name} · {d.diverted_kg} kg
                  </h3>
                  <p className="text-[0.75rem] text-stone-600 dark:text-stone-400">
                    {d.store_name} → {d.partner_name}
                  </p>
                </div>
                <span className="px-2 py-0.5 rounded-md text-xs font-semibold border border-stone-300 dark:border-stone-700">
                  {d.status}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-[0.75rem] tabular-nums">
                <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2">
                  <p className="text-stone-500">Hauling Saved</p>
                  <p className="font-semibold text-emerald-700 dark:text-emerald-400">{fmtBDT(d.hauling_cost_saved_bdt)}</p>
                </div>
                <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2">
                  <p className="text-stone-500">Bio Fee</p>
                  <p className="font-semibold">{fmtBDT(d.brokerage_fee_bdt)}</p>
                </div>
                <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2">
                  <p className="text-stone-500">CO2e Avoided</p>
                  <p className="font-semibold text-teal-700 dark:text-teal-400">{d.co2e_avoided_kg} kg</p>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-stone-200 dark:border-stone-800">
              <button
                type="button"
                onClick={() => onOpenQr && onOpenQr(d.qr_code)}
                className="inline-flex items-center gap-1 text-[0.75rem] font-medium text-stone-600 dark:text-stone-300 hover:text-emerald-700 cursor-pointer"
              >
                <QrCode className="w-3.5 h-3.5" />
                <span>{d.qr_code}</span>
              </button>

              <div className="flex items-center gap-2">
                {isOps && d.status === "pending" && (
                  <>
                    <button
                      type="button"
                      disabled={busyId === `disp-${d.id}`}
                      onClick={() => handleApprove(d.id, "dispatched")}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-[0.75rem] font-semibold cursor-pointer"
                    >
                      <Truck className="w-3.5 h-3.5" />
                      <span>Approve</span>
                    </button>
                    <button
                      type="button"
                      disabled={busyId === `disp-${d.id}`}
                      onClick={() => handleApprove(d.id, "rejected")}
                      className="px-3 py-1.5 rounded-lg border border-rose-300 text-rose-700 text-[0.75rem] font-semibold cursor-pointer"
                    >
                      Reject
                    </button>
                  </>
                )}

                {isOps && d.status === "approved" && (
                  <button
                    type="button"
                    disabled={busyId === `disp-${d.id}`}
                    onClick={() => handleApprove(d.id, "dispatched")}
                    className="px-3 py-1.5 rounded-lg bg-teal-700 text-white text-[0.75rem] font-semibold cursor-pointer"
                  >
                    Mark Dispatched
                  </button>
                )}

                {(isPartner || isAdmin) && (d.status === "dispatched" || d.status === "approved") && (
                  <button
                    type="button"
                    disabled={busyId === `pick-${d.id}`}
                    onClick={() => handlePickup(d.id, d.dispatch_code)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-[0.75rem] font-semibold cursor-pointer"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Confirm Pickup</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        ))}
        {dispatches.length === 0 && (
          <div className="glass-card rounded-2xl p-8 text-center text-[0.8125rem] text-stone-500 col-span-full">
            No recovery dispatches queued yet.
          </div>
        )}
      </div>
    </div>
  );
}
