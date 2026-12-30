(() => {
  const DEFAULT_SETTINGS = {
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

  let alive = true;

  function isContextValid() {
    try {
      return alive && Boolean(chrome && chrome.runtime && chrome.runtime.id);
    } catch (_) {
      return false;
    }
  }

  function shutdown() {
    alive = false;
    window.removeEventListener("message", onPageMessage);
  }

  function readAndSendConfig() {
    if (!isContextValid()) {
      shutdown();
      return;
    }
    try {
      chrome.storage.sync.get(DEFAULT_SETTINGS, (res) => {
        if (chrome.runtime.lastError) return;
        const merged = {
          enabled: typeof res.enabled === "boolean" ? res.enabled : true,
          effects: { ...DEFAULT_SETTINGS.effects, ...(res.effects || {}) }
        };
        window.postMessage(
          {
            source: "mac-gesture-reactions-ext",
            type: "CONFIG",
            settings: merged
          },
          "*"
        );
      });
    } catch (_) {
      shutdown();
    }
  }

  function onPageMessage(event) {
    if (event.source !== window) return;
    const msg = event.data;
    if (!msg || msg.source !== "mac-gesture-reactions-page") return;

    if (!isContextValid()) {
      shutdown();
      if (msg.type === "DETECT_FRAME") {
        window.postMessage(
          {
            source: "mac-gesture-reactions-ext",
            type: "DETECT_RESULT",
            reqId: msg.reqId,
            ok: false,
            detected: null,
            error: "Extension reloaded — please refresh this tab."
          },
          "*"
        );
      }
      return;
    }

    if (msg.type === "REQUEST_CONFIG") {
      readAndSendConfig();
      return;
    }

    if (msg.type === "WARMUP") {
      try {
        chrome.runtime
          .sendMessage({ target: "background", type: "WARMUP" })
          .then((res) => {
            window.postMessage(
              {
                source: "mac-gesture-reactions-ext",
                type: "WARMUP_RESULT",
                ok: !!(res && res.ok),
                error: res && res.error
              },
              "*"
            );
          })
          .catch(() => {});
      } catch (_) {
        shutdown();
      }
      return;
    }

    if (msg.type === "DETECT_FRAME" && msg.dataUrl) {
      try {
        chrome.runtime
          .sendMessage({
            target: "background",
            type: "DETECT_FRAME",
            dataUrl: msg.dataUrl
          })
          .then((res) => {
            window.postMessage(
              {
                source: "mac-gesture-reactions-ext",
                type: "DETECT_RESULT",
                reqId: msg.reqId,
                ok: !!(res && res.ok),
                handCount: res && res.handCount ? res.handCount : 0,
                detected: res && res.detected ? res.detected : null,
                error: res && res.error
              },
              "*"
            );
          })
          .catch((err) => {
            window.postMessage(
              {
                source: "mac-gesture-reactions-ext",
                type: "DETECT_RESULT",
                reqId: msg.reqId,
                ok: false,
                detected: null,
                error: String(err)
              },
              "*"
            );
          });
      } catch (_) {
        shutdown();
        window.postMessage(
          {
            source: "mac-gesture-reactions-ext",
            type: "DETECT_RESULT",
            reqId: msg.reqId,
            ok: false,
            detected: null,
            error: "Extension reloaded — please refresh this tab."
          },
          "*"
        );
      }
    }
  }

  readAndSendConfig();

  try {
    chrome.storage.onChanged.addListener((_changes, area) => {
      if (area === "sync") readAndSendConfig();
    });
    chrome.runtime.onMessage.addListener((msg) => {
      if (msg && msg.type === "TEST_EFFECT" && msg.effect) {
        window.postMessage(
          {
            source: "mac-gesture-reactions-ext",
            type: "TEST_EFFECT",
            effect: msg.effect
          },
          "*"
        );
      }
    });
  } catch (_) {
    shutdown();
  }

  window.addEventListener("message", onPageMessage);
})();
