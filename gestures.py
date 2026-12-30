"""Hand gesture classifier for macOS-style camera reactions using MediaPipe landmarks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple


@dataclass
class GestureResult:
    name: str  # e.g. 'thumbs_up', 'hearts', 'balloons', etc.
    label: str  # Human-readable label
    anchor: Tuple[float, float]  # Normalized (x, y) anchor point for effects


GESTURE_META = {
    "thumbs_up": ("Thumbs Up", "thumbs_up"),
    "thumbs_down": ("Thumbs Down", "thumbs_down"),
    "heart_hands": ("Heart Hands", "hearts"),
    "peace": ("Peace -> Balloons", "balloons"),
    "two_peace": ("2x Peace -> Confetti", "confetti"),
    "two_thumbs_up": ("2x Thumbs Up -> Fireworks", "fireworks"),
    "two_thumbs_down": ("2x Thumbs Down -> Storm", "rain_storm"),
    "rock": ("Rock On -> Lasers", "lasers"),
}


def _dist(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _palm_size(lm) -> float:
    return max(1e-4, _dist(lm[0], lm[9]))


def _is_finger_extended(lm, tip_idx: int, pip_idx: int, mcp_idx: int) -> bool:
    """True if finger tip is clearly further from wrist than its PIP joint."""
    wrist = lm[0]
    d_tip = _dist(lm[tip_idx], wrist)
    d_pip = _dist(lm[pip_idx], wrist)
    d_mcp = _dist(lm[mcp_idx], wrist)
    return d_tip > d_pip * 1.12 and d_tip > d_mcp * 1.25


def _is_finger_curled(lm, tip_idx: int, pip_idx: int) -> bool:
    wrist = lm[0]
    return _dist(lm[tip_idx], wrist) < _dist(lm[pip_idx], wrist) * 1.06


def _classify_single_hand(lm) -> Optional[str]:
    scale = _palm_size(lm)
    idx_ext = _is_finger_extended(lm, 8, 6, 5)
    mid_ext = _is_finger_extended(lm, 12, 10, 9)
    rng_ext = _is_finger_extended(lm, 16, 14, 13)
    pnk_ext = _is_finger_extended(lm, 20, 18, 17)

    idx_cur = _is_finger_curled(lm, 8, 6)
    mid_cur = _is_finger_curled(lm, 12, 10)
    rng_cur = _is_finger_curled(lm, 16, 14)
    pnk_cur = _is_finger_curled(lm, 20, 18)

    other_four_curled = idx_cur and mid_cur and rng_cur and pnk_cur

    # Thumbs Up / Down
    thumb_tip = lm[4]
    thumb_ip = lm[3]
    thumb_mcp = lm[2]
    thumb_ext = _dist(thumb_tip, lm[0]) > _dist(thumb_mcp, lm[0]) * 1.22
    thumb_away_from_palm = _dist(thumb_tip, lm[5]) > scale * 0.48

    if other_four_curled and thumb_ext and thumb_away_from_palm:
        dy_up = (thumb_mcp.y - thumb_tip.y) / scale
        dx = abs(thumb_tip.x - thumb_mcp.x) / scale
        # Clearly pointing vertically up or down
        if dy_up > 0.48 and dy_up > dx * 0.85 and thumb_tip.y < thumb_ip.y:
            return "thumbs_up"
        if dy_up < -0.48 and abs(dy_up) > dx * 0.85 and thumb_tip.y > thumb_ip.y:
            return "thumbs_down"

    # Peace sign (index + middle up & spread, ring + pinky curled)
    if idx_ext and mid_ext and rng_cur and pnk_cur:
        spread = _dist(lm[8], lm[12]) / scale
        pointing_up = lm[8].y < lm[6].y and lm[12].y < lm[10].y
        if spread > 0.30 and pointing_up:
            return "peace"

    # Rock on (index + pinky extended, middle + ring curled)
    if idx_ext and pnk_ext and mid_cur and rng_cur:
        return "rock"

    return None


def _is_heart_hands(lm_a, lm_b) -> bool:
    """Detect two hands forming a heart with index fingertips (top) and thumb tips (bottom)."""
    scale = max(1e-4, 0.5 * (_palm_size(lm_a) + _palm_size(lm_b)))
    idx_gap = _dist(lm_a[8], lm_b[8]) / scale
    thumb_gap = _dist(lm_a[4], lm_b[4]) / scale
    if idx_gap > 0.85 or thumb_gap > 0.85:
        return False

    avg_idx_y = 0.5 * (lm_a[8].y + lm_b[8].y)
    avg_thumb_y = 0.5 * (lm_a[4].y + lm_b[4].y)
    # Index tips should be noticeably above thumb tips
    if (avg_thumb_y - avg_idx_y) / scale < 0.45:
        return False

    # Wrist centers should be horizontally separated
    wrist_gap = abs(lm_a[0].x - lm_b[0].x) / scale
    return wrist_gap > 0.65


def classify_hands(hands_landmarks: Sequence) -> Optional[GestureResult]:
    """Return the detected gesture (prioritizing two-hand combos), or None."""
    if not hands_landmarks:
        return None

    # Check 2-hand combos first
    if len(hands_landmarks) >= 2:
        lm_a, lm_b = hands_landmarks[0], hands_landmarks[1]
        mid_x = 0.5 * (lm_a[9].x + lm_b[9].x)
        mid_y = 0.5 * (lm_a[9].y + lm_b[9].y)

        if _is_heart_hands(lm_a, lm_b):
            return GestureResult("heart_hands", GESTURE_META["heart_hands"][0], (mid_x, mid_y))

        g_a = _classify_single_hand(lm_a)
        g_b = _classify_single_hand(lm_b)
        if g_a == "thumbs_up" and g_b == "thumbs_up":
            return GestureResult("two_thumbs_up", GESTURE_META["two_thumbs_up"][0], (mid_x, mid_y))
        if g_a == "thumbs_down" and g_b == "thumbs_down":
            return GestureResult("two_thumbs_down", GESTURE_META["two_thumbs_down"][0], (mid_x, mid_y))
        if g_a == "peace" and g_b == "peace":
            return GestureResult("two_peace", GESTURE_META["two_peace"][0], (mid_x, mid_y))

    # Fallback to single hand
    for lm in hands_landmarks:
        g = _classify_single_hand(lm)
        if g is not None:
            return GestureResult(g, GESTURE_META[g][0], (lm[9].x, lm[9].y))

    return None
