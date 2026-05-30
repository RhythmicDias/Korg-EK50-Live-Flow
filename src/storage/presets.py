from __future__ import annotations

"""
Korg EK50 Live Flow — Local Preset Save / Load
===================================
Saves and loads slider + sound values to/from a JSON file chosen by the user.

Preset format (version 1):
{
  "korg_ek50_live_flow_version": 1,
  "volume":         100,
  "brightness":     64,
  "resonance":      64,
  "effect_send_1":  40,
  "effect_send_2":  0,
  "bank_msb":       0,
  "bank_lsb":       0,
  "program":        1,    # 1-based (as displayed in the UI)
  "channel":        0     # 0-based MIDI channel
}
"""

import json

PRESET_VERSION = 1

# All keys stored in a preset (used for forward/backward compatibility)
_PRESET_KEYS = [
    "volume", "brightness", "resonance",
    "effect_send_1", "effect_send_2",
    "bank_msb", "bank_lsb", "program", "channel",
]


def default_preset() -> dict:
    """Return the factory-default preset values."""
    return {
        "korg_ek50_live_flow_version": PRESET_VERSION,
        "volume":         100,
        "brightness":     64,
        "resonance":      64,
        "effect_send_1":  40,
        "effect_send_2":  0,
        "bank_msb":       0,
        "bank_lsb":       0,
        "program":        1,    # 1-based for display
        "channel":        0,    # 0-based MIDI channel
    }


def save_preset(path: str, data: dict) -> None:
    """Write a preset dict to a JSON file at `path`."""
    out_channels = {}
    for ch, state in data.items():
        if isinstance(ch, int):
            out_channels[str(ch + 1)] = state
        elif isinstance(ch, str) and ch.isdigit():
            out_channels[str(int(ch) + 1)] = state
            
    payload = {"korg_ek50_live_flow_version": 3, "channels": out_channels}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def load_preset(path: str) -> dict:
    """
    Load and return a preset dict from a JSON file.
    Returns a dictionary with 0-based integer keys for the channels.
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    version = data.get("korg_ek50_live_flow_version", data.get("ekflow_version", 1))
    out = {}

    if version == 3:
        # Version 3 uses 1-based string keys (e.g., "1", "2")
        for ch_str, state in data.get("channels", {}).items():
            try:
                ch = int(ch_str) - 1
                if 0 <= ch <= 15:
                    out[ch] = state
            except ValueError:
                pass
        return out
        
    if version == 2:
        # Version 2 uses 0-based string keys (e.g., "0", "1")
        for ch_str, state in data.get("channels", {}).items():
            try:
                ch = int(ch_str)
                if 0 <= ch <= 15:
                    out[ch] = state
            except ValueError:
                pass
        return out

    # Legacy Version 1 fallback
    defaults = default_preset()
    for key in _PRESET_KEYS:
        if key not in data:
            data[key] = defaults[key]
            
    try:
        ch = int(data.get("channel", 0))
        out[ch] = data
    except ValueError:
        out[0] = data
        
    return out
