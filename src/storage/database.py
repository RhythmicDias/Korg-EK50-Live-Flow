from __future__ import annotations

"""
EKFlow — Sound Database
=========================
Loads the JSON database of EK-50 sounds and provides lookups.
"""

import json
import os
from collections import defaultdict

_CATEGORIES: list[str] = []
_SOUNDS_BY_CATEGORY: dict[str, list[dict]] = {}
_SOUND_BY_RAW: dict[tuple[int, int, int], dict] = {}

_STYLE_CATEGORIES: list[str] = []
_STYLES_BY_CATEGORY: dict[str, list[dict]] = {}
_STYLE_BY_RAW: dict[tuple[int, int, int], dict] = {}


def load_sound_database():
    """Load storage/sounds.json into memory."""
    global _CATEGORIES, _SOUNDS_BY_CATEGORY, _SOUND_BY_RAW
    
    db_path = os.path.join(os.path.dirname(__file__), "sounds.json")
    if not os.path.exists(db_path):
        return

    with open(db_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for category, sounds in data.items():
        _CATEGORIES.append(category)
        _SOUNDS_BY_CATEGORY[category] = []
        for sound in sounds:
            _SOUNDS_BY_CATEGORY[category].append(sound)
            # The JSON now stores 1-based program numbers.
            # We subtract 1 to store the raw 0-based MIDI program number in our lookup key.
            key = (sound["msb"], sound["lsb"], sound["program"] - 1)
            _SOUND_BY_RAW[key] = sound
    
    style_path = os.path.join(os.path.dirname(__file__), "styles.json")
    if os.path.exists(style_path):
        with open(style_path, "r") as f:
            styles_data = json.load(f)
            
        for category, styles in styles_data.items():
            _STYLE_CATEGORIES.append(category)
            _STYLES_BY_CATEGORY[category] = []
            for style in styles:
                _STYLES_BY_CATEGORY[category].append(style)
                # Like sounds, styles.json has 1-based program numbers. We subtract 1 for the key.
                key = (style["msb"], style["lsb"], style["program"] - 1)
                _STYLE_BY_RAW[key] = style

def get_categories() -> list[str]:
    return _CATEGORIES

def get_sounds_for_category(category: str) -> list[dict]:
    return _SOUNDS_BY_CATEGORY.get(category, [])

def resolve_sound_name(msb: int, lsb: int, prog: int) -> str | None:
    """
    Given 0-based MIDI values, return the human-readable sound name,
    or None if not found.
    """
    sound = _SOUND_BY_RAW.get((msb, lsb, prog))
    return sound["name"] if sound else None

def get_style_categories() -> list[str]:
    """Return a list of all style category names."""
    return list(_STYLE_CATEGORIES)

def get_styles_for_category(category: str) -> list[dict]:
    """Return a list of style dictionaries for the given category."""
    return _STYLES_BY_CATEGORY.get(category, [])

def resolve_style_name(msb: int, lsb: int, prog: int) -> str | None:
    """
    Given 0-based MIDI values, return the human-readable style name,
    or None if not found.
    """
    style = _STYLE_BY_RAW.get((msb, lsb, prog))
    return style["name"] if style else None
