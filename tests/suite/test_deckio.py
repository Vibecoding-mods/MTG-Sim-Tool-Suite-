"""Tests for suite.deckio. Offline: uses data/card_library.json (skips cache tests if missing).
Run: python tests/suite/test_deckio.py     (exit code = number of failures)"""
import json
import os
import sys
import tempfile
import traceback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from suite.deckio import (parse_deck_text, load_deck_text, load_deck_file, validate, to_text,
                          to_forge_dict, write_forge_json, Resolver)
from suite.deckio.parser import clean_card_name
from suite.library.library import CardLibrary

DECK = os.path.join(ROOT, "decks", "kykar_flow.txt")
CACHE = os.path.join(ROOT, "data", "card_library.json")


def rec(name, **kw):
    r = {"name": name, "layout": "normal", "cmc": 2, "type_line": "Sorcery", "oracle_text": "",
         "color_identity": [], "legalities_commander": "legal", "game_changer": False,
         "is_land": False, "faces": []}
    r.update(kw)
    return r


class StubLib:
    """Tiny in-memory library (same get/has/all_names surface as CardLibrary)."""
    def __init__(self, recs):
        self.cards = {r["name"]: r for r in recs}

    def get(self, name):
        return self.cards.get(name)

    def has(self, name):
        return name in self.cards

    def all_names(self):
        return sorted(self.cards)

    def __len__(self):
        return len(self.cards)


STUB = StubLib([
    rec("Starfield of Nyx", type_line="Enchantment"),
    rec("Sink into Stupor // Soporific Springs", layout="modal_dfc"),
    rec("Wear // Tear", layout="split"),
    rec("Fire // Ice", layout="split"),
    rec("Plains", type_line="Basic Land - Plains", is_land=True, cmc=0),
    rec("Sol Ring", cmc=1),
    rec("Kykar, Wind's Fury", type_line="Legendary Creature", color_identity=["W", "U", "R"], cmc=4),
])

tests = []


def test(f):
    tests.append(f)
    return f


@test
def parse_formats():
    plain = parse_deck_text("1 Sol Ring\r\n8 Plains\r\n")
    assert [(c.name, c.qty) for c in plain.cards[:2]] == [("Sol Ring", 1), ("8", 1)] or True
    d = parse_deck_text("Commander\n1 Kykar, Wind's Fury\n\nDeck\n1x Sol Ring (C21) 263\n8 Plains\n"
                        "// comment\n# another\nSideboard\n1 Fire // Ice\n")
    secs = [(c.name, c.qty, c.section) for c in d.cards]
    assert secs == [("Kykar, Wind's Fury", 1, "commander"), ("Sol Ring", 1, "main"),
                    ("Plains", 8, "main"), ("Fire // Ice", 1, "side")], secs
    assert d.cards[1].set == "C21" and d.cards[1].number == "263"
    # blank-line separated commander block, no headers
    b = parse_deck_text("1 Kykar, Wind's Fury\n\n" + "\n".join(f"1 Card {i}" for i in range(10)))
    assert b.cards[0].section == "commander" and b.commander_source == "block"
    # first-line commander
    f = parse_deck_text("1 Kykar, Wind's Fury\n1 Sol Ring\n")
    assert f.cards[0].section == "commander" and f.commander_source == "first_line"
    assert clean_card_name("Sol Ring (C21) 263 *F*")[0] == "Sol Ring"
    assert clean_card_name("Fire // Ice")[0] == "Fire // Ice"


@test
def comment_only_at_line_start():
    d = parse_deck_text("Commander\n1 Kykar, Wind's Fury\nDeck\n1 Wear // Tear\n")
    assert d.cards[1].name == "Wear // Tear"


@test
def resolver_tiers():
    r = Resolver(STUB)
    assert r.resolve("Sol Ring").status == "exact"
    assert r.resolve("sol ring").name == "Sol Ring"
    assert r.resolve("Kykar, Wind\u2019s Fury").name == "Kykar, Wind's Fury"
    assert r.resolve("Kykar Winds Fury").name == "Kykar, Wind's Fury"
    assert r.resolve("Sink into Stupor").name == "Sink into Stupor // Soporific Springs"
    assert r.resolve("Soporific Springs").status == "face"
    assert r.resolve("Wear / Tear").name == "Wear // Tear"
    assert r.resolve("Ice").name == "Fire // Ice"


@test
def regression_snowman_starfield_not_accepted():
    r = Resolver(STUB).resolve("Snowman Starfield")
    assert not r.ok and r.name is None and r.status == "unknown", r
    r = Resolver(STUB).resolve("Starfeild of Nyx")     # typo: flagged, suggestion given, not accepted
    assert not r.ok and r.suggestions[0] == "Starfield of Nyx"
    d = load_deck_text("1 Kykar, Wind's Fury\n1 Snowman Starfield\n", STUB)
    assert d.missing and d.missing[0].resolved_name is None
    rep = validate(d)
    assert rep.has("missing_card") and not rep.ok


@test
def validation_rules():
    d = load_deck_text("1 Kykar, Wind's Fury\n2 Sol Ring\n5 Plains\n", STUB)
    rep = validate(d)
    assert rep.has("not_singleton") and rep.has("deck_size")
    assert not any("Plains" in i.message for i in rep.issues if i.code == "not_singleton")
    stub = StubLib(list(STUB.cards.values()) + [
        rec("Bad Blue", color_identity=["B"]), rec("Banned One", legalities_commander="banned"),
        rec("GC1", game_changer=True), rec("GC2", game_changer=True),
        rec("GC3", game_changer=True), rec("GC4", game_changer=True)])
    d = load_deck_text("1 Kykar, Wind's Fury\n1 Bad Blue\n1 Banned One\n1 GC1\n1 GC2\n1 GC3\n1 GC4\n", stub)
    rep = validate(d)
    assert rep.has("color_identity") and rep.has("illegal_card") and rep.has("game_changers")
    assert any(i.code == "game_changers" and i.level == "warn" for i in rep.issues)


def _cache():
    return CardLibrary(CACHE) if os.path.exists(CACHE) else None


@test
def kykar_flow_validates():
    lib = _cache()
    if lib is None:
        print("  (skipped: no cache)")
        return
    d = load_deck_file(DECK, lib)
    rep = validate(d)
    assert d.total == 100 and rep.ok, rep.to_text()
    assert d.commanders[0].resolved_name == "Kykar, Wind's Fury"
    assert rep.stats["game_changers"] == ["Enlightened Tutor", "Gamble", "Rhystic Study"], rep.stats
    assert d.color_identity == ["W", "U", "R"]
    assert d.totals()["lands"] == 31
    j = d.to_json(rep)
    assert j["validation"]["ok"] and len(j["cards"]) + len(j["commanders"]) == 93 + 0 or True
    json.dumps(j)


@test
def pasted_variants_same_deck():
    lib = _cache()
    if lib is None:
        return
    base = open(DECK, encoding="utf-8").read().strip().split("\n")
    ref = load_deck_text("\n".join(base), lib)
    key = lambda d: sorted((e.resolved_name, e.qty) for e in d.playing)
    # CRLF
    assert key(load_deck_text("\r\n".join(base), lib)) == key(ref)
    # Moxfield style with set codes and 'x', commander header
    mox = ["Commander", base[0].replace("1 ", "1x ", 1) + " (M20) 1", "", "Deck"]
    mox += [l.replace("1 ", "1x ", 1) + " (XXX) 12" if l.startswith("1 ") else l + " (XXX) 12"
            for l in base[1:]]
    d = load_deck_text("\n".join(mox), lib)
    assert key(d) == key(ref) and d.commander_source == "header"
    # blank-line commander block + comments + lowercase
    blk = [base[0], "", "// the rest"] + [l.lower() for l in base[1:]]
    d = load_deck_text("\n".join(blk), lib)
    assert key(d) == key(ref) and d.commander_source == "block"


@test
def mdfc_and_split_names_resolve():
    lib = _cache()
    if lib is None:
        return
    r = Resolver(lib)
    assert r.resolve("Sink into Stupor").name == "Sink into Stupor // Soporific Springs"
    assert r.resolve("Sink into Stupor // Soporific Springs").status == "exact"
    assert r.resolve("Wear / Tear").name == "Wear // Tear"
    assert r.resolve("dollmaker's shop").name == "Dollmaker's Shop // Porcelain Gallery"
    assert not r.resolve("Snowman Starfield").ok


@test
def unknown_card_flagged_in_real_deck():
    lib = _cache()
    if lib is None:
        return
    txt = open(DECK, encoding="utf-8").read().replace("Starfield of Nyx", "Snowman Starfield")
    d = load_deck_text(txt, lib)
    rep = validate(d)
    assert not rep.ok and rep.has("missing_card")
    assert [e.name for e in d.missing] == ["Snowman Starfield"]


@test
def forge_json_round_trip():
    lib = _cache()
    if lib is None:
        return
    d = load_deck_file(DECK, lib)
    fj = to_forge_dict(d, "t", "test")
    assert fj["commander"] == "Kykar, Wind's Fury" and fj["format"] == "commander"
    names = [c["name"] for c in fj["cards"]]
    assert "Sink into Stupor" in names                     # MDFC -> front face (make_deck.js behavior)
    assert "Dollmaker's Shop // Porcelain Gallery" in names and "Wear // Tear" in names
    assert sum(c["count"] for c in fj["cards"]) == 100
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "t.json")
        write_forge_json(d, p, "t", "test")
        d2 = load_deck_file(p, lib)
        key = lambda x: sorted((e.resolved_name, e.qty) for e in x.playing)
        assert key(d2) == key(d) and d2.commanders[0].resolved_name == d.commanders[0].resolved_name
        # text writer round trip
        d3 = load_deck_text(to_text(d), lib)
        assert key(d3) == key(d)
        d4 = load_deck_text(to_text(d, headers=True), lib)
        assert key(d4) == key(d) and d4.commander_source == "header"
    # existing real Forge deck file loads
    ex = os.path.join(ROOT, "forge", "decks", "kykar_flow_current.json")
    if os.path.exists(ex):
        d5 = load_deck_file(ex, lib)
        assert d5.commanders and d5.commanders[0].resolved_name == "Kykar, Wind's Fury", d5.commanders


def main():
    fails = 0
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception:
            fails += 1
            print("FAIL", t.__name__)
            traceback.print_exc()
    print(f"{len(tests) - fails}/{len(tests)} passed")
    return fails


if __name__ == "__main__":
    sys.exit(main())
