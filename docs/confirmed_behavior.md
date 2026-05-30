# EKFlow — Confirmed EK-50 Behavior Notes

This file records what has been **verified on the real keyboard** versus
what is documented-only or still experimental.  
Last updated: 2026-05-27 (firmware 2.10.0.0, tested on macOS).

---

## Device Identity

| Field | Value |
|---|---|
| Manufacturer | Korg |
| SysEx ID | `F0 7E 00 06 02 42 4C 01 05 …` |
| Manufacturer byte | `0x42` |
| Family | `0x4C01` |
| Firmware version | `2.10.0.0` |

The Universal SysEx Identity Request (`F0 7E 7F 06 01 F7`) **does** receive a reply from the EK-50. Parsing confirmed.

---

## Port Names (macOS)

| Direction | Port name |
|---|---|
| Input (from keyboard) | `EK-50 KEYBOARD` |
| Output (to keyboard) | `EK-50 SOUND` |

Auto-detection via substring match is reliable.

---

## Confirmed Channel Messages

| Feature | CC / Message | Notes |
|---|---|---|
| Note On / Off | MIDI standard | Confirmed |
| Program Change | `program_change` | 0-based internally; display 1-based |
| Bank Select MSB | CC 0 | Must precede Program Change |
| Bank Select LSB | CC 32 | Must precede Program Change |
| Volume | CC 7 | Sent per channel in Set List dump |
| Expression | CC 11 | Standard |
| Pan | CC 10 | Standard |
| Hold Pedal | CC 64 | Standard |
| Soft Pedal | CC 67 | Standard |
| Effect Send (Reverb) | CC 91 | Sent per channel in Set List dump |
| Effect Send (Chorus) | CC 93 | Sent per channel in Set List dump |
| Resonance | CC 71 | Confirmed |
| Release Time | CC 72 | Confirmed |
| Attack Time | CC 73 | Confirmed |
| Brightness / Cutoff | CC 74 | Confirmed |
| Decay Time | CC 75 | Confirmed |
| Vibrato Rate | CC 76 | Confirmed |
| Vibrato Depth | CC 77 | Confirmed |
| Vibrato Delay | CC 78 | Confirmed |

---

## Set List (User Bank) State Dump — Observed Behaviour

When the user selects a patch from the **Set List** (user bank) on the keyboard, the EK-50 sends a structured dump across all active MIDI channels. This is NOT sent on USB connect — it is triggered by the patch selection itself.

### Observed dump sequence (for one patch):

1. **Volume messages** (CC 7) for active channels
2. **Intermediate bank+program** for some channels (transitional state)
3. **Volume messages again** (CC 7 repeated for some channels)
4. **Final Bank MSB / Bank LSB / Program Change triplets** for all active channels
5. **Effect Send Reverb** (CC 91) per channel
6. **Effect Send Chorus** (CC 93) per channel
7. **Further bank+program triplets** for remaining channels

> **Important:** Some channels (e.g., Ch 1) receive Bank+Program 2–3 times.  
> Always use the **last** received triplet as the settled state.  
> EKFlow does this correctly by overwriting `_channel_states` on each Program Change.

### Only active channels are reported

Channels with no part assigned in the current patch are **not included** in the dump.  
In testing, Ch 5–8 were absent for a 4-part + rhythm patch. This is expected.

---

## Confirmed XG Bank MSB Values (observed on EK-50)

| Bank MSB | Name | Notes |
|---|---|---|
| 0 | GM | General MIDI |
| 32 | S.Art Pf | Confirmed live — Ch 1 lead piano part |
| 120 | GM Drum | Confirmed live — Ch 10/11 rhythm parts |
| 121 | Standard (GM2) | Confirmed live — majority of parts |

> Bank MSB=33 appeared as an **intermediate/transitional** state for Ch 1 before being overridden by MSB=32.  
> It may be a Korg-specific intermediate voice category. Not yet mapped.

---

## USB File Workflow (confirmed from user manual)

- Create `EK-50/` at the root of a USB flash drive.
- Create `EK-50/STYLE/` and `EK-50/PROGRAM/` inside it.
- Place `.STY` files in `EK-50/STYLE/`.
- Place `.PCG` files in `EK-50/PROGRAM/`.
- Use the EK-50's MEDIA function to load files.
- User styles: slot 901 onward.
- User programs: slot 001 onward.
- FAT32 filesystem assumed — use 8.3-compatible filenames (no spaces, no special chars).

---

## Program Change is Temporary

Sending Bank Select + Program Change via MIDI **plays the sound immediately** but does **not** write it to user bank memory. The keyboard reverts to the previously saved state when the bank is changed. Permanent user program storage requires the USB workflow (`.PCG` files via MEDIA).

---

## Experimental — Not Yet Verified

Do not implement until confirmed on real hardware:

- Style change via MIDI (exact bank numbers for style selection not yet mapped)
- Full user style read/write over MIDI
- Full user program read/write over MIDI
- Complete dump/restore of keyboard memory
- NRPN/RPN parameter editing (specific addresses not yet confirmed)
- Direct internal memory write beyond documented USB workflow

---

## Testing Log

| Date | Feature | Result | Notes |
|---|---|---|---|
| 2026-05-27 | Port auto-detect | ✅ Confirmed | `EK-50 KEYBOARD` / `EK-50 SOUND` |
| 2026-05-27 | Device inquiry | ✅ Confirmed | Korg, firmware 2.10.0.0 |
| 2026-05-27 | Set List state dump | ✅ Confirmed | Triggered by patch selection, not connect |
| 2026-05-27 | Volume per channel | ✅ Confirmed | CC 7 included in dump |
| 2026-05-27 | Effect sends in dump | ✅ Confirmed | CC 91 + CC 93 per active channel |
| 2026-05-27 | Only active ch reported | ✅ Confirmed | Ch 5–8 absent in 4-part patch |
| 2026-05-27 | Bank MSB=32 = S.Art Pf | ✅ Confirmed | Live data, Ch 1 |
| 2026-05-27 | Bank MSB=121 = Standard/GM2 | ✅ Confirmed | Multiple channels |
| 2026-05-27 | Bank MSB=120 = GM Drum | ✅ Confirmed | Ch 10, 11 |
| 2026-05-27 | Program Change temp only | ✅ Confirmed | Reverts on bank change, no write to memory |
| 2026-05-27 | Style selection via MIDI | ⬜ Not tested | Experimental |
