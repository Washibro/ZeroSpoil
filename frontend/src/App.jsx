import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, Route, Routes } from "react-router-dom";
import {
  AlertTriangle,
  Camera,
  Check,
  CloudSun,
  Download,
  FileText,
  KeyRound,
  LogOut,
  Menu,
  Moon,
  QrCode,
  RefreshCw,
  Send,
  Sun,
  UserCircle2,
  X,
} from "lucide-react";
import { api } from "./lib/api";
import { useAuth } from "./lib/auth";
import { BootHydrationScreen, StartupAndLogin } from "./components/StartupAndLogin";
import { GlossaryModal, InfoPill } from "./components/GlossaryModal";
import { VisionScannerTab } from "./components/VisionScannerTab";
import { AskZeroSpoilTab } from "./components/AskZeroSpoilTab";
import { QrBatchModal } from "./components/QrBatchModal";
import { MapLeaderboardTab } from "./components/MapLeaderboardTab";
import { RecoveryPortalTab } from "./components/RecoveryPortalTab";
import { BenchmarkTab } from "./components/BenchmarkTab";
import { AboutImpactTab } from "./components/AboutImpactTab";
import { PublicDocsPage } from "./components/PublicDocsPage";
import { AppFooter } from "./components/AppFooter";

const OPS_TABS = [
  { id: "overview", label: "Overview" },
  { id: "allocation", label: "Allocation Hub" },
  { id: "benchmark", label: "Benchmark" },
  { id: "fefo", label: "FEFO Batches" },
  { id: "recovery", label: "Recovery" },
  { id: "map", label: "Map & Ranks" },
  { id: "vision", label: "Vision QA", isVision: true },
  { id: "ask", label: "Ask ZeroSpoil" },
  { id: "about", label: "About" },
];

const PARTNER_TABS = [
  { id: "recovery", label: "Incoming Pickups" },
  { id: "map", label: "Map & Ranks" },
];

function fmtBDT(amount) {
  return `৳ ${Number(amount || 0).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

function ChangePasswordModal({ open, onClose, onNotify }) {
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  if (!open) return null;

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api.changePassword(cur, next);
      setCur("");
      setNext("");
      onNotify("Password updated.");
      onClose();
    } catch (error) {
      setErr(error.message || "Failed to update password.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-950/55 p-4" onClick={onClose}>
      <div className="glass-card w-full max-w-sm rounded-2xl p-6 space-y-4" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h3 className="font-display text-[1.125rem] font-semibold">Change Password</h3>
          <button type="button" onClick={onClose} className="p-1 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>
        <form onSubmit={submit} className="space-y-3">
          <input type="password" required value={cur} onChange={(e) => setCur(e.target.value)} placeholder="Current password" className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-2 text-[0.8125rem]" />
          <input type="password" required minLength={6} value={next} onChange={(e) => setNext(e.target.value)} placeholder="New password (min 6 chars)" className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-2 text-[0.8125rem]" />
          {err && <p className="text-[0.75rem] text-rose-600">{err}</p>}
          <button type="submit" disabled={busy} className="w-full py-2 rounded-xl bg-emerald-700 text-white text-[0.8125rem] font-semibold cursor-pointer">
            {busy ? "Saving..." : "Update Password"}
          </button>
        </form>
      </div>
    </div>
  );
}

function DashboardShell({ darkMode, setDarkMode }) {
  const { user, checking, setSession, logout, isPartner, isOps } = useAuth();
  const [activeTab, setActiveTab] = useState("overview");
  const [glossaryKey, setGlossaryKey] = useState(null);
  const [qrOpen, setQrOpen] = useState(false);
  const [qrToken, setQrToken] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);

  const [hydrating, setHydrating] = useState(false);
  const [bootStage, setBootStage] = useState({ label: "AUTH", pct: 20, steps: 1 });
  const [waking, setWaking] = useState(false);

  const [overview, setOverview] = useState(null);
  const [proposalsData, setProposalsData] = useState({ proposals: [], rebalance_opportunities: [], pricing_summary: null });
  const [forecasts, setForecasts] = useState(null);
  const [benchmark, setBenchmark] = useState(null);
  const [emissions, setEmissions] = useState(null);
  const [batches, setBatches] = useState([]);
  const [stores, setStores] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [tgAlerts, setTgAlerts] = useState([]);

  const [storeFilter, setStoreFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [highlightedBatch, setHighlightedBatch] = useState("");
  const [busyAction, setBusyAction] = useState("");
  const [toast, setToast] = useState("");
  const toastTimerRef = useRef(null);

  const showToast = useCallback((msg) => {
    setToast(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToast(""), 3600);
  }, []);

  useEffect(() => {
    if (user) {
      setActiveTab(user.role === "recovery_partner" ? "recovery" : "overview");
    }
  }, [user?.role]);

  const loadAllData = useCallback(
    async (withBoot = false) => {
      if (!user || !isOps) return;
      let wakeTimer;
      if (withBoot) {
        setHydrating(true);
        setBootStage({ label: "12 BRANCHES", pct: 35, steps: 2 });
        wakeTimer = setTimeout(() => setWaking(true), 3000);
      }
      try {
        const [ov, pr, bm, em, bt, al, tg, fc] = await Promise.all([
          api.getOverview(),
          api.getProposals(),
          api.getBenchmark(),
          api.getEmissions(),
          api.getBatches(),
          api.getAuditLog(15),
          api.getTelegramAlerts(),
          api.getForecasts(),
        ]);
        if (withBoot) setBootStage({ label: "WEATHER & RECOVERY", pct: 85, steps: 3 });
        setOverview(ov);
        setProposalsData(pr);
        setBenchmark(bm);
        setEmissions(em);
        setBatches(bt.batches || []);
        setStores(bt.stores || []);
        setAuditLogs(al.logs || []);
        setTgAlerts(tg.alerts || []);
        setForecasts(fc);
        if (withBoot) setBootStage({ label: "READY", pct: 100, steps: 4 });
      } catch (err) {
        showToast(err.message || "Unable to sync with backend.");
      } finally {
        clearTimeout(wakeTimer);
        setWaking(false);
        if (withBoot) setTimeout(() => setHydrating(false), 180);
      }
    },
    [user, isOps, showToast]
  );

  useEffect(() => {
    if (user && isOps) loadAllData(true);
  }, [user?.id, isOps]);

  if (checking) {
    return <BootHydrationScreen stageLabel="AUTH CHECK" progress={30} activeSteps={1} />;
  }

  if (!user) {
    return <StartupAndLogin onAuthenticated={setSession} />;
  }

  if (hydrating && isOps) {
    return <BootHydrationScreen stageLabel={bootStage.label} progress={bootStage.pct} activeSteps={bootStage.steps} wakingServer={waking} />;
  }

  const tabs = isPartner ? PARTNER_TABS : OPS_TABS;
  const weather = overview?.weather;
  const kpis = overview?.kpis;
  const tickerAlerts = overview?.ticker_alerts || [];

  const openQr = (token = "") => {
    setQrToken(token);
    setQrOpen(true);
  };

  const handleDecision = async (id, decision) => {
    setBusyAction(`prop-${id}`);
    try {
      const res = await api.decideProposal(id, decision);
      showToast(`${res.proposal_code} ${res.status} (${res.approved_by_email}).`);
      await loadAllData(false);
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusyAction("");
    }
  };

  const handleApplyMarkdown = async (batchCode, pct) => {
    setBusyAction(`batch-${batchCode}`);
    try {
      await api.applyBatchMarkdown(batchCode, pct);
      showToast(`Approved ${pct}% markdown on ${batchCode}.`);
      await loadAllData(false);
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusyAction("");
    }
  };

  const handleTelegramDecision = async (id, decision) => {
    setBusyAction(`tg-${id}`);
    try {
      const res = await api.decideTelegramAlert(id, decision);
      showToast(`Telegram alert ${res.status} (${res.approved_by_email}).`);
      await loadAllData(false);
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusyAction("");
    }
  };

  const handleRunPipeline = async () => {
    setBusyAction("pipeline");
    try {
      const res = await api.runAgentPipeline();
      showToast(`Pipeline complete: ${res.forecast_count} forecasts, ${res.markdown_count} markdowns, ${res.rebalance_count} routes.`);
      await loadAllData(false);
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusyAction("");
    }
  };

  const filteredBatches = batches.filter((b) => {
    if (storeFilter && b.store_code !== storeFilter) return false;
    if (statusFilter && b.status !== statusFilter) return false;
    return true;
  });

  const batchBadgeStyle = (b) => {
    if (b.status === "SPOILED" || b.remaining_hours <= 0)
      return "bg-stone-900 text-white border-stone-900 dark:bg-stone-100 dark:text-stone-900";
    if (b.remaining_hours <= 24)
      return "bg-rose-50 dark:bg-rose-950/50 border-rose-300 dark:border-rose-800 text-rose-700 dark:text-rose-300";
    if (b.remaining_hours <= 48)
      return "bg-amber-50 dark:bg-amber-950/50 border-amber-300 dark:border-amber-800 text-amber-800 dark:text-amber-300";
    return "bg-emerald-50 dark:bg-emerald-950/50 border-emerald-300 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300";
  };

  return (
    <div className="w-full min-h-screen flex flex-col bg-[#FAF8F5] dark:bg-[#0F0E0D] text-[#1C1917] dark:text-[#FAFAF9]">
      {/* Role-Aware Sticky Header (z-40) */}
      <header className="print:hidden sticky top-0 z-40 glass-card border-b border-stone-200 dark:border-stone-800 px-[3%] py-2.5">
        <div className="w-full flex items-center justify-between gap-3">
          {/* Left: Logo + Status */}
          <div className="flex items-center gap-3 shrink-0">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-stone-200 dark:border-stone-700 cursor-pointer"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <img
              src="/zerospoil-logo.png"
              alt="ZeroSpoil"
              className="h-9 object-contain cursor-pointer dark:hidden print:!block"
              onClick={() => setActiveTab(isPartner ? "recovery" : "overview")}
            />
            <img
              src="/zerospoil-logo-dark.png"
              alt="ZeroSpoil"
              className="h-9 object-contain cursor-pointer hidden dark:block print:!hidden"
              onClick={() => setActiveTab(isPartner ? "recovery" : "overview")}
            />
            {weather && isOps && (
              <span className="hidden xl:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-sky-50 dark:bg-sky-950/50 border border-sky-200 dark:border-sky-800 text-[0.75rem] font-semibold text-sky-800 dark:text-sky-200 tabular-nums">
                <CloudSun className="w-3.5 h-3.5" />
                <span>{weather.current.temperature_c}°C · {weather.current.humidity_pct}%</span>
              </span>
            )}
          </div>

          {/* Center: Single-row Desktop Navigation */}
          <nav className="hidden lg:flex items-center gap-1 overflow-x-auto">
            {tabs.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[0.8125rem] font-medium whitespace-nowrap transition-colors cursor-pointer ${
                    active
                      ? "bg-emerald-700 text-white"
                      : "text-stone-700 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800"
                  }`}
                >
                  {tab.isVision && <Camera className="w-3.5 h-3.5" />}
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Right: QR Lookup, Live /docs, Theme, User Menu */}
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => openQr("")}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-stone-300 dark:border-stone-700 hover:border-emerald-600 text-[0.75rem] font-semibold cursor-pointer"
            >
              <QrCode className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">QR Lookup</span>
            </button>

            <Link
              to="/docs"
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-stone-300 dark:border-stone-700 hover:border-emerald-600 text-[0.75rem] font-semibold"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>/docs</span>
            </Link>

            <button
              type="button"
              onClick={() => setDarkMode((d) => !d)}
              className="p-2 rounded-lg border border-stone-200 dark:border-stone-700 hover:border-emerald-600 cursor-pointer"
              aria-label="Toggle theme"
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {/* User Menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setUserMenuOpen((o) => !o)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-stone-200 dark:border-stone-700 text-[0.75rem] font-semibold cursor-pointer"
              >
                <UserCircle2 className="w-4 h-4 text-emerald-700 dark:text-emerald-400" />
                <span className="hidden md:inline max-w-[7rem] truncate">{user.full_name}</span>
              </button>
              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-56 z-50 glass-card rounded-xl p-2 shadow-lg text-[0.8125rem] space-y-1">
                  <div className="px-2.5 py-2 border-b border-stone-200 dark:border-stone-800">
                    <p className="font-semibold truncate">{user.full_name}</p>
                    <p className="text-[0.75rem] text-stone-500 truncate">{user.email}</p>
                    <span className="inline-block mt-1 px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 text-xs font-semibold">
                      {user.role.replace("_", " ")}
                    </span>
                  </div>
                  {user.can_change_password && (
                    <button
                      type="button"
                      onClick={() => {
                        setUserMenuOpen(false);
                        setPwOpen(true);
                      }}
                      className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg hover:bg-stone-100 dark:hover:bg-stone-800 cursor-pointer"
                    >
                      <KeyRound className="w-3.5 h-3.5" /> Change Password
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setUserMenuOpen(false);
                      logout();
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 cursor-pointer"
                  >
                    <LogOut className="w-3.5 h-3.5" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Mobile Slide-Out Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex bg-stone-950/50" onClick={() => setDrawerOpen(false)}>
          <div className="w-64 h-full bg-[#FAF8F5] dark:bg-[#0F0E0D] border-r border-stone-200 dark:border-stone-800 p-4 space-y-2" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between pb-3 border-b border-stone-200 dark:border-stone-800">
              <span className="font-display font-semibold">Navigation</span>
              <button type="button" onClick={() => setDrawerOpen(false)} className="p-1 cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            {tabs.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setActiveTab(tab.id);
                  setDrawerOpen(false);
                }}
                className={`w-full text-left px-3 py-2 rounded-lg text-[0.875rem] font-medium cursor-pointer ${
                  activeTab === tab.id ? "bg-emerald-700 text-white" : "hover:bg-stone-100 dark:hover:bg-stone-800"
                }`}
              >
                {tab.label}
              </button>
            ))}
            <Link to="/docs" onClick={() => setDrawerOpen(false)} className="block px-3 py-2 rounded-lg text-[0.875rem] font-medium border border-stone-200 dark:border-stone-800 mt-3">
              Live Pitch &amp; /docs
            </Link>
          </div>
        </div>
      )}

      {/* Clickable Marquee Ticker (Ops only) */}
      {isOps && tickerAlerts.length > 0 && (
        <div className="print:hidden marquee-container w-full overflow-hidden border-b border-stone-200 dark:border-stone-800 bg-white/80 dark:bg-stone-950/80 py-1.5">
          <div className="marquee-track gap-6 px-4">
            {[...tickerAlerts, ...tickerAlerts].map((alert, i) => (
              <button
                key={`${alert.id}-${i}`}
                type="button"
                onClick={() => {
                  if (alert.batch_code) setHighlightedBatch(alert.batch_code);
                  setActiveTab(alert.target_tab || "fefo");
                }}
                className="inline-flex items-center gap-2 text-[0.75rem] font-medium hover:underline cursor-pointer whitespace-nowrap"
              >
                <span
                  className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-white text-xs font-semibold ${
                    alert.severity === "CRITICAL" ? "bg-rose-600" : alert.severity === "CAUTION" ? "bg-amber-600" : "bg-sky-600"
                  }`}
                >
                  {alert.severity !== "INFO" && <AlertTriangle className="w-3 h-3" />}
                  {alert.tag}
                </span>
                <span>{alert.message}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div className="print:hidden fixed bottom-5 right-5 z-50 rounded-xl bg-stone-900 dark:bg-emerald-800 text-white px-4 py-2 text-[0.8125rem] font-medium shadow-lg">
          {toast}
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 w-full px-[3%] py-6">
        {/* TAB: OVERVIEW */}
        {isOps && activeTab === "overview" && (
          <div className="space-y-6">
            {overview?.critical_banner && (
              <div className="rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-300 dark:border-rose-800 p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0" />
                  <p className="text-[0.875rem] font-semibold tabular-nums">
                    {overview.critical_banner.product} ({overview.critical_banner.batch_code}) · {overview.critical_banner.store} · {overview.critical_banner.remaining_hours}h left · {fmtBDT(overview.critical_banner.value_at_risk_bdt)} at risk
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setHighlightedBatch(overview.critical_banner.batch_code);
                    setActiveTab("fefo");
                  }}
                  className="px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-[0.8125rem] font-semibold cursor-pointer"
                >
                  Open Batch
                </button>
              </div>
            )}

            {/* 4 KPI Row */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 tabular-nums">
              <div className="glass-card rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-[0.75rem] text-stone-500">Edible Waste Cut</span>
                  <InfoPill termKey="benchmark" onOpen={setGlossaryKey} label="Benchmark" />
                </div>
                <p className="font-display text-[1.875rem] font-semibold text-emerald-700 dark:text-emerald-400 mt-1">
                  {kpis?.waste_reduction_pct ?? 38.89}%
                </p>
                <p className="text-[0.75rem] text-stone-500 mt-0.5">vs 30% target · {kpis?.food_saved_kg ?? 2310} kg saved</p>
              </div>

              <div className="glass-card rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-[0.75rem] text-stone-500">Landfill Diversion</span>
                  <InfoPill termKey="circular" onOpen={setGlossaryKey} label="Circular Recovery" />
                </div>
                <p className="font-display text-[1.875rem] font-semibold text-teal-700 dark:text-teal-400 mt-1">
                  {kpis?.landfill_diversion_pct ?? 87.78}%
                </p>
                <p className="text-[0.75rem] text-stone-500 mt-0.5">{kpis?.diverted_kg ?? 2904} kg routed to partners</p>
              </div>

              <div className="glass-card rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-[0.75rem] text-stone-500">Capital Recovered (30d)</span>
                  <InfoPill termKey="markdown" onOpen={setGlossaryKey} label="Markdown" />
                </div>
                <p className="font-display text-[1.875rem] font-semibold text-orange-600 mt-1">
                  {fmtBDT(kpis?.capital_recovered_bdt ?? 1458600)}
                </p>
                <p className="text-[0.75rem] text-stone-500 mt-0.5">12 Dhaka branches (5 chains)</p>
              </div>

              <div className="glass-card rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-[0.75rem] text-stone-500">Pending M-09 / &lt;48h</span>
                  <InfoPill termKey="hitl" onOpen={setGlossaryKey} label="M-09 Gate" />
                </div>
                <p className="font-display text-[1.875rem] font-semibold text-amber-600 mt-1">
                  {kpis?.pending_approvals ?? 0} / {kpis?.expiring_48h_count ?? 0}
                </p>
                <p className="text-[0.75rem] text-stone-500 mt-0.5">{kpis?.co2e_avoided_tonnes ?? 8.61} t CO2e avoided</p>
              </div>
            </div>

            {/* 12-Branch Reconciliation Table */}
            <div className="glass-card rounded-2xl p-5">
              <div className="flex items-center gap-2 mb-3">
                <h2 className="font-display text-[1.125rem] font-semibold">Inventory Reconciliation (12 Branches)</h2>
                <InfoPill termKey="reconciliation" onOpen={setGlossaryKey} label="Reconciliation" />
              </div>
              <div className="w-full overflow-x-auto">
                <table className="w-full text-left border-collapse text-[0.8125rem] tabular-nums">
                  <thead>
                    <tr className="border-b border-stone-200 dark:border-stone-800 text-[0.75rem] text-stone-500">
                      <th className="py-2 pr-3">Branch</th>
                      <th className="py-2 px-2 text-right">Opening</th>
                      <th className="py-2 px-2 text-right">Received</th>
                      <th className="py-2 px-2 text-right">Sold</th>
                      <th className="py-2 px-2 text-right">Waste</th>
                      <th className="py-2 px-2 text-right">Expected</th>
                      <th className="py-2 px-2 text-right">Physical</th>
                      <th className="py-2 px-2 text-right">Variance</th>
                      <th className="py-2 pl-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-200/70 dark:divide-stone-800/70">
                    {(overview?.reconciliation?.stores || []).map((row) => (
                      <tr key={row.store_code} className="hover:bg-stone-50/70 dark:hover:bg-stone-900/50">
                        <td className="py-2.5 pr-3 font-semibold">{row.store_name}</td>
                        <td className="py-2.5 px-2 text-right">{row.opening_stock_kg}</td>
                        <td className="py-2.5 px-2 text-right">{row.received_kg}</td>
                        <td className="py-2.5 px-2 text-right">{row.sold_kg}</td>
                        <td className="py-2.5 px-2 text-right text-rose-600">{row.recorded_waste_kg}</td>
                        <td className="py-2.5 px-2 text-right">{row.expected_closing_kg}</td>
                        <td className="py-2.5 px-2 text-right font-semibold">{row.physical_closing_kg}</td>
                        <td className={`py-2.5 px-2 text-right font-semibold ${Math.abs(row.discrepancy_kg) > 12 ? "text-rose-600" : "text-emerald-700 dark:text-emerald-400"}`}>
                          {row.discrepancy_kg > 0 ? `+${row.discrepancy_kg}` : row.discrepancy_kg} kg
                        </td>
                        <td className="py-2.5 pl-3">
                          <span className={`px-2 py-0.5 rounded-md text-xs font-semibold border ${row.status === "DISCREPANCY_FLAGGED" ? "bg-rose-50 dark:bg-rose-950/50 border-rose-300 text-rose-700" : "bg-emerald-50 dark:bg-emerald-950/50 border-emerald-300 text-emerald-800 dark:text-emerald-300"}`}>
                            {row.status === "DISCREPANCY_FLAGGED" ? "Audit" : "Reconciled"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Compact Audit Trail */}
            <div className="glass-card rounded-2xl p-5">
              <h3 className="font-display text-[1.0625rem] font-semibold mb-3">Recent Agent Activity</h3>
              <div className="space-y-2">
                {auditLogs.slice(0, 6).map((log) => (
                  <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-stone-200 dark:border-stone-800 px-3.5 py-2 text-[0.8125rem]">
                    <div>
                      <span className="font-semibold text-emerald-800 dark:text-emerald-300 mr-2">{log.agent_name}</span>
                      <span className="text-stone-700 dark:text-stone-300">{log.summary}</span>
                    </div>
                    {log.citation && <span className="text-xs text-stone-500">{log.citation}</span>}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* TAB: ALLOCATION HUB (with Profitability Overlays & Telegram M-09 Queue) */}
        {isOps && activeTab === "allocation" && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <h2 className="font-display text-[1.25rem] font-semibold">Allocation Hub</h2>
                <InfoPill termKey="hitl" onOpen={setGlossaryKey} label="M-09 Gate" />
                <InfoPill termKey="rebalance" onOpen={setGlossaryKey} label="Rebalancing" />
              </div>
              <div className="flex flex-wrap gap-2">
                <button type="button" onClick={handleRunPipeline} disabled={busyAction === "pipeline"} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-emerald-700 text-emerald-800 dark:text-emerald-300 text-[0.8125rem] font-semibold cursor-pointer">
                  <RefreshCw className={`w-4 h-4 ${busyAction === "pipeline" ? "animate-spin" : ""}`} />
                  <span>Re-run Agents</span>
                </button>
                <button type="button" onClick={() => api.downloadManifest("excel")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-700 text-white text-[0.8125rem] font-semibold cursor-pointer">
                  <Download className="w-4 h-4" /> Excel
                </button>
                <button type="button" onClick={() => api.downloadManifest("pdf")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-orange-600 text-white text-[0.8125rem] font-semibold cursor-pointer">
                  <Download className="w-4 h-4" /> PDF
                </button>
              </div>
            </div>

            {/* Profitability Overlays */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 tabular-nums">
              <div className="glass-card rounded-2xl p-4">
                <p className="text-[0.75rem] text-stone-500">Working Capital Saved</p>
                <p className="font-display text-[1.5rem] font-semibold text-emerald-700 dark:text-emerald-400">
                  {fmtBDT(forecasts?.working_capital_saved_bdt || 0)}
                </p>
                <p className="text-[0.75rem] text-stone-500">Weather mult {weather?.demand_multiplier ?? 1}x</p>
              </div>
              <div className="glass-card rounded-2xl p-4">
                <p className="text-[0.75rem] text-stone-500">Cash Recovered (Markdowns)</p>
                <p className="font-display text-[1.5rem] font-semibold text-orange-600">
                  {fmtBDT(proposalsData.pricing_summary?.cash_recovered_bdt || 0)}
                </p>
                <span className="inline-block mt-1 px-2 py-0.5 rounded-md bg-orange-50 dark:bg-orange-950/60 border border-orange-200 dark:border-orange-800 text-orange-700 dark:text-orange-300 text-xs font-semibold">
                  Margin Floor: {proposalsData.pricing_summary?.margin_floor || "20-40% Cap"}
                </span>
              </div>
              <div className="glass-card rounded-2xl p-4">
                <p className="text-[0.75rem] text-stone-500">Unacted Write-Off Risk</p>
                <p className="font-display text-[1.5rem] font-semibold text-rose-600">
                  {fmtBDT(proposalsData.pricing_summary?.unacted_writeoff_risk_bdt || 0)}
                </p>
                <p className="text-[0.75rem] text-stone-500">Top expiring batches</p>
              </div>
            </div>

            {/* M-09 Proposal Cards */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {(proposalsData.proposals || []).map((prop) => (
                <div key={prop.id} className="glass-card rounded-2xl p-5 flex flex-col justify-between gap-4">
                  <div className="space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-semibold px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300">
                            {prop.agent_name}
                          </span>
                          {prop.action_type === "TRANSFER" && prop.net_profit_bdt > 0 && (
                            <span className="text-xs font-semibold px-2 py-0.5 rounded-md bg-emerald-700 text-white">
                              Profitable Transfer
                            </span>
                          )}
                        </div>
                        <h3 className="font-display text-[1.0625rem] font-semibold mt-1">
                          {prop.action_type}: {prop.product_name} ({prop.recommended_qty_kg} kg)
                        </h3>
                        <p className="text-[0.75rem] text-stone-500">
                          {prop.target_store_name ? `${prop.store_name} → ${prop.target_store_name}` : prop.partner_name ? `${prop.store_name} → ${prop.partner_name}` : prop.store_name}
                        </p>
                      </div>
                      <span className="text-xs font-semibold px-2 py-0.5 rounded-md border border-stone-300 dark:border-stone-700">
                        {prop.status}
                      </span>
                    </div>

                    <p className="text-[0.8125rem] text-stone-700 dark:text-stone-300 bg-stone-50 dark:bg-stone-900 rounded-xl p-3 border border-stone-200 dark:border-stone-800">
                      {prop.explanation}
                    </p>

                    <div className="grid grid-cols-3 gap-2 text-[0.75rem] tabular-nums">
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2">
                        <p className="text-stone-500">Net Gain</p>
                        <p className="font-semibold text-emerald-700 dark:text-emerald-400">{fmtBDT(prop.net_profit_bdt)}</p>
                      </div>
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2">
                        <p className="text-stone-500">Avoided</p>
                        <p className="font-semibold">{prop.projected_waste_avoided_kg} kg</p>
                      </div>
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2">
                        <p className="text-stone-500">{prop.action_type === "RECOVERY" ? "Bio Fee" : "Discount"}</p>
                        <p className="font-semibold">{prop.action_type === "RECOVERY" ? fmtBDT(prop.brokerage_fee_bdt) : prop.discount_pct ? `${prop.discount_pct}%` : prop.truck_id || "Hub"}</p>
                      </div>
                    </div>
                  </div>

                  <div className="pt-3 border-t border-stone-200 dark:border-stone-800">
                    {prop.status === "PENDING" ? (
                      <div className="flex gap-2">
                        <button type="button" disabled={busyAction === `prop-${prop.id}`} onClick={() => handleDecision(prop.id, "APPROVED")} className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-[0.8125rem] font-semibold cursor-pointer">
                          <Check className="w-4 h-4" /> Approve
                        </button>
                        <button type="button" disabled={busyAction === `prop-${prop.id}`} onClick={() => handleDecision(prop.id, "REJECTED")} className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl border border-rose-300 text-rose-700 text-[0.8125rem] font-semibold cursor-pointer">
                          <X className="w-4 h-4" /> Reject
                        </button>
                      </div>
                    ) : (
                      <p className="text-[0.75rem] text-stone-500">
                        {prop.status} by {prop.approved_by_email || prop.decided_by}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {/* Telegram Alert Approval Queue (Telegram-only) */}
            {tgAlerts.length > 0 && (
              <div className="glass-card rounded-2xl p-5 space-y-3">
                <div className="flex items-center gap-2 font-display font-semibold">
                  <Send className="w-4 h-4 text-sky-600" />
                  <span>Telegram Alert Queue</span>
                </div>
                <div className="space-y-2">
                  {tgAlerts.slice(0, 6).map((a) => (
                    <div key={a.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-stone-200 dark:border-stone-800 px-3.5 py-2.5 text-[0.8125rem]">
                      <div className="min-w-0 flex-1">
                        <p className="font-semibold">{a.recipient_label} · <span className="text-xs text-stone-500">{a.severity}</span></p>
                        <p className="text-stone-600 dark:text-stone-400 text-[0.75rem] truncate">{a.message}</p>
                      </div>
                      {a.status === "pending" ? (
                        <div className="flex gap-1.5">
                          <button type="button" disabled={busyAction === `tg-${a.id}`} onClick={() => handleTelegramDecision(a.id, "APPROVED")} className="px-3 py-1 rounded-lg bg-sky-600 text-white text-[0.75rem] font-semibold cursor-pointer">
                            Send Telegram
                          </button>
                          <button type="button" disabled={busyAction === `tg-${a.id}`} onClick={() => handleTelegramDecision(a.id, "REJECTED")} className="px-2.5 py-1 rounded-lg border border-rose-300 text-rose-700 text-[0.75rem] cursor-pointer">
                            Reject
                          </button>
                        </div>
                      ) : (
                        <span className="text-[0.75rem] text-stone-500 font-mono">{a.status}</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB: BENCHMARK */}
        {isOps && activeTab === "benchmark" && (
          <BenchmarkTab benchmark={benchmark} emissions={emissions} onOpenGlossary={setGlossaryKey} />
        )}

        {/* TAB: FEFO BATCHES (All 108 rows, dynamic 12-branch filter, QR codes) */}
        {isOps && activeTab === "fefo" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <h2 className="font-display text-[1.25rem] font-semibold">FEFO Batches ({filteredBatches.length})</h2>
                <InfoPill termKey="fefo" onOpen={setGlossaryKey} label="FEFO" />
              </div>
              <div className="flex flex-wrap gap-2">
                <select value={storeFilter} onChange={(e) => setStoreFilter(e.target.value)} className="rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-1.5 text-[0.8125rem]">
                  <option value="">All 12 Branches</option>
                  {stores.map((s) => (
                    <option key={s.code} value={s.code}>{s.name}</option>
                  ))}
                </select>
                <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-1.5 text-[0.8125rem]">
                  <option value="">All States</option>
                  <option value="SPOILED">Spoiled</option>
                  <option value="CRITICAL">Critical (≤24h)</option>
                  <option value="CAUTION">Caution (24–48h)</option>
                  <option value="MARKDOWN_ACTIVE">Markdown Active</option>
                  <option value="OPTIMAL">Healthy</option>
                  <option value="DIVERTED">Diverted</option>
                </select>
              </div>
            </div>

            <div className="glass-card rounded-2xl p-4 overflow-x-auto">
              <table className="w-full text-left border-collapse text-[0.8125rem] tabular-nums">
                <thead>
                  <tr className="border-b border-stone-200 dark:border-stone-800 text-[0.75rem] text-stone-500">
                    <th className="py-2 pr-3">Batch / QR</th>
                    <th className="py-2 px-2">SKU</th>
                    <th className="py-2 px-2">Branch</th>
                    <th className="py-2 px-2">Shelf Life</th>
                    <th className="py-2 px-2 text-right">Qty</th>
                    <th className="py-2 px-2 text-right">Value</th>
                    <th className="py-2 pl-3 text-right">Markdown</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200/70 dark:divide-stone-800/70">
                  {filteredBatches.map((b) => (
                    <tr key={b.batch_code} className={highlightedBatch === b.batch_code ? "bg-orange-50/90 dark:bg-orange-950/30" : "hover:bg-stone-50/70 dark:hover:bg-stone-900/50"}>
                      <td className="py-2.5 pr-3">
                        <button type="button" onClick={() => openQr(b.qr_code)} className="inline-flex items-center gap-1.5 font-mono text-[0.75rem] font-semibold hover:text-emerald-700 cursor-pointer">
                          <QrCode className="w-3.5 h-3.5" />
                          {b.batch_code}
                        </button>
                      </td>
                      <td className="py-2.5 px-2">
                        <p className="font-semibold">{b.product_name}</p>
                        <p className="text-[0.75rem] text-stone-500">{b.optimal_temp_c}</p>
                      </td>
                      <td className="py-2.5 px-2">{b.store_name}</td>
                      <td className="py-2.5 px-2">
                        <span className={`px-2 py-0.5 rounded-md border text-xs font-semibold ${batchBadgeStyle(b)}`}>
                          {b.remaining_hours <= 0 ? "Spoiled" : `${b.remaining_hours}h`}
                        </span>
                      </td>
                      <td className="py-2.5 px-2 text-right">{b.current_qty_kg} kg</td>
                      <td className="py-2.5 px-2 text-right font-semibold">{fmtBDT(b.value_bdt)}</td>
                      <td className="py-2.5 pl-3 text-right">
                        <div className="inline-flex gap-1">
                          {[20, 30, 40].map((pct) => (
                            <button
                              key={pct}
                              type="button"
                              disabled={busyAction === `batch-${b.batch_code}`}
                              onClick={() => handleApplyMarkdown(b.batch_code, pct)}
                              className={`px-2 py-1 rounded-lg border text-xs font-semibold cursor-pointer ${
                                b.markdown_pct === pct ? "bg-orange-600 text-white border-orange-600" : "border-stone-300 dark:border-stone-700 hover:border-orange-600"
                              }`}
                            >
                              -{pct}%
                            </button>
                          ))}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB: RECOVERY (Both Manager & Scoped Partner Portal) */}
        {activeTab === "recovery" && (
          <RecoveryPortalTab
            batches={batches}
            onOpenQr={openQr}
            onOpenGlossary={setGlossaryKey}
            onNotify={showToast}
            onDataMutated={() => loadAllData(false)}
          />
        )}

        {/* TAB: MAP & DUAL LEADERBOARD */}
        {activeTab === "map" && (
          <MapLeaderboardTab onOpenQr={openQr} onNotify={showToast} onDataMutated={() => loadAllData(false)} active={activeTab === "map"} />
        )}

        {/* TAB: VISION QA */}
        {isOps && activeTab === "vision" && (
          <VisionScannerTab
            batches={batches}
            onOpenGlossary={setGlossaryKey}
            onDataMutated={() => loadAllData(false)}
            onNotify={showToast}
            onNavigateTab={setActiveTab}
          />
        )}

        {/* TAB: ASK ZEROSPOIL */}
        {isOps && activeTab === "ask" && <AskZeroSpoilTab onOpenGlossary={setGlossaryKey} />}

        {/* TAB: ABOUT */}
        {isOps && activeTab === "about" && <AboutImpactTab />}
      </main>

      <AppFooter onNavigateTab={isOps ? setActiveTab : undefined} />
      <QrBatchModal open={qrOpen} initialToken={qrToken} onClose={() => setQrOpen(false)} />
      <GlossaryModal termKey={glossaryKey} onClose={() => setGlossaryKey(null)} />
      <ChangePasswordModal open={pwOpen} onClose={() => setPwOpen(false)} onNotify={showToast} />
    </div>
  );
}

export default function App() {
  const [darkMode, setDarkMode] = useState(false);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  return (
    <Routes>
      <Route path="/docs" element={<PublicDocsPage />} />
      <Route path="*" element={<DashboardShell darkMode={darkMode} setDarkMode={setDarkMode} />} />
    </Routes>
  );
}
