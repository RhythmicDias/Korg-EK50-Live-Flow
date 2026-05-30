from __future__ import annotations

"""
EKFlow — DAW Export
===================
Generates Instrument Definition files for major DAWs (Reaper, Cakewalk, Cubase/Studio One).
"""

from storage import database

def generate_reabank() -> str:
    """Generate a Reaper .reabank file."""
    lines = ["// Korg EK-50 Reaper Bank", "// Format: Bank MSB LSB Name", ""]
    
    # Group sounds by (msb, lsb)
    banks = {}
    for cat in database.get_categories():
        for sound in database.get_sounds_for_category(cat):
            key = (sound["msb"], sound["lsb"])
            if key not in banks:
                banks[key] = []
            banks[key].append(sound)
            
    for (msb, lsb) in sorted(banks.keys()):
        lines.append(f"Bank {msb} {lsb} Bank {msb}-{lsb}")
        sounds = sorted(banks[(msb, lsb)], key=lambda x: x["program"])
        for sound in sounds:
            prog_0 = sound["program"] - 1  # 0-based for MIDI files
            lines.append(f'{prog_0} {sound["name"]}')
        lines.append("")
        
    return "\n".join(lines)

def generate_cakewalk() -> str:
    """Generate a Cakewalk / Sonar .ins file."""
    patch_names = [".Patch Names", ""]
    instrument_defs = [".Instrument Definitions", "", "[Korg EK-50]", "Control=Standard"]
    
    banks = {}
    for cat in database.get_categories():
        for sound in database.get_sounds_for_category(cat):
            key = (sound["msb"], sound["lsb"])
            if key not in banks:
                banks[key] = []
            banks[key].append(sound)
            
    for (msb, lsb) in sorted(banks.keys()):
        bank_idx = msb * 128 + lsb
        bank_name = f"EK-50 Bank {msb}-{lsb}"
        
        patch_names.append(f"[{bank_name}]")
        sounds = sorted(banks[(msb, lsb)], key=lambda x: x["program"])
        for sound in sounds:
            prog_0 = sound["program"] - 1
            patch_names.append(f'{prog_0}={sound["name"]}')
        patch_names.append("")
        
        instrument_defs.append(f"Patch[{bank_idx}]={bank_name}")
        
    return "\n".join(patch_names) + "\n" + "\n".join(instrument_defs)

def generate_cubase() -> str:
    """Generate a Cubase / Studio One Patch Script .txt file."""
    lines = ["[Cubase IDE]", "", "[Device]", "Name=Korg EK-50", ""]
    
    for cat in database.get_categories():
        lines.append("[Patch Bank]")
        lines.append(f"Name={cat}")
        
        # Sort sounds logically within the category
        sounds = sorted(database.get_sounds_for_category(cat), key=lambda x: (x["msb"], x["lsb"], x["program"]))
        for sound in sounds:
            prog_0 = sound["program"] - 1
            lines.append("[Patch]")
            lines.append(f'Name={sound["name"]}')
            lines.append(f'MIDI Bank Select MSB={sound["msb"]}')
            lines.append(f'MIDI Bank Select LSB={sound["lsb"]}')
            lines.append(f'MIDI Program Change={prog_0}')
            lines.append("")
            
    return "\n".join(lines)
