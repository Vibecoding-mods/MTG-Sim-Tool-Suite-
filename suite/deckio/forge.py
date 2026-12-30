"""Forge / mtg-tts deck JSON: {id, label, commander, format, cards:[{name, count[, set, cardNumber]}]}.

Same card order as the text (commander first, count 1, inside cards), like forge/make_deck.js.
Naming: MDFC/transform/adventure cards use the front-face name only (make_deck.js did this for
'Sink into Stupor'); split cards and rooms keep the full 'A // B' (as in forge/decks/*.json).
"""
import json

from .parser import RawDeck, RawCard

FULL_NAME_LAYOUTS = {"split", "room"}


def forge_card_name(entry):
    name = entry.resolved_name or entry.name
    layout = (entry.record or {}).get("layout", "normal")
    if " // " in name and layout not in FULL_NAME_LAYOUTS:
        return name.split(" // ")[0].strip()
    return name


def to_forge_dict(deck, deck_id, label=None):
    cards = []
    for e in deck.commanders + deck.main:
        c = {"name": forge_card_name(e), "count": e.qty}
        if e.set:
            c["set"] = e.set
        if e.number:
            c["cardNumber"] = e.number
        cards.append(c)
    cmd = deck.commanders[0] if deck.commanders else None
    d = {"id": deck_id, "label": label or deck_id,
         "commander": forge_card_name(cmd) if cmd else None,
         "format": "commander", "cards": cards}
    if len(deck.commanders) > 1:
        d["partner"] = forge_card_name(deck.commanders[1])
    return d


def write_forge_json(deck, path, deck_id, label=None):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(to_forge_dict(deck, deck_id, label), f, indent=1, ensure_ascii=False)
        f.write("\n")


def raw_from_forge_json(text):
    d = json.loads(text) if isinstance(text, str) else text
    cmds = [d.get("commander")] + ([d["partner"]] if d.get("partner") else [])
    cmds = [c for c in cmds if c]
    raw = RawDeck(commander_source="header" if cmds else "none")
    placed = set()
    for i, c in enumerate(d.get("cards", [])):
        sec = "main"
        if c["name"] in cmds and c["name"] not in placed:
            sec = "commander"
            placed.add(c["name"])
        raw.cards.append(RawCard(c["name"], int(c.get("count", 1)), sec, c.get("set"),
                                 c.get("cardNumber"), i))
    for c in cmds:
        if c not in placed:
            raw.cards.insert(0, RawCard(c, 1, "commander"))
    return raw
