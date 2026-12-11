"""Shared layout and label helpers for Input Synapse."""

from __future__ import annotations

ORBWEAVER_DEVICE = "Razer Razer Orbweaver"

ORBWEAVER_SLOTS = [
    {"id": "k01", "num": "01", "code": 41, "default": "Esc", "kind": "main", "row": 0, "col": 0},
    {"id": "k02", "num": "02", "code": 2, "default": "1", "kind": "main", "row": 0, "col": 1},
    {"id": "k03", "num": "03", "code": 3, "default": "2", "kind": "main", "row": 0, "col": 2},
    {"id": "k04", "num": "04", "code": 4, "default": "3", "kind": "main", "row": 0, "col": 3},
    {"id": "k05", "num": "05", "code": 5, "default": "4", "kind": "main", "row": 0, "col": 4},
    {"id": "k06", "num": "06", "code": 15, "default": "Tab", "kind": "main", "row": 1, "col": 0},
    {"id": "k07", "num": "07", "code": 16, "default": "Q", "kind": "main", "row": 1, "col": 1},
    {"id": "k08", "num": "08", "code": 17, "default": "W", "kind": "main", "row": 1, "col": 2},
    {"id": "k09", "num": "09", "code": 18, "default": "E", "kind": "main", "row": 1, "col": 3},
    {"id": "k10", "num": "10", "code": 19, "default": "R", "kind": "main", "row": 1, "col": 4},
    {"id": "k11", "num": "11", "code": 58, "default": "Caps", "kind": "main", "row": 2, "col": 0},
    {"id": "k12", "num": "12", "code": 30, "default": "A", "kind": "main", "row": 2, "col": 1},
    {"id": "k13", "num": "13", "code": 31, "default": "S", "kind": "main", "row": 2, "col": 2},
    {"id": "k14", "num": "14", "code": 32, "default": "D", "kind": "main", "row": 2, "col": 3},
    {"id": "k15", "num": "15", "code": 33, "default": "F", "kind": "main", "row": 2, "col": 4},
    {"id": "k16", "num": "16", "code": 42, "default": "Shift", "kind": "main", "row": 3, "col": 0},
    {"id": "k17", "num": "17", "code": 44, "default": "Z", "kind": "main", "row": 3, "col": 1},
    {"id": "k18", "num": "18", "code": 45, "default": "X", "kind": "main", "row": 3, "col": 2},
    {"id": "k19", "num": "19", "code": 46, "default": "C", "kind": "main", "row": 3, "col": 3},
    {"id": "k20", "num": "20", "code": 47, "default": "V", "kind": "main", "row": 3, "col": 4},
    {"id": "t_up", "num": "", "code": 103, "default": "Pad Up", "kind": "pad", "pos": "up"},
    {"id": "t_left", "num": "", "code": 105, "default": "Pad Left", "kind": "pad", "pos": "left"},
    {"id": "t_right", "num": "", "code": 106, "default": "Pad Right", "kind": "pad", "pos": "right"},
    {"id": "t_down", "num": "", "code": 108, "default": "Pad Down", "kind": "pad", "pos": "down"},
    {"id": "t_btn1", "num": "", "code": 56, "default": "Thumb 1 (Alt)", "kind": "thumb", "pos": "btn1"},
    {"id": "t_btn2", "num": "", "code": 57, "default": "Thumb 2 (Space)", "kind": "thumb", "pos": "btn2"},
]

SLOT_BY_CODE = {slot["code"]: slot for slot in ORBWEAVER_SLOTS}

SYMBOL_LABELS = {
    " ": "Space",
    "KEY_SPACE": "Space",
    "space": "Space",
    "Escape": "Esc",
    "KEY_ESC": "Esc",
    "Tab": "Tab",
    "KEY_TAB": "Tab",
    "Return": "Enter",
    "KEY_ENTER": "Enter",
    "BackSpace": "Backspace",
    "KEY_BACKSPACE": "Backspace",
    "Shift_L": "Shift",
    "KEY_LEFTSHIFT": "Shift",
    "Shift_R": "R Shift",
    "KEY_RIGHTSHIFT": "R Shift",
    "Control_L": "Ctrl",
    "KEY_LEFTCTRL": "Ctrl",
    "Control_R": "R Ctrl",
    "KEY_RIGHTCTRL": "R Ctrl",
    "Alt_L": "Alt",
    "KEY_LEFTALT": "Alt",
    "Alt_R": "R Alt",
    "KEY_RIGHTALT": "R Alt",
    "Caps_Lock": "Caps",
    "KEY_CAPSLOCK": "Caps",
    "Super_L": "Super",
    "KEY_LEFTMETA": "Super",
    "Up": "↑",
    "Down": "↓",
    "Left": "←",
    "Right": "→",
    "KEY_UP": "↑",
    "KEY_DOWN": "↓",
    "KEY_LEFT": "←",
    "KEY_RIGHT": "→",
    "BTN_LEFT": "LMB",
    "BTN_RIGHT": "RMB",
    "BTN_MIDDLE": "MMB",
    "BTN_SIDE": "Mouse 4",
    "BTN_EXTRA": "Mouse 5",
    "BTN_FORWARD": "Mouse Fwd",
    "BTN_BACK": "Mouse Back",
}


def is_orbweaver(device: str) -> bool:
    return "orbweaver" in (device or "").lower()


def is_macro(symbol: str) -> bool:
    return "(" in str(symbol) or ")" in str(symbol)


def format_symbol(raw) -> str:
    if raw is None:
        return "—"
    symbol = str(raw)
    if symbol == "":
        return "—"
    if is_macro(symbol):
        return symbol if len(symbol) <= 16 else symbol[:15] + "…"
    if symbol in SYMBOL_LABELS:
        return SYMBOL_LABELS[symbol]
    if symbol.startswith("KEY_") and symbol[4:].replace("_", "").isalnum():
        trimmed = symbol[4:]
        if len(trimmed) == 1:
            return trimmed
        return trimmed.lower().replace("_", " ").title()
    if len(symbol) == 1 and symbol.isalpha() and symbol.islower():
        return symbol.upper()
    return symbol


def raw_symbol(raw) -> str:
    if raw is None:
        return ""
    value = str(raw).replace(" ", "␣")
    return value if len(value) <= 18 else value[:17] + "…"
