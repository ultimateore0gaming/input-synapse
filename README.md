# Input Synapse

A local web UI for the **Razer Orbweaver**, built on top of
[input-remapper](https://github.com/sezanzeb/input-remapper).

Synapse-style visual of the Orbweaver's 20 keys plus thumb module, with every
mapped key shaded green and showing its mapped value. Click a key to remap it,
then save straight into input-remapper's own preset storage and apply it. The
UI runs in your PC browser and on your phone over the local network.

No Docker, no installed service, no auto-start. Start it when you want it,
stop it with `Ctrl+C`.

## Why this exists

input-remapper is excellent at what it does, but configuring it normally means
working through a Linux desktop dialog or editing preset JSON by hand. There
was no quick, Synapse-style way to see the Orbweaver's physical layout, read
every mapped key at a glance, and change one from whatever device is nearby.

Input Synapse is deliberately small: a local Python server that reuses
input-remapper's own presets and control CLI, plus a responsive web UI. No
account, cloud sync, telemetry, database, or background daemon. It is for
people who already run input-remapper on Linux and want a fast visual editor
for the Orbweaver — including from a phone on the same LAN.

This is an unofficial project and is not affiliated with Razer or
input-remapper.

![Input Synapse web UI](assets/screenshot.png)

## What it does

- **Visual Orbweaver layout** — keys 01–20 in their physical rows, plus the
  8-way thumb pad and the two thumb buttons.
- **Mapped keys are green** and labelled with their output symbol. Unmapped
  keys stay dark and show the key's default label. Every key shows its
  physical number and input code.
- **Click a key to remap it.** Enter a key name, character or macro, pick the
  target (keyboard / mouse / gamepad), and stage the change.
- **Save writes a real input-remapper preset** to
  `~/.config/input-remapper-2/presets/<device>/<preset>.json` in the exact
  format input-remapper reads.
- **Load / create / delete presets** for the Orbweaver, and toggle **Autoload**
  into input-remapper's `config.json`.
- **Apply / Stop** call `input-remapper-control`.
- **Works on your phone** — responsive layout, add-to-home-screen shortcut.
- **Reads from input-remapper itself** — the device list comes from
  `input-remapper-control --list-devices` (with a built-in fallback).
- Advanced / multi-input mappings already in a preset are **left untouched**.

## Requirements

- Linux with **input-remapper 2.x** installed and its daemon running.
- **Python 3** with only the standard library — no pip packages.
- `input-remapper-control` available in `PATH` (normally
  `/usr/bin/input-remapper-control`).
- A modern browser; a phone on the same network is optional.
- A Razer Orbweaver for the visual keypad. Other input-remapper devices appear
  in the device list, but the layout is Orbweaver-specific.

Nothing is installed system-wide: no root, Docker, GTK/PyGObject, or background
service is required.

## Quick start

```bash
./run.sh
```

or, without the launcher:

```bash
python3 webapp/isynapse_web.py
```

It prints something like:

```
Input Synapse web UI
  local:   http://127.0.0.1:8737/
  network: http://192.168.1.50:8737/
  config:  /home/you/.config/input-remapper-2
  control: /usr/bin/input-remapper-control
  press Ctrl+C to stop
```

Open the **local** URL on the PC and the **network** URL on your phone (same
Wi-Fi). Stop the server with `Ctrl+C`, or press **Quit** in the top bar to stop
it from the browser (handy when you launched it without leaving a terminal
open). Quit asks for confirmation first.

### Options

| Option | Default | Purpose |
| --- | --- | --- |
| `--host` | `0.0.0.0` | Bind address. Use `127.0.0.1` to disable phone access. |
| `--port` | `8737` | HTTP port. |
| `--config` | `~/.config/input-remapper-2` | Alternate input-remapper config dir. |

**Security:** the default bind is `0.0.0.0`, so anyone on your LAN can open the
UI and edit presets while the server is running. Bind `127.0.0.1` if you only
need it on this PC, and press **Quit** when you are done.

## Phone / PWA

Open the printed network URL on the phone and use *Add to Home Screen*. The
app is a PWA, but browsers only register service workers on HTTPS or
`localhost`; over plain LAN HTTP the UI still works, it just is not cached
offline. Same command starts both the PC and phone experience — no separate
phone app.

## Control binary

Input Synapse runs on the same machine as input-remapper and calls
`input-remapper-control` from `PATH` (normally
`/usr/bin/input-remapper-control`). If your install places it somewhere else:

```bash
INPUT_REMAPPER_CONTROL=/usr/bin/input-remapper-control ./run.sh
```

## Typical workflow

1. Pick **Razer Razer Orbweaver** in the device dropdown.
2. Pick a preset in the sidebar (or create a new one with **+ New**).
3. Click a key, type its output (e.g. `KEY_SPACE`, `e`, `Escape`, or a macro
   such as `key(a).key(b)`), choose a target, and press **Set mapping**.
4. Press **Save** (the dirty bar appears when you have unsaved keys).
5. Press **Apply to device** to push it through `input-remapper-control`.
6. Turn on the ★ **Autoload** marker if you want that preset loaded
   automatically when the Orbweaver connects.

## Architecture

```
webapp/isynapse_web.py   dependency-free HTTP server:
                         serves static files + POST /api
webapp/static/           index.html, app.js, styles.css,
                         manifest.webmanifest, sw.js, icons
isynapse_cli.py          headless backend: the only part that reads/writes
                         presets and calls input-remapper-control
isynapse_core.py         Orbweaver slot layout + symbol formatting helpers
```

Every UI action is one JSON request:

```json
{"action": "save", "device": "Razer Razer Orbweaver", "preset": "my-preset", "changes": {"2": {"output_symbol": "KEY_ENTER", "target_uinput": "keyboard"}}}
```

Responses are JSON with an `ok` field. Actions: `bootstrap`, `devices`,
`presets`, `layout`, `symbols`, `save`, `delete`, `duplicate`, `rename`,
`autoload`, `apply`, `stop`, `stop-all`, `autoload-all`, `status`, `shutdown`
(stops the web server itself; the **Quit** button).

## Command-line equivalents

Input Synapse does the same thing you already do by hand:

```bash
input-remapper-control --command start --device "Razer Razer Orbweaver" --preset "my-preset"
input-remapper-control --command stop  --device "Razer Razer Orbweaver"
input-remapper-control --command autoload --device "Razer Razer Orbweaver"
input-remapper-control --list-devices
```

The backend can also be used from a shell directly:

```bash
python3 isynapse_cli.py presets "Razer Razer Orbweaver"
python3 isynapse_cli.py layout  "Razer Razer Orbweaver" "my-preset"
python3 isynapse_cli.py apply   "Razer Razer Orbweaver" "my-preset"
python3 isynapse_cli.py stop    "Razer Razer Orbweaver"
echo '{"action":"bootstrap"}' | python3 isynapse_cli.py
```

## Configuration

| Variable | Purpose |
| --- | --- |
| `INPUT_REMAPPER_CONTROL` | Path to `input-remapper-control` if it is not in `PATH`. |
| `INPUT_SYNAPSE_CONFIG` / `INPUT_REMAPPER_CONFIG` | Override the input-remapper config dir (default `~/.config/input-remapper-2`). |
| `ISYN_DEBUG=1` | Print backend/debug messages to stderr. |

## Notes on the Orbweaver layout

`isynapse_core.py` assumes the standard Orbweaver default key codes:

```
row 1: 01 02 03 04 05     Esc  1  2  3  4
row 2: 06 07 08 09 10     Tab  Q  W  E  R
row 3: 11 12 13 14 15     Caps A  S  D  F
row 4: 16 17 18 19 20     Shift Z  X  C  V
thumb: pad up/left/right/down + 2 buttons (Alt / Space)
```

If your unit reports different default codes, edit the slot table at the top of
`isynapse_core.py` — everything else is driven by the preset file.

## How this was built (vibe-coded disclosure)

This project was built iteratively with heavy AI assistance — the "vibe coded"
approach. It was driven by real use on an Orbweaver, but it has not been through
formal architecture review, a security audit, or a comprehensive automated test
suite.

- **Tested:** preset create/save/delete, autoload, layout rendering, the JSON
  API, tokenless local operation, server shutdown, responsive phone layout, and
  the PWA assets.
- **Not exhaustively tested:** every input-remapper version and device pairing,
  every macro/multi-input preset shape, long-running use, or real Apply/Stop
  behavior across different hardware.
- **Expect rough edges:** naming, error messages, and some code paths may be
  inconsistent or unidiomatic.

Please back up presets before relying on it, review the code before running it
somewhere important, and keep it on a trusted network. Issues and pull requests
are welcome. There is no warranty; use it at your own risk.

## License

MIT — see [LICENSE](LICENSE).

## Files

```
run.sh               starts the local web UI
webapp/isynapse_web.py  web server (static + JSON API)
webapp/static/       frontend (HTML/CSS/JS + PWA assets)
isynapse_cli.py      headless JSON backend (input-remapper bridge)
isynapse_core.py     Orbweaver slot layout + symbol formatting
assets/icon.svg      icon artwork
install-desktop.sh   optional app-menu shortcut
```
