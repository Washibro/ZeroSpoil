// Dedicated Web Worker for <5ms OffscreenCanvas Vision Quality Gate + CIE L*a*b* / GLCM features
// Includes a clean optional ONNX plug-in slot (/models/freshness.int8.onnx) for Phase 2.

let optionalOnnxSession = null;

function rgbToLab(r, g, b) {
  let R = r / 255;
  let G = g / 255;
  let B = b / 255;
  R = R > 0.04045 ? Math.pow((R + 0.055) / 1.055, 2.4) : R / 12.92;
  G = G > 0.04045 ? Math.pow((G + 0.055) / 1.055, 2.4) : G / 12.92;
  B = B > 0.04045 ? Math.pow((B + 0.055) / 1.055, 2.4) : B / 12.92;

  const X = (R * 0.4124 + G * 0.3576 + B * 0.1805) / 0.95047;
  const Y = (R * 0.2126 + G * 0.7152 + B * 0.0722) / 1.0;
  const Z = (R * 0.0193 + G * 0.1192 + B * 0.9505) / 1.08883;

  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const fx = f(X);
  const fy = f(Y);
  const fz = f(Z);
  return {
    L: 116 * fy - 16,
    a: 500 * (fx - fy),
    b: 200 * (fy - fz),
  };
}

function computeFrameMetrics(imageData, naturallyBrownSkin = false) {
  const { data, width, height } = imageData;
  const totalPixels = width * height;
  const gray = new Float32Array(totalPixels);

  let sumR = 0;
  let sumG = 0;
  let sumB = 0;
  let clipped = 0;
  let dark = 0;

  for (let i = 0, p = 0; i < data.length; i += 4, p += 1) {
    const r = data[i];
    const g = data[i + 1];
    const b = data[i + 2];
    sumR += r;
    sumG += g;
    sumB += b;
    const lum = 0.299 * r + 0.587 * g + 0.114 * b;
    gray[p] = lum;
    if (r > 250 && g > 250 && b > 250) clipped += 1;
    if (r < 10 && g < 10 && b < 10) dark += 1;
  }

  // Gray-world white balance gains
  const avgR = Math.max(1, sumR / totalPixels);
  const avgG = Math.max(1, sumG / totalPixels);
  const avgB = Math.max(1, sumB / totalPixels);
  const avgGray = (avgR + avgG + avgB) / 3;
  const gainR = Math.min(1.4, Math.max(0.7, avgGray / avgR));
  const gainG = Math.min(1.4, Math.max(0.7, avgGray / avgG));
  const gainB = Math.min(1.4, Math.max(0.7, avgGray / avgB));

  // Laplacian variance blur metric & lightweight GLCM contrast/roughness proxy
  let lapSum = 0;
  let lapSq = 0;
  let lapN = 0;
  let texDiff = 0;
  for (let y = 1; y < height - 1; y += 1) {
    for (let x = 1; x < width - 1; x += 1) {
      const idx = y * width + x;
      const lap =
        gray[idx - 1] + gray[idx + 1] + gray[idx - width] + gray[idx + width] - 4 * gray[idx];
      lapSum += lap;
      lapSq += lap * lap;
      lapN += 1;
      texDiff += Math.abs(gray[idx] - gray[idx + 1]) + Math.abs(gray[idx] - gray[idx + width]);
    }
  }
  const meanLap = lapSum / Math.max(1, lapN);
  const lapVar = Math.max(0, lapSq / Math.max(1, lapN) - meanLap * meanLap);
  const glcmRoughness = Math.min(1, texDiff / Math.max(1, lapN * 120));

  // Sample foreground CIE L*a*b* inside center 70% box
  let sumL = 0;
  let sumA = 0;
  let sumBl = 0;
  let count = 0;
  let greenPx = 0;
  let yellowPx = 0;
  let brownPx = 0;
  let moldPx = 0;
  let wetRotPx = 0;

  const x0 = Math.floor(width * 0.15);
  const x1 = Math.floor(width * 0.85);
  const y0 = Math.floor(height * 0.15);
  const y1 = Math.floor(height * 0.85);

  for (let y = y0; y < y1; y += 1) {
    for (let x = x0; x < x1; x += 1) {
      const i = (y * width + x) * 4;
      const r = Math.min(255, data[i] * gainR);
      const g = Math.min(255, data[i + 1] * gainG);
      const b = Math.min(255, data[i + 2] * gainB);
      const maxC = Math.max(r, g, b);
      const minC = Math.min(r, g, b);
      const sat = maxC > 0 ? (maxC - minC) / maxC : 0;

      if (maxC > 240 && sat < 0.08) continue; // ignore white cloth/glare
      const lab = rgbToLab(r, g, b);
      sumL += lab.L;
      sumA += lab.a;
      sumBl += lab.b;
      count += 1;

      if (lab.a < -10 && lab.L > 22) greenPx += 1;
      else if (lab.b > 28 && lab.L > 55) yellowPx += 1;
      else if (lab.b > 8 && lab.L < 58 && lab.a > 0) brownPx += 1;

      if (sat < 0.12 && lab.L > 70) moldPx += 1;
      if (lab.L < 22 && sat < 0.25) wetRotPx += 1;
    }
  }

  const denom = Math.max(1, count);
  const greenPct = (greenPx / denom) * 100;
  const yellowPct = (yellowPx / denom) * 100;
  const brownPct = (brownPx / denom) * 100;
  const moldPct = (moldPx / denom) * 100;
  const wetRotPct = (wetRotPx / denom) * 100;

  const glarePct = (clipped / totalPixels) * 100;
  const darkPct = (dark / totalPixels) * 100;
  const qualityOk = lapVar >= 45 && glarePct < 18 && darkPct < 35;
  const lightingStatus =
    glarePct >= 18 ? "Glare high" : darkPct >= 35 ? "Too dark" : "Balanced";

  // Naturally-brown-skin produce classification rules
  let stage = 2;
  let grade = "PEAK FRESHNESS";
  let remHours = 120;
  let markdownPct = 0;
  let confidence = 0.86;
  let defects = "None";

  if (naturallyBrownSkin) {
    if (wetRotPct >= 12 || moldPct >= 10) {
      stage = 6;
      grade = "CRITICAL SPOILAGE RISK";
      remHours = 12;
      markdownPct = 35;
      confidence = 0.72; // escalate borderline/rot cases to Cloud VLM
      defects = "Wet glossy rot / fuzzy mold suspected";
    } else if (greenPct >= 16) {
      stage = 5;
      grade = "CAUTION — GREENING";
      remHours = 24;
      markdownPct = 30;
      confidence = 0.76;
      defects = "Greening chlorophyll shift (-a*)";
    } else {
      stage = 2;
      grade = "PEAK FRESHNESS";
      remHours = 240;
      markdownPct = 0;
      confidence = 0.89;
      defects = "None — natural brown peel protected";
    }
  } else if (brownPct >= 28) {
    stage = 6;
    grade = "CRITICAL SPOILAGE RISK";
    remHours = 16;
    markdownPct = 35;
    confidence = 0.81;
    defects = `Heavy browning (${brownPct.toFixed(1)}%)`;
  } else if (brownPct >= 14) {
    stage = 5;
    grade = "CAUTION — BRUISING";
    remHours = 24;
    markdownPct = 30;
    confidence = 0.73;
    defects = `Spotted bruising (${brownPct.toFixed(1)}%)`;
  } else if (yellowPct >= 34 && greenPct < 20) {
    stage = 4;
    grade = "CAUTION — RIPENING FAST";
    remHours = 44;
    markdownPct = 20;
    confidence = 0.79;
    defects = "Rapid ripening";
  } else if (greenPct >= 28) {
    stage = 2;
    grade = "PEAK FRESHNESS";
    remHours = 96;
    markdownPct = 0;
    confidence = 0.88;
    defects = "None";
  } else {
    stage = 3;
    grade = "MODERATE — AUDIT";
    remHours = 60;
    markdownPct = 0;
    confidence = 0.62;
    defects = "Mixed coloration";
  }

  return {
    engine: optionalOnnxSession ? "On-Device Edge (ONNX INT8)" : "On-Device Edge (CIE L*a*b* + GLCM)",
    sharpness: Math.round(lapVar),
    lightingStatus,
    textureRoughness: Number(glcmRoughness.toFixed(2)),
    qualityOk,
    glarePct: Number(glarePct.toFixed(1)),
    darkPct: Number(darkPct.toFixed(1)),
    lab: {
      L: Number((sumL / denom).toFixed(1)),
      a: Number((sumA / denom).toFixed(1)),
      b: Number((sumBl / denom).toFixed(1)),
    },
    color_ratios: {
      green_pct: Number(greenPct.toFixed(1)),
      yellow_pct: Number(yellowPct.toFixed(1)),
      brown_pct: Number(brownPct.toFixed(1)),
    },
    ripeness_stage: stage,
    grade,
    estimated_remaining_hours: remHours,
    recommended_markdown_pct: markdownPct,
    confidence,
    observed_defects: defects,
  };
}

// Optional Phase 2 ONNX plug-in hook (never crashes when /models/freshness.int8.onnx is absent)
async function tryLoadOptionalOnnx() {
  return null;
}

self.onmessage = async (event) => {
  const { type, imageData, naturallyBrownSkin } = event.data || {};
  if (type === "init") {
    optionalOnnxSession = await tryLoadOptionalOnnx();
    self.postMessage({ type: "ready", onnxLoaded: Boolean(optionalOnnxSession) });
    return;
  }
  if (type === "analyze" && imageData) {
    const start = performance.now();
    const metrics = computeFrameMetrics(imageData, Boolean(naturallyBrownSkin));
    metrics.elapsedMs = Number(Math.max(0.4, performance.now() - start).toFixed(1));
    self.postMessage({ type: "result", metrics });
  }
};
