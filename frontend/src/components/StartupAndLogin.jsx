import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GoogleLogin } from "@react-oauth/google";
import { CloudSun, FileText, Recycle, ShieldCheck, Store } from "lucide-react";
import { api } from "../lib/api";

const BOOT_PILLS = [
  { key: "auth", label: "Auth", Icon: ShieldCheck },
  { key: "branches", label: "12 Branches", Icon: Store },
  { key: "weather", label: "Weather", Icon: CloudSun },
  { key: "recovery", label: "Recovery", Icon: Recycle },
];

export function BootHydrationScreen({ stageLabel = "INITIALIZING", progress = 15, activeSteps = 1, wakingServer = false }) {
  return (
    <div className="w-full min-h-screen flex items-center justify-center px-4 py-10 bg-[#FAF8F5] dark:bg-[#0F0E0D]">
      <div className="glass-card w-full max-w-[30rem] rounded-2xl p-8 text-center">
        <img
          src="/zerospoil-logo.png"
          alt="ZeroSpoil"
          className="h-16 mx-auto object-contain mb-6 dark:hidden"
        />
        <img
          src="/zerospoil-logo-dark.png"
          alt="ZeroSpoil"
          className="h-16 mx-auto object-contain mb-6 hidden dark:block"
        />

        <div className="flex items-center justify-between text-xs font-semibold text-emerald-700 dark:text-emerald-400 mb-2">
          <span>{stageLabel}</span>
          <span className="tabular-nums">{progress}%</span>
        </div>

        <div className="w-full h-2 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden">
          <div
            className="h-full bg-emerald-600 transition-all duration-300 ease-out"
            style={{ width: `${Math.min(100, Math.max(5, progress))}%` }}
          />
        </div>

        {wakingServer && (
          <p className="mt-3 text-[0.75rem] text-amber-700 dark:text-amber-300">
            Waking server...
          </p>
        )}

        <div className="mt-6 grid grid-cols-2 sm:grid-cols-4 gap-2 text-[0.75rem]">
          {BOOT_PILLS.map(({ key, label, Icon }, idx) => (
            <div
              key={key}
              className={`py-2 px-2 rounded-lg border flex items-center justify-center gap-1.5 font-medium transition-colors ${
                idx < activeSteps
                  ? "bg-emerald-50 dark:bg-emerald-950/50 border-emerald-300 dark:border-emerald-700 text-emerald-800 dark:text-emerald-300"
                  : "border-stone-200 dark:border-stone-800 text-stone-400"
              }`}
            >
              <Icon className="w-3.5 h-3.5 shrink-0" />
              <span>{label}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function StartupAndLogin({ onAuthenticated }) {
  const [mode, setMode] = useState("login"); // login | register
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("manager");
  const [partners, setPartners] = useState([]);
  const [partnerId, setPartnerId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [booting, setBooting] = useState(false);
  const [waking, setWaking] = useState(false);

  const hasGoogleClient = Boolean(import.meta.env.VITE_GOOGLE_CLIENT_ID);

  useEffect(() => {
    const t = setTimeout(() => setWaking(true), 3000);
    api
      .health()
      .then(() => setBooting(false))
      .catch(() => {})
      .finally(() => {
        clearTimeout(t);
        setWaking(false);
      });
    return () => clearTimeout(t);
  }, []);

  const handleLocalSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data =
        mode === "login"
          ? await api.login({ email, password })
          : await api.register({
              email,
              password,
              full_name: fullName,
              role,
              partner_id: role === "recovery_partner" && partnerId ? Number(partnerId) : undefined,
            });
      onAuthenticated(data);
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async (demoRole = "manager") => {
    setBusy(true);
    setError("");
    try {
      const data = await api.demoLogin(demoRole);
      onAuthenticated(data);
    } catch (err) {
      setError(err.message || "Backend unreachable on port 8000.");
    } finally {
      setBusy(false);
    }
  };

  const handleGoogleSuccess = async (resp) => {
    if (!resp?.credential) return;
    setBusy(true);
    setError("");
    try {
      const data = await api.googleAuth(resp.credential);
      onAuthenticated(data);
    } catch (err) {
      setError(err.message || "Google sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  if (booting) {
    return <BootHydrationScreen stageLabel="AUTH CHECK" progress={35} activeSteps={1} wakingServer={waking} />;
  }

  return (
    <div className="w-full min-h-screen flex flex-col items-center justify-center px-4 py-10 bg-[#FAF8F5] dark:bg-[#0F0E0D]">
      <div className="glass-card w-full max-w-[30rem] rounded-2xl p-7">
        <div className="text-center border-b border-stone-200 dark:border-stone-800 pb-5">
          <img src="/zerospoil-logo.png" alt="ZeroSpoil" className="h-14 mx-auto object-contain mb-3 dark:hidden" />
          <img src="/zerospoil-logo-dark.png" alt="ZeroSpoil" className="h-14 mx-auto object-contain mb-3 hidden dark:block" />
          <h1 className="font-display text-[1.375rem] font-semibold text-stone-900 dark:text-stone-50">
            Dhaka Supply Command Center
          </h1>
          <p className="text-[0.8125rem] text-stone-600 dark:text-stone-400 mt-1">
            12 Dhaka supermarket branches · 8 recovery partners
          </p>
        </div>

        {/* Mode Switcher */}
        <div className="mt-5 grid grid-cols-2 gap-1 p-1 rounded-xl bg-stone-100 dark:bg-stone-900 border border-stone-200 dark:border-stone-800">
          {[
            { id: "login", label: "Sign In" },
            { id: "register", label: "Create Account" },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setMode(tab.id);
                setError("");
              }}
              className={`py-2 rounded-lg text-[0.8125rem] font-semibold transition-colors cursor-pointer ${
                mode === tab.id
                  ? "bg-white dark:bg-stone-800 text-stone-900 dark:text-stone-50 shadow-sm"
                  : "text-stone-500 hover:text-stone-800 dark:hover:text-stone-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleLocalSubmit} className="mt-4 space-y-3">
          {mode === "register" && (
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Full name"
              className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2.5 text-[0.8125rem] focus:outline-none focus:border-emerald-600"
            />
          )}

          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Work email"
            className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2.5 text-[0.8125rem] focus:outline-none focus:border-emerald-600"
          />

          <input
            type="password"
            required
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2.5 text-[0.8125rem] focus:outline-none focus:border-emerald-600"
          />

          {mode === "register" && (
            <select
              value={role}
              onChange={(e) => {
                setRole(e.target.value);
                setPartners([]);
                setPartnerId("");
              }}
              className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2.5 text-[0.8125rem]"
            >
              <option value="manager">Branch Manager</option>
              <option value="recovery_partner">Recovery Partner (Biogas / Compost / NGO / Feed)</option>
            </select>
          )}

          {mode === "register" && role === "recovery_partner" && partners.length > 0 && (
            <select
              value={partnerId}
              onChange={(e) => setPartnerId(e.target.value)}
              className="w-full rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2.5 text-[0.8125rem]"
            >
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.partner_type})
                </option>
              ))}
            </select>
          )}

          {error && (
            <div className="rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 px-3 py-2 text-[0.8125rem] text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 px-4 rounded-xl bg-stone-900 dark:bg-stone-100 hover:opacity-90 disabled:opacity-60 text-white dark:text-stone-900 text-[0.875rem] font-semibold cursor-pointer"
          >
            {busy ? "Signing in..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>

        {hasGoogleClient && (
          <div className="mt-4 flex justify-center">
            <GoogleLogin onSuccess={handleGoogleSuccess} onError={() => setError("Google sign-in cancelled.")} />
          </div>
        )}

        <div className="mt-5 pt-4 border-t border-stone-200 dark:border-stone-800 space-y-2.5">
          <button
            type="button"
            onClick={() => handleDemo("manager")}
            disabled={busy}
            className="w-full py-2.5 px-4 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-60 text-white text-[0.875rem] font-semibold transition-colors cursor-pointer"
          >
            Try Demo Account (No Signup)
          </button>

          <div className="flex items-center justify-between text-[0.75rem] pt-1">
            <button
              type="button"
              onClick={() => handleDemo("recovery_partner")}
              disabled={busy}
              className="text-emerald-700 dark:text-emerald-400 hover:underline font-medium cursor-pointer"
            >
              Preview as Recovery Partner
            </button>
            <Link to="/docs" className="inline-flex items-center gap-1 text-stone-600 dark:text-stone-300 hover:text-emerald-700 font-medium">
              <FileText className="w-3.5 h-3.5" />
              <span>View Live Pitch &amp; /docs</span>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
