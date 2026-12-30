"""Normalized Deck object, built from parsed text/JSON + a CardLibrary."""
from dataclasses import dataclass, field

from .parser import parse_deck_text, RawDeck, RawCard
from .resolve import Resolver, UNKNOWN, AMBIGUOUS, EXACT

COLOR_ORDER = "WUBRG"


@dataclass
class Entry:
    name: str                   # as written in the input
    qty: int
    section: str                # commander | main | side
    resolved_name: str = None
    status: str = UNKNOWN
    suggestions: list = field(default_factory=list)
    set: str = None
    number: str = None
    record: dict = field(default_factory=dict, repr=False)

    @property
    def resolved(self):
        return self.resolved_name is not None

    @property
    def is_land(self):
        return bool(self.record.get("is_land"))

    @property
    def cmc(self):
        return self.record.get("cmc", 0) or 0

    def to_json(self):
        d = {"name": self.name, "qty": self.qty, "resolved_name": self.resolved_name,
             "status": self.status, "is_land": self.is_land, "cmc": self.cmc}
        if self.suggestions:
            d["suggestions"] = self.suggestions
        if self.set:
            d["set"] = self.set
        if self.number:
            d["number"] = self.number
        return d


@dataclass
class Deck:
    entries: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    commander_source: str = "none"
    name: str = ""

    def section(self, s):
        return [e for e in self.entries if e.section == s]

    @property
    def commanders(self):
        return self.section("commander")

    @property
    def main(self):
        return self.section("main")

    @property
    def sideboard(self):
        return self.section("side")

    @property
    def playing(self):
        """Commander(s) + main deck (the cards in the 100)."""
        return self.commanders + self.main

    @property
    def total(self):
        return sum(e.qty for e in self.playing)

    @property
    def missing(self):
        return [e for e in self.entries if not e.resolved]

    @property
    def color_identity(self):
        ci = set()
        for c in self.commanders:
            ci |= set(c.record.get("color_identity") or [])
        return [c for c in COLOR_ORDER if c in ci]

    def totals(self):
        play = [e for e in self.playing if e.resolved]
        lands = sum(e.qty for e in play if e.is_land)
        nonland = [e for e in play if not e.is_land]
        n = sum(e.qty for e in nonland)
        avg = round(sum(e.cmc * e.qty for e in nonland) / n, 3) if n else 0.0
        return {"cards": self.total, "lands": lands, "nonland": n, "avg_cmc_nonland": avg,
                "unique": len(self.playing), "sideboard": sum(e.qty for e in self.sideboard),
                "missing": len(self.missing)}

    def to_json(self, validation=None):
        d = {"name": self.name,
             "commanders": [e.to_json() for e in self.commanders],
             "cards": [e.to_json() for e in self.main],
             "sideboard": [e.to_json() for e in self.sideboard],
             "totals": self.totals(), "color_identity": self.color_identity,
             "commander_source": self.commander_source, "warnings": self.warnings}
        if validation is not None:
            d["validation"] = validation.to_json()
        return d


def build_deck(raw, library, name="", commander=None):
    """RawDeck -> Deck. `commander` optionally overrides which card is the commander."""
    res = Resolver(library)
    deck = Deck(warnings=list(raw.warnings), commander_source=raw.commander_source, name=name)
    for c in raw.cards:
        r = res.resolve(c.name)
        e = Entry(c.name, c.qty, c.section, r.name, r.status, r.suggestions, c.set, c.number)
        if r.ok:
            e.record = library.get(r.name) or {}
            if r.status != EXACT:
                deck.warnings.append(f"resolved {c.name!r} -> {r.name!r} ({r.status})")
        elif r.status == AMBIGUOUS:
            deck.warnings.append(f"ambiguous name {c.name!r}: could be {r.suggestions}")
        deck.entries.append(e)
    if commander:
        r = res.resolve(commander)
        target = r.name or commander
        found = False
        for e in deck.entries:
            if e.section == "commander" and e.resolved_name != target:
                e.section = "main"
        for e in deck.entries:
            if e.section != "side" and (e.resolved_name == target or e.name == commander):
                e.section, found = "commander", True
                break
        if not found:
            deck.warnings.append(f"requested commander {commander!r} not found in the list")
        deck.commander_source = "argument"
    return deck


def load_deck_text(text, library, name="", commander=None):
    return build_deck(parse_deck_text(text), library, name, commander)


def load_deck_file(path, library, commander=None):
    import os
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    name = os.path.splitext(os.path.basename(path))[0]
    if text.lstrip().startswith("{"):
        from .forge import raw_from_forge_json
        return build_deck(raw_from_forge_json(text), library, name, commander)
    return load_deck_text(text, library, name, commander)


def to_text(deck, headers=False):
    """Plain-text writer ('N Name', commander first). Round-trips through the parser."""
    def nm(e):
        return e.resolved_name or e.name
    lines = []
    if headers:
        lines.append("Commander")
    lines += [f"{e.qty} {nm(e)}" for e in deck.commanders]
    if headers:
        lines += ["", "Deck"]
    lines += [f"{e.qty} {nm(e)}" for e in deck.main]
    if deck.sideboard:
        lines += ["", "Sideboard"] + [f"{e.qty} {nm(e)}" for e in deck.sideboard]
    return "\n".join(lines) + "\n"
