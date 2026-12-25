import React from "react";
import { Link } from "react-router-dom";
import { FileText, Leaf, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";

export function AppFooter({ onNavigateTab }) {
  return (
    <footer className="print:hidden mt-12 border-t border-stone-200 dark:border-stone-800 bg-white/75 dark:bg-stone-950/75 px-[3%] py-8">
      <div className="max-w-[96rem] mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 text-[0.8125rem]">
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-display font-semibold text-stone-900 dark:text-stone-100">
            <Leaf className="w-4 h-4 text-emerald-700 dark:text-emerald-400" />
            <span>ZeroSpoil</span>
          </div>
          <p className="text-stone-600 dark:text-stone-400 leading-snug">
            Team Lonewolves · Dhaka B2B perishable supply &amp; circular recovery platform.
          </p>
        </div>

        <div className="space-y-2">
          <p className="text-[0.75rem] font-semibold text-stone-900 dark:text-stone-100">Workspace</p>
          <ul className="space-y-1.5 text-stone-600 dark:text-stone-400">
            {onNavigateTab && (
              <>
                <li>
                  <button type="button" onClick={() => onNavigateTab("overview")} className="hover:text-emerald-700 cursor-pointer">
                    Executive Overview
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => onNavigateTab("map")} className="hover:text-emerald-700 cursor-pointer">
                    Map &amp; Leaderboard
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => onNavigateTab("benchmark")} className="hover:text-emerald-700 cursor-pointer">
                    30% Circular Benchmark
                  </button>
                </li>
              </>
            )}
            <li>
              <Link to="/docs" className="inline-flex items-center gap-1 hover:text-emerald-700">
                <FileText className="w-3.5 h-3.5" />
                <span>Live Pitch &amp; /docs</span>
              </Link>
            </li>
            <li>
              <a href={api.swaggerDocsUrl} target="_blank" rel="noreferrer" className="hover:text-emerald-700">
                FastAPI Swagger API
              </a>
            </li>
          </ul>
        </div>

        <div className="space-y-2">
          <p className="text-[0.75rem] font-semibold text-stone-900 dark:text-stone-100">Data Attribution</p>
          <ul className="space-y-1.5 text-stone-600 dark:text-stone-400">
            <li>© OpenStreetMap contributors</li>
            <li>USDA FoodKeeper Guidelines</li>
            <li>Open Food Facts &amp; Open-Meteo</li>
            <li>UN FAOSTAT Emission Factors</li>
          </ul>
        </div>

        <div className="space-y-2">
          <p className="text-[0.75rem] font-semibold text-stone-900 dark:text-stone-100">Platform Status</p>
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300 text-[0.75rem] font-semibold">
            <ShieldCheck className="w-4 h-4" />
            <span>v2.1 Live · M-09 Gated</span>
          </div>
          <p className="text-[0.75rem] text-stone-500 dark:text-stone-400">
            12 branches · 8 recovery partners · Telegram ops
          </p>
        </div>
      </div>
      <div className="max-w-[96rem] mx-auto mt-6 pt-4 border-t border-stone-200 dark:border-stone-800 text-center text-xs text-stone-500 dark:text-stone-400">
        &copy; 2026 Team Lonewolves &middot; ZeroSpoil v2.1
      </div>
    </footer>
  );
}
