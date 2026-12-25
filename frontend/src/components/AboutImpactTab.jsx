import React, { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Building2, FileText, ImageOff, Layers, Leaf, ShieldCheck } from "lucide-react";

const STORY_GALLERY = [
  {
    src: "/gallery/cold-chain-crates.jpg",
    title: "Cold-Chain Dispatch",
    caption: "Chilled crates across 12 Dhaka supermarket branches",
  },
  {
    src: "/gallery/field-qa-scan.jpg",
    title: "Field QA & QR Audit",
    caption: "Edge vision check protecting brown-skin staples",
  },
  {
    src: "/gallery/circular-recovery.jpg",
    title: "Circular Recovery Loop",
    caption: "80% of spoiled stock diverted to biogas & compost",
  },
];

const WORKFLOW_PLATES = [
  {
    src: "/images/about/illustrations/dhaka-weather-shelf-life.png",
    title: "Weather-Aware Shelf Life",
    caption: "Open-Meteo Dhaka heat and humidity shift dispatch quantities and FEFO urgency",
  },
  {
    src: "/images/about/illustrations/brown-skin-safeguard.png",
    title: "Brown-Skin Safeguard",
    caption: "Natural peel on potatoes, onions, ginger, sofeda, and mushrooms is never flagged as rot",
  },
  {
    src: "/images/about/illustrations/smart-markdown-transfer.png",
    title: "Smart Markdown & Transfer",
    caption: "Moves surplus stock to busy branches when net gain beats van cost, with 20–40% markdowns",
  },
  {
    src: "/images/about/illustrations/live-ops-telegram-alert.png",
    title: "Live Ops Telegram Alerts",
    caption: "Branch managers receive M-09 human-approved alerts directly in Telegram",
  },
];

const CIRCULAR_TIERS = [
  {
    step: "Tier 1",
    title: "Markdown & NGO Rescue",
    detail: "Edible near-expiry produce cleared at 20–40% off or routed to Mirpur & Old Dhaka kitchens.",
  },
  {
    step: "Tier 2",
    title: "Animal Feed Co-ops",
    detail: "Non-retail trimmings collected by Gazipur and Ashulia livestock feed units.",
  },
  {
    step: "Tier 3",
    title: "Organic Compost Beds",
    detail: "High-moisture produce turned into nutrient-rich soil at Matuail & Keraniganj (~405 kg/mo).",
  },
  {
    step: "Tier 4",
    title: "Clean Biogas Energy",
    detail: "Anaerobic digestion at Aminbazar & Savar generates ~384 kWh/mo clean energy.",
  },
];

export function AboutImpactTab() {
  const [failedImgs, setFailedImgs] = useState({});

  const renderImg = (src, alt, className = "w-full h-full object-cover") =>
    failedImgs[src] ? (
      <ImageOff className="w-7 h-7 text-stone-400" aria-hidden="true" />
    ) : (
      <img
        src={src}
        alt={alt}
        loading="lazy"
        onError={() => setFailedImgs((prev) => ({ ...prev, [src]: true }))}
        className={className}
      />
    );

  return (
    <div className="space-y-6 max-w-[78rem] mx-auto">
      {/* Header */}
      <div className="glass-card rounded-2xl p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400 text-xs font-semibold">
            <Leaf className="w-4 h-4" />
            <span>Team Lonewolves · Dhaka, Bangladesh</span>
          </div>
          <h2 className="font-display text-[1.5rem] font-semibold">About &amp; Impact</h2>
        </div>
        <Link
          to="/docs"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-[0.8125rem] font-semibold"
        >
          <FileText className="w-4 h-4" />
          <span>Open Live Pitch &amp; /docs</span>
        </Link>
      </div>

      {/* Original 3-Card Story Gallery */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {STORY_GALLERY.map((item) => (
          <figure key={item.src} className="glass-card rounded-2xl overflow-hidden flex flex-col">
            <div className="aspect-video w-full bg-[#FAF8F5] dark:bg-stone-900 overflow-hidden flex items-center justify-center">
              {renderImg(item.src, item.title)}
            </div>
            <figcaption className="p-4 space-y-0.5">
              <p className="font-display text-[1rem] font-semibold text-stone-900 dark:text-stone-100">
                {item.title}
              </p>
              <p className="text-xs text-stone-500 dark:text-stone-400">{item.caption}</p>
            </figcaption>
          </figure>
        ))}
      </div>

      {/* 4 New Watercolor-and-Ink Operational Plates (16:9) */}
      <div className="space-y-3">
        <h3 className="font-display text-[1.125rem] font-semibold">How ZeroSpoil Works</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {WORKFLOW_PLATES.map((plate) => (
            <figure key={plate.src} className="glass-card rounded-2xl overflow-hidden flex flex-col">
              <div className="aspect-video w-full bg-[#FAF9F6] overflow-hidden flex items-center justify-center">
                {renderImg(plate.src, plate.title)}
              </div>
              <figcaption className="p-4 space-y-0.5">
                <p className="font-display text-[1rem] font-semibold text-stone-900 dark:text-stone-100">
                  {plate.title}
                </p>
                <p className="text-xs text-stone-500 dark:text-stone-400">{plate.caption}</p>
              </figcaption>
            </figure>
          ))}
        </div>
      </div>

      {/* 5th Illustration: 9:16 Circular Recovery Cascade with Aligned Tier Labels */}
      <div className="glass-card rounded-2xl p-6 grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
        <div className="md:col-span-5 flex justify-center">
          <div className="w-full max-w-[18rem] aspect-[9/16] rounded-xl overflow-hidden bg-[#FAF9F6] flex items-center justify-center border border-stone-200 dark:border-stone-800">
            {renderImg("/images/about/illustrations/circular-flow-vertical.png", "4-tier circular recovery cascade", "w-full h-full object-contain")}
          </div>
        </div>
        <div className="md:col-span-7 space-y-4">
          <h3 className="font-display text-[1.25rem] font-semibold">Zero-Landfill Circular Cascade</h3>
          <div className="space-y-3">
            {CIRCULAR_TIERS.map((tier) => (
              <div key={tier.step} className="rounded-xl border border-stone-200 dark:border-stone-800 p-4 space-y-0.5">
                <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">{tier.step}</p>
                <p className="font-semibold text-[0.9375rem] text-stone-900 dark:text-stone-100">{tier.title}</p>
                <p className="text-xs text-stone-600 dark:text-stone-400">{tier.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Revenue Model */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 tabular-nums">
        {[
          { label: "Branch SaaS", value: "৳ 15,000 / mo", sub: "Core forecasting, FEFO & QA" },
          { label: "Recovery Share", value: "5%", sub: "Aligned with recovered revenue" },
          { label: "Biomass Coordination", value: "৳ 2–4 / kg", sub: "Circular diversion routing" },
          { label: "Target Gross Margin", value: "80%+", sub: "Edge CV + local SQL/Ridge" },
        ].map((card) => (
          <div key={card.label} className="glass-card rounded-2xl p-5">
            <p className="text-xs text-stone-500">{card.label}</p>
            <p className="font-display text-[1.5rem] font-semibold text-emerald-700 dark:text-emerald-400 mt-1">
              {card.value}
            </p>
            <p className="text-xs text-stone-500 mt-1">{card.sub}</p>
          </div>
        ))}
      </div>

      {/* Scalability Roadmap */}
      <div className="glass-card rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2 font-display text-[1.125rem] font-semibold">
          <Layers className="w-5 h-5 text-teal-700 dark:text-teal-400" />
          <span>Scalability Roadmap</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-[0.8125rem]">
          <div className="rounded-xl border border-emerald-300 dark:border-emerald-800 p-4 space-y-1.5">
            <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">Live · v2.1</p>
            <p className="font-semibold">12-Branch Dhaka Network</p>
            <p className="text-stone-600 dark:text-stone-400">8 recovery partners, QR lifecycle audit, edge CV, Telegram ops.</p>
          </div>
          <div className="rounded-xl border border-amber-300 dark:border-amber-800 p-4 space-y-1.5">
            <p className="text-xs font-semibold text-amber-700 dark:text-amber-400">Phase 2 Roadmap</p>
            <p className="font-semibold">50+ Multi-Chain Outlets</p>
            <p className="text-stone-600 dark:text-stone-400">Flash-Rescue B2B marketplace &amp; custom INT8 ONNX edge models.</p>
          </div>
          <div className="rounded-xl border border-sky-300 dark:border-sky-800 p-4 space-y-1.5">
            <p className="text-xs font-semibold text-sky-700 dark:text-sky-400">Phase 3 Scale</p>
            <p className="font-semibold">National Cold-Chain Grid</p>
            <p className="text-stone-600 dark:text-stone-400">Cross-district hubs integrated with municipal biogas plants.</p>
          </div>
        </div>
      </div>

      {/* Safeguards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[0.8125rem]">
        <div className="glass-card rounded-2xl p-5 flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 text-emerald-700 dark:text-emerald-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">M-09 Human Sign-Off</p>
            <p className="text-stone-600 dark:text-stone-400 mt-0.5">
              Every dispatch, markdown, transfer, recovery route, and Telegram alert stamps approver email in PostgreSQL.
            </p>
          </div>
        </div>
        <div className="glass-card rounded-2xl p-5 flex items-start gap-3">
          <Building2 className="w-5 h-5 text-orange-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Enterprise ESG Add-On</p>
            <p className="text-stone-600 dark:text-stone-400 mt-0.5">
              Print-ready A4 UN FAOSTAT audit exports aligned with corporate sustainability reporting.
            </p>
            <ArrowRight className="w-3.5 h-3.5 text-stone-400 mt-1" />
          </div>
        </div>
      </div>
    </div>
  );
}
