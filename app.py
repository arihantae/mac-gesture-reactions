"""macOS-style Gesture Camera Reactions for Windows.

Usage:
    python app.py

Controls:
    Q / Esc : Quit
    H       : Toggle gesture guide HUD
    L       : Toggle hand landmark debug skeleton
    M       : Toggle mirror flip
    1 - 8   : Manually trigger reaction effects
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from effects import ReactionEngine
from gestures import GESTURE_META, classify_hands

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
except Exception as exc:  # pragma: no cover
    print(f"[ERROR] Failed to import mediapipe: {exc}")
    print("Run: python -m pip install --user mediapipe")
    sys.exit(1)

try:
    import pyvirtualcam
except Exception:
    pyvirtualcam = None


APP_DIR = Path(__file__).resolve().parent
MODEL_PATH = APP_DIR / "hand_landmarker.task"

HOLD_TO_TRIGGER_SEC = 0.42
COOLDOWN_SEC = 2.6

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

TEST_KEYS = {
    ord("1"): ("thumbs_up", "Thumbs Up"),
    ord("2"): ("thumbs_down", "Thumbs Down"),
    ord("3"): ("hearts", "Hearts"),
    ord("4"): ("balloons", "Balloons"),
    ord("5"): ("confetti", "Confetti"),
    ord("6"): ("fireworks", "Fireworks"),
    ord("7"): ("rain_storm", "Rain Storm"),
    ord("8"): ("lasers", "Lasers"),
}


def _draw_landmarks(frame: np.ndarray, hands_landmarks) -> None:
    h, w = frame.shape[:2]
    for lm in hands_landmarks:
        pts = [(int(p.x * w), int(p.y * h)) for p in lm]
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], (110, 240, 180), 2, cv2.LINE_AA)
        for pt in pts:
            cv2.circle(frame, pt, 4, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, pt, 2, (40, 180, 120), -1, cv2.LINE_AA)


def _draw_pill(
    frame: np.ndarray,
    x: int,
    y: int,
    w: int,
    h: int,
    color=(22, 22, 26),
    alpha: float = 0.68,
) -> None:
    fh, fw = frame.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(fw, x + w), min(fh, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    roi = frame[y0:y1, x0:x1]
    layer = roi.copy()
    cv2.rectangle(layer, (0, 0), (x1 - x0, y1 - y0), color, -1)
    cv2.addWeighted(layer, alpha, roi, 1.0 - alpha, 0, roi)
    cv2.rectangle(frame, (x0, y0), (x1, y1), (95, 95, 108), 1, cv2.LINE_AA)


def _draw_hud(
    frame: np.ndarray,
    fps: float,
    vcam_active: bool,
    hold_label: Optional[str],
    hold_progress: float,
    toast_text: str,
    toast_alpha: float,
    show_guide: bool,
) -> None:
    h, w = frame.shape[:2]

    # Top-left status chip
    status_text = f"FPS {fps:4.1f}  |  VCam: {'ON' if vcam_active else 'Preview Only'}"
    _draw_pill(frame, 14, 14, 285, 32, alpha=0.62)
    cv2.putText(frame, status_text, (26, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (235, 240, 245), 1, cv2.LINE_AA)

    # Top-right active toast
    if toast_text and toast_alpha > 0.02:
        tw = max(170, len(toast_text) * 11 + 36)
        _draw_pill(frame, w - tw - 14, 14, tw, 36, color=(32, 34, 42), alpha=0.78 * toast_alpha)
        cv2.putText(frame, toast_text, (w - tw + 4, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (95, 235, 255), 2, cv2.LINE_AA)

    # Center hold-progress indicator
    if hold_label and hold_progress > 0.05:
        cx, cy = w // 2, 72
        radius = 24
        cv2.circle(frame, (cx, cy), radius, (30, 30, 36), -1, cv2.LINE_AA)
        cv2.circle(frame, (cx, cy), radius, (110, 110, 120), 2, cv2.LINE_AA)
        end_angle = int(360 * min(1.0, hold_progress))
        cv2.ellipse(frame, (cx, cy), (radius, radius), -90, 0, end_angle, (85, 230, 255), 4, cv2.LINE_AA)
        cv2.putText(
            frame,
            hold_label,
            (cx - len(hold_label) * 5, cy + 44),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    # Bottom compact guide bar
    if show_guide:
        line1 = "1:ThumbUp  2:ThumbDown  3:HeartHands  4:Peace(Balloons)  5:2xPeace(Confetti)  6:2xUp(Fireworks)  7:2xDown(Storm)  8:Rock(Lasers)"
        line2 = "H:Hide HUD   L:Skeleton   M:Mirror   Q/Esc:Quit"
        bar_h = 52
        _draw_pill(frame, 14, h - bar_h - 12, w - 28, bar_h, alpha=0.62)
        cv2.putText(frame, line1, (26, h - bar_h + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (235, 240, 245), 1, cv2.LINE_AA)
        cv2.putText(frame, line2, (26, h - bar_h + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.41, (175, 185, 195), 1, cv2.LINE_AA)


def _open_camera(index: int = 0) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap.release()
        cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError("Could not open webcam. Close other apps using the camera and try again.")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    return cap


def main() -> None:
    if not MODEL_PATH.exists():
        print(f"[ERROR] Missing model file: {MODEL_PATH}")
        print("Download it from:")
        print("https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task")
        sys.exit(1)

    base_opts = mp_python.BaseOptions(model_asset_path=str(MODEL_PATH))
    landmarker_opts = mp_vision.HandLandmarkerOptions(
        base_options=base_opts,
        running_mode=mp_vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.55,
        min_hand_presence_confidence=0.50,
        min_tracking_confidence=0.50,
    )

    cap = _open_camera(0)
    ret, sample_frame = cap.read()
    if not ret:
        cap.release()
        raise RuntimeError("Webcam opened, but failed to read frames.")
    height, width = sample_frame.shape[:2]

    # Try starting virtual camera automatically (OBS Virtual Camera, etc.)
    vcam = None
    if pyvirtualcam is not None:
        try:
            vcam = pyvirtualcam.Camera(width=width, height=height, fps=30, fmt=pyvirtualcam.PixelFormat.BGR)
            print(f"[VCam] Active virtual camera: {vcam.device}")
            print("[VCam] Select it in Zoom / Google Meet / Teams / Discord!")
        except Exception:
            print("[INFO] No virtual camera backend detected (OBS Virtual Camera).")
            print("[INFO] Running in Live Preview mode. Install OBS Studio to use in Zoom/Meet/Teams/Discord.")
    else:
        print("[INFO] Running in Live Preview mode.")

    engine = ReactionEngine()
    mirror = True
    show_hud = True
    show_landmarks = False

    pending_gesture: Optional[str] = None
    pending_start = 0.0
    last_trigger_time: dict[str, float] = {}
    toast_text = ""
    toast_until = 0.0

    prev_t = time.perf_counter()
    start_t = prev_t
    fps_smooth = 30.0
    window_name = "Gesture Reactions Camera (Windows)"

    with mp_vision.HandLandmarker.create_from_options(landmarker_opts) as landmarker:
        print("[READY] Show a gesture to your camera! Press Q or Esc to quit.")
        while True:
            ok, frame = cap.read()
            if not ok:
                continue

            now = time.perf_counter()
            dt = max(0.001, now - prev_t)
            prev_t = now
            fps_smooth = fps_smooth * 0.88 + (1.0 / dt) * 0.12

            if mirror:
                frame = cv2.flip(frame, 1)

            # Detect hands
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            timestamp_ms = int((now - start_t) * 1000)
            result = landmarker.detect_for_video(mp_image, timestamp_ms)
            hands_lm = result.hand_landmarks if result and result.hand_landmarks else []

            if show_landmarks and hands_lm:
                _draw_landmarks(frame, hands_lm)

            # Classify gesture with hold-to-trigger buffer
            gesture = classify_hands(hands_lm)
            hold_label = None
            hold_progress = 0.0

            if gesture is not None:
                last_t = last_trigger_time.get(gesture.name, -999.0)
                if now - last_t >= COOLDOWN_SEC:
                    if pending_gesture == gesture.name:
                        elapsed = now - pending_start
                        hold_label = gesture.label
                        hold_progress = elapsed / HOLD_TO_TRIGGER_SEC
                        if elapsed >= HOLD_TO_TRIGGER_SEC:
                            effect_name = GESTURE_META[gesture.name][1]
                            engine.trigger(effect_name, width, height, gesture.anchor)
                            last_trigger_time[gesture.name] = now
                            toast_text = gesture.label
                            toast_until = now + 2.2
                            pending_gesture = None
                            hold_label = None
                            hold_progress = 0.0
                    else:
                        pending_gesture = gesture.name
                        pending_start = now
                        hold_label = gesture.label
                        hold_progress = 0.08
                else:
                    pending_gesture = None
            else:
                pending_gesture = None

            # Render active effects
            engine.update_and_render(frame, dt)

            # Send clean effect frame (without guide HUD) to virtual camera if active
            if vcam is not None:
                vcam.send(frame)
                vcam.sleep_until_next_frame()

            # Draw HUD on local preview window only
            preview = frame.copy() if vcam is not None else frame
            toast_alpha = max(0.0, min(1.0, (toast_until - now) / 0.5)) if now < toast_until else 0.0
            _draw_hud(
                preview,
                fps=fps_smooth,
                vcam_active=vcam is not None,
                hold_label=hold_label,
                hold_progress=hold_progress,
                toast_text=toast_text,
                toast_alpha=toast_alpha,
                show_guide=show_hud,
            )

            cv2.imshow(window_name, preview)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            elif key in (ord("h"), ord("H")):
                show_hud = not show_hud
            elif key in (ord("l"), ord("L")):
                show_landmarks = not show_landmarks
            elif key in (ord("m"), ord("M")):
                mirror = not mirror
            elif key in TEST_KEYS:
                eff_name, label = TEST_KEYS[key]
                engine.trigger(eff_name, width, height)
                toast_text = f"Test: {label}"
                toast_until = now + 2.0

    cap.release()
    if vcam is not None:
        vcam.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    main()
