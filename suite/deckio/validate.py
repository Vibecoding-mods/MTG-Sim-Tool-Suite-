"""Commander validation report for a Deck."""
from dataclasses import dataclass, field

BASICS = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes",
          "Snow-Covered Plains", "Snow-Covered Island", "Snow-Covered Swamp",
          "Snow-Covered Mountain", "Snow-Covered Forest"}
GC_LIMIT = 3          # bracket 3: max 3 Game Changers
DECK_SIZE = 100


@dataclass
class Issue:
    level: str          # error | warn | info
    code: str
    message: str

    def to_json(self):
        return {"level": self.level, "code": self.code, "message": self.message}


@dataclass
class Report:
    issues: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def errors(self):
        return [i for i in self.issues if i.level == "error"]

    @property
    def ok(self):
        return not self.errors

    def has(self, code):
        return any(i.code == code for i in self.issues)

    def to_json(self):
        return {"ok": self.ok, "stats": self.stats, "issues": [i.to_json() for i in self.issues]}

    def to_text(self):
        s = self.stats
        out = []
        out.append(f"Cards: {s['cards']} (commander: {', '.join(s['commanders']) or 'NONE'})")
        out.append(f"Color identity: {''.join(s['color_identity']) or 'colorless'}")
        out.append(f"Lands: {s['lands']}   Average mana value (no lands): {s['avg_cmc_nonland']}")
        gc = s["game_changers"]
        out.append(f"Game Changers: {len(gc)}" + (f" ({', '.join(gc)})" if gc else ""))
        out.append("")
        for lvl, label in (("error", "PROBLEMS"), ("warn", "WARNINGS"), ("info", "NOTES")):
            items = [i for i in self.issues if i.level == lvl]
            if items:
                out.append(label + ":")
                out += [f"  - {i.message}" for i in items]
        out.append("")
        out.append("RESULT: " + ("OK, deck is valid" if self.ok else f"NOT VALID ({len(self.errors)} problem(s))"))
        return "\n".join(out)


def _can_be_commander(rec):
    t = rec.get("type_line", "") or ""
    o = (rec.get("oracle_text", "") or "").lower()
    if "can be your commander" in o:
        return True
    if "Legendary" in t and ("Creature" in t or "Background" in t):
        return True
    if "Legendary" in t and ("Vehicle" in t or "Spacecraft" in t) and rec.get("power") is not None:
        return True
    return False


def validate(deck, size=DECK_SIZE, max_game_changers=GC_LIMIT):
    rep = Report()
    add = lambda lvl, code, msg: rep.issues.append(Issue(lvl, code, msg))
    play = deck.playing
    totals = deck.totals()
    gcs = sorted({e.resolved_name for e in play if e.record.get("game_changer")})
    rep.stats = dict(totals, commanders=[e.resolved_name or e.name for e in deck.commanders],
                     color_identity=deck.color_identity, game_changers=gcs)

    # missing / ambiguous
    for e in deck.missing:
        sug = f" Did you mean: {', '.join(e.suggestions)}?" if e.suggestions else ""
        kind = "ambiguous" if e.status == "ambiguous" else "not found"
        add("error", "missing_card", f"{e.name!r} is {kind} in the card library.{sug}")

    # commander presence
    if not deck.commanders:
        add("error", "no_commander", "No commander found.")
    elif sum(e.qty for e in deck.commanders) > 2:
        add("error", "too_many_commanders", "More than 2 commander cards.")
    for e in deck.commanders:
        if e.qty != 1:
            add("error", "commander_qty", f"Commander {e.name!r} has quantity {e.qty}.")
        if e.resolved and not _can_be_commander(e.record):
            add("warn", "commander_ineligible", f"{e.resolved_name!r} may not be able to be a commander.")

    # size
    if deck.total != size:
        add("error", "deck_size", f"Deck has {deck.total} cards, expected {size} (commander included).")

    # singleton
    counts = {}
    for e in play:
        key = e.resolved_name or e.name
        counts[key] = counts.get(key, 0) + e.qty
    for key, n in sorted(counts.items()):
        if n > 1 and key not in BASICS:
            rec = next((e.record for e in play if (e.resolved_name or e.name) == key), {})
            if "any number of cards named" in (rec.get("oracle_text", "") or ""):
                continue
            add("error", "not_singleton", f"{key!r} appears {n} times (Commander is singleton).")

    # color identity
    ci = set(deck.color_identity)
    if deck.commanders and all(c.resolved for c in deck.commanders):
        for e in deck.main:
            if e.resolved:
                bad = set(e.record.get("color_identity") or []) - ci
                if bad:
                    add("error", "color_identity",
                        f"{e.resolved_name!r} has colors {''.join(sorted(bad))} outside the commander's identity.")

    # legality
    for e in play:
        if not e.resolved:
            continue
        leg = e.record.get("legalities_commander")
        if leg is not None and leg != "legal":
            add("error", "illegal_card", f"{e.resolved_name!r} is {leg} in Commander.")

    # game changers
    if len(gcs) > max_game_changers:
        add("warn", "game_changers", f"{len(gcs)} Game Changers ({', '.join(gcs)}); "
            f"bracket 3 allows at most {max_game_changers}.")
    elif gcs:
        add("info", "game_changers", f"{len(gcs)} Game Changer(s): {', '.join(gcs)} "
            f"(limit for bracket 3 is {max_game_changers}).")

    # lands
    if totals["lands"] < 30 and not deck.missing:
        add("warn", "few_lands", f"Only {totals['lands']} lands.")
    elif totals["lands"] > 42:
        add("warn", "many_lands", f"{totals['lands']} lands is a lot.")
    for w in deck.warnings:
        add("info", "loader", w)
    return rep
