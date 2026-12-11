"use strict";

const $ = (id) => document.getElementById(id);

const QUICK_KEYS = [
  ["Esc", "KEY_ESC"], ["Tab", "KEY_TAB"], ["Space", "KEY_SPACE"],
  ["Enter", "KEY_ENTER"], ["Ctrl", "KEY_LEFTCTRL"], ["Shift", "KEY_LEFTSHIFT"],
  ["Alt", "KEY_LEFTALT"], ["Super", "KEY_LEFTMETA"], ["Bksp", "KEY_BACKSPACE"],
  ["Del", "KEY_DELETE"], ["Up", "KEY_UP"], ["Down", "KEY_DOWN"],
  ["Left", "KEY_LEFT"], ["Right", "KEY_RIGHT"], ["F1", "KEY_F1"],
  ["F2", "KEY_F2"], ["F3", "KEY_F3"], ["F4", "KEY_F4"],
  ["LMB", "BTN_LEFT"], ["RMB", "BTN_RIGHT"], ["MMB", "BTN_MIDDLE"],
];

const LABELS = {
  ESC: "Esc", ENTER: "Enter", SPACE: "Space", TAB: "Tab",
  BACKSPACE: "Backspace", DELETE: "Del", LEFTCTRL: "Ctrl", RIGHTCTRL: "R Ctrl",
  LEFTSHIFT: "Shift", RIGHTSHIFT: "R Shift", LEFTALT: "Alt", RIGHTALT: "R Alt",
  LEFTMETA: "Super", RIGHTMETA: "R Meta", UP: "Up", DOWN: "Down",
  LEFT: "Left", RIGHT: "Right", CAPSLOCK: "Caps",
};
const BTN_LABELS = { LEFT: "LMB", RIGHT: "RMB", MIDDLE: "MMB", SIDE: "Side", EXTRA: "Extra" };
const ARROWS = { up: "UP", down: "DOWN", left: "LEFT", right: "RIGHT" };

let token = new URLSearchParams(location.search).get("token") || localStorage.getItem("isyn.token") || "";
if (new URLSearchParams(location.search).get("token")) {
  localStorage.setItem("isyn.token", token);
  const clean = location.pathname + location.hash;
  history.replaceState(null, "", clean);
}

const state = {
  devices: [],
  device: null,
  presets: [],
  preset: null,
  layout: null,
  dirty: {},
  info: {},
  editorSlot: null,
  promptOk: null,
  promptInput: false,
  stopped: false,
};

function fmtSymbol(symbol) {
  if (!symbol) return "";
  if (symbol.startsWith("KEY_")) {
    const key = symbol.slice(4);
    return LABELS[key] || key.charAt(0) + key.slice(1).toLowerCase();
  }
  if (symbol.startsWith("BTN_")) return BTN_LABELS[symbol.slice(4)] || symbol.slice(4);
  return symbol;
}

async function api(action, payload = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers["X-Token"] = token;
  let res;
  try {
    res = await fetch("/api", {
      method: "POST",
      headers,
      body: JSON.stringify({ action, ...payload }),
    });
  } catch (err) {
    throw new Error("Cannot reach the Input Synapse server");
  }
  if (res.status === 401) throw new Error("Not authorised — open the URL with ?token=… once");
  let data;
  try {
    data = await res.json();
  } catch (err) {
    throw new Error(`Server returned ${res.status}`);
  }
  if (!data || data.ok === false) {
    throw new Error((data && (data.error || data.stderr)) || "Request failed");
  }
  return data;
}

function setDaemon(on) {
  const el = $("daemon");
  el.className = "status " + (on ? "on" : "off");
  el.innerHTML = "";
  const dot = document.createElement("i");
  el.append(dot, document.createTextNode(on ? "daemon running" : "daemon offline"));
}

let toastTimer = null;
function toast(message, ok = true) {
  const el = $("toast");
  el.textContent = message;
  el.className = "toast" + (ok ? "" : " error");
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, ok ? 2600 : 5200);
}

function setBusy(busy) {
  for (const id of ["reload", "new-preset", "save", "discard", "apply", "stop", "autoload-all", "shutdown"]) {
    const el = $(id);
    if (el) el.disabled = busy;
  }
}

function effective(slot) {
  const pending = state.dirty[slot.code];
  if (pending === undefined) {
    return { mapped: !!slot.mapped, symbol: slot.output_symbol || "", target: slot.target_uinput || "keyboard" };
  }
  return {
    mapped: !!pending.output_symbol,
    symbol: pending.output_symbol || "",
    target: pending.target_uinput || "keyboard",
  };
}

function tile(slot, extra = "") {
  const eff = effective(slot);
  const btn = document.createElement("button");
  btn.className = "tile" + (eff.mapped ? " mapped" : "") + (extra ? " " + extra : "");
  btn.type = "button";

  const num = document.createElement("div");
  num.className = "num";
  const sym = document.createElement("div");
  sym.className = "sym";
  const sub = document.createElement("div");
  sub.className = "sub";

  if (slot.kind === "pad") {
    num.textContent = "";
    sym.textContent = ARROWS[slot.pos] || "";
    sub.textContent = String(slot.code || "");
  } else if (slot.kind === "thumb") {
    num.textContent = slot.pos === "btn2" ? "THUMB 2" : "THUMB 1";
    sym.textContent = eff.mapped ? fmtSymbol(eff.symbol) : (slot.pos === "btn1" ? "Alt" : "Space");
    sub.textContent = eff.mapped ? eff.symbol : "unmapped";
  } else {
    num.textContent = slot.num || "";
    sym.textContent = eff.mapped ? fmtSymbol(eff.symbol) : (slot.default || "");
    sub.textContent = eff.mapped ? eff.symbol : "unmapped";
  }

  btn.append(num, sym, sub);
  btn.addEventListener("click", () => openEditor(slot));
  return btn;
}

function renderKeypad() {
  const keypad = $("keypad");
  const dpad = $("dpad");
  const thumbs = $("thumbs");
  keypad.innerHTML = "";
  dpad.innerHTML = "";
  thumbs.innerHTML = "";
  if (!state.layout) return;

  const slots = state.layout.slots || [];
  const main = slots
    .filter((slot) => slot.kind === "main" || slot.kind === "generic")
    .sort((a, b) => (a.row - b.row) || (a.col - b.col));
  for (const slot of main) keypad.appendChild(tile(slot));

  const pads = {};
  for (const slot of slots.filter((s) => s.kind === "pad")) pads[slot.pos] = slot;
  const places = { "0,1": "up", "1,0": "left", "1,2": "right", "2,1": "down" };
  for (let r = 0; r < 3; r += 1) {
    for (let c = 0; c < 3; c += 1) {
      const pos = places[`${r},${c}`];
      if (pos && pads[pos]) {
        dpad.appendChild(tile(pads[pos]));
      } else if (r === 1 && c === 1) {
        const center = document.createElement("div");
        center.className = "center";
        center.textContent = "8-way";
        dpad.appendChild(center);
      } else {
        dpad.appendChild(document.createElement("div"));
      }
    }
  }

  for (const slot of slots.filter((s) => s.kind === "thumb")) {
    thumbs.appendChild(tile(slot, "big"));
  }

  $("preset-title").textContent = state.preset
    ? `${state.preset}${state.layout.exists === false ? " (new)" : ""}`
    : "";
  const meta = $("meta");
  const hash = state.layout.originHash ? String(state.layout.originHash).slice(0, 16) : "—";
  meta.textContent = [
    state.device ? state.device.name : "",
    `origin hash ${hash}`,
    `config ${state.info.configDir || "?"}`,
    `control ${state.info.control || "?"}`,
  ].join("\n");
}

function renderDirty() {
  const count = Object.keys(state.dirty).length;
  $("dirty").hidden = count === 0;
  $("dirty-text").textContent = `${count} unsaved key${count === 1 ? "" : "s"}`;
}

function renderPresets() {
  const box = $("presets");
  box.innerHTML = "";
  if (!state.presets.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "No presets on this device yet.";
    box.appendChild(empty);
    return;
  }
  for (const preset of state.presets) {
    const row = document.createElement("div");
    row.className = "preset";

    const open = document.createElement("button");
    open.className = "preset-open" + (preset.name === state.preset ? " active" : "");
    const name = document.createElement("span");
    name.className = "name";
    name.textContent = preset.name;
    const count = document.createElement("span");
    count.className = "count";
    count.textContent = `${preset.mapped} mapped`;
    open.append(name, count);
    open.addEventListener("click", () => choosePreset(preset.name));

    const star = document.createElement("button");
    star.className = "star" + (preset.autoload ? " on" : "");
    star.textContent = preset.autoload ? "★" : "☆";
    star.title = "Autoload on connect";
    star.addEventListener("click", () => toggleAutoload(preset));

    const del = document.createElement("button");
    del.className = "del";
    del.textContent = "✕";
    del.title = "Delete preset";
    del.addEventListener("click", () => confirmDelete(preset));

    row.append(open, star, del);
    box.appendChild(row);
  }
}

function renderAll() {
  renderKeypad();
  renderPresets();
  renderDirty();
}

async function loadPreset(name) {
  const data = await api("layout", { device: state.device.name, preset: name });
  state.preset = name;
  state.layout = data;
  state.dirty = {};
  localStorage.setItem("isyn.preset", name);
  renderAll();
}

async function loadPresets(preferred) {
  const data = await api("presets", { device: state.device.name });
  state.presets = data.presets || [];
  renderPresets();
  let target = preferred;
  if (!target) {
    const saved = localStorage.getItem("isyn.preset");
    if (saved && state.presets.some((p) => p.name === saved)) target = saved;
  }
  if (!target) {
    const auto = state.presets.find((p) => p.autoload);
    target = auto ? auto.name : (state.presets[0] && state.presets[0].name);
  }
  if (target) {
    await loadPreset(target);
  } else {
    state.preset = null;
    state.layout = null;
    state.dirty = {};
    renderAll();
  }
}

async function choosePreset(name) {
  if (name === state.preset) return;
  if (Object.keys(state.dirty).length) {
    const go = await promptDialog({
      title: "Discard changes?",
      message: "This preset has unsaved changes.",
      ok: "Discard & switch",
    });
    if (!go) return;
  }
  state.dirty = {};
  setBusy(true);
  try {
    await loadPreset(name);
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

async function boot() {
  setBusy(true);
  try {
    const data = await api("bootstrap");
    state.info = data;
    state.devices = data.devices || [];
    setDaemon(!!data.daemonRunning);
    const select = $("device");
    select.innerHTML = "";
    for (const dev of state.devices) {
      const opt = document.createElement("option");
      opt.value = dev.name;
      opt.textContent = dev.name;
      select.appendChild(opt);
    }
    if (!state.devices.length) {
      toast("No input-remapper devices found", false);
      return;
    }
    const saved = localStorage.getItem("isyn.device");
    const found = state.devices.find((d) => d.name === saved)
      || state.devices.find((d) => d.orbweaver && d.hasPresets)
      || state.devices.find((d) => d.orbweaver)
      || state.devices[0];
    state.device = found;
    select.value = found.name;
    await loadPresets();
    setDaemon(!!data.daemonRunning);
  } catch (err) {
    toast(err.message, false);
    setDaemon(false);
  } finally {
    setBusy(false);
  }
}

async function onDeviceChange() {
  const name = $("device").value;
  const dev = state.devices.find((d) => d.name === name);
  if (!dev) return;
  state.device = dev;
  state.preset = null;
  state.layout = null;
  state.dirty = {};
  localStorage.setItem("isyn.device", name);
  setBusy(true);
  try {
    await loadPresets();
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

function openEditor(slot) {
  const eff = effective(slot);
  state.editorSlot = slot;
  const code = slot.code;
  const label = slot.kind === "main" || slot.kind === "generic"
    ? `Key ${slot.num || ""}`.trim()
    : slot.kind === "pad" ? `D-pad ${ARROWS[slot.pos] || ""}` : `Thumb ${slot.pos === "btn2" ? 2 : 1}`;
  $("editor-num").textContent = `CODE ${code}`;
  $("editor-title").textContent = `${label}${slot.default ? " — " + slot.default : ""}`;
  $("editor-symbol").value = eff.symbol || "";
  $("editor-target").value = eff.target || "keyboard";

  const quick = $("quick");
  quick.innerHTML = "";
  for (const [name, raw] of QUICK_KEYS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = name;
    btn.addEventListener("click", () => { $("editor-symbol").value = raw; });
    quick.appendChild(btn);
  }
  $("editor").hidden = false;
  setTimeout(() => $("editor-symbol").focus(), 30);
}

function closeEditor() {
  $("editor").hidden = true;
  state.editorSlot = null;
}

function applyEditor(clear = false) {
  const slot = state.editorSlot;
  if (!slot) return;
  const symbol = clear ? "" : $("editor-symbol").value.trim();
  const target = $("editor-target").value || "keyboard";
  const original = {
    output_symbol: slot.output_symbol || "",
    target_uinput: slot.target_uinput || "keyboard",
  };
  if (!clear && symbol === original.output_symbol && target === original.target_uinput) {
    delete state.dirty[slot.code];
  } else if (clear && !original.output_symbol) {
    delete state.dirty[slot.code];
  } else {
    state.dirty[slot.code] = { output_symbol: symbol, target_uinput: target };
  }
  closeEditor();
  renderAll();
}

async function savePreset() {
  if (!state.preset) { toast("Choose or create a preset first", false); return; }
  if (!Object.keys(state.dirty).length) return;
  setBusy(true);
  try {
    await api("save", {
      device: state.device.name,
      preset: state.preset,
      changes: state.dirty,
      create: false,
    });
    state.dirty = {};
    await loadPresets(state.preset);
    toast("Saved");
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

function discardChanges() {
  state.dirty = {};
  renderAll();
}

function promptDialog({ title, message = "", value = "", input = false, ok = "OK" }) {
  return new Promise((resolve) => {
    $("prompt-title").textContent = title;
    $("prompt-message").textContent = message;
    $("prompt-message").hidden = !message;
    const field = $("prompt-input");
    field.hidden = !input;
    field.value = value;
    $("prompt-ok").textContent = ok;
    state.promptInput = input;
    $("prompt").hidden = false;
    if (input) setTimeout(() => field.focus(), 40);
    state.promptOk = (confirmed) => {
      $("prompt").hidden = true;
      state.promptOk = null;
      resolve(confirmed ? (input ? field.value.trim() : true) : false);
    };
  });
}

function promptAccept() {
  if (!state.promptOk) return;
  const isInput = state.promptInput;
  const value = isInput ? $("prompt-input").value.trim() : true;
  if (isInput && !value) return;
  state.promptOk(value);
}

async function newPreset() {
  const name = await promptDialog({
    title: "New preset",
    message: "A blank preset with the Orbweaver keys.",
    input: true,
    ok: "Create",
  });
  if (!name) return;
  setBusy(true);
  try {
    await api("save", {
      device: state.device.name,
      preset: name,
      changes: {},
      create: true,
    });
    await loadPresets(name);
    toast(`Created ${name}`);
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

async function confirmDelete(preset) {
  const ok = await promptDialog({
    title: "Delete preset?",
    message: `“${preset.name}” will be removed from the host.`,
    ok: "Delete",
  });
  if (!ok) return;
  setBusy(true);
  try {
    await api("delete", { device: state.device.name, preset: preset.name });
    const wasActive = state.preset === preset.name;
    if (wasActive) {
      state.preset = null;
      state.layout = null;
      state.dirty = {};
    }
    await loadPresets(wasActive ? null : state.preset);
    toast("Deleted");
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

async function toggleAutoload(preset) {
  const next = preset.autoload ? null : preset.name;
  setBusy(true);
  try {
    await api("autoload", { device: state.device.name, preset: next });
    await loadPresets(state.preset);
    toast(next ? `Autoload: ${next}` : "Autoload cleared");
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

function resultMessage(data, fallback) {
  const out = (data && data.stdout) || "";
  const err = (data && data.stderr) || "";
  if (err && !out) return err;
  if (out && err) return `${out}\n${err}`;
  return out || fallback;
}

async function applyPreset() {
  if (!state.preset) { toast("Choose a preset first", false); return; }
  if (Object.keys(state.dirty).length) { toast("Save your changes first", false); return; }
  setBusy(true);
  try {
    const data = await api("apply", { device: state.device.name, preset: state.preset });
    toast(resultMessage(data, "Applied"), true);
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

async function stopDevice() {
  if (!state.device) return;
  setBusy(true);
  try {
    const data = await api("stop", { device: state.device.name });
    toast(resultMessage(data, "Stopped"), true);
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

async function autoloadAll() {
  setBusy(true);
  try {
    const data = await api("autoload-all", { device: state.device ? state.device.name : null });
    toast(resultMessage(data, "Autoload triggered"), true);
  } catch (err) {
    toast(err.message, false);
  } finally {
    setBusy(false);
  }
}

async function shutdownServer() {
  const unsaved = Object.keys(state.dirty).length ? " Unsaved key changes will be lost." : "";
  const ok = await promptDialog({
    title: "Stop the server?",
    message: `The web UI will disconnect.${unsaved} Start it again later with ./run.sh.`,
    ok: "Stop server",
  });
  if (!ok) return;
  setBusy(true);
  try {
    await api("shutdown");
  } catch (err) {
    toast(err.message, false);
    setBusy(false);
    return;
  }
  state.stopped = true;
  state.dirty = {};
  $("toast").hidden = true;
  $("goodbye").hidden = false;
  setDaemon(false);
}

function bind() {
  $("device").addEventListener("change", onDeviceChange);
  $("reload").addEventListener("click", boot);
  $("new-preset").addEventListener("click", newPreset);
  $("save").addEventListener("click", savePreset);
  $("discard").addEventListener("click", discardChanges);
  $("apply").addEventListener("click", applyPreset);
  $("stop").addEventListener("click", stopDevice);
  $("autoload-all").addEventListener("click", autoloadAll);
  $("shutdown").addEventListener("click", shutdownServer);
  $("editor-close").addEventListener("click", closeEditor);
  $("editor-set").addEventListener("click", () => applyEditor(false));
  $("editor-clear").addEventListener("click", () => applyEditor(true));
  $("editor-symbol").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") applyEditor(false);
  });
  $("prompt-cancel").addEventListener("click", () => state.promptOk && state.promptOk(false));
  $("prompt-ok").addEventListener("click", promptAccept);
  $("prompt-input").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") promptAccept();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (!$("editor").hidden) closeEditor();
      if (!$("prompt").hidden && state.promptOk) state.promptOk(false);
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && state.device && !state.stopped) {
      api("bootstrap").then((data) => setDaemon(!!data.daemonRunning)).catch(() => {});
    }
  });
}

if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
  window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
}

window.addEventListener("beforeunload", (ev) => {
  if (Object.keys(state.dirty).length) {
    ev.preventDefault();
    ev.returnValue = "";
  }
});

bind();
boot();
