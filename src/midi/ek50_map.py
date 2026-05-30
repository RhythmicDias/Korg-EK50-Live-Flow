from __future__ import annotations

"""
EKFlow — EK-50 Specific Mappings
==================================
Constants and helpers derived from confirmed EK-50 / XG documentation.
Anything experimental is clearly labelled.
"""

# ---------------------------------------------------------------------------
# Port auto-detection
# ---------------------------------------------------------------------------

# Substrings that identify EK-50 ports (case-insensitive).
# Confirmed port names observed on macOS: "EK-50 KEYBOARD" / "EK-50 SOUND"
_EK50_INPUT_HINTS  = ["EK-50 KEYBOARD", "EK-50"]
_EK50_OUTPUT_HINTS = ["EK-50 SOUND",    "EK-50"]


def auto_detect_ports(
    inputs: list[str],
    outputs: list[str],
) -> tuple[str | None, str | None]:
    """
    Scan port lists and return the best EK-50 match for each direction.
    Returns (input_name, output_name); either may be None if not found.
    """
    def _best(names: list[str], hints: list[str]) -> str | None:
        for hint in hints:
            for name in names:
                if hint.upper() in name.upper():
                    return name
        return None

    return _best(inputs, _EK50_INPUT_HINTS), _best(outputs, _EK50_OUTPUT_HINTS)


# ---------------------------------------------------------------------------
# XG Bank MSB names
# (Standard Yamaha XG spec — confirmed present in EK-50 screenshots)
# ---------------------------------------------------------------------------

XG_BANK_MSB_NAMES: dict[int, str] = {
    0:   "GM",
    8:   "S.Art",
    16:  "S.Art2",
    24:  "MegaVoice",
    32:  "S.Art Pf",
    40:  "S.Art Gtr",
    48:  "S.Art Bass",
    64:  "VH",
    80:  "XG Perc",
    96:  "SFX",
    120: "GM Drum",
    121: "Standard",
    126: "GM Mono",
    127: "Drums Alt",
}


def format_channel_state(
    channel: int,
    bank_msb: int,
    bank_lsb: int,
    program: int,
    volume: int | None = None,
    reverb: int | None = None,
    chorus: int | None = None,
    sound_name: str | None = None,
) -> str:
    """
    Return a short human-readable string for one MIDI channel's current state.
    channel is 0-based; program is 0-based.
    """
    bank_name = XG_BANK_MSB_NAMES.get(bank_msb, f"B{bank_msb}")
    
    ch_label = f"Ch {channel + 1:>2}"
    if channel == 0:
        ch_label = "UPPER1"
    elif channel == 1:
        ch_label = "UPPER2"
    elif channel == 2:
        ch_label = "UPPER3"
    elif channel == 3:
        ch_label = "LOWER "
    
    if sound_name:
        base = f"{ch_label:<6}   {bank_name}/{bank_lsb:<3}   Prog {program + 1:<3}   {sound_name:<16}"
    else:
        base = f"{ch_label:<6}   {bank_name}/{bank_lsb:<3}   Prog {program + 1:<3}"
    
    extras = []
    if volume is not None:
        extras.append(f"Vol {volume}")
    if reverb is not None:
        extras.append(f"Rev {reverb}")
    if chorus is not None:
        extras.append(f"Cho {chorus}")
        
    if extras:
        return f"{base}   [{', '.join(extras)}]"
    return base


# ---------------------------------------------------------------------------
# USB filename validation
# EK-50 uses FAT32; safe to assume DOS 8.3 constraints.
# ---------------------------------------------------------------------------

_VALID_STEM_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


def validate_usb_filename(filename: str) -> list[str]:
    """
    Check a filename for EK-50 USB compatibility.
    Returns a (possibly empty) list of warning strings.
    """
    warnings: list[str] = []
    upper = filename.upper()
    stem, _, _ = upper.rpartition(".")

    if " " in filename:
        warnings.append("contains spaces")

    invalid = sorted({c for c in stem if c not in _VALID_STEM_CHARS})
    if invalid:
        warnings.append(f"contains unsupported characters: {', '.join(invalid)}")

    if len(stem) > 8:
        warnings.append(f"name is {len(stem)} chars long (max 8 before extension)")

    return warnings


# ---------------------------------------------------------------------------
# SysEx identity reply parser
# ---------------------------------------------------------------------------

# Manufacturer IDs from the MIDI spec (single-byte)
_MANUFACTURER_IDS: dict[tuple, str] = {
    (0x42,): "Korg",
    (0x43,): "Yamaha",
    (0x41,): "Roland",
}


def parse_sysex_identity(data: tuple | list) -> dict:
    """
    Parse a Universal SysEx Identity Reply:
      F0 7E <device_id> 06 02 <manuf> <family_lsb> <family_msb>
             <member_lsb> <member_msb> <ver1> <ver2> <ver3> <ver4> F7

    Returns a dict with keys: manufacturer, family, member, version, raw.
    If unrecognised, returns {"raw": data}.
    """
    data = list(data)

    # Minimum meaningful length: 7E dev 06 02 manuf(1) + 4 bytes
    if len(data) < 6:
        return {"raw": data}

    if data[0] != 0x7E or data[2] != 0x06 or data[3] != 0x02:
        return {"raw": data}

    # Manufacturer ID (1 or 3 bytes)
    if data[4] == 0x00 and len(data) >= 7:
        manuf_id = (0x00, data[5], data[6])
        rest = data[7:]
    else:
        manuf_id = (data[4],)
        rest = data[5:]

    manuf_name = _MANUFACTURER_IDS.get(manuf_id, f"ID {list(manuf_id)}")

    result: dict = {"manufacturer": manuf_name, "raw": data}

    if len(rest) >= 8:
        family  = rest[0] | (rest[1] << 7)
        member  = rest[2] | (rest[3] << 7)
        version = f"{rest[4]}.{rest[5]}.{rest[6]}.{rest[7]}"
        result.update({"family": family, "member": member, "version": version})

    return result
