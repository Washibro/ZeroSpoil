import React, { useEffect, useRef, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { Camera, CameraOff, QrCode, Search, ShieldCheck, X } from "lucide-react";
import { api } from "../lib/api";

export function QrBatchModal({ open, initialToken = "", onClose }) {
  const [token, setToken] = useState(initialToken);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [scanning, setScanning] = useState(false);

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const rafRef = useRef(0);

  const stopScan = () => {
    cancelAnimationFrame(rafRef.current);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setScanning(false);
  };

  useEffect(() => {
    if (!open) {
      stopScan();
      return;
    }
    setToken(initialToken || "");
    if (initialToken) lookup(initialToken);
    else {
      setData(null);
      setError("");
    }
    return () => stopScan();
  }, [open, initialToken]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const lookup = async (val) => {
    const clean = (val ?? token).trim();
    if (!clean) return;
    setLoading(true);
    setError("");
    try {
      const res = await api.lookupBatchQr(clean);
      setData(res);
    } catch (err) {
      setData(null);
      setError(err.message || "Batch QR token not found.");
    } finally {
      setLoading(false);
    }
  };

  const toggleScan = async () => {
    if (scanning) {
      stopScan();
      return;
    }
    setError("");
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setError("Camera access requires HTTPS or localhost.");
      return;
    }
    try {
      const hasNative = "BarcodeDetector" in window;
      const detector = hasNative ? new window.BarcodeDetector({ formats: ["qr_code"] }) : null;
      const jsQR = hasNative ? null : (await import("jsqr")).default;
      const scanCanvas = hasNative ? null : document.createElement("canvas");

      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      });
      streamRef.current = stream;
      setScanning(true);

      const scanLoop = async () => {
        const video = videoRef.current;
        if (!streamRef.current) return;
        if (video && video.readyState >= 2) {
          try {
            let raw = "";
            if (detector) {
              const codes = await detector.detect(video);
              raw = codes?.[0]?.rawValue?.trim() || "";
            } else if (jsQR && scanCanvas) {
              const w = Math.min(480, video.videoWidth || 320);
              const h = Math.round(w * ((video.videoHeight || 240) / (video.videoWidth || 320)));
              scanCanvas.width = w;
              scanCanvas.height = h;
              const ctx = scanCanvas.getContext("2d", { willReadFrequently: true });
              ctx.drawImage(video, 0, 0, w, h);
              const img = ctx.getImageData(0, 0, w, h);
              raw = jsQR(img.data, w, h, { inversionAttempts: "dontInvert" })?.data?.trim() || "";
            }
            if (raw) {
              stopScan();
              setToken(raw);
              lookup(raw);
              return;
            }
          } catch {}
        }
        rafRef.current = requestAnimationFrame(scanLoop);
      };

      requestAnimationFrame(() => {
        if (!videoRef.current) return;
        videoRef.current.srcObject = stream;
        videoRef.current.onloadedmetadata = () => {
          videoRef.current?.play().catch(() => {});
          rafRef.current = requestAnimationFrame(scanLoop);
        };
      });
    } catch {
      stopScan();
      setError("Camera permission denied or unavailable.");
    }
  };

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-stone-950/55 p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="glass-card w-full max-w-[44rem] max-h-[90vh] overflow-y-auto rounded-2xl p-6 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-stone-200 dark:border-stone-800 pb-3">
          <div className="flex items-center gap-2">
            <QrCode className="w-5 h-5 text-emerald-700 dark:text-emerald-400" />
            <h3 className="font-display text-[1.1875rem] font-semibold">Batch QR Lookup</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg border border-stone-200 dark:border-stone-700 cursor-pointer"
            aria-label="Close QR lookup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            lookup();
          }}
          className="mt-4 flex gap-2"
        >
          <input
            type="text"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Enter QR token or batch code (e.g. ZS-QR-GUL2-1001)"
            className="flex-1 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2 text-[0.8125rem] focus:outline-none focus:border-emerald-600"
          />
          <button
            type="button"
            onClick={toggleScan}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-[0.8125rem] font-semibold cursor-pointer ${
              scanning
                ? "bg-rose-600 text-white border-rose-600"
                : "border-stone-300 dark:border-stone-700 hover:border-emerald-600"
            }`}
            title="Scan QR code with camera"
          >
            {scanning ? <CameraOff className="w-4 h-4" /> : <Camera className="w-4 h-4" />}
            <span className="hidden sm:inline">{scanning ? "Stop" : "Scan"}</span>
          </button>
          <button
            type="submit"
            disabled={loading || !token.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white text-[0.8125rem] font-semibold cursor-pointer"
          >
            <Search className="w-4 h-4" />
            <span>Lookup</span>
          </button>
        </form>

        {scanning && (
          <div className="mt-3 relative w-full h-56 rounded-xl overflow-hidden bg-stone-900 border border-stone-700">
            <video ref={videoRef} playsInline muted className="w-full h-full object-cover" />
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="w-36 h-36 border-2 border-emerald-400 rounded-xl" />
            </div>
            <span className="absolute bottom-2 left-1/2 -translate-x-1/2 px-2.5 py-0.5 rounded-md bg-stone-950/75 text-white text-xs">
              Point at batch QR code
            </span>
          </div>
        )}

        {error && (
          <div className="mt-3 rounded-lg border border-rose-300 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 px-3 py-2 text-[0.8125rem] text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {loading && <p className="mt-6 text-center text-[0.8125rem] text-stone-500">Loading traceability audit...</p>}

        {data && (
          <div className="mt-5 space-y-5">
            <div className="flex flex-col sm:flex-row gap-5 items-center sm:items-start rounded-xl border border-stone-200 dark:border-stone-800 bg-white/80 dark:bg-stone-900/80 p-4">
              <div className="p-2.5 bg-white rounded-xl border border-stone-200 shrink-0">
                <QRCodeSVG value={data.batch.qr_code} size={96} />
              </div>
              <div className="flex-1 text-center sm:text-left space-y-1.5">
                <p className="font-mono text-[0.75rem] text-emerald-700 dark:text-emerald-400 font-semibold">
                  {data.batch.qr_code} · {data.batch.batch_code}
                </p>
                <h4 className="font-display text-[1.125rem] font-semibold">{data.batch.product_name}</h4>
                <p className="text-[0.8125rem] text-stone-600 dark:text-stone-400">
                  {data.batch.store_name} · {data.batch.optimal_temp_c} · {data.batch.foodkeeper_ref}
                </p>
                <div className="flex flex-wrap justify-center sm:justify-start gap-2 pt-1 tabular-nums text-[0.75rem]">
                  <span className="px-2 py-0.5 rounded bg-stone-100 dark:bg-stone-800 font-semibold">
                    {data.batch.current_qty_kg} / {data.batch.initial_qty_kg} kg
                  </span>
                  <span className="px-2 py-0.5 rounded bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 font-semibold">
                    {data.batch.remaining_hours}h left
                  </span>
                  <span className="px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300 font-semibold">
                    Stage {data.batch.ripeness_stage}/7 · {data.batch.status}
                  </span>
                  {data.batch.naturally_brown_skin && (
                    <span className="px-2 py-0.5 rounded bg-sky-50 dark:bg-sky-950/50 border border-sky-200 dark:border-sky-800 text-sky-800 dark:text-sky-300 font-semibold">
                      Brown-skin protected
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Freshness Audit Summary */}
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 text-[0.8125rem] font-semibold">
                <ShieldCheck className="w-4 h-4 text-emerald-700 dark:text-emerald-400" />
                <span>Lifecycle &amp; Freshness Audit Trail</span>
              </div>
              <ol className="space-y-2 border-l-2 border-emerald-200 dark:border-emerald-800 pl-4 ml-1.5">
                {(data.lifecycle_timeline || []).map((step, i) => (
                  <li key={i} className="text-[0.8125rem]">
                    <p className="font-semibold text-stone-900 dark:text-stone-100">{step.stage}</p>
                    <p className="text-stone-600 dark:text-stone-400">{step.detail}</p>
                    <p className="text-[0.75rem] text-stone-500">
                      {step.actor}
                      {step.timestamp ? ` · ${new Date(step.timestamp).toLocaleString()}` : ""}
                    </p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
