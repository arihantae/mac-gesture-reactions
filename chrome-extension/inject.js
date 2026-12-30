(() => {
  if (window.__macGestureReactionsInstalled) return;
  window.__macGestureReactionsInstalled = true;

  const HOLD_TO_TRIGGER_MS = 400;
  const COOLDOWN_MS = 2500;
  const DETECT_INTERVAL_MS = 95;

  let settings = {
    enabled: true,
    effects: {
      thumbs_up: true,
      thumbs_down: true,
      hearts: true,
      balloons: true,
      confetti: true,
      fireworks: true,
      rain_storm: true,
      lasers: true
    }
  };

  let inFlight = false;
  let inFlightSince = 0;
  let lastReqId = 0;
  let activeEngines = new Set();
  let lastFrameHandler = null;

  function emitStatus(payload) {
    window.postMessage({ source: "mac-gesture-reactions-status", ...payload }, "*");
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    const msg = event.data;
    if (!msg || msg.source !== "mac-gesture-reactions-ext") return;

    if (msg.type === "CONFIG" && msg.settings) {
      settings = {
        enabled: !!msg.settings.enabled,
        effects: { ...settings.effects, ...(msg.settings.effects || {}) }
      };
      return;
    }

    if (msg.type === "DETECT_RESULT") {
      inFlight = false;
      if (lastFrameHandler) lastFrameHandler(msg);
      return;
    }

    if (msg.type === "WARMUP_RESULT" && !msg.ok) {
      console.warn("[Gesture Reactions] Offscreen detector warmup warning:", msg.error);
      return;
    }

    if (msg.type === "TEST_EFFECT" && msg.effect) {
      for (const item of activeEngines) {
        item.engine.trigger(msg.effect, item.canvas.width, item.canvas.height);
      }
    }
  });

  window.postMessage({ source: "mac-gesture-reactions-page", type: "REQUEST_CONFIG" }, "*");

  // ---------------- Canvas 2D macOS Sonoma-style Effects Engine ----------------
  function rand(min, max) {
    return min + Math.random() * (max - min);
  }
  function pick(arr) {
    return arr[Math.floor(Math.random() * arr.length)];
  }
  function easeOutBack(t) {
    const c1 = 1.70158;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  }
  function clamp01(v) {
    return Math.max(0, Math.min(1, v));
  }

  function hexToRgba(hex, a) {
    const clean = hex.replace("#", "");
    const n = parseInt(clean, 16);
    const r = (n >> 16) & 255;
    const g = (n >> 8) & 255;
    const b = n & 255;
    return `rgba(${r},${g},${b},${a})`;
  }

  class EffectsEngine {
    constructor() {
      this.particles = [];
      this.stormTimer = 0;
      this.stormDuration = 4.5;
      this.laserTimer = 0;
      this.laserDuration = 4.0;
      this.fireworkDimTimer = 0;
      this.laserPhase = 0;
      this.lightning = 0;
      this.cloudOffset = 0;
    }

    trigger(name, w, h, anchor) {
      const ax = anchor ? anchor.x * w : w * 0.5;
      const ay = anchor ? anchor.y * h : h * 0.55;
      const unit = Math.min(w, h);

      if (name === "thumbs_up" || name === "thumbs_down") {
        const up = name === "thumbs_up";
        const bx = Math.max(unit * 0.16, Math.min(w - unit * 0.16, ax));
        const by = Math.max(unit * 0.18, Math.min(h - unit * 0.18, ay - unit * 0.08));
        // Main macOS frosted speech bubble
        this.particles.push({
          kind: "mac_bubble",
          x: bx,
          y: by,
          vx: up ? rand(-6, 6) : rand(-4, 4),
          vy: up ? -unit * 0.065 : unit * 0.04,
          size: unit * 0.11,
          up,
          tilt: up ? rand(-0.12, 0.08) : rand(-0.08, 0.12),
          age: 0,
          life: 2.35
        });
        // Soft luminous bokeh halo dots (subtle, Apple-like)
        for (let i = 0; i < 10; i++) {
          const ang = (i / 10) * Math.PI * 2 + rand(-0.25, 0.25);
          const spd = rand(unit * 0.10, unit * 0.22);
          this.particles.push({
            kind: "bokeh_spark",
            x: bx,
            y: by,
            vx: Math.cos(ang) * spd,
            vy: Math.sin(ang) * spd,
            size: rand(unit * 0.008, unit * 0.022),
            color: up ? (i % 2 === 0 ? "#ffffff" : "#fde68a") : (i % 2 === 0 ? "#ffffff" : "#fda4af"),
            age: 0,
            life: rand(0.65, 1.1)
          });
        }
      } else if (name === "hearts") {
        // Layered 3D glossy hearts rising in a dreamy cluster
        const palette = [
          ["#ff5c8a", "#e11d48", "#881337"],
          ["#ff7597", "#f43f5e", "#9f1239"],
          ["#fb7185", "#e11d48", "#881337"],
          ["#ff4d6d", "#c9184a", "#6f1d32"],
          ["#ff8fab", "#fb6f92", "#be123c"]
        ];
        for (let i = 0; i < 22; i++) {
          const depth = rand(0.55, 1.25); // parallax depth
          this.particles.push({
            kind: "mac_heart",
            x: ax + rand(-w * 0.26, w * 0.26),
            y: h * rand(0.55, 1.05) + i * 10,
            vx: rand(-14, 14) * depth,
            vy: -rand(unit * 0.14, unit * 0.26) * depth,
            size: rand(unit * 0.032, unit * 0.072) * depth,
            colors: pick(palette),
            depth,
            rot: rand(-0.28, 0.28),
            rotSpeed: rand(-0.6, 0.6),
            phase: rand(0, 6.28),
            age: 0,
            life: rand(2.6, 4.2)
          });
        }
      } else if (name === "balloons") {
        // Glossy translucent macOS helium balloons with depth parallax
        const palette = [
          { hi: "#ff9b9f", mid: "#ff4f5e", lo: "#b91c3a" }, // coral red
          { hi: "#ffe394", mid: "#ffb703", lo: "#c96f00" }, // golden amber
          { hi: "#9be7ff", mid: "#0ea5e9", lo: "#035388" }, // sky blue
          { hi: "#a7f3c8", mid: "#10b981", lo: "#046c4e" }, // emerald mint
          { hi: "#e9d5ff", mid: "#a855f7", lo: "#5b21b6" }, // violet
          { hi: "#ffd0a1", mid: "#f97316", lo: "#9a3412" }, // tangerine
          { hi: "#fbcfe8", mid: "#ec4899", lo: "#9d174d" }  // rose pink
        ];
        for (let i = 0; i < 18; i++) {
          const depth = rand(0.62, 1.28);
          this.particles.push({
            kind: "mac_balloon",
            x: rand(w * 0.06, w * 0.94),
            y: h + rand(unit * 0.08, unit * 0.55) + i * unit * 0.045,
            vx: rand(-10, 10),
            vy: -rand(unit * 0.16, unit * 0.25) * depth,
            size: rand(unit * 0.055, unit * 0.095) * depth,
            pal: pick(palette),
            depth,
            phase: rand(0, 6.28),
            age: 0,
            life: rand(5.4, 7.6)
          });
        }
      } else if (name === "confetti") {
        // Full-width tumbling metallic + matte confetti ribbons
        const colors = [
          "#fde047", "#f59e0b", "#fb7185", "#f43f5e",
          "#38bdf8", "#0ea5e9", "#4ade80", "#c084fc",
          "#f8fafc", "#fda4af"
        ];
        for (let i = 0; i < 145; i++) {
          const isRibbon = Math.random() < 0.72;
          const fromTop = Math.random() < 0.65;
          const ox = fromTop ? rand(w * 0.02, w * 0.98) : pick([w * 0.18, w * 0.82]);
          const oy = fromTop ? -rand(10, h * 0.25) : h * rand(0.02, 0.16);
          const spd = fromTop ? rand(40, 140) : rand(140, 320);
          const ang = fromTop ? rand(Math.PI * 0.3, Math.PI * 0.7) : rand(Math.PI * 0.18, Math.PI * 0.82);
          this.particles.push({
            kind: "mac_confetti",
            x: ox,
            y: oy,
            vx: Math.cos(ang) * spd * (ox < w * 0.5 ? 1 : -1) * 0.75 + rand(-55, 55),
            vy: fromTop ? rand(-30, 110) : rand(-140, 90),
            w: isRibbon ? rand(unit * 0.011, unit * 0.022) : rand(unit * 0.008, unit * 0.013),
            h: isRibbon ? rand(unit * 0.005, unit * 0.009) : rand(unit * 0.008, unit * 0.013),
            isCircle: !isRibbon,
            color: pick(colors),
            angle: rand(0, 6.28),
            spin: rand(-7.5, 7.5),
            flipSpeed: rand(5.5, 11.5),
            phase: rand(0, 6.28),
            age: 0,
            life: rand(3.2, 5.2)
          });
        }
      } else if (name === "fireworks") {
        // Subtle room dim + staggered glowing willow/chrysanthemum bursts
        this.fireworkDimTimer = 3.8;
        const colors = ["#7dd3fc", "#fda4af", "#fde68a", "#c4b5fd", "#6ee7b7", "#fdba74"];
        for (let i = 0; i < 6; i++) {
          this.particles.push({
            kind: "mac_rocket",
            x: rand(w * 0.16, w * 0.84),
            y: h + i * unit * 0.16,
            vx: rand(-26, 26),
            vy: -rand(unit * 0.72, unit * 0.92),
            targetY: rand(h * 0.16, h * 0.44),
            color: pick(colors),
            secondary: pick(colors),
            unit,
            age: 0,
            life: 3.0
          });
        }
      } else if (name === "rain_storm") {
        this.stormTimer = this.stormDuration;
        this.lightning = 0;
        this.spawnRain(w, h, 110);
      } else if (name === "lasers") {
        this.laserTimer = this.laserDuration;
      }
    }

    spawnRain(w, h, count) {
      for (let i = 0; i < count; i++) {
        const depth = rand(0.45, 1.15);
        this.particles.push({
          kind: "mac_rain",
          x: rand(-w * 0.08, w * 1.12),
          y: rand(-h * 0.35, h * 0.9),
          vx: -110 * depth,
          vy: rand(560, 860) * depth,
          len: rand(18, 42) * depth,
          depth,
          age: 0,
          life: rand(0.75, 1.5)
        });
      }
    }

    explodeFirework(x, y, primary, secondary, unit) {
      // Soft radial bloom flash
      this.particles.push({
        kind: "fw_bloom",
        x, y,
        size: unit * 0.24,
        color: primary,
        age: 0,
        life: 0.55
      });
      // Outer chrysanthemum ring
      const count = 48;
      for (let i = 0; i < count; i++) {
        const ang = (i / count) * Math.PI * 2 + rand(-0.07, 0.07);
        const spd = rand(unit * 0.18, unit * 0.38);
        this.particles.push({
          kind: "mac_fw_spark",
          x, y,
          prevX: x, prevY: y,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd,
          size: rand(2.2, 4.0),
          color: i % 4 === 0 ? "#ffffff" : (i % 2 === 0 ? primary : secondary),
          age: 0,
          life: rand(1.15, 1.85)
        });
      }
      // Tighter inner shimmer core
      for (let i = 0; i < 18; i++) {
        const ang = rand(0, Math.PI * 2);
        const spd = rand(unit * 0.06, unit * 0.15);
        this.particles.push({
          kind: "mac_fw_spark",
          x, y,
          prevX: x, prevY: y,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd,
          size: rand(1.8, 3.0),
          color: "#ffffff",
          age: 0,
          life: rand(0.75, 1.25)
        });
      }
    }

    drawMacBubble(ctx, p) {
      const t = p.age / p.life;
      const enter = p.age < 0.28 ? easeOutBack(clamp01(p.age / 0.28)) : 1;
      const exitFade = t > 0.72 ? clamp01(1 - (t - 0.72) / 0.28) : 1;
      const alpha = clamp01(p.age / 0.12) * exitFade;
      const r = p.size * enter;
      if (r <= 2 || alpha <= 0.01) return;

      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(p.x, p.y);
      ctx.rotate(p.tilt * (p.up ? 1 : -1) * Math.sin(Math.min(1, p.age / 0.45) * Math.PI * 0.5));

      // Soft ambient drop shadow
      ctx.shadowColor = "rgba(0, 0, 0, 0.32)";
      ctx.shadowBlur = r * 0.55;
      ctx.shadowOffsetY = r * 0.18;

      // Frosted glossy white macOS speech bubble path (circle + smooth tail)
      const grad = ctx.createRadialGradient(-r * 0.28, -r * 0.32, r * 0.1, 0, 0, r * 1.12);
      grad.addColorStop(0, "rgba(255, 255, 255, 0.96)");
      grad.addColorStop(0.65, "rgba(241, 245, 249, 0.90)");
      grad.addColorStop(1, "rgba(218, 226, 238, 0.86)");
      ctx.fillStyle = grad;

      ctx.beginPath();
      ctx.arc(0, 0, r, 0, Math.PI * 2);
      ctx.fill();

      // Little speech bubble tail
      ctx.shadowBlur = 0;
      ctx.shadowOffsetY = 0;
      ctx.beginPath();
      if (p.up) {
        ctx.moveTo(-r * 0.55, r * 0.62);
        ctx.quadraticCurveTo(-r * 0.72, r * 1.12, -r * 0.96, r * 1.08);
        ctx.quadraticCurveTo(-r * 0.45, r * 1.04, -r * 0.22, r * 0.88);
      } else {
        ctx.moveTo(-r * 0.55, -r * 0.62);
        ctx.quadraticCurveTo(-r * 0.72, -r * 1.12, -r * 0.96, -r * 1.08);
        ctx.quadraticCurveTo(-r * 0.45, -r * 1.04, -r * 0.22, -r * 0.88);
      }
      ctx.closePath();
      ctx.fill();

      // Subtle crisp outer rim highlight
      ctx.strokeStyle = "rgba(255, 255, 255, 0.9)";
      ctx.lineWidth = Math.max(1.5, r * 0.04);
      ctx.beginPath();
      ctx.arc(0, 0, r - 1, 0, Math.PI * 2);
      ctx.stroke();

      // Subtle top gloss crescent
      const gloss = ctx.createLinearGradient(0, -r, 0, -r * 0.08);
      gloss.addColorStop(0, "rgba(255,255,255,0.62)");
      gloss.addColorStop(1, "rgba(255,255,255,0.0)");
      ctx.fillStyle = gloss;
      ctx.beginPath();
      ctx.ellipse(0, -r * 0.46, r * 0.64, r * 0.34, 0, 0, Math.PI * 2);
      ctx.fill();

      // Crisp centered emoji icon
      ctx.font = `${Math.round(r * 1.12)}px "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(p.up ? "👍" : "👎", 0, r * 0.04);
      ctx.restore();
    }

    drawMacHeart(ctx, p, alpha) {
      const s = p.size;
      const [hi, mid, lo] = p.colors;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);

      ctx.shadowColor = hexToRgba(mid, 0.45);
      ctx.shadowBlur = s * 0.45;

      const grad = ctx.createRadialGradient(-s * 0.25, -s * 0.35, s * 0.05, 0, 0, s * 1.05);
      grad.addColorStop(0, hi);
      grad.addColorStop(0.55, mid);
      grad.addColorStop(1, lo);
      ctx.fillStyle = grad;

      ctx.beginPath();
      ctx.moveTo(0, s * 0.42);
      ctx.bezierCurveTo(-s * 0.92, -s * 0.18, -s * 0.72, -s * 0.96, 0, -s * 0.38);
      ctx.bezierCurveTo(s * 0.72, -s * 0.96, s * 0.92, -s * 0.18, 0, s * 0.42);
      ctx.closePath();
      ctx.fill();

      // Specular glossy highlight
      ctx.shadowBlur = 0;
      ctx.fillStyle = "rgba(255, 255, 255, 0.48)";
      ctx.beginPath();
      ctx.ellipse(-s * 0.30, -s * 0.34, s * 0.16, s * 0.10, -0.55, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    drawMacBalloon(ctx, p, alpha) {
      const rx = p.size * 0.76;
      const ry = p.size * 0.96;
      const { hi, mid, lo } = p.pal;

      ctx.save();
      ctx.globalAlpha = alpha;

      // Delicate gently curving string
      ctx.strokeStyle = "rgba(255, 255, 255, 0.58)";
      ctx.lineWidth = Math.max(1.2, 1.8 * p.depth);
      ctx.beginPath();
      ctx.moveTo(p.x, p.y + ry + 3);
      for (let k = 1; k <= 6; k++) {
        const sway = Math.sin(p.age * 2.2 + p.phase + k * 0.65) * k * 2.6;
        ctx.lineTo(p.x + sway, p.y + ry + 3 + k * p.size * 0.28);
      }
      ctx.stroke();

      // Balloon body with soft translucent 3D radial shading
      ctx.globalAlpha = alpha * 0.90;
      ctx.shadowColor = "rgba(0,0,0,0.22)";
      ctx.shadowBlur = p.size * 0.3;
      ctx.shadowOffsetY = p.size * 0.1;

      const grad = ctx.createRadialGradient(p.x - rx * 0.32, p.y - ry * 0.35, rx * 0.08, p.x, p.y, ry * 1.05);
      grad.addColorStop(0, hi);
      grad.addColorStop(0.55, mid);
      grad.addColorStop(1, lo);
      ctx.fillStyle = grad;

      ctx.beginPath();
      ctx.ellipse(p.x, p.y, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();

      // Balloon knot
      ctx.shadowBlur = 0;
      ctx.shadowOffsetY = 0;
      ctx.fillStyle = lo;
      ctx.beginPath();
      ctx.moveTo(p.x - rx * 0.12, p.y + ry + 4);
      ctx.lineTo(p.x + rx * 0.12, p.y + ry + 4);
      ctx.lineTo(p.x, p.y + ry - 3);
      ctx.closePath();
      ctx.fill();

      // Curved soft window reflection sheen
      ctx.fillStyle = "rgba(255, 255, 255, 0.42)";
      ctx.beginPath();
      ctx.ellipse(p.x - rx * 0.34, p.y - ry * 0.30, rx * 0.18, ry * 0.30, -0.32, 0, Math.PI * 2);
      ctx.fill();

      // Tiny secondary bounce rim light
      ctx.strokeStyle = "rgba(255, 255, 255, 0.25)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(p.x, p.y, rx * 0.92, Math.PI * 0.15, Math.PI * 0.42);
      ctx.stroke();

      ctx.restore();
    }

    drawCloudLayer(ctx, w, fade, t) {
      ctx.save();
      const skyGrad = ctx.createLinearGradient(0, 0, 0, w * 0.20);
      skyGrad.addColorStop(0, `rgba(28, 36, 52, ${0.88 * fade})`);
      skyGrad.addColorStop(0.55, `rgba(42, 52, 70, ${0.42 * fade})`);
      skyGrad.addColorStop(1, "rgba(42, 52, 70, 0)");
      ctx.fillStyle = skyGrad;
      ctx.fillRect(0, 0, w, w * 0.22);

      // Soft layered volumetric storm puffs
      const puffs = 11;
      for (let i = 0; i < puffs; i++) {
        const cx = ((i / (puffs - 1)) * w * 1.16 - w * 0.08) + Math.sin(t * 0.55 + i * 1.1) * 26;
        const cy = (i % 2 === 0 ? 12 : 34) + Math.cos(t * 0.4 + i) * 6;
        const rad = w * (0.09 + (i % 3) * 0.025);
        const cg = ctx.createRadialGradient(cx, cy - rad * 0.2, rad * 0.12, cx, cy, rad);
        cg.addColorStop(0, `rgba(68, 78, 96, ${0.86 * fade})`);
        cg.addColorStop(0.65, `rgba(44, 52, 66, ${0.65 * fade})`);
        cg.addColorStop(1, "rgba(30, 36, 48, 0)");
        ctx.fillStyle = cg;
        ctx.beginPath();
        ctx.arc(cx, cy, rad, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    render(ctx, w, h, dt) {
      dt = Math.max(0.001, Math.min(0.08, dt));

      // Subtle dark night-sky exposure dim for Fireworks
      if (this.fireworkDimTimer > 0) {
        this.fireworkDimTimer = Math.max(0, this.fireworkDimTimer - dt);
        const dim = clamp01(this.fireworkDimTimer / 0.7) * 0.34;
        ctx.save();
        ctx.fillStyle = `rgba(6, 10, 24, ${dim})`;
        ctx.fillRect(0, 0, w, h);
        ctx.restore();
      }

      // Cinematic Rain Storm
      if (this.stormTimer > 0) {
        this.stormTimer = Math.max(0, this.stormTimer - dt);
        this.cloudOffset += dt;
        const fade = clamp01(this.stormTimer / 0.9);
        ctx.save();
        // Cool overcast blue-slate vignette
        const vig = ctx.createRadialGradient(w * 0.5, h * 0.55, Math.min(w, h) * 0.22, w * 0.5, h * 0.5, Math.max(w, h) * 0.72);
        vig.addColorStop(0, `rgba(28, 42, 62, ${0.22 * fade})`);
        vig.addColorStop(1, `rgba(14, 22, 36, ${0.54 * fade})`);
        ctx.fillStyle = vig;
        ctx.fillRect(0, 0, w, h);
        ctx.restore();

        this.drawCloudLayer(ctx, w, fade, this.cloudOffset);

        if (Math.random() < dt * 0.75) this.lightning = 0.38;
        if (this.lightning > 0) {
          ctx.save();
          const lg = ctx.createRadialGradient(w * rand(0.25, 0.75), 0, 20, w * 0.5, h * 0.2, Math.max(w, h) * 0.75);
          lg.addColorStop(0, `rgba(235, 245, 255, ${this.lightning * fade})`);
          lg.addColorStop(1, "rgba(210, 230, 255, 0)");
          ctx.fillStyle = lg;
          ctx.fillRect(0, 0, w, h);
          ctx.restore();
          this.lightning = Math.max(0, this.lightning - dt * 2.3);
        }
        if (this.stormTimer > 0.35 && this.particles.filter(p => p.kind === "mac_rain").length < 130) {
          this.spawnRain(w, h, 26);
        }
      }

      // Concert Laser Beams
      if (this.laserTimer > 0) {
        this.laserTimer = Math.max(0, this.laserTimer - dt);
        this.laserPhase += dt * 2.1;
        const fade = clamp01(this.laserTimer / 0.75);

        ctx.save();
        // Dark club exposure dim so lasers look cinematic
        ctx.fillStyle = `rgba(4, 6, 18, ${0.38 * fade})`;
        ctx.fillRect(0, 0, w, h);

        // Volumetric sweeping cones from upper corners
        ctx.globalCompositeOperation = "screen";
        const sources = [
          { x: w * 0.04, y: -12, hues: ["#22d3ee", "#818cf8", "#34d399"] },
          { x: w * 0.96, y: -12, hues: ["#f472b6", "#c084fc", "#facc15"] }
        ];
        sources.forEach((src, sIdx) => {
          src.hues.forEach((col, bIdx) => {
            const centerAng = (sIdx === 0 ? Math.PI * 0.28 : Math.PI * 0.72) +
              Math.sin(this.laserPhase * (0.95 + bIdx * 0.28) + sIdx * 1.9 + bIdx * 1.2) * 0.34;
            const spread = 0.048;
            const len = Math.hypot(w, h) * 1.25;
            const x1 = src.x + Math.cos(centerAng - spread) * len;
            const y1 = src.y + Math.sin(centerAng - spread) * len;
            const x2 = src.x + Math.cos(centerAng + spread) * len;
            const y2 = src.y + Math.sin(centerAng + spread) * len;
            const xm = src.x + Math.cos(centerAng) * len;
            const ym = src.y + Math.sin(centerAng) * len;

            const cone = ctx.createLinearGradient(src.x, src.y, xm, ym);
            cone.addColorStop(0, hexToRgba(col, 0.58 * fade));
            cone.addColorStop(0.55, hexToRgba(col, 0.20 * fade));
            cone.addColorStop(1, hexToRgba(col, 0));
            ctx.fillStyle = cone;
            ctx.beginPath();
            ctx.moveTo(src.x, src.y);
            ctx.lineTo(x1, y1);
            ctx.lineTo(x2, y2);
            ctx.closePath();
            ctx.fill();

            // Crisp bright laser core line
            const core = ctx.createLinearGradient(src.x, src.y, xm, ym);
            core.addColorStop(0, `rgba(255,255,255,${0.88 * fade})`);
            core.addColorStop(0.45, hexToRgba(col, 0.65 * fade));
            core.addColorStop(1, "rgba(255,255,255,0)");
            ctx.strokeStyle = core;
            ctx.lineWidth = 2.6;
            ctx.beginPath();
            ctx.moveTo(src.x, src.y);
            ctx.lineTo(xm, ym);
            ctx.stroke();
          });
        });
        ctx.restore();
      }

      // Render particles
      const next = [];
      for (const p of this.particles) {
        p.age += dt;
        if (p.age >= p.life) continue;
        const prog = p.age / p.life;
        let alpha = 1;
        if (prog > 0.72) alpha = clamp01(1 - (prog - 0.72) / 0.28);
        if (p.age < 0.14) alpha = Math.min(alpha, p.age / 0.14);

        if (p.kind === "mac_bubble") {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.vy *= 0.985;
          this.drawMacBubble(ctx, p);
        } else if (p.kind === "bokeh_spark") {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.vx *= 0.92;
          p.vy *= 0.92;
          ctx.save();
          ctx.globalAlpha = alpha * 0.85;
          const sg = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.size * 2.2);
          sg.addColorStop(0, p.color);
          sg.addColorStop(1, "rgba(255,255,255,0)");
          ctx.fillStyle = sg;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.size * 2.2, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        } else if (p.kind === "mac_heart") {
          p.y += p.vy * dt;
          p.x += (p.vx + Math.sin(p.age * 2.4 + p.phase) * 28 * p.depth) * dt;
          p.rot += p.rotSpeed * dt * 0.45;
          this.drawMacHeart(ctx, p, alpha * Math.min(1, 0.75 + p.depth * 0.25));
        } else if (p.kind === "mac_balloon") {
          p.y += p.vy * dt;
          p.x += (p.vx + Math.sin(p.age * 1.6 + p.phase) * 22 * p.depth) * dt;
          this.drawMacBalloon(ctx, p, alpha);
        } else if (p.kind === "mac_confetti") {
          p.vy = Math.min(280, p.vy + 220 * dt);
          p.x += (p.vx + Math.sin(p.age * 4.2 + p.phase) * 52) * dt;
          p.y += p.vy * dt;
          p.vx *= 0.98;
          p.angle += p.spin * dt;
          ctx.save();
          ctx.globalAlpha = alpha;
          ctx.translate(p.x, p.y);
          ctx.rotate(p.angle);
          const flip = Math.cos(p.age * p.flipSpeed + p.phase);
          ctx.scale(1, Math.max(0.18, Math.abs(flip)));
          ctx.fillStyle = flip < 0 ? "#ffffff" : p.color;
          if (p.isCircle) {
            ctx.beginPath();
            ctx.arc(0, 0, p.w * 0.5, 0, Math.PI * 2);
            ctx.fill();
          } else {
            ctx.fillRect(-p.w * 0.5, -p.h * 0.5, p.w, p.h);
          }
          ctx.restore();
        } else if (p.kind === "mac_rocket") {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          ctx.save();
          ctx.globalCompositeOperation = "screen";
          const tg = ctx.createLinearGradient(p.x, p.y, p.x - p.vx * 0.08, p.y - p.vy * 0.08);
          tg.addColorStop(0, "rgba(255,255,255,0.95)");
          tg.addColorStop(1, hexToRgba(p.color, 0));
          ctx.strokeStyle = tg;
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(p.x - p.vx * 0.08, p.y - p.vy * 0.08);
          ctx.stroke();
          ctx.restore();
          if (p.y <= p.targetY) {
            this.explodeFirework(p.x, p.y, p.color, p.secondary, p.unit);
            continue;
          }
        } else if (p.kind === "fw_bloom") {
          const r = p.size * (0.4 + prog * 1.1);
          ctx.save();
          ctx.globalCompositeOperation = "screen";
          const bg = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
          bg.addColorStop(0, hexToRgba("#ffffff", (1 - prog) * 0.65));
          bg.addColorStop(0.35, hexToRgba(p.color, (1 - prog) * 0.42));
          bg.addColorStop(1, "rgba(0,0,0,0)");
          ctx.fillStyle = bg;
          ctx.beginPath();
          ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        } else if (p.kind === "mac_fw_spark") {
          p.prevX = p.x;
          p.prevY = p.y;
          p.vy += 125 * dt;
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.vx *= 0.962;
          p.vy *= 0.962;
          ctx.save();
          ctx.globalCompositeOperation = "screen";
          ctx.globalAlpha = alpha;
          ctx.strokeStyle = p.color;
          ctx.lineWidth = p.size;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(p.prevX, p.prevY);
          ctx.lineTo(p.x, p.y);
          ctx.stroke();
          ctx.fillStyle = "#ffffff";
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.size * 0.52, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        } else if (p.kind === "mac_rain") {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          if (p.y > h + 30) continue;
          ctx.save();
          ctx.strokeStyle = `rgba(215, 232, 255, ${(0.28 + 0.34 * p.depth) * alpha})`;
          ctx.lineWidth = 1.0 + p.depth * 1.1;
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(p.x + p.vx * 0.032, p.y + p.len);
          ctx.stroke();
          ctx.restore();
        }
        next.push(p);
      }
      this.particles = next;
    }
  }

  // ---------------- Wrap navigator.mediaDevices.getUserMedia ----------------
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
  const origGetUserMedia = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);

  function enhanceStream(rawStream) {
    const videoTracks = rawStream.getVideoTracks();
    if (!videoTracks.length) return rawStream;

    const video = document.createElement("video");
    video.srcObject = rawStream;
    video.muted = true;
    video.playsInline = true;
    video.autoplay = true;

    const trackSettings = videoTracks[0].getSettings ? videoTracks[0].getSettings() : {};
    const canvas = document.createElement("canvas");
    canvas.width = trackSettings.width || 1280;
    canvas.height = trackSettings.height || 720;
    const ctx = canvas.getContext("2d");

    // Small capture canvas for fast offscreen gesture detection
    const sendCanvas = document.createElement("canvas");
    sendCanvas.width = 320;
    sendCanvas.height = 180;
    const sendCtx = sendCanvas.getContext("2d");

    const engine = new EffectsEngine();
    const entry = { engine, canvas };
    activeEngines.add(entry);

    let stopped = false;
    let rafId = null;
    let lastTime = performance.now();
    let lastSendTime = 0;
    let pendingGesture = null;
    let pendingStart = 0;
    const lastTriggered = new Map();

    // Warm up offscreen detector right away
    window.postMessage({ source: "mac-gesture-reactions-page", type: "WARMUP" }, "*");

    lastFrameHandler = (msg) => {
      if (stopped || !settings.enabled) return;
      const now = performance.now();
      const latencyMs = Math.round(now - inFlightSince);
      const detected = msg.ok ? msg.detected : null;
      emitStatus({
        type: "DETECT_STATUS",
        ok: !!msg.ok,
        error: msg.error || null,
        handCount: msg.handCount || 0,
        gesture: detected ? detected.gesture : null,
        effect: detected ? detected.effect : null,
        latencyMs
      });
      if (detected && settings.effects[detected.effect]) {
        const lastT = lastTriggered.get(detected.gesture) || 0;
        if (now - lastT >= COOLDOWN_MS) {
          if (pendingGesture === detected.gesture) {
            if (now - pendingStart >= HOLD_TO_TRIGGER_MS) {
              engine.trigger(detected.effect, canvas.width, canvas.height, detected.anchor);
              emitStatus({ type: "TRIGGERED", gesture: detected.gesture, effect: detected.effect });
              lastTriggered.set(detected.gesture, now);
              pendingGesture = null;
            }
          } else {
            pendingGesture = detected.gesture;
            pendingStart = now;
          }
        } else {
          pendingGesture = null;
        }
      } else {
        pendingGesture = null;
      }
    };

    function frameLoop(now) {
      if (stopped) return;
      rafId = requestAnimationFrame(frameLoop);
      if (video.readyState < 2) return;

      if (video.videoWidth > 0 && (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight)) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
      }

      const dt = (now - lastTime) / 1000;
      lastTime = now;

      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

      // Safety timeout so detection can never stall if a message drops
      if (inFlight && now - inFlightSince > 1500) {
        inFlight = false;
        emitStatus({ type: "DETECT_STATUS", ok: false, error: "Detector reply timeout (reload extension/tab)", handCount: 0, gesture: null, latencyMs: Math.round(now - inFlightSince) });
      }

      // Send a small JPEG frame to the extension's CSP-free offscreen detector
      if (settings.enabled && !inFlight && now - lastSendTime >= DETECT_INTERVAL_MS) {
        lastSendTime = now;
        inFlight = true;
        inFlightSince = now;
        sendCtx.drawImage(video, 0, 0, sendCanvas.width, sendCanvas.height);
        const dataUrl = sendCanvas.toDataURL("image/jpeg", 0.65);
        window.postMessage(
          {
            source: "mac-gesture-reactions-page",
            type: "DETECT_FRAME",
            reqId: ++lastReqId,
            dataUrl
          },
          "*"
        );
      }

      if (settings.enabled) {
        engine.render(ctx, canvas.width, canvas.height, dt);
      }
    }

    video.play().catch(() => {});
    rafId = requestAnimationFrame(frameLoop);

    const outStream = canvas.captureStream(30);
    rawStream.getAudioTracks().forEach((t) => outStream.addTrack(t));

    const outVideoTrack = outStream.getVideoTracks()[0];
    if (outVideoTrack) {
      const origStop = outVideoTrack.stop.bind(outVideoTrack);
      outVideoTrack.stop = () => {
        stopped = true;
        activeEngines.delete(entry);
        if (rafId !== null) cancelAnimationFrame(rafId);
        rawStream.getVideoTracks().forEach((t) => t.stop());
        video.srcObject = null;
        return origStop();
      };
    }

    console.info("[Gesture Reactions] Camera hooked — automatic reactions active!");
    return outStream;
  }

  navigator.mediaDevices.getUserMedia = async function (constraints) {
    const stream = await origGetUserMedia(constraints);
    if (!constraints || !constraints.video || !settings.enabled) {
      return stream;
    }
    try {
      return enhanceStream(stream);
    } catch (err) {
      console.warn("[Gesture Reactions] Falling back to raw camera stream:", err);
      return stream;
    }
  };
})();
