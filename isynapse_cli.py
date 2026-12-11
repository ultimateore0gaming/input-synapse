#!/usr/bin/env python3
"""Input Synapse command-line backend.

This is the only component that talks to input-remapper. It reads and writes
input-remapper presets and invokes ``input-remapper-control`` for device
enumeration, symbol names, apply and stop.

Protocol (used by the GUI, local or over SSH):

    echo '{"action": "presets", "device": "Razer Razer Orbweaver"}' \
        | python3 isynapse_cli.py

A single JSON request on stdin, a single JSON response on stdout.

For humans there are shortcut subcommands, e.g.:

    python3 isynapse_cli.py devices
    python3 isynapse_cli.py presets "Razer Razer Orbweaver"
    python3 isynapse_cli.py layout "Razer Razer Orbweaver" my-preset
    python3 isynapse_cli.py apply "Razer Razer Orbweaver" my-preset
    python3 isynapse_cli.py symbols
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from isynapse_core import ORBWEAVER_DEVICE, SLOT_BY_CODE, is_orbweaver

FALLBACK_SYMBOLS = """
Escape 1 2 3 4 5 6 7 8 9 0 minus equal BackSpace Tab q w e r t y u i o p
bracketleft bracketright Return Control_L a s d f g h j k l semicolon apostrophe
grave Shift_L backslash z x c v b n m comma period slash Shift_R Alt_L space Caps_Lock
F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Print Sys_Req Scroll_Lock Pause Insert Home
Prior Next End Begin Delete KP_0 KP_1 KP_2 KP_3 KP_4 KP_5 KP_6 KP_7 KP_8 KP_9
Up Down Left Right Control_R Alt_R Super_L Super_R Menu
KEY_ESC KEY_1 KEY_2 KEY_3 KEY_4 KEY_5 KEY_6 KEY_7 KEY_8 KEY_9 KEY_0 KEY_MINUS
KEY_EQUAL KEY_BACKSPACE KEY_TAB KEY_Q KEY_W KEY_E KEY_R KEY_T KEY_Y KEY_U KEY_I
KEY_O KEY_P KEY_LEFTBRACE KEY_RIGHTBRACE KEY_ENTER KEY_LEFTCTRL KEY_A KEY_S KEY_D
KEY_F KEY_G KEY_H KEY_J KEY_K KEY_L KEY_SEMICOLON KEY_APOSTROPHE KEY_GRAVE
KEY_LEFTSHIFT KEY_BACKSLASH KEY_Z KEY_X KEY_C KEY_V KEY_B KEY_N KEY_M KEY_COMMA
KEY_DOT KEY_SLASH KEY_RIGHTSHIFT KEY_KPASTERISK KEY_LEFTALT KEY_SPACE KEY_CAPSLOCK
KEY_F1 KEY_F2 KEY_F3 KEY_F4 KEY_F5 KEY_F6 KEY_F7 KEY_F8 KEY_F9 KEY_F10 KEY_F11
KEY_F12 KEY_UP KEY_DOWN KEY_LEFT KEY_RIGHT KEY_HOME KEY_END KEY_PAGEUP KEY_PAGEDOWN
KEY_INSERT KEY_DELETE KEY_LEFTMETA KEY_RIGHTMETA KEY_PLAYPAUSE KEY_NEXTSONG
KEY_PREVIOUSSONG KEY_MUTE KEY_VOLUMEUP KEY_VOLUMEDOWN KEY_SYSRQ KEY_SCROLLLOCK
KEY_PAUSE BTN_LEFT BTN_RIGHT BTN_MIDDLE BTN_SIDE BTN_EXTRA BTN_FORWARD BTN_BACK
BTN_TASK
""".split()


def config_dir() -> Path:
    override = os.environ.get("INPUT_SYNAPSE_CONFIG") or os.environ.get(
        "INPUT_REMAPPER_CONFIG"
    )
    if override:
        return Path(os.path.expanduser(override))
    return Path.home() / ".config" / "input-remapper-2"


def presets_root() -> Path:
    return config_dir() / "presets"


def control_prefix() -> list[str]:
    """Command prefix that can invoke input-remapper-control.

    Honors INPUT_REMAPPER_CONTROL, else uses a local binary, else falls back to
    running it on the host (useful when the web UI runs inside a distrobox).
    """
    override = os.environ.get("INPUT_REMAPPER_CONTROL")
    if override:
        return [override]
    found = shutil.which("input-remapper-control")
    if found:
        return [found]
    for wrapper in ("distrobox-host-exec", "host-spawn"):
        if shutil.which(wrapper):
            return [wrapper, "input-remapper-control"]
    if shutil.which("flatpak-spawn"):
        return ["flatpak-spawn", "--host", "input-remapper-control"]
    return ["input-remapper-control"]


def control_bin() -> str:
    return " ".join(control_prefix())


def run_control(args: list[str], timeout: int = 25) -> dict:
    cmd = [*control_prefix(), *args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {
            "ok": proc.returncode == 0,
            "code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "cmd": cmd,
        }
    except FileNotFoundError:
        return {
            "ok": False,
            "code": 127,
            "stdout": "",
            "stderr": "input-remapper-control was not found in PATH.",
            "cmd": cmd,
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "code": 124,
            "stdout": "",
            "stderr": "input-remapper-control timed out.",
            "cmd": cmd,
        }


def safe_component(name: str) -> str:
    if not name or name in (".", ".."):
        raise ValueError("invalid name")
    if "/" in name or "\\" in name or "\x00" in name:
        raise ValueError("invalid name")
    return name


def device_path(device: str) -> Path:
    safe_component(device)
    root = presets_root().resolve()
    path = (root / device).resolve()
    if path != root and root not in path.parents:
        raise ValueError("device escapes presets directory")
    return path


def preset_path(device: str, preset: str) -> Path:
    if preset.endswith(".json"):
        preset = preset[:-5]
    safe_component(preset)
    return device_path(device) / f"{preset}.json"


def read_json(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=4)
        handle.write("\n")
    os.replace(tmp, path)


def read_autoload() -> dict:
    data = read_json(config_dir() / "config.json", {})
    autoload = data.get("autoload") if isinstance(data, dict) else None
    return autoload if isinstance(autoload, dict) else {}


def write_autoload(device: str, preset: str | None) -> None:
    path = config_dir() / "config.json"
    data = read_json(path, {})
    if not isinstance(data, dict):
        data = {}
    autoload = data.get("autoload")
    if not isinstance(autoload, dict):
        autoload = {}
    if preset:
        autoload[device] = preset
    else:
        autoload.pop(device, None)
    data["autoload"] = autoload
    write_json(path, data)


def single_key_code(mapping: dict) -> int | None:
    combo = mapping.get("input_combination")
    if not isinstance(combo, list) or len(combo) != 1:
        return None
    event = combo[0]
    if not isinstance(event, dict) or event.get("type") != 1:
        return None
    code = event.get("code")
    return code if isinstance(code, int) else None


def mapping_origin_hash(mappings: list) -> str | None:
    for mapping in mappings:
        combo = mapping.get("input_combination")
        if isinstance(combo, list):
            for event in combo:
                if isinstance(event, dict) and event.get("origin_hash"):
                    return event["origin_hash"]
    return None


def has_output(mapping: dict) -> bool:
    symbol = mapping.get("output_symbol")
    if isinstance(symbol, str) and symbol.strip():
        return True
    return mapping.get("output_code") is not None


def load_preset_mappings(device: str, preset: str) -> tuple[list, bool]:
    data = read_json(preset_path(device, preset), None)
    if isinstance(data, list):
        return data, True
    return [], False


def list_devices() -> list[dict]:
    names: dict[str, bool] = {}
    root = presets_root()
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if child.is_dir():
                names[child.name] = False
    result = run_control(["--list-devices"], timeout=15)
    if result["ok"]:
        for line in result["stdout"].splitlines():
            line = line.strip()
            if line:
                names[line] = True
    autoload = read_autoload()
    return [
        {
            "name": name,
            "connected": connected,
            "hasPresets": (root / name).is_dir(),
            "autoload": autoload.get(name),
            "orbweaver": is_orbweaver(name),
        }
        for name, connected in names.items()
    ]


def preset_summary(device: str, path: Path, autoload: dict) -> dict:
    mappings = read_json(path, [])
    if not isinstance(mappings, list):
        mappings = []
    mapped = sum(1 for m in mappings if isinstance(m, dict) and has_output(m))
    try:
        modified = int(path.stat().st_mtime)
    except OSError:
        modified = 0
    return {
        "name": path.stem,
        "file": path.name,
        "mapped": mapped,
        "total": len([m for m in mappings if single_key_code(m) is not None]),
        "autoload": autoload.get(device) == path.stem,
        "modified": modified,
    }


def list_presets(device: str) -> list[dict]:
    folder = device_path(device)
    autoload = read_autoload()
    if not folder.is_dir():
        return []
    presets = [
        preset_summary(device, path, autoload)
        for path in sorted(folder.glob("*.json"))
        if path.is_file()
    ]
    presets.sort(key=lambda item: item["name"].lower())
    return presets


def origin_hash_for(device: str) -> str | None:
    folder = device_path(device)
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            mappings = read_json(path, [])
            if isinstance(mappings, list):
                found = mapping_origin_hash(mappings)
                if found:
                    return found
    return None


def default_codes_for(device: str) -> list[dict]:
    template = read_json(device_path(device) / "new preset.json", [])
    result = []
    if isinstance(template, list):
        for mapping in template:
            if single_key_code(mapping) is not None:
                result.append(mapping)
    return result


def build_layout(device: str, preset: str) -> dict:
    mappings, exists = load_preset_mappings(device, preset)
    origin = mapping_origin_hash(mappings) or origin_hash_for(device)
    by_code: dict[int, dict] = {}
    extras: list[dict] = []
    slot_codes = set(SLOT_BY_CODE)
    for mapping in mappings:
        if not isinstance(mapping, dict):
            continue
        code = single_key_code(mapping)
        if code is None:
            extras.append(mapping)
        elif code in slot_codes and code not in by_code:
            by_code[code] = mapping
        else:
            extras.append(mapping)

    if is_orbweaver(device):
        slots = []
        for slot in SLOT_BY_CODE.values():
            mapping = by_code.get(slot["code"])
            item = dict(slot)
            item["mapped"] = bool(mapping and has_output(mapping))
            item["output_symbol"] = (mapping or {}).get("output_symbol")
            item["target_uinput"] = (mapping or {}).get("target_uinput", "keyboard")
            item["mapping_type"] = (mapping or {}).get("mapping_type")
            item["has_mapping"] = mapping is not None
            slots.append(item)
        slots.sort(key=lambda item: (item["kind"] != "main", item.get("col", 0), item.get("row", 0)))
    else:
        slots = []
        seen = set()
        ordered = []
        for source in (default_codes_for(device), mappings):
            for mapping in source:
                code = single_key_code(mapping)
                if code is None or code in seen:
                    continue
                seen.add(code)
                ordered.append((code, mapping))
        for index, (code, mapping) in enumerate(ordered, start=1):
            slots.append(
                {
                    "id": f"generic_{code}",
                    "num": f"{index:02d}",
                    "code": code,
                    "default": f"code {code}",
                    "kind": "generic",
                    "row": (index - 1) // 6,
                    "col": (index - 1) % 6,
                    "mapped": has_output(mapping),
                    "output_symbol": mapping.get("output_symbol"),
                    "target_uinput": mapping.get("target_uinput", "keyboard"),
                    "mapping_type": mapping.get("mapping_type"),
                    "has_mapping": True,
                }
            )

    return {
        "device": device,
        "preset": preset,
        "exists": exists,
        "originHash": origin,
        "slots": slots,
        "extras": extras,
        "autoload": read_autoload().get(device),
    }


_SYMBOL_CACHE: list[str] | None = None


def get_symbols() -> list[str]:
    global _SYMBOL_CACHE
    if _SYMBOL_CACHE is not None:
        return _SYMBOL_CACHE
    symbols: set[str] = set(FALLBACK_SYMBOLS)
    xmodmap = read_json(config_dir() / "xmodmap.json", {})
    if isinstance(xmodmap, dict):
        symbols.update(str(key) for key in xmodmap)
    result = run_control(["--symbol-names"], timeout=30)
    if result["ok"]:
        for line in result["stdout"].splitlines():
            name = line.strip()
            if name and " " not in name:
                symbols.add(name)
    _SYMBOL_CACHE = sorted(symbols, key=lambda value: (value.lower(), value))
    return _SYMBOL_CACHE


def save_preset(device: str, preset: str, changes: dict, create: bool) -> dict:
    path = preset_path(device, preset)
    if not create and not path.exists():
        raise ValueError("preset does not exist")
    mappings = read_json(path, [])
    if not isinstance(mappings, list):
        mappings = []
    origin = mapping_origin_hash(mappings) or origin_hash_for(device)
    index_by_code: dict[int, int] = {}
    for index, mapping in enumerate(mappings):
        if not isinstance(mapping, dict):
            continue
        code = single_key_code(mapping)
        if code is not None and code not in index_by_code:
            index_by_code[code] = index

    template_by_code = {
        single_key_code(m): m
        for m in default_codes_for(device)
        if single_key_code(m) is not None
    }

    for raw_code, change in changes.items():
        try:
            code = int(raw_code)
        except (TypeError, ValueError):
            continue
        if not isinstance(change, dict):
            continue
        existing_index = index_by_code.get(code)
        if existing_index is not None:
            mapping = mappings[existing_index]
        else:
            template = template_by_code.get(code)
            combo = (
                json.loads(json.dumps(template["input_combination"]))
                if template and template.get("input_combination")
                else [{"type": 1, "code": code}]
            )
            for event in combo:
                if isinstance(event, dict):
                    event.pop("analog_threshold", None)
                    if origin and not event.get("origin_hash"):
                        event["origin_hash"] = origin
            mapping = {"input_combination": combo, "target_uinput": "keyboard"}
            mappings.append(mapping)
            index_by_code[code] = len(mappings) - 1

        target = (change.get("target_uinput") or "keyboard").strip()
        symbol = change.get("output_symbol")
        if isinstance(symbol, str):
            symbol = symbol.strip()
        mapping["target_uinput"] = target
        if not symbol:
            mapping.pop("output_symbol", None)
            mapping.pop("mapping_type", None)
        else:
            mapping["output_symbol"] = symbol
            mapping["mapping_type"] = "key_macro"

    write_json(path, mappings)
    return {"ok": True, "path": str(path), "count": len(mappings)}


def duplicate_preset(device: str, old: str, new: str, move: bool = False) -> dict:
    source = preset_path(device, old)
    target = preset_path(device, new)
    if not source.exists():
        raise ValueError("source preset does not exist")
    if target.exists():
        raise ValueError("target preset already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    if move:
        source.unlink()
        if read_autoload().get(device) == old:
            write_autoload(device, new)
    return {"ok": True, "preset": new}


def delete_preset(device: str, preset: str) -> dict:
    path = preset_path(device, preset)
    if not path.exists():
        raise ValueError("preset does not exist")
    path.unlink()
    if read_autoload().get(device) == preset:
        write_autoload(device, None)
    return {"ok": True}


def daemon_running() -> bool:
    try:
        return (
            subprocess.run(
                ["pgrep", "-f", "input-remapper-service"],
                capture_output=True,
                text=True,
            ).returncode
            == 0
        )
    except FileNotFoundError:
        return False


def status_payload() -> dict:
    return {
        "ok": True,
        "daemonRunning": daemon_running(),
        "control": control_bin(),
        "configDir": str(config_dir()),
    }


def bootstrap_payload() -> dict:
    return {
        "ok": True,
        "devices": list_devices(),
        "daemonRunning": daemon_running(),
        "control": control_bin(),
        "configDir": str(config_dir()),
        "defaultDevice": ORBWEAVER_DEVICE,
    }


def handle(request: dict) -> dict:
    action = request.get("action")
    if action == "bootstrap":
        return bootstrap_payload()
    if action == "devices":
        return {"ok": True, "devices": list_devices()}
    if action == "presets":
        device = str(request.get("device", ""))
        return {"ok": True, "device": device, "presets": list_presets(device),
                "autoload": read_autoload().get(device)}
    if action == "layout":
        device = str(request.get("device", ORBWEAVER_DEVICE))
        preset = str(request.get("preset", "new preset"))
        return {"ok": True, **build_layout(device, preset)}
    if action == "symbols":
        return {"ok": True, "symbols": get_symbols()}
    if action == "save":
        return save_preset(
            str(request.get("device", "")),
            str(request.get("preset", "")),
            request.get("changes") or {},
            bool(request.get("create")),
        )
    if action == "delete":
        return delete_preset(str(request.get("device", "")), str(request.get("preset", "")))
    if action == "duplicate":
        return duplicate_preset(
            str(request.get("device", "")),
            str(request.get("from", "")),
            str(request.get("to", "")),
        )
    if action == "rename":
        return duplicate_preset(
            str(request.get("device", "")),
            str(request.get("from", "")),
            str(request.get("to", "")),
            move=True,
        )
    if action == "autoload":
        device = str(request.get("device", ""))
        preset = request.get("preset")
        write_autoload(device, str(preset) if preset else None)
        return {"ok": True, "autoload": preset}
    if action == "apply":
        return run_control(
            [
                "--command",
                "start",
                "--device",
                str(request.get("device", "")),
                "--preset",
                str(request.get("preset", "")),
            ]
        )
    if action == "stop":
        return run_control(["--command", "stop", "--device", str(request.get("device", ""))])
    if action == "stop-all":
        return run_control(["--command", "stop-all"])
    if action == "autoload-all":
        device = request.get("device")
        args = ["--command", "autoload"]
        if device:
            args += ["--device", str(device)]
        return run_control(args)
    if action == "status":
        return status_payload()
    return {"ok": False, "error": f"unknown action: {action}"}


def human_main(argv: list[str]) -> int:
    command = argv[0]
    args = argv[1:]
    request: dict = {"action": command}
    if command == "presets":
        request["device"] = args[0] if args else ORBWEAVER_DEVICE
    elif command == "layout":
        request["device"] = args[0] if args else ORBWEAVER_DEVICE
        request["preset"] = args[1] if len(args) > 1 else "new preset"
    elif command == "apply":
        request["device"] = args[0] if args else ORBWEAVER_DEVICE
        request["preset"] = args[1] if len(args) > 1 else ""
    elif command == "stop":
        request["device"] = args[0] if args else ORBWEAVER_DEVICE
    elif command == "autoload":
        request["device"] = args[0] if args else ORBWEAVER_DEVICE
        request["preset"] = None if len(args) < 2 or args[1] in ("--none", "-n") else args[1]
    elif command in ("bootstrap", "devices", "symbols", "status"):
        pass
    else:
        print(json.dumps({"ok": False, "error": f"unknown command: {command}"}))
        return 2
    try:
        result = handle(request)
    except Exception as exc:  # noqa: BLE001
        result = {"ok": False, "error": str(exc)}
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


def main() -> int:
    argv = sys.argv[1:]
    if argv and not argv[0].startswith("-"):
        return human_main(argv)
    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps({"ok": False, "error": "empty request"}))
        return 2
    try:
        request = json.loads(raw)
        if not isinstance(request, dict):
            raise ValueError("request must be a JSON object")
    except (json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": f"invalid request: {exc}"}))
        return 2
    try:
        result = handle(request)
    except Exception as exc:  # noqa: BLE001
        result = {"ok": False, "error": str(exc)}
    print(json.dumps(result))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
