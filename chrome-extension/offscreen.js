import * as vision from "./vendor/vision_bundle.mjs";

let landmarker = null;
let loadingPromise = null;
const workCanvas = document.createElement("canvas");
const workCtx = workCanvas.getContext("2d", { willReadFrequently: false });

async function getLandmarker() {
  if (landmarker) return landmarker;
  if (loadingPromise) return loadingPromise;

  loadingPromise = (async () => {
    const wasmBase = chrome.runtime.getURL("vendor/wasm");
    const modelPath = chrome.runtime.getURL("vendor/hand_landmarker.task");
    const fileset = await vision.FilesetResolver.forVisionTasks(wasmBase);

    try {
      landmarker = await vision.HandLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: modelPath, delegate: "GPU" },
        runningMode: "IMAGE",
        numHands: 2,
        minHandDetectionConfidence: 0.50,
        minHandPresenceConfidence: 0.45,
        minTrackingConfidence: 0.45
      });
    } catch (_) {
      landmarker = await vision.HandLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: modelPath, delegate: "CPU" },
        runningMode: "IMAGE",
        numHands: 2,
        minHandDetectionConfidence: 0.50,
        minHandPresenceConfidence: 0.45,
        minTrackingConfidence: 0.45
      });
    }
    return landmarker;
  })().finally(() => {
    loadingPromise = null;
  });

  return loadingPromise;
}

// ---------------- Gesture classifier ----------------
function dist(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}
function palmSize(lm) {
  return Math.max(1e-4, dist(lm[0], lm[9]));
}
function isFingerExtended(lm, tip, pip, mcp) {
  const w = lm[0];
  const dt = dist(lm[tip], w);
  return dt > dist(lm[pip], w) * 1.12 && dt > dist(lm[mcp], w) * 1.25;
}
function isFingerCurled(lm, tip, pip) {
  const w = lm[0];
  return dist(lm[tip], w) < dist(lm[pip], w) * 1.06;
}

function classifySingle(lm) {
  const scale = palmSize(lm);
  const idxExt = isFingerExtended(lm, 8, 6, 5);
  const midExt = isFingerExtended(lm, 12, 10, 9);
  const rngCur = isFingerCurled(lm, 16, 14);
  const pnkCur = isFingerCurled(lm, 20, 18);
  const pnkExt = isFingerExtended(lm, 20, 18, 17);
  const idxCur = isFingerCurled(lm, 8, 6);
  const midCur = isFingerCurled(lm, 12, 10);

  const otherFourCurled = idxCur && midCur && rngCur && pnkCur;
  const thumbTip = lm[4];
  const thumbIp = lm[3];
  const thumbMcp = lm[2];
  const thumbExt = dist(thumbTip, lm[0]) > dist(thumbMcp, lm[0]) * 1.20;
  const thumbAway = dist(thumbTip, lm[5]) > scale * 0.45;

  if (otherFourCurled && thumbExt && thumbAway) {
    const dyUp = (thumbMcp.y - thumbTip.y) / scale;
    const dx = Math.abs(thumbTip.x - thumbMcp.x) / scale;
    if (dyUp > 0.45 && dyUp > dx * 0.80 && thumbTip.y < thumbIp.y) return "thumbs_up";
    if (dyUp < -0.45 && Math.abs(dyUp) > dx * 0.80 && thumbTip.y > thumbIp.y) return "thumbs_down";
  }

  if (idxExt && midExt && rngCur && pnkCur) {
    const spread = dist(lm[8], lm[12]) / scale;
    const pointingUp = lm[8].y < lm[6].y && lm[12].y < lm[10].y;
    if (spread > 0.28 && pointingUp) return "peace";
  }

  if (idxExt && pnkExt && midCur && rngCur) return "rock";
  return null;
}

function isHeartHands(a, b) {
  const scale = Math.max(1e-4, 0.5 * (palmSize(a) + palmSize(b)));
  if (dist(a[8], b[8]) / scale > 0.85) return false;
  if (dist(a[4], b[4]) / scale > 0.85) return false;
  const avgIdxY = 0.5 * (a[8].y + b[8].y);
  const avgThumbY = 0.5 * (a[4].y + b[4].y);
  if ((avgThumbY - avgIdxY) / scale < 0.42) return false;
  return Math.abs(a[0].x - b[0].x) / scale > 0.62;
}

function classifyHands(hands) {
  if (!hands || !hands.length) return null;
  if (hands.length >= 2) {
    const a = hands[0];
    const b = hands[1];
    const anchor = { x: 0.5 * (a[9].x + b[9].x), y: 0.5 * (a[9].y + b[9].y) };
    if (isHeartHands(a, b)) return { gesture: "heart_hands", effect: "hearts", anchor };
    const ga = classifySingle(a);
    const gb = classifySingle(b);
    if (ga === "thumbs_up" && gb === "thumbs_up") return { gesture: "two_thumbs_up", effect: "fireworks", anchor };
    if (ga === "thumbs_down" && gb === "thumbs_down") return { gesture: "two_thumbs_down", effect: "rain_storm", anchor };
    if (ga === "peace" && gb === "peace") return { gesture: "two_peace", effect: "confetti", anchor };
  }
  for (const lm of hands) {
    const g = classifySingle(lm);
    if (g === "thumbs_up") return { gesture: g, effect: "thumbs_up", anchor: { x: lm[9].x, y: lm[9].y } };
    if (g === "thumbs_down") return { gesture: g, effect: "thumbs_down", anchor: { x: lm[9].x, y: lm[9].y } };
    if (g === "peace") return { gesture: g, effect: "balloons", anchor: { x: lm[9].x, y: lm[9].y } };
    if (g === "rock") return { gesture: g, effect: "lasers", anchor: { x: lm[9].x, y: lm[9].y } };
  }
  return null;
}

function loadImage(dataUrl) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = dataUrl;
  });
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.target !== "offscreen") return false;

  if (msg.type === "WARMUP") {
    getLandmarker()
      .then(() => sendResponse({ ok: true }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  if (msg.type === "DETECT_FRAME") {
    (async () => {
      try {
        const lm = await getLandmarker();
        const img = await loadImage(msg.dataUrl);
        if (workCanvas.width !== img.width || workCanvas.height !== img.height) {
          workCanvas.width = img.width;
          workCanvas.height = img.height;
        }
        workCtx.drawImage(img, 0, 0);
        const res = lm.detect(workCanvas);
        const hands = res && res.landmarks ? res.landmarks : [];
        const detected = classifyHands(hands);
        sendResponse({ ok: true, handCount: hands.length, detected });
      } catch (err) {
        sendResponse({ ok: false, error: String(err) });
      }
    })();
    return true;
  }

  return false;
});
