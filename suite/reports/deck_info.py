"""What the reports need to know about the Kykar deck. Another deck needs its own lists; nothing else here is deck-specific."""
from suite.library import CardLibrary

# cards that can actually finish a game in this deck
WIN_CONDITIONS = {"Impact Tremors", "Purphoros, God of the Forge", "Warleader's Call", "Crackle with Power", "Approach of the Second Sun",
                  "Cathars' Crusade"}
# the commander plus the engine list of src/kykar_trace.py (ENGINE)
KEY_PIECES = {"Kykar, Wind's Fury", "Impact Tremors", "Purphoros, God of the Forge", "Warleader's Call", "Anointed Procession", "Arcane Bombardment",
              "Cathars' Crusade", "Harmonic Prodigy", "Roaming Throne", "Jin-Gitaxias, Progress Tyrant", "Third Path Iconoclast", "Monastery Mentor",
              "Vraska, Soul of Stone", "Starfield of Nyx", "Arcane Adaptation", "Stormchaser's Talent", "Artist's Talent", "Jeskai Ascendancy",
              "Rhystic Study"}
NOT_IN_LIBRARY = {"Caretaker's Talent": "Enchantment"}      # in the recorded list, not in data/card_library.json
_LIB = CardLibrary()


def canon(name):
    """full card name: 'Wear' -> 'Wear // Tear'"""
    rec = _LIB.get(name)
    return rec["name"] if rec else name


def is_creature(name):
    """True / False, or None when the card is in neither list"""
    rec = _LIB.get(name)
    if rec:
        return "Creature" in rec["type_line"].split(" // ")[0]
    return "Creature" in NOT_IN_LIBRARY[name] if name in NOT_IN_LIBRARY else None


def is_land(name):
    rec = _LIB.get(name)
    return name == "Basic" or bool(rec and "Land" in rec["type_line"].split(" // ")[0])
