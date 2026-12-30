"""Procedural macOS-style camera reaction effects rendered with OpenCV + NumPy."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import cv2
import numpy as np


Color = Tuple[int, int, int]  # BGR


@dataclass
class EffectParticle:
    x: float
    y: float
    vx: float
    vy: float
    size: float
    color: Color
    age: float = 0.0
    life: float = 2.0
    phase: float = 0.0
    angle: float = 0.0
    spin: float = 0.0
    kind: str = "generic"
    extra: dict = field(default_factory=dict)


def _blend_circle(
    overlay: np.ndarray,
    center: Tuple[int, int],
    radius: int,
    color: Color,
    alpha: float,
    thickness: int = -1,
) -> None:
    if alpha <= 0.01 or radius <= 0:
        return
    h, w = overlay.shape[:2]
    cx, cy = center
    pad = radius + max(2, thickness if thickness > 0 else 2)
    x0, x1 = max(0, cx - pad), min(w, cx + pad)
    y0, y1 = max(0, cy - pad), min(h, cy + pad)
    if x1 <= x0 or y1 <= y0:
        return
    roi = overlay[y0:y1, x0:x1]
    layer = roi.copy()
    cv2.circle(layer, (cx - x0, cy - y0), radius, color, thickness, cv2.LINE_AA)
    cv2.addWeighted(layer, float(np.clip(alpha, 0.0, 1.0)), roi, 1.0 - float(np.clip(alpha, 0.0, 1.0)), 0, roi)


def _draw_heart(
    img: np.ndarray,
    cx: float,
    cy: float,
    size: float,
    color: Color,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01 or size <= 2:
        return
    pts = []
    for i in range(28):
        t = (i / 28.0) * 2.0 * math.pi
        hx = 16.0 * (math.sin(t) ** 3)
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((int(cx + hx * (size / 18.0)), int(cy + hy * (size / 18.0))))
    poly = np.array(pts, dtype=np.int32)
    if alpha >= 0.98:
        cv2.fillPoly(img, [poly], color, cv2.LINE_AA)
        # Subtle glossy highlight
        hx = int(cx - size * 0.30)
        hy = int(cy - size * 0.25)
        cv2.circle(img, (hx, hy), max(2, int(size * 0.14)), (240, 235, 255), -1, cv2.LINE_AA)
        return
    h, w = img.shape[:2]
    x0 = max(0, int(poly[:, 0].min()) - 2)
    x1 = min(w, int(poly[:, 0].max()) + 2)
    y0 = max(0, int(poly[:, 1].min()) - 2)
    y1 = min(h, int(poly[:, 1].max()) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    layer = roi.copy()
    shifted = poly - np.array([[x0, y0]], dtype=np.int32)
    cv2.fillPoly(layer, [shifted], color, cv2.LINE_AA)
    cv2.circle(
        layer,
        (int(cx - size * 0.30) - x0, int(cy - size * 0.25) - y0),
        max(2, int(size * 0.14)),
        (240, 235, 255),
        -1,
        cv2.LINE_AA,
    )
    a = float(np.clip(alpha, 0.0, 1.0))
    cv2.addWeighted(layer, a, roi, 1.0 - a, 0, roi)


def _draw_thumb_icon(img: np.ndarray, cx: int, cy: int, size: float, up: bool = True, color: Color = (60, 215, 255)) -> None:
    """Draw a clean vector thumbs-up or thumbs-down icon centered at (cx, cy)."""
    s = size / 32.0
    sign = 1.0 if up else -1.0

    # Cuff
    cuff = np.array([
        (cx - 20 * s, cy - 6 * s * sign),
        (cx - 10 * s, cy - 6 * s * sign),
        (cx - 10 * s, cy + 16 * s * sign),
        (cx - 20 * s, cy + 16 * s * sign),
    ], dtype=np.int32)
    cv2.fillPoly(img, [cuff], (235, 235, 235), cv2.LINE_AA)

    # Palm + curled fingers
    palm = np.array([
        (cx - 8 * s, cy - 4 * s * sign),
        (cx - 1 * s, cy - 22 * s * sign),
        (cx + 5 * s, cy - 22 * s * sign),
        (cx + 5 * s, cy - 6 * s * sign),
        (cx + 18 * s, cy - 6 * s * sign),
        (cx + 21 * s, cy - 1 * s * sign),
        (cx + 19 * s, cy + 13 * s * sign),
        (cx + 14 * s, cy + 16 * s * sign),
        (cx - 8 * s, cy + 16 * s * sign),
    ], dtype=np.int32)
    cv2.fillPoly(img, [palm], color, cv2.LINE_AA)
    cv2.polylines(img, [palm], True, (255, 255, 255), max(1, int(1.5 * s)), cv2.LINE_AA)

    # Finger crease lines
    for i in range(1, 4):
        yy = int(cy + (-6 + i * 5.6) * s * sign)
        cv2.line(img, (int(cx + 9 * s), yy), (int(cx + 18 * s), yy), (40, 140, 190) if up else (40, 50, 150), max(1, int(1.2 * s)), cv2.LINE_AA)


class ReactionEngine:
    """Manages active macOS-style reaction animations overlaid on camera frames."""

    def __init__(self) -> None:
        self.particles: List[EffectParticle] = []
        self.active_banners: Dict[str, float] = {}  # effect_name -> remaining seconds
        self.storm_timer: float = 0.0
        self.storm_duration: float = 4.0
        self.laser_timer: float = 0.0
        self.laser_duration: float = 3.5
        self.laser_phase: float = 0.0
        self.lightning_flash: float = 0.0
        self.rng = random.Random()

    def trigger(self, name: str, width: int, height: int, anchor: Tuple[float, float] | None = None) -> None:
        ax = int(anchor[0] * width) if anchor else width // 2
        ay = int(anchor[1] * height) if anchor else int(height * 0.55)

        if name == "thumbs_up":
            self._spawn_thumb_bubble(ax, ay, width, height, up=True)
        elif name == "thumbs_down":
            self._spawn_thumb_bubble(ax, ay, width, height, up=False)
        elif name == "hearts":
            self._spawn_hearts(width, height)
        elif name == "balloons":
            self._spawn_balloons(width, height)
        elif name == "confetti":
            self._spawn_confetti(width, height)
        elif name == "fireworks":
            self._spawn_fireworks(width, height)
        elif name == "rain_storm":
            self.storm_timer = self.storm_duration
            self.lightning_flash = 0.0
            self._spawn_rain_batch(width, height, count=110)
        elif name == "lasers":
            self.laser_timer = self.laser_duration

    def _spawn_thumb_bubble(self, ax: int, ay: int, w: int, h: int, up: bool) -> None:
        bx = int(np.clip(ax, 120, max(120, w - 120)))
        by = int(np.clip(ay - 40, 140, max(140, h - 100)))
        self.particles.append(
            EffectParticle(
                x=float(bx),
                y=float(by),
                vx=0.0,
                vy=-42.0 if up else 28.0,
                size=52.0,
                color=(60, 215, 255) if up else (75, 95, 245),
                life=2.4,
                kind="thumb_bubble",
                extra={"up": up},
            )
        )
        # Expanding sparkle ring
        ring_color = (80, 235, 255) if up else (90, 110, 255)
        for i in range(12):
            ang = (i / 12.0) * 2.0 * math.pi
            spd = self.rng.uniform(70, 145)
            self.particles.append(
                EffectParticle(
                    x=float(bx),
                    y=float(by),
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    size=self.rng.uniform(4, 8),
                    color=ring_color,
                    life=0.85,
                    kind="spark",
                )
            )

    def _spawn_hearts(self, w: int, h: int) -> None:
        palette = [
            (95, 65, 255),
            (120, 80, 255),
            (155, 60, 245),
            (80, 50, 235),
            (190, 120, 255),
        ]
        for _ in range(26):
            self.particles.append(
                EffectParticle(
                    x=self.rng.uniform(w * 0.12, w * 0.88),
                    y=self.rng.uniform(h * 0.55, h * 1.15),
                    vx=self.rng.uniform(-18, 18),
                    vy=-self.rng.uniform(95, 195),
                    size=self.rng.uniform(18, 42),
                    color=self.rng.choice(palette),
                    life=self.rng.uniform(2.5, 4.2),
                    phase=self.rng.uniform(0, 6.28),
                    kind="heart",
                )
            )

    def _spawn_balloons(self, w: int, h: int) -> None:
        palette = [
            (70, 95, 255),   # coral red
            (60, 200, 255),  # warm yellow
            (255, 170, 55),  # sky blue
            (130, 220, 95),  # mint green
            (225, 105, 220), # lavender
            (55, 150, 255),  # orange
        ]
        for i in range(16):
            self.particles.append(
                EffectParticle(
                    x=self.rng.uniform(w * 0.08, w * 0.92),
                    y=h + self.rng.uniform(40, 340) + i * 16,
                    vx=self.rng.uniform(-12, 12),
                    vy=-self.rng.uniform(105, 165),
                    size=self.rng.uniform(30, 52),
                    color=self.rng.choice(palette),
                    life=self.rng.uniform(5.2, 7.2),
                    phase=self.rng.uniform(0, 6.28),
                    kind="balloon",
                )
            )

    def _spawn_confetti(self, w: int, h: int) -> None:
        palette = [
            (60, 220, 255),
            (80, 90, 255),
            (120, 235, 100),
            (255, 170, 50),
            (240, 90, 220),
            (255, 245, 95),
        ]
        origins = [(w * 0.25, h * 0.15), (w * 0.75, h * 0.15), (w * 0.5, h * 0.05)]
        for _ in range(130):
            ox, oy = self.rng.choice(origins)
            ang = self.rng.uniform(0.15 * math.pi, 0.85 * math.pi)
            spd = self.rng.uniform(90, 360)
            self.particles.append(
                EffectParticle(
                    x=ox + self.rng.uniform(-80, 80),
                    y=oy + self.rng.uniform(-30, 40),
                    vx=math.cos(ang) * spd * self.rng.choice([-1, 1]) * 0.75,
                    vy=self.rng.uniform(-220, 140),
                    size=self.rng.uniform(7, 13),
                    color=self.rng.choice(palette),
                    life=self.rng.uniform(2.8, 4.4),
                    angle=self.rng.uniform(0, 6.28),
                    spin=self.rng.uniform(-9.0, 9.0),
                    phase=self.rng.uniform(0, 6.28),
                    kind="confetti",
                )
            )

    def _spawn_fireworks(self, w: int, h: int) -> None:
        palette = [
            (80, 230, 255),
            (130, 110, 255),
            (255, 210, 75),
            (125, 255, 145),
            (245, 120, 255),
        ]
        for idx in range(5):
            tx = self.rng.uniform(w * 0.18, w * 0.82)
            ty = self.rng.uniform(h * 0.15, h * 0.48)
            color = self.rng.choice(palette)
            self.particles.append(
                EffectParticle(
                    x=tx,
                    y=h + idx * 120,
                    vx=self.rng.uniform(-25, 25),
                    vy=-self.rng.uniform(460, 560),
                    size=6.0,
                    color=color,
                    life=2.5,
                    kind="rocket",
                    extra={"target_y": ty},
                )
            )

    def _explode_firework(self, x: float, y: float, base_color: Color) -> None:
        alt_colors = [base_color, (255, 255, 255), (80, 225, 255), (255, 150, 240)]
        for i in range(52):
            ang = (i / 52.0) * 2.0 * math.pi + self.rng.uniform(-0.08, 0.08)
            spd = self.rng.uniform(70, 250)
            self.particles.append(
                EffectParticle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    size=self.rng.uniform(3.0, 6.0),
                    color=self.rng.choice(alt_colors) if i % 3 == 0 else base_color,
                    life=self.rng.uniform(1.0, 1.8),
                    kind="fw_spark",
                )
            )

    def _spawn_rain_batch(self, w: int, h: int, count: int = 80) -> None:
        for _ in range(count):
            self.particles.append(
                EffectParticle(
                    x=self.rng.uniform(-80, w + 120),
                    y=self.rng.uniform(-h * 0.4, h),
                    vx=-120.0,
                    vy=self.rng.uniform(620, 920),
                    size=self.rng.uniform(14, 28),
                    color=(245, 220, 195),
                    life=self.rng.uniform(0.9, 1.8),
                    kind="rain",
                )
            )

    def update_and_render(self, frame: np.ndarray, dt: float) -> np.ndarray:
        dt = float(np.clip(dt, 0.001, 0.1))
        h, w = frame.shape[:2]

        # Storm atmosphere
        if self.storm_timer > 0:
            self.storm_timer = max(0.0, self.storm_timer - dt)
            fade = min(1.0, self.storm_timer / 0.8)
            tint = np.full_like(frame, (55, 42, 32))
            cv2.addWeighted(tint, 0.30 * fade, frame, 1.0 - 0.30 * fade, 0, frame)

            # Soft storm cloud puffs along top
            cloud_alpha = 0.55 * fade
            for i in range(9):
                cx = int((i / 8.0) * w + math.sin(self.storm_timer * 0.9 + i) * 28)
                cy = int(28 + (i % 2) * 20)
                _blend_circle(frame, (cx, cy), 95 + (i % 3) * 22, (72, 68, 66), cloud_alpha)

            # Keep spawning rain while active
            if self.storm_timer > 0.35 and len([p for p in self.particles if p.kind == "rain"]) < 120:
                self._spawn_rain_batch(w, h, count=24)

            # Occasional subtle lightning flash
            if self.rng.random() < dt * 0.7:
                self.lightning_flash = 0.42
            if self.lightning_flash > 0:
                flash = np.full_like(frame, (255, 250, 235))
                cv2.addWeighted(flash, self.lightning_flash * fade, frame, 1.0 - self.lightning_flash * fade, 0, frame)
                self.lightning_flash = max(0.0, self.lightning_flash - dt * 2.4)

        # Concert laser beams
        if self.laser_timer > 0:
            self.laser_timer = max(0.0, self.laser_timer - dt)
            self.laser_phase += dt * 2.4
            fade = min(1.0, self.laser_timer / 0.6)
            laser_layer = frame.copy()
            colors = [(255, 230, 50), (255, 75, 220), (60, 240, 255), (120, 255, 110)]
            origins = [(0, 0), (w, 0), (0, h), (w, h)]
            for idx, (ox, oy) in enumerate(origins):
                for b in range(3):
                    base_angle = math.atan2(h * 0.5 - oy, w * 0.5 - ox)
                    sweep = math.sin(self.laser_phase * (1.2 + b * 0.35) + idx * 1.4 + b) * 0.72
                    ang = base_angle + sweep
                    ex = int(ox + math.cos(ang) * w * 1.4)
                    ey = int(oy + math.sin(ang) * h * 1.4)
                    col = colors[(idx + b) % len(colors)]
                    cv2.line(laser_layer, (ox, oy), (ex, ey), col, 10, cv2.LINE_AA)
                    cv2.line(laser_layer, (ox, oy), (ex, ey), (255, 255, 255), 2, cv2.LINE_AA)
            cv2.addWeighted(laser_layer, 0.38 * fade, frame, 1.0 - 0.38 * fade, 0, frame)

        # Update & draw particles
        alive: List[EffectParticle] = []
        new_particles: List[EffectParticle] = []
        for p in self.particles:
            p.age += dt
            if p.age >= p.life:
                continue

            progress = p.age / p.life
            alpha = 1.0
            if progress > 0.72:
                alpha = max(0.0, 1.0 - (progress - 0.72) / 0.28)
            if p.age < 0.14:
                alpha = min(alpha, p.age / 0.14)

            if p.kind == "thumb_bubble":
                p.y += p.vy * dt
                scale = 1.0
                if p.age < 0.18:
                    t = p.age / 0.18
                    scale = 0.55 + 0.58 * math.sin(t * math.pi * 0.65)
                rad = int(p.size * scale)
                cx, cy = int(p.x), int(p.y)
                # Glow ring
                _blend_circle(frame, (cx, cy), rad + 10, p.color, 0.25 * alpha)
                # Frosted dark pill circle
                _blend_circle(frame, (cx, cy), rad, (26, 26, 30), 0.82 * alpha)
                _blend_circle(frame, (cx, cy), rad, p.color, 0.90 * alpha, thickness=3)
                _draw_thumb_icon(frame, cx, cy, rad * 0.95, up=bool(p.extra.get("up", True)), color=p.color)

            elif p.kind == "spark":
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.vx *= 0.94
                p.vy *= 0.94
                _blend_circle(frame, (int(p.x), int(p.y)), max(2, int(p.size * (1.0 - progress))), p.color, alpha)

            elif p.kind == "heart":
                p.y += p.vy * dt
                p.x += (p.vx + math.sin(p.age * 3.0 + p.phase) * 28.0) * dt
                _draw_heart(frame, p.x, p.y, p.size, p.color, alpha=alpha * 0.92)

            elif p.kind == "balloon":
                p.y += p.vy * dt
                p.x += (p.vx + math.sin(p.age * 1.8 + p.phase) * 24.0) * dt
                cx, cy = int(p.x), int(p.y)
                rx, ry = int(p.size * 0.78), int(p.size)
                # String
                s_pts = []
                for k in range(6):
                    sy = cy + ry + k * 14
                    sx = int(cx + math.sin(p.age * 2.8 + p.phase + k * 0.7) * (k * 2.5))
                    s_pts.append((sx, sy))
                cv2.polylines(frame, [np.array(s_pts, dtype=np.int32)], False, (220, 220, 220), 2, cv2.LINE_AA)
                # Balloon body
                h0, w0 = frame.shape[:2]
                if -ry - 20 <= cy <= h0 + ry + 20 and -rx - 20 <= cx <= w0 + rx + 20:
                    x0, x1 = max(0, cx - rx - 6), min(w0, cx + rx + 6)
                    y0, y1 = max(0, cy - ry - 6), min(h0, cy + ry + 10)
                    if x1 > x0 and y1 > y0:
                        roi = frame[y0:y1, x0:x1]
                        layer = roi.copy()
                        cv2.ellipse(layer, (cx - x0, cy - y0), (rx, ry), 0, 0, 360, p.color, -1, cv2.LINE_AA)
                        cv2.ellipse(layer, (cx - x0 - rx // 3, cy - y0 - ry // 3), (max(3, rx // 5), max(4, ry // 4)), -20, 0, 360, (255, 255, 255), -1, cv2.LINE_AA)
                        cv2.circle(layer, (cx - x0, cy - y0 + ry), 4, p.color, -1, cv2.LINE_AA)
                        cv2.addWeighted(layer, 0.85 * alpha, roi, 1.0 - 0.85 * alpha, 0, roi)

            elif p.kind == "confetti":
                p.vy += 260.0 * dt
                p.x += (p.vx + math.sin(p.age * 4.5 + p.phase) * 45.0) * dt
                p.y += p.vy * dt
                p.vx *= 0.985
                p.angle += p.spin * dt
                cx, cy = int(p.x), int(p.y)
                s = p.size
                dx = math.cos(p.angle) * s
                dy = math.sin(p.angle) * s
                w_scale = max(0.25, abs(math.cos(p.age * 6.0 + p.phase)))
                px = -math.sin(p.angle) * s * 0.45 * w_scale
                py = math.cos(p.angle) * s * 0.45 * w_scale
                quad = np.array([
                    (cx - dx - px, cy - dy - py),
                    (cx + dx - px, cy + dy - py),
                    (cx + dx + px, cy + dy + py),
                    (cx - dx + px, cy - dy + py),
                ], dtype=np.int32)
                cv2.fillPoly(frame, [quad], p.color, cv2.LINE_AA)

            elif p.kind == "rocket":
                p.x += p.vx * dt
                p.y += p.vy * dt
                cv2.circle(frame, (int(p.x), int(p.y)), 4, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.line(frame, (int(p.x), int(p.y)), (int(p.x - p.vx * 0.04), int(p.y - p.vy * 0.04)), p.color, 3, cv2.LINE_AA)
                if p.y <= p.extra.get("target_y", h * 0.3):
                    self._explode_firework(p.x, p.y, p.color)
                    continue

            elif p.kind == "fw_spark":
                p.vy += 120.0 * dt
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.vx *= 0.96
                p.vy *= 0.96
                tx = int(p.x - p.vx * 0.04)
                ty = int(p.y - p.vy * 0.04)
                cv2.line(frame, (tx, ty), (int(p.x), int(p.y)), p.color, max(1, int(p.size * 0.7)), cv2.LINE_AA)
                _blend_circle(frame, (int(p.x), int(p.y)), max(2, int(p.size * 0.8)), (255, 255, 255), alpha)

            elif p.kind == "rain":
                p.x += p.vx * dt
                p.y += p.vy * dt
                if p.y > h + 40:
                    continue
                x2 = int(p.x + p.vx * 0.03)
                y2 = int(p.y + p.size)
                cv2.line(frame, (int(p.x), int(p.y)), (x2, y2), p.color, 2, cv2.LINE_AA)

            alive.append(p)

        alive.extend(new_particles)
        self.particles = alive
        return frame
