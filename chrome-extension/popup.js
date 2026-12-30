const EFFECTS = [
  { key: "thumbs_up", emoji: "👍", label: "Thumbs Up -> Bubble" },
  { key: "thumbs_down", emoji: "👎", label: "Thumbs Down -> Bubble" },
  { key: "hearts", emoji: "❤️", label: "Heart Hands -> Hearts" },
  { key: "balloons", emoji: "✌️", label: "Peace -> Balloons" },
  { key: "confetti", emoji: "🎉", label: "2x Peace -> Confetti" },
  { key: "fireworks", emoji: "🎆", label: "2x Thumbs Up -> Fireworks" },
  { key: "rain_storm", emoji: "🌧️", label: "2x Thumbs Down -> Storm" },
  { key: "lasers", emoji: "🤘", label: "Rock On -> Lasers" }
];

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

const masterToggle = document.getElementById("masterToggle");
const effectList = document.getElementById("effectList");
const statusText = document.getElementById("statusText");

let current = structuredClone(DEFAULT_SETTINGS);

function updateStatus() {
  statusText.textContent = current.enabled ? "Active automatically on camera sites" : "Paused — normal camera feed";
  statusText.style.color = current.enabled ? "#38bdf8" : "#94a3b8";
}

function save() {
  chrome.storage.sync.set(current);
  updateStatus();
}

function render() {
  masterToggle.checked = current.enabled;
  effectList.innerHTML = "";
  for (const eff of EFFECTS) {
    const label = document.createElement("label");
    label.className = "effect-item";
    label.innerHTML = `
      <span class="left">
        <span class="emoji">${eff.emoji}</span>
        <span>${eff.label}</span>
      </span>
      <input type="checkbox" ${current.effects[eff.key] ? "checked" : ""} />
    `;
    const input = label.querySelector("input");
    input.addEventListener("change", () => {
      current.effects[eff.key] = input.checked;
      save();
    });
    effectList.appendChild(label);
  }
  updateStatus();
}

masterToggle.addEventListener("change", () => {
  current.enabled = masterToggle.checked;
  save();
});

chrome.storage.sync.get(DEFAULT_SETTINGS, (res) => {
  current = {
    enabled: typeof res.enabled === "boolean" ? res.enabled : true,
    effects: { ...DEFAULT_SETTINGS.effects, ...(res.effects || {}) }
  };
  render();
});
