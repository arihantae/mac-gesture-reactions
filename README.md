# Mac-Style Gesture Reactions for Windows & Web

Automatic **macOS Sonoma / Sequoia-style hand gesture reactions** for your Windows laptop webcam — both as a **Chrome / Edge / Brave extension** (works automatically on Google Meet, Zoom Web, Discord Web, Teams Web, etc.) and as a **Python desktop app** (with optional OBS Virtual Camera support).

## Gestures

Hold any gesture for ~0.4 seconds in front of your camera:

| Gesture | Reaction |
|---|---|
| 👍 Thumbs up | Frosted macOS-style thumbs-up speech bubble + sparkles |
| 👎 Thumbs down | Frosted macOS-style thumbs-down speech bubble |
| ❤️ Heart hands (both hands) | Glossy floating hearts with parallax drift |
| ✌️ Peace sign (1 hand) | Translucent 3D helium balloons |
| ✌️✌️ Two peace signs | Full-width tumbling confetti shower |
| 👍👍 Two thumbs up | Night-sky dim + fireworks |
| 👎👎 Two thumbs down | Overcast storm clouds + rain + lightning |
| 🤘 Rock on | Volumetric sweeping laser beams |

---

## 1. Chrome / Edge / Brave Extension (Recommended for Web)

Automatically hooks into `navigator.mediaDevices.getUserMedia` on every website (`<all_urls>`, `all_frames: true`). Uses an extension **offscreen document** so MediaPipe Hand Landmarker runs locally under the extension's own CSP (`wasm-unsafe-eval`) — bypassing strict site CSPs like Google Meet.

### Install
1. Open `chrome://extensions` (or `edge://extensions`).
2. Turn **ON** **Developer mode**.
3. Click **Load unpacked** and select the [`chrome-extension/`](./chrome-extension) folder.
4. Refresh any open call tab (Google Meet, Zoom Web, Discord Web, Teams Web, etc.).

Click the toolbar icon anytime to toggle reactions ON/OFF or enable/disable individual effects.

### Test Without Meet
Serve this folder locally and open `http://127.0.0.1:8765/test-camera.html`:

```powershell
python -m http.server 8765 --bind 127.0.0.1
```

Includes live hook status, hand count, latency readout, and quick preview buttons for all 8 overlays.

---

## 2. Windows Desktop App (`app.py`)

Runs locally with OpenCV + MediaPipe, and automatically sends clean frames (without the HUD) to **OBS Virtual Camera** if installed so desktop apps (Zoom, Discord, Teams, WhatsApp Desktop) can use it.

### Install Dependencies
```powershell
python -m pip install opencv-python mediapipe pyvirtualcam
```

### Run
Double-click `run.bat` or run:

```powershell
python app.py
```

### Keyboard Shortcuts
- `1`–`8`: Manually test any reaction effect
- `H`: Toggle gesture guide HUD
- `L`: Toggle hand skeleton overlay
- `M`: Toggle mirror flip
- `Q` / `Esc`: Quit

---

## Project Structure

- `chrome-extension/` — Self-contained MV3 extension (`inject.js`, `content.js`, `background.js`, `offscreen.html/js`, `popup.html/css/js`, bundled MediaPipe `vendor/` assets).
- `app.py`, `gestures.py`, `effects.py` — Python desktop app and procedural reaction renderer.
- `run.bat` — One-click Windows launcher.
- `test-camera.html` — Local browser test page with live diagnostics.
- `hand_landmarker.task` — MediaPipe hand landmarker model.
