from __future__ import annotations

"""
EKFlow — MIDI Message Builders
================================
Helper functions that return mido.Message objects (or lists of them)
for confirmed EK-50 MIDI operations.

All SysEx messages are taken from the MIDI implementation guide and the
standard Universal MIDI / Yamaha XG / Roland GS specifications.
"""

import mido


# ---------------------------------------------------------------------------
# Universal SysEx
# ---------------------------------------------------------------------------

def device_inquiry() -> mido.Message:
    """
    Universal SysEx Identity Request.
    Byte sequence: F0 7E 7F 06 01 F7
    The EK-50 may (or may not) respond — treat the response as experimental
    until confirmed on the real keyboard.
    """
    return mido.Message("sysex", data=[0x7E, 0x7F, 0x06, 0x01])


def master_volume(level: int) -> mido.Message:
    """
    Universal SysEx Master Volume (0–16383; pass 0–127 for simple use).
    Byte sequence: F0 7F 7F 04 01 ll mm F7
    """
    level = max(0, min(16383, level))
    ll = level & 0x7F
    mm = (level >> 7) & 0x7F
    return mido.Message("sysex", data=[0x7F, 0x7F, 0x04, 0x01, ll, mm])


# ---------------------------------------------------------------------------
# Mode reset messages (confirmed in AGENT.md)
# ---------------------------------------------------------------------------

def gm_on() -> mido.Message:
    """GM On — F0 7E 7F 09 01 F7"""
    return mido.Message("sysex", data=[0x7E, 0x7F, 0x09, 0x01])


def xg_on() -> mido.Message:
    """
    Yamaha XG On — F0 43 10 4C 00 00 7E 00 F7
    Resets the EK-50 to XG default state.
    """
    return mido.Message("sysex", data=[0x43, 0x10, 0x4C, 0x00, 0x00, 0x7E, 0x00])


def gs_reset() -> mido.Message:
    """Roland GS Reset — F0 41 10 42 12 40 00 7F 00 41 F7"""
    return mido.Message("sysex", data=[0x41, 0x10, 0x42, 0x12, 0x40, 0x00, 0x7F, 0x00, 0x41])


# ---------------------------------------------------------------------------
# Channel messages
# ---------------------------------------------------------------------------

def bank_and_program(
    channel: int,
    bank_msb: int,
    bank_lsb: int,
    program: int,
) -> list[mido.Message]:
    """
    Return [Bank Select MSB (CC 0), Bank Select LSB (CC 32), Program Change]
    in the correct order required by the MIDI spec.

    Parameters
    ----------
    channel  : 0-based MIDI channel (0–15)
    bank_msb : CC 0 value (0–127)
    bank_lsb : CC 32 value (0–127)
    program  : 0-based program number (0–127)
    """
    return [
        mido.Message("control_change", channel=channel, control=0,  value=bank_msb),
        mido.Message("control_change", channel=channel, control=32, value=bank_lsb),
        mido.Message("program_change", channel=channel, program=program),
    ]
