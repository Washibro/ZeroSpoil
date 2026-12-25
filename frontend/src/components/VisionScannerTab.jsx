import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Camera, Flashlight, Recycle, Sparkles, Tag, Upload } from "lucide-react";
import { api } from "../lib/api";
import { InfoPill } from "./GlossaryModal";

const DEFAULT_PRESETS = [
  { preset_id: "fresh_green", label: "Fresh Green (Stage 2)", grade: "PEAK FRESHNESS" },
  { preset_id: "deshi_potato_healthy", label: "Deshi Potato (Healthy Brown)", grade: "PEAK FRESHNESS" },
  { preset_id: "overripe_spotted", label: "Overripe Spotted (Stage 6)", grade: "CRITICAL SPOILAGE RISK" },
];

export function VisionScannerTab({ batches, onOpenGlossary, onDataMutated, onNotify, onNavigateTab }) {
  const [presets, setPresets] = useState(DEFAULT_PRESETS);
  const [selectedBatch, setSelectedBatch] = useState("");
  const [brownProduce, setBrownProduce] = useState(false);
  const [cloudAudit, setCloudAudit] = useState(true);
  const [cameraActive, setCameraActive] = useState(false);
  const [torchSupported, setTorchSupported] = useState(false);
  const [torchOn, setTorchOn] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  const [hud, setHud] = useState(null);
  const [stableCount, setStableCount] = useState(0);
  const [result, setResult] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [detectorReady, setDetectorReady] = useState(false);

  const videoRef = useRef(null);
  const overlayRef = useRef(null);
  const workCanvasRef = useRef(null);
  const streamRef = useRef(null);
  const workerRef = useRef(null);
  const detectorRef = useRef(null);
  const rafRef = useRef(0);
  const lastHudTsRef = useRef(0);
  const windowRef = useRef([]);
  const stableFramesRef = useRef(0);
  const brownRef = useRef(false);

  useEffect(() => {
    brownRef.current = brownProduce;
  }, [brownProduce]);

  useEffect(() => {
    api.getVisionPresets().then((d) => {
      if (d.presets?.length) setPresets(d.presets);
    }).catch(() => {});

    // Boot dedicated ES Web Worker
    const worker = new Worker(new URL("../workers/visionWorker.js", import.meta.url), { type: "module" });
    worker.postMessage({ type: "init" });
    worker.onmessage = (e) => {
      if (e.data?.type === "result") {
        const m = e.data.metrics;
        const now = performance.now();
        windowRef.current.push(m);
        if (windowRef.current.length > 5) windowRef.current.shift();

        if (m.qualityOk) stableFramesRef.current += 1;
        else stableFramesRef.current = 0;

        // Throttle React HUD updates to ~4-5 Hz
        if (now - lastHudTsRef.current >= 220) {
          lastHudTsRef.current = now;
          setHud(m);
          setStableCount(Math.min(6, stableFramesRef.current));
        }

        if (stableFramesRef.current >= 6 && streamRef.current) {
          stableFramesRef.current = 0;
          captureAndClassify(false);
        }
      }
    };
    workerRef.current = worker;

    // Lazy-load MediaPipe ObjectDetector in background without blocking initial app paint
    import("@mediapipe/tasks-vision")
      .then(async ({ FilesetResolver, ObjectDetector }) => {
        const vision = await FilesetResolver.forVisionTasks(
          "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.18/wasm"
        );
        const det = await ObjectDetector.createFromOptions(vision, {
          baseOptions: {
            modelAssetPath:
              "https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float16/1/efficientdet_lite0.tflite",
            delegate: "GPU",
          },
          runningMode: "VIDEO",
          scoreThreshold: 0.45,
          maxResults: 2,
        });
        detectorRef.current = det;
        setDetectorReady(true);
      })
      .catch(() => {
        setDetectorReady(false);
      });

    return () => {
      stopCamera();
      worker.terminate();
      detectorRef.current?.close?.();
    };
  }, []);

  const stopCamera = () => {
    cancelAnimationFrame(rafRef.current);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
    setTorchOn(false);
    setTorchSupported(false);
    stableFramesRef.current = 0;
    setStableCount(0);
  };

  const toggleTorch = async () => {
    const track = streamRef.current?.getVideoTracks?.()[0];
    if (!track) return;
    try {
      const next = !torchOn;
      await track.applyConstraints({ advanced: [{ torch: next }] });
      setTorchOn(next);
    } catch {
      setTorchSupported(false);
    }
  };

  const startCamera = async () => {
    setCameraError("");
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setCameraError("Live camera requires HTTPS or localhost. Use photo upload instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      const track = stream.getVideoTracks()[0];
      const caps = track?.getCapabilities?.() || {};
      setTorchSupported(Boolean(caps.torch));
      setCameraActive(true);
      windowRef.current = [];
      stableFramesRef.current = 0;

      requestAnimationFrame(() => {
        if (!videoRef.current) return;
        videoRef.current.srcObject = stream;
        videoRef.current.onloadedmetadata = () => {
          videoRef.current?.play().catch(() => {});
          runFrameLoop();
        };
      });
    } catch {
      setCameraError("Camera unavailable or denied. Use photo upload or presets.");
    }
  };

  const runFrameLoop = () => {
    const tick = () => {
      const video = videoRef.current;
      const overlay = overlayRef.current;
      const work = workCanvasRef.current;
      if (!video || !streamRef.current) return;

      if (video.readyState >= 2 && work && overlay) {
        const vw = video.videoWidth || 640;
        const vh = video.videoHeight || 480;
        overlay.width = vw;
        overlay.height = vh;
        const octx = overlay.getContext("2d");
        octx.clearRect(0, 0, vw, vh);

        // Draw MediaPipe detection box if loaded
        let box = { x: vw * 0.2, y: vh * 0.18, w: vw * 0.6, h: vh * 0.64 };
        if (detectorRef.current) {
          try {
            const dets = detectorRef.current.detectForVideo(video, performance.now());
            const top = dets?.detections?.[0]?.boundingBox;
            if (top && top.width > 40 && top.height > 40) {
              box = { x: top.originX, y: top.originY, w: top.width, h: top.height };
            }
          } catch {}
        }
        octx.strokeStyle = "#16A34A";
        octx.lineWidth = 2.5;
        octx.strokeRect(box.x, box.y, box.w, box.h);

        // Send compact crop to Web Worker
        work.width = 128;
        work.height = 128;
        const wctx = work.getContext("2d", { willReadFrequently: true });
        wctx.drawImage(video, box.x, box.y, box.w, box.h, 0, 0, 128, 128);
        const imageData = wctx.getImageData(0, 0, 128, 128);
        workerRef.current?.postMessage({
          type: "analyze",
          imageData,
          naturallyBrownSkin: brownRef.current,
        });
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  };

  const medianMetric = () => {
    const arr = windowRef.current;
    if (!arr.length) return hud;
    const sorted = [...arr].sort((a, b) => a.confidence - b.confidence);
    return sorted[Math.floor(sorted.length / 2)];
  };

  const compressCropToFile = (sourceEl, maxDim = 512, quality = 0.72) =>
    new Promise((resolve) => {
      const c = document.createElement("canvas");
      const sw = sourceEl.videoWidth || sourceEl.naturalWidth || 512;
      const sh = sourceEl.videoHeight || sourceEl.naturalHeight || 512;
      const scale = Math.min(1, maxDim / Math.max(sw, sh));
      c.width = Math.round(sw * scale);
      c.height = Math.round(sh * scale);
      c.getContext("2d").drawImage(sourceEl, 0, 0, c.width, c.height);
      setPreviewUrl(c.toDataURL("image/jpeg", quality));
      c.toBlob((blob) => {
        resolve(blob ? new File([blob], "produce_crop.jpg", { type: "image/jpeg" }) : null);
      }, "image/jpeg", quality);
    });

  const captureAndClassify = async (forceCloud = false) => {
    if (!videoRef.current || analyzing) return;
    const edge = medianMetric();
    const file = await compressCropToFile(videoRef.current, 512, 0.72);
    stopCamera();
    if (!file) return;

    // Confidence-gated escalation: >=85% high-confidence local finishes instantly
    if (edge && edge.confidence >= 0.85 && !forceCloud) {
      setResult({
        ...edge,
        detected_item: brownProduce ? "Brown-Skin Produce (Verified)" : "Produce Sample",
        recommendation:
          edge.ripeness_stage >= 5
            ? "Propose dynamic markdown or circular diversion immediately."
            : "Healthy on-device read. Standard FEFO cold-chain storage.",
        batch_updated_in_db: false,
      });
      if (onNotify) onNotify(`On-device verdict in ${edge.elapsedMs} ms (0 cloud tokens).`);
      return;
    }

    await submitToCloud(file, edge, forceCloud || cloudAudit);
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    stopCamera();
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    const img = new Image();
    img.onload = async () => {
      const work = workCanvasRef.current;
      let edge = null;
      if (work) {
        work.width = 128;
        work.height = 128;
        const wctx = work.getContext("2d", { willReadFrequently: true });
        wctx.drawImage(img, 0, 0, 128, 128);
        const imageData = wctx.getImageData(0, 0, 128, 128);
        workerRef.current?.postMessage({ type: "analyze", imageData, naturallyBrownSkin: brownRef.current });
      }
      const compressed = await compressCropToFile(img, 512, 0.72);
      await submitToCloud(compressed || file, edge, cloudAudit);
    };
    img.src = url;
  };

  const submitToCloud = async (file, edge, useGemini) => {
    setAnalyzing(true);
    try {
      const linked = (batches || []).find((b) => b.batch_code === selectedBatch);
      const res = await api.analyzeVision({
        file,
        batchCode: selectedBatch || undefined,
        useGemini,
        edgeTelemetry: edge,
        qrProductName: linked?.product_name,
        naturallyBrownSkin: linked ? Boolean(linked.naturally_brown_skin) : brownProduce,
      });
      setResult(res);
      if (res.batch_updated_in_db && onDataMutated) onDataMutated();
    } catch (err) {
      setCameraError(err.message || "Vision analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  const runPreset = async (presetId) => {
    stopCamera();
    setPreviewUrl("");
    setAnalyzing(true);
    try {
      const res = await api.analyzeVision({
        presetId,
        batchCode: selectedBatch || undefined,
        useGemini: false,
      });
      setResult(res);
      if (res.batch_updated_in_db && onDataMutated) onDataMutated();
    } catch (err) {
      setCameraError(err.message);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleBatchSelect = (code) => {
    setSelectedBatch(code);
    const b = (batches || []).find((x) => x.batch_code === code);
    if (b) setBrownProduce(Boolean(b.naturally_brown_skin));
  };

  const produceBatches = (batches || []).filter(
    (b) => b.category === "Fruits" || b.category === "Vegetables"
  );

  const stageTone = (stage) => {
    if (stage >= 5) return "bg-rose-50 dark:bg-rose-950/40 border-rose-300 dark:border-rose-800 text-rose-800 dark:text-rose-200";
    if (stage === 4) return "bg-amber-50 dark:bg-amber-950/40 border-amber-300 dark:border-amber-800 text-amber-800 dark:text-amber-200";
    return "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-300 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200";
  };

  return (
    <div className="space-y-5">
      <canvas ref={workCanvasRef} className="hidden" />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Camera className="w-5 h-5 text-emerald-700 dark:text-emerald-400" />
          <h2 className="font-display text-[1.25rem] font-semibold">Edge Vision QA</h2>
          <InfoPill termKey="vision" onOpen={onOpenGlossary} label="Vision Scanner" />
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-[0.8125rem]">
          <select
            value={selectedBatch}
            onChange={(e) => handleBatchSelect(e.target.value)}
            className="rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3 py-1.5"
          >
            <option value="">Auto-link urgent batch</option>
            {produceBatches.slice(0, 24).map((b) => (
              <option key={b.batch_code} value={b.batch_code}>
                {b.batch_code} · {b.product_name} {b.naturally_brown_skin ? "(Brown-skin)" : ""}
              </option>
            ))}
          </select>

          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={brownProduce}
              onChange={(e) => setBrownProduce(e.target.checked)}
              className="accent-emerald-700"
            />
            <span>Brown-skin safe</span>
          </label>

          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={cloudAudit}
              onChange={(e) => setCloudAudit(e.target.checked)}
              className="accent-emerald-700"
            />
            <span>Cloud Audit</span>
          </label>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 glass-card rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap gap-2.5">
            {!cameraActive ? (
              <button
                type="button"
                onClick={startCamera}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-[0.8125rem] font-semibold cursor-pointer"
              >
                <Camera className="w-4 h-4" />
                <span>Start Camera</span>
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => captureAndClassify(false)}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-[0.8125rem] font-semibold cursor-pointer"
                >
                  <Camera className="w-4 h-4" />
                  <span>Inspect</span>
                </button>
                <button
                  type="button"
                  onClick={() => captureAndClassify(true)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-sky-400 text-sky-700 dark:text-sky-300 text-[0.8125rem] font-semibold cursor-pointer"
                >
                  <Sparkles className="w-4 h-4" />
                  <span>Deep Cloud Audit</span>
                </button>
                {torchSupported && (
                  <button
                    type="button"
                    onClick={toggleTorch}
                    className={`p-2 rounded-xl border cursor-pointer ${torchOn ? "bg-amber-500 text-white border-amber-500" : "border-stone-300 dark:border-stone-700"}`}
                    aria-label="Toggle torch"
                  >
                    <Flashlight className="w-4 h-4" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={stopCamera}
                  className="px-3 py-2 rounded-xl border border-stone-300 dark:border-stone-700 text-[0.8125rem] cursor-pointer"
                >
                  Stop
                </button>
              </>
            )}

            <label className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 text-[0.8125rem] font-semibold cursor-pointer">
              <Upload className="w-4 h-4" />
              <span>Upload Photo</span>
              <input type="file" accept="image/*" capture="environment" onChange={handleFileUpload} className="hidden" />
            </label>
          </div>

          {cameraError && (
            <div className="rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 px-3 py-2 text-[0.8125rem] text-amber-900 dark:text-amber-200 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{cameraError}</span>
            </div>
          )}

          {/* Camera Viewport + Overlay Canvas */}
          <div className="relative w-full h-[18rem] rounded-xl bg-stone-900 overflow-hidden flex items-center justify-center border border-stone-700">
            {cameraActive ? (
              <>
                <video ref={videoRef} playsInline muted className="w-full h-full object-cover" />
                <canvas ref={overlayRef} className="pointer-events-none absolute inset-0 w-full h-full object-cover" />
                {hud && !hud.qualityOk && (
                  <div className="absolute top-3 left-3 px-2.5 py-1 rounded-lg bg-amber-600/90 text-white text-[0.75rem] font-semibold">
                    Hold steady...
                  </div>
                )}
                <div className="absolute bottom-3 right-3 px-2.5 py-1 rounded-lg bg-stone-950/75 text-white text-[0.75rem] tabular-nums">
                  Lock {stableCount}/6 · {detectorReady ? "MediaPipe" : "Frame Gate"}
                </div>
              </>
            ) : previewUrl ? (
              <img src={previewUrl} alt="Produce crop preview" className="w-full h-full object-contain" />
            ) : (
              <div className="text-center px-6 text-stone-400">
                <Camera className="w-8 h-8 mx-auto mb-2 text-stone-500" />
                <p className="text-[0.8125rem]">640x480 edge stream ready</p>
              </div>
            )}
          </div>

          {/* Live Edge Telemetry HUD */}
          {hud && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[0.75rem] tabular-nums">
              <div className="rounded-lg border border-stone-200 dark:border-stone-800 px-3 py-2">
                <p className="text-stone-500">Sharpness</p>
                <p className="font-semibold">{hud.sharpness}</p>
              </div>
              <div className="rounded-lg border border-stone-200 dark:border-stone-800 px-3 py-2">
                <p className="text-stone-500">Lighting</p>
                <p className="font-semibold">{hud.lightingStatus}</p>
              </div>
              <div className="rounded-lg border border-stone-200 dark:border-stone-800 px-3 py-2">
                <p className="text-stone-500">Texture</p>
                <p className="font-semibold">{hud.textureRoughness}</p>
              </div>
              <div className="rounded-lg border border-stone-200 dark:border-stone-800 px-3 py-2">
                <p className="text-stone-500">Latency</p>
                <p className="font-semibold">{hud.elapsedMs} ms</p>
              </div>
            </div>
          )}

          {/* Presets */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {presets.map((p) => (
              <button
                key={p.preset_id}
                type="button"
                onClick={() => runPreset(p.preset_id)}
                disabled={analyzing}
                className="text-left p-3 rounded-xl border border-stone-200 dark:border-stone-700 hover:border-emerald-600 bg-white/70 dark:bg-stone-900/70 transition-colors cursor-pointer"
              >
                <p className="text-[0.8125rem] font-semibold">{p.label}</p>
                <p className="text-[0.75rem] text-stone-500 mt-0.5">{p.grade}</p>
              </button>
            ))}
          </div>
        </div>

        {/* Verdict & Financial Action Box */}
        <div className="lg:col-span-5 glass-card rounded-2xl p-5 flex flex-col justify-between gap-4">
          {analyzing ? (
            <div className="py-16 text-center text-[0.8125rem] text-stone-500">
              Analyzing produce crop &amp; syncing audit log...
            </div>
          ) : result ? (
            <div className="space-y-4">
              <div className={`rounded-xl border p-4 ${stageTone(result.ripeness_stage)}`}>
                <p className="text-[0.75rem] font-semibold">
                  Stage {result.ripeness_stage}/7 · {result.detected_item}
                </p>
                <p className="font-display text-[1.25rem] font-semibold mt-0.5">{result.grade}</p>
                <p className="text-[0.75rem] mt-1 opacity-90">{result.engine}</p>
              </div>

              <div className="grid grid-cols-2 gap-3 tabular-nums">
                <div className="rounded-xl border border-stone-200 dark:border-stone-800 p-3">
                  <p className="text-[0.75rem] text-stone-500">Est. Remaining</p>
                  <p className="font-display text-[1.375rem] font-semibold">
                    {result.estimated_remaining_hours}h
                  </p>
                </div>
                <div className="rounded-xl border border-stone-200 dark:border-stone-800 p-3">
                  <p className="text-[0.75rem] text-stone-500">Confidence</p>
                  <p className="font-display text-[1.375rem] font-semibold">
                    {Math.round((result.confidence || 0.8) * 100)}%
                  </p>
                </div>
              </div>

              <div className="rounded-xl border border-stone-200 dark:border-stone-800 p-3.5 text-[0.8125rem] space-y-1">
                <p className="font-semibold">QA Finding</p>
                <p className="text-stone-700 dark:text-stone-300">{result.recommendation}</p>
                {result.observed_defects && (
                  <p className="text-[0.75rem] text-stone-500">Defects: {result.observed_defects}</p>
                )}
              </div>

              {/* Financial Action Box */}
              {result.financial_action && (
                <div className="rounded-xl bg-orange-50 dark:bg-orange-950/40 border border-orange-300 dark:border-orange-800 p-4 space-y-2">
                  <p className="text-[0.75rem] font-semibold text-orange-800 dark:text-orange-300">
                    Financial Action ({result.financial_action.batch_code})
                  </p>
                  <button
                    type="button"
                    onClick={() =>
                      onNavigateTab &&
                      onNavigateTab(result.financial_action.type === "RECOVERY" ? "recovery" : "allocation")
                    }
                    className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-[0.8125rem] font-semibold cursor-pointer"
                  >
                    {result.financial_action.type === "RECOVERY" ? (
                      <Recycle className="w-4 h-4" />
                    ) : (
                      <Tag className="w-4 h-4" />
                    )}
                    <span>{result.financial_action.label}</span>
                  </button>
                </div>
              )}

              {result.batch_updated_in_db && (
                <p className="text-[0.75rem] text-emerald-700 dark:text-emerald-400">
                  Batch {result.linked_batch_code} synced &amp; logged.
                </p>
              )}
            </div>
          ) : (
            <div className="py-16 text-center text-[0.8125rem] text-stone-500">
              Start camera, upload a crop, or click a preset.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
