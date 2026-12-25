import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Download,
  Lock,
  Printer,
  Search,
  Settings2,
  Share2,
  ShieldCheck,
  X,
} from "lucide-react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";

function ArchitectureSvg() {
  return (
    <svg viewBox="0 0 820 200" className="w-full h-auto rounded-xl border border-stone-200 dark:border-stone-800 bg-stone-50 dark:bg-stone-900 p-2" role="img" aria-label="ZeroSpoil v2.1 Architecture Diagram">
      {[
        { x: 18, y: 55, w: 165, h: 90, title: "React 18 SPA", sub: "Vercel · Vite · Tailwind\nLeaflet · Edge Worker\n/ & Public /docs" },
        { x: 228, y: 30, w: 185, h: 140, title: "FastAPI + FastMCP", sub: "Render Python 3.11\nPyJWT · Argon2id · RBAC\n6 MCP Tools (/mcp)\nSSE RAG + Vision VLM" },
        { x: 458, y: 55, w: 155, h: 90, title: "PostgreSQL 16", sub: "17 Normalized Tables\n12 Stores · 8 Partners\n108 QR Batches · M-09" },
        { x: 658, y: 18, w: 144, h: 48, title: "Groq -> Gemini", sub: "SSE RAG & VLM Audit" },
        { x: 658, y: 76, w: 144, h: 48, title: "Open-Meteo", sub: "Dhaka Weather Live" },
        { x: 658, y: 134, w: 144, h: 48, title: "Telegram / OAuth", sub: "Alerts & Google SSO" },
      ].map((n) => (
        <g key={n.title}>
          <rect x={n.x} y={n.y} width={n.w} height={n.h} rx="10" fill="#FFFFFF" stroke="#15803D" strokeWidth="1.5" />
          <text x={n.x + 12} y={n.y + 22} fontSize="12" fontWeight="700" fill="#14532D">{n.title}</text>
          {n.sub.split("\n").map((line, i) => (
            <text key={line} x={n.x + 12} y={n.y + 40 + i * 16} fontSize="10" fill="#44403C">{line}</text>
          ))}
        </g>
      ))}
      <line x1="183" y1="100" x2="228" y2="100" stroke="#15803D" strokeWidth="2" />
      <line x1="413" y1="100" x2="458" y2="100" stroke="#15803D" strokeWidth="2" />
      <line x1="613" y1="75" x2="658" y2="42" stroke="#0F766E" strokeWidth="1.5" strokeDasharray="4 3" />
      <line x1="613" y1="100" x2="658" y2="100" stroke="#0F766E" strokeWidth="1.5" strokeDasharray="4 3" />
      <line x1="613" y1="125" x2="658" y2="158" stroke="#0F766E" strokeWidth="1.5" strokeDasharray="4 3" />
    </svg>
  );
}

function DataFlowSvg() {
  const steps = ["Intake & QR", "Edge QA", "AI Proposals", "M-09 Sign-Off", "Dispatch / Pickup", "Live Ranks"];
  return (
    <svg viewBox="0 0 820 92" className="w-full h-auto rounded-xl border border-stone-200 dark:border-stone-800 bg-stone-50 dark:bg-stone-900 p-2" role="img" aria-label="ZeroSpoil Data Flow Diagram">
      {steps.map((label, i) => {
        const x = 14 + i * 134;
        return (
          <g key={label}>
            <rect x={x} y="20" width="118" height="50" rx="9" fill="#ECFDF5" stroke="#0F766E" strokeWidth="1.5" />
            <text x={x + 59} y="49" textAnchor="middle" fontSize="11" fontWeight="600" fill="#134E4A">{label}</text>
            {i < steps.length - 1 && (
              <line x1={x + 118} y1="45" x2={x + 134} y2="45" stroke="#0F766E" strokeWidth="2" />
            )}
          </g>
        );
      })}
    </svg>
  );
}

function buildMarkdown(doc) {
  const lines = [
    `# ZeroSpoil v${doc.version} — Pitch Deck & Technical Whitepaper`,
    `Generated: ${doc.generated_at}`,
    "",
    "## Live PostgreSQL KPIs",
    `- Branches: ${doc.live_kpis.supermarket_branches}`,
    `- Recovery Partners: ${doc.live_kpis.recovery_partners}`,
    `- Perishable SKUs: ${doc.live_kpis.perishable_skus}`,
    `- Active QR Batches: ${doc.live_kpis.active_batches}`,
    `- Edible Waste Reduced: ${doc.live_kpis.edible_waste_reduction_pct}%`,
    `- Total Landfill Diversion: ${doc.live_kpis.total_landfill_diversion_pct}%`,
    `- Capital Recovered (30d): BDT ${Number(doc.live_kpis.capital_recovered_bdt_30d || 0).toLocaleString()}`,
    "",
    "## A. YC-Style Pitch Deck",
  ];
  for (const s of doc.pitch_sections || []) {
    lines.push(`### ${s.title}: ${s.headline}`, s.body, "");
  }
  lines.push("## B–O. Technical Whitepaper");
  for (const s of doc.whitepaper_sections || []) {
    lines.push(`### ${s.code}. ${s.title}`, s.summary, "");
  }
  lines.push("## Team Lonewolves");
  for (const m of doc.team_members || []) {
    lines.push(`- **${m.name}** — ${m.role}${m.email ? ` (${m.email})` : ""}`);
  }
  return lines.join("\n");
}

function AdminDocsDrawer({ open, onClose, doc, onSaved, isAdminUser }) {
  const [adminKey, setAdminKey] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [override, setOverride] = useState("auto");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [team, setTeam] = useState([]);
  const [pitch, setPitch] = useState([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!open || !doc) return;
    setEnabled(Boolean(doc.config?.is_public_enabled));
    setOverride(doc.config?.force_override || "auto");
    setStartAt(doc.config?.schedule_start_at ? doc.config.schedule_start_at.slice(0, 16) : "");
    setEndAt(doc.config?.schedule_end_at ? doc.config.schedule_end_at.slice(0, 16) : "");
    setTeam(doc.team_members || []);
    setPitch(doc.pitch_sections || []);
    setMsg("");
    setErr("");
  }, [open, doc]);

  if (!open) return null;

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    setMsg("");
    setErr("");
    try {
      const updated = await api.updatePublicDocsAdmin(
        {
          is_public_enabled: enabled,
          force_override: override,
          schedule_start_at: startAt ? new Date(startAt).toISOString() : "",
          schedule_end_at: endAt ? new Date(endAt).toISOString() : "",
          team_members: team,
          pitch_sections: pitch,
        },
        isAdminUser ? "" : adminKey
      );
      setMsg("Saved to PostgreSQL docs_config.");
      if (onSaved) onSaved(updated);
    } catch (error) {
      setErr(error.message || "Admin save failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="print:hidden fixed inset-0 z-50 flex justify-end bg-stone-950/60" onClick={onClose}>
      <div className="w-full max-w-lg h-full bg-[#FAF8F5] dark:bg-[#0F0E0D] border-l border-stone-200 dark:border-stone-800 p-6 overflow-y-auto space-y-5" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-stone-200 dark:border-stone-800 pb-3">
          <div className="flex items-center gap-2 font-display font-semibold">
            <Settings2 className="w-4 h-4 text-emerald-700" />
            <span>/docs Admin Control</span>
          </div>
          <button type="button" onClick={onClose} className="p-1 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={save} className="space-y-4 text-[0.8125rem]">
          {!isAdminUser && (
            <div>
              <label className="block text-[0.75rem] text-stone-500 mb-1">X-Admin-Key Fallback</label>
              <input type="password" value={adminKey} onChange={(e) => setAdminKey(e.target.value)} placeholder="DOCS_ADMIN_KEY" className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-2" />
            </div>
          )}

          <label className="flex items-center gap-2 font-semibold cursor-pointer">
            <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} className="accent-emerald-700" />
            <span>Public /docs Enabled</span>
          </label>

          <div>
            <label className="block text-[0.75rem] text-stone-500 mb-1">Availability Override</label>
            <select value={override} onChange={(e) => setOverride(e.target.value)} className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-2">
              <option value="auto">Auto (use toggle + schedule)</option>
              <option value="force_on">Force ON</option>
              <option value="force_off">Force OFF</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-[0.75rem] text-stone-500 mb-1">Start At</label>
              <input type="datetime-local" value={startAt} onChange={(e) => setStartAt(e.target.value)} className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-[0.75rem] text-stone-500 mb-1">End At</label>
              <input type="datetime-local" value={endAt} onChange={(e) => setEndAt(e.target.value)} className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-2.5 py-1.5" />
            </div>
          </div>

          {/* Team Editor */}
          <div className="space-y-2 pt-2 border-t border-stone-200 dark:border-stone-800">
            <p className="font-semibold">Team Lonewolves</p>
            {team.map((m, idx) => (
              <div key={idx} className="grid grid-cols-3 gap-1.5">
                <input value={m.name} onChange={(e) => setTeam((prev) => prev.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)))} placeholder="Name" className="rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-2 py-1 text-[0.75rem]" />
                <input value={m.role} onChange={(e) => setTeam((prev) => prev.map((x, i) => (i === idx ? { ...x, role: e.target.value } : x)))} placeholder="Role" className="rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-2 py-1 text-[0.75rem]" />
                <input value={m.email} onChange={(e) => setTeam((prev) => prev.map((x, i) => (i === idx ? { ...x, email: e.target.value } : x)))} placeholder="Email" className="rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-2 py-1 text-[0.75rem]" />
              </div>
            ))}
          </div>

          {/* Pitch Problem Headline Editor */}
          {pitch.length > 0 && (
            <div className="space-y-2 pt-2 border-t border-stone-200 dark:border-stone-800">
              <p className="font-semibold">Quick Pitch Headline Edit</p>
              {pitch.slice(0, 3).map((s, idx) => (
                <div key={s.id} className="space-y-1">
                  <span className="text-xs text-stone-500">{s.title}</span>
                  <input value={s.headline} onChange={(e) => setPitch((prev) => prev.map((x, i) => (i === idx ? { ...x, headline: e.target.value } : x)))} className="w-full rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-2.5 py-1.5 text-[0.75rem]" />
                </div>
              ))}
            </div>
          )}

          {err && <p className="text-rose-600 text-[0.75rem]">{err}</p>}
          {msg && <p className="text-emerald-700 text-[0.75rem]">{msg}</p>}

          <button type="submit" disabled={busy} className="w-full py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold cursor-pointer">
            {busy ? "Saving..." : "Save /docs Config"}
          </button>
        </form>
      </div>
    </div>
  );
}

export function PublicDocsPage() {
  const { isAdmin } = useAuth();
  const [doc, setDoc] = useState(null);
  const [blockedMsg, setBlockedMsg] = useState("");
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [copied, setCopied] = useState(false);
  const [adminOpen, setAdminOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setBlockedMsg("");
    try {
      const data = await api.getPublicDocs();
      setDoc(data);
    } catch (err) {
      if (err.status === 403) setBlockedMsg(err.message || "Public docs are currently unavailable.");
      else setBlockedMsg(err.message || "Failed to load /docs.");
      setDoc(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const needle = search.trim().toLowerCase();
  const filteredPitch = useMemo(
    () => (doc?.pitch_sections || []).filter((s) => !needle || `${s.title} ${s.headline} ${s.body}`.toLowerCase().includes(needle)),
    [doc, needle]
  );
  const filteredWp = useMemo(
    () => (doc?.whitepaper_sections || []).filter((s) => !needle || `${s.code} ${s.title} ${s.summary}`.toLowerCase().includes(needle)),
    [doc, needle]
  );

  const handleShare = () => {
    navigator.clipboard?.writeText(window.location.href).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleMdExport = () => {
    if (!doc) return;
    const blob = new Blob([buildMarkdown(doc)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ZeroSpoil_v${doc.version}_Docs.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#FAF8F5] dark:bg-[#0F0E0D] text-[0.875rem] text-stone-500">
        Loading live ZeroSpoil documentation...
      </div>
    );
  }

  if (blockedMsg && !doc) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 bg-[#FAF8F5] dark:bg-[#0F0E0D]">
        <div className="glass-card max-w-md w-full rounded-2xl p-8 text-center space-y-4">
          <Lock className="w-8 h-8 text-amber-600 mx-auto" />
          <h1 className="font-display text-[1.5rem] font-semibold">Documentation Unavailable</h1>
          <p className="text-[0.875rem] text-stone-600 dark:text-stone-400">{blockedMsg}</p>
          <div className="flex justify-center gap-2">
            <Link to="/" className="px-4 py-2 rounded-xl bg-emerald-700 text-white text-[0.8125rem] font-semibold">
              Back to App
            </Link>
            <button type="button" onClick={() => setAdminOpen(true)} className="px-4 py-2 rounded-xl border border-stone-300 dark:border-stone-700 text-[0.8125rem] font-semibold cursor-pointer">
              Admin Unlock
            </button>
          </div>
        </div>
        <AdminDocsDrawer open={adminOpen} onClose={() => setAdminOpen(false)} doc={{ config: { is_public_enabled: false, force_override: "auto" }, team_members: [], pitch_sections: [] }} onSaved={() => load()} isAdminUser={isAdmin} />
      </div>
    );
  }

  const k = doc.live_kpis;

  return (
    <div className="min-h-screen flex flex-col bg-[#FAF8F5] dark:bg-[#0F0E0D] text-[#1C1917] dark:text-[#FAFAF9]">
      {/* Minimal Sticky Header (print:hidden) */}
      <header className="print:hidden sticky top-0 z-40 glass-card border-b border-stone-200 dark:border-stone-800 px-[3%] py-2.5">
        <div className="max-w-[92rem] mx-auto flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-3">
            <Link to="/" className="inline-flex items-center gap-1.5 text-[0.8125rem] font-semibold hover:text-emerald-700">
              <ArrowLeft className="w-4 h-4" />
              <span>Back to App</span>
            </Link>
            <span className="font-display font-semibold text-stone-900 dark:text-stone-50">ZeroSpoil /docs</span>
            <span className="text-xs font-mono px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300">
              v{doc.version}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-stone-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search sections..."
                className="pl-8 pr-3 py-1.5 rounded-lg border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-[0.8125rem] w-44"
              />
            </div>
            <button type="button" onClick={handleShare} className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-stone-300 dark:border-stone-700 text-[0.75rem] font-semibold cursor-pointer">
              <Share2 className="w-3.5 h-3.5" /> {copied ? "Copied" : "Share"}
            </button>
            <button type="button" onClick={handleMdExport} className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-stone-300 dark:border-stone-700 text-[0.75rem] font-semibold cursor-pointer">
              <Download className="w-3.5 h-3.5" /> .md
            </button>
            <button type="button" onClick={() => window.print()} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-stone-900 dark:bg-stone-100 text-white dark:text-stone-900 text-[0.75rem] font-semibold cursor-pointer">
              <Printer className="w-3.5 h-3.5" /> PDF
            </button>
            <button type="button" onClick={() => setAdminOpen(true)} className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-emerald-700 text-emerald-800 dark:text-emerald-300 text-[0.75rem] font-semibold cursor-pointer">
              <Settings2 className="w-3.5 h-3.5" /> Admin
            </button>
          </div>
        </div>
      </header>

      <div className="flex-1 max-w-[92rem] w-full mx-auto px-[3%] py-6 flex gap-6">
        {/* Section-Jump Sidebar (print:hidden) */}
        <aside className="print:hidden hidden lg:block w-56 shrink-0 sticky top-20 self-start space-y-4 text-[0.75rem]">
          <div>
            <p className="font-semibold text-stone-500 mb-1.5">A. Pitch Deck</p>
            <ul className="space-y-1">
              {(doc.pitch_sections || []).map((s) => (
                <li key={s.id}>
                  <a href={`#pitch-${s.id}`} className="block px-2 py-1 rounded hover:bg-stone-200/60 dark:hover:bg-stone-800 text-stone-700 dark:text-stone-300">
                    {s.title}
                  </a>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="font-semibold text-stone-500 mb-1.5">B–O. Whitepaper</p>
            <ul className="space-y-1">
              {(doc.whitepaper_sections || []).map((s) => (
                <li key={s.code}>
                  <a href={`#wp-${s.code}`} className="block px-2 py-1 rounded hover:bg-stone-200/60 dark:hover:bg-stone-800 text-stone-700 dark:text-stone-300 truncate">
                    {s.code}. {s.title}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </aside>

        {/* Main Print-Safe Content */}
        <main className="print-container flex-1 min-w-0 space-y-8">
          {/* Cover + Live KPIs */}
          <section className="glass-card rounded-2xl p-6 space-y-4 print-avoid-break">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <img src="/zerospoil-logo.png" alt="ZeroSpoil" className="h-12 object-contain mb-2 dark:hidden print:!block" />
                <img src="/zerospoil-logo-dark.png" alt="ZeroSpoil" className="h-12 object-contain mb-2 hidden dark:block print:!hidden" />
                <h1 className="font-display text-[1.75rem] font-semibold">Live Pitch Deck &amp; Technical Whitepaper</h1>
              </div>
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300 text-[0.75rem] font-semibold">
                <ShieldCheck className="w-4 h-4" /> Synced with PostgreSQL
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 tabular-nums">
              {[
                { label: "Branches", val: k.supermarket_branches },
                { label: "Recovery Partners", val: k.recovery_partners },
                { label: "QR Batches", val: k.active_batches },
                { label: "Edible Cut / Diversion", val: `${k.edible_waste_reduction_pct}% / ${k.total_landfill_diversion_pct}%` },
              ].map((stat) => (
                <div key={stat.label} className="rounded-xl border border-stone-200 dark:border-stone-800 p-3">
                  <p className="text-[0.75rem] text-stone-500">{stat.label}</p>
                  <p className="font-display text-[1.25rem] font-semibold">{stat.val}</p>
                </div>
              ))}
            </div>
          </section>

          {/* A. YC-Style Pitch Deck (12 Sections) */}
          <section className="space-y-4">
            <h2 className="font-display text-[1.375rem] font-semibold border-b border-stone-200 dark:border-stone-800 pb-2">
              A. YC-Style Pitch Deck
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 print:grid-cols-2">
              {filteredPitch.map((s) => (
                <article id={`pitch-${s.id}`} key={s.id} className="glass-card rounded-2xl p-5 space-y-2.5 print-avoid-break">
                  <p className="text-[0.75rem] font-semibold text-emerald-700 dark:text-emerald-400">{s.title}</p>
                  <h3 className="font-display text-[1.0625rem] font-semibold leading-snug">{s.headline}</h3>
                  <p className="text-[0.8125rem] text-stone-700 dark:text-stone-300 leading-relaxed">{s.body}</p>
                  {s.metrics?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1 tabular-nums">
                      {s.metrics.map((m) => (
                        <span key={m} className="px-2 py-0.5 rounded-md bg-stone-100 dark:bg-stone-800 text-xs font-semibold">
                          {m}
                        </span>
                      ))}
                    </div>
                  )}
                </article>
              ))}
            </div>

            {/* Mandatory Team Lonewolves Cards */}
            <div className="glass-card rounded-2xl p-5 space-y-4 print-avoid-break">
              <h3 className="font-display text-[1.125rem] font-semibold">Team Lonewolves</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 print:grid-cols-2">
                {(doc.team_members || []).map((m, idx) => {
                  const content = (
                    <>
                      {m.avatar_url ? (
                        <img
                          src={m.avatar_url}
                          alt={m.name}
                          loading="lazy"
                          onError={(e) => {
                            e.currentTarget.style.display = "none";
                          }}
                          className="w-11 h-11 rounded-full object-cover border border-stone-200 dark:border-stone-700 shrink-0"
                        />
                      ) : (
                        <div className="w-11 h-11 rounded-full bg-emerald-700 text-white font-semibold flex items-center justify-center shrink-0 text-[0.875rem]">
                          {m.initials || m.name.slice(0, 2).toUpperCase()}
                        </div>
                      )}
                      <div className="min-w-0">
                        <p className="font-semibold text-[0.8125rem] truncate">{m.name}</p>
                        <p className="text-[0.75rem] text-stone-500 truncate">{m.role}</p>
                        {m.email && <p className="text-xs font-mono text-stone-400 truncate">{m.email}</p>}
                        {m.github && (
                          <p className="text-xs text-emerald-700 dark:text-emerald-400 truncate">
                            @{m.github.split("/").pop()}
                          </p>
                        )}
                      </div>
                    </>
                  );
                  return m.github ? (
                    <a
                      key={`${m.name}-${idx}`}
                      href={m.github}
                      target="_blank"
                      rel="noreferrer"
                      className="rounded-xl border border-stone-200 dark:border-stone-800 hover:border-emerald-600 p-4 flex items-center gap-3 transition-colors print-avoid-break"
                    >
                      {content}
                    </a>
                  ) : (
                    <div key={`${m.name}-${idx}`} className="rounded-xl border border-stone-200 dark:border-stone-800 p-4 flex items-center gap-3 print-avoid-break">
                      {content}
                    </div>
                  );
                })}
              </div>
            </div>
          </section>

          {/* B–O. Technical Whitepaper (14 Sections) */}
          <section className="print:break-before-page space-y-4">
            <h2 className="font-display text-[1.375rem] font-semibold border-b border-stone-200 dark:border-stone-800 pb-2">
              B–O. Technical Whitepaper
            </h2>
            <div className="space-y-4">
              {filteredWp.map((s) => (
                <article id={`wp-${s.code}`} key={s.code} className="glass-card rounded-2xl p-5 space-y-3 print-avoid-break">
                  <h3 className="font-display text-[1.0625rem] font-semibold">
                    {s.code}. {s.title}
                  </h3>
                  <p className="text-[0.8125rem] text-stone-700 dark:text-stone-300 leading-relaxed">{s.summary}</p>
                  {s.code === "D" && <ArchitectureSvg />}
                  {s.code === "E" && <DataFlowSvg />}
                  {s.code === "M" && (
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[0.75rem] tabular-nums">
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2.5"><p className="text-stone-500">Vision Scans</p><p className="font-semibold">{k.vision_scans}</p></div>
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2.5"><p className="text-stone-500">Transfers</p><p className="font-semibold">{k.inter_store_transfers}</p></div>
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2.5"><p className="text-stone-500">Recovery Dispatches</p><p className="font-semibold">{k.recovery_dispatches}</p></div>
                      <div className="rounded-lg border border-stone-200 dark:border-stone-800 p-2.5"><p className="text-stone-500">Telegram Alerts</p><p className="font-semibold">{k.telegram_alerts}</p></div>
                    </div>
                  )}
                  {s.code === "O" && (
                    <ul className="space-y-1.5 text-[0.8125rem]">
                      {(doc.changelog || []).map((c) => (
                        <li key={c.version} className="border-l-2 border-emerald-600 pl-3">
                          <strong>{c.version}</strong> ({c.date}) — {c.notes}
                        </li>
                      ))}
                    </ul>
                  )}
                </article>
              ))}
            </div>
          </section>
        </main>
      </div>

      <footer className="print:hidden border-t border-stone-200 dark:border-stone-800 px-[3%] py-4 text-center text-[0.75rem] text-stone-500">
        ZeroSpoil v{doc.version} · Team Lonewolves · Live data synced from PostgreSQL
      </footer>

      <AdminDocsDrawer open={adminOpen} onClose={() => setAdminOpen(false)} doc={doc} onSaved={(updated) => setDoc(updated)} isAdminUser={isAdmin} />
    </div>
  );
}
