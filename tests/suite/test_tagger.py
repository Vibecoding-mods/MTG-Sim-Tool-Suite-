"""Tests for suite.tagger (plain asserts, offline: uses data/card_library.json plus a few inline fixtures).

Run:  python tests/suite/test_tagger.py        (from anywhere; exit code 0 = all pass)
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.library import CardLibrary          # noqa: E402
from suite.tagger import tag_card, VOCAB, TYPES  # noqa: E402

LIB = CardLibrary()


def card(name):
    rec = LIB.get(name)
    assert rec is not None, f"{name} missing from the cache (run the library builder)"
    return tag_card(rec)


def fixture(name, type_line, text, mana_cost="", cmc=0, power=None, toughness=None, produced=None, layout="normal"):
    return {"name": name, "layout": layout, "mana_cost": mana_cost, "cmc": cmc, "type_line": type_line,
            "oracle_text": text, "faces": [], "produced_mana": produced or [], "keywords": [],
            "power": power, "toughness": toughness}


def auto(res, typ, *tags):
    assert not res["needs_module"], res
    assert res["type"] == typ, res
    for t in tags:
        assert t in res["tags"], (t, res)
    assert res["confidence"] >= 0.9, res


def module(res):
    assert res["needs_module"], res
    assert res["confidence"] <= 0.5, res
    assert any(n.startswith("needs_module:") for n in res["notes"]), res


# ---------------- lands ----------------
def test_basic_land():
    r = card("Island"); auto(r, "land", "land_basic"); assert r["attrs"]["colors"] == ["U"]

def test_command_tower():
    auto(card("Command Tower"), "land", "mana_commander_colors")

def test_shock_land():
    r = card("Hallowed Fountain"); auto(r, "land", "land_shock"); assert r["attrs"]["colors"] == ["U", "W"]

def test_check_land():
    r = card("Clifftop Retreat"); auto(r, "land", "land_check"); assert r["attrs"]["colors"] == ["R", "W"]

def test_fast_land():
    auto(card("Inspiring Vantage"), "land", "land_fast")

def test_pain_land():
    r = card("Adarkar Wastes"); auto(r, "land", "land_pain"); assert r["attrs"]["colors"] == ["C", "U", "W"]

def test_verge():
    auto(card("Floodfarm Verge"), "land", "land_verge")

def test_triome():
    auto(card("Raugrin Triome"), "land", "land_triome", "land_tapped", "cycling")

def test_utility_land():
    auto(card("Karn's Bastion"), "land", "land_utility")


# ---------------- mana ----------------
def test_sol_ring():
    r = card("Sol Ring"); auto(r, "rock", "rock"); assert r["attrs"]["mana_net"] == 2

def test_arcane_signet():
    r = card("Arcane Signet"); auto(r, "rock", "rock", "mana_commander_colors"); assert r["attrs"]["mana_net"] == 1

def test_signet_net_one():
    r = card("Izzet Signet"); auto(r, "rock", "rock_filter"); assert r["attrs"]["mana_net"] == 1

def test_talisman_pain():
    auto(card("Talisman of Progress"), "rock", "rock", "rock_pain")

def test_ritual():
    auto(card("Seething Song"), "inst", "ritual")

def test_mana_dork_fixture():
    r = tag_card(fixture("Llanowar Elves", "Creature - Elf Druid", "{T}: Add {G}.", "{G}", 1, "1", "1", ["G"]))
    auto(r, "creature", "mana_dork")


# ---------------- spells ----------------
def test_brainstorm_cantrip():
    r = card("Brainstorm"); auto(r, "inst", "cantrip", "draw"); assert r["attrs"]["draw"] == 3

def test_opt():
    auto(card("Opt"), "inst", "cantrip", "selection")

def test_counterspell():
    auto(card("Counterspell"), "inst", "counter_hard")

def test_swords():
    r = card("Swords to Plowshares"); auto(r, "inst", "removal", "removal_exile", "instant_speed")

def test_path():
    auto(card("Path to Exile"), "inst", "removal", "removal_exile")

def test_akroma_vengeance_wipe():
    r = card("Akroma's Vengeance"); auto(r, "sorc", "wipe")
    assert "enchantments" in r["attrs"]["wipe_hits"]       # wipes the deck's own enchantments: caller must see this

def test_enlightened_tutor_top():
    r = card("Enlightened Tutor"); auto(r, "inst", "tutor", "tutor_top")

def test_idyllic_tutor_hand():
    auto(card("Idyllic Tutor"), "sorc", "tutor", "tutor_hand")

def test_ghostly_prison():
    auto(card("Ghostly Prison"), "ench", "attack_tax")


# ---------------- creatures ----------------
def test_plain_creature():
    r = tag_card(fixture("Grizzly Bears", "Creature - Bear", "", "{1}{G}", 2, "2", "2"))
    auto(r, "creature", "creature_vanilla")

def test_evasion_creature():
    r = tag_card(fixture("Serra Angel", "Creature - Angel", "Flying, vigilance", "{3}{W}{W}", 5, "4", "4"))
    auto(r, "creature", "evasion"); assert "creature_vanilla" in r["tags"]

def test_etb_tutor_creature():
    auto(card("Spellseeker"), "creature", "etb_effect", "tutor_hand")


# ---------------- must be needs_module ----------------
def test_engine_cards_need_module():
    for n in ["Kykar, Wind's Fury", "Harmonic Prodigy", "Approach of the Second Sun", "Rhystic Study",
              "Arcane Bombardment", "Jin-Gitaxias, Progress Tyrant", "Anointed Procession", "Roaming Throne",
              "Cathars' Crusade", "Monastery Mentor", "Starfield of Nyx", "Sapphire Medallion", "Skullclamp",
              "Gamble", "Wear // Tear", "Akroma's Will", "Crackle with Power", "Stormchaser's Talent",
              "Dollmaker's Shop // Porcelain Gallery", "Sink into Stupor // Soporific Springs",
              "Hullbreaker Horror", "Reiterate", "Return the Favor", "Replenish"]:
        module(card(n))

def test_unknown_text_is_zero_confidence():
    r = tag_card(fixture("Mystery", "Creature - Weird", "Frobnicate the quux whenever the moon is full.", "{1}", 1, "1", "1"))
    assert r["needs_module"] and r["confidence"] == 0.0, r
    assert "unexplained" in " ".join(r["notes"]), r

def test_extra_turn_x_spell_fixtures():
    r = tag_card(fixture("Time Warp", "Sorcery", "Target player takes an extra turn after this one.", "{3}{U}{U}", 5))
    auto(r, "sorc", "extra_turn")
    r = tag_card(fixture("Fireball", "Sorcery", "Fireball deals X damage divided as you choose among any number of targets.", "{X}{R}", 1))
    module(r)


# ---------------- vocabulary and schema ----------------
def test_all_emitted_tags_are_in_vocab():
    for n in LIB.all_names():
        r = tag_card(LIB.get(n))
        assert r["type"] in TYPES, (n, r["type"])
        for t in r["tags"]:
            assert t in VOCAB, (n, t)

def test_schema_doc_lists_every_tag():
    with open(os.path.join(ROOT, "suite", "tagger", "SCHEMA.md"), encoding="utf-8") as f:
        doc = f.read()
    for t in VOCAB:
        assert f"`{t}`" in doc, t

def test_no_crash_on_whole_cache():
    for n in LIB.all_names():
        r = tag_card(LIB.get(n))
        assert set(r) >= {"type", "tags", "confidence", "needs_module", "notes"}
        assert 0.0 <= r["confidence"] <= 1.0
        assert r["needs_module"] or r["confidence"] >= 0.9, (n, r)    # confident means >= 0.9, never in between

def test_confident_implies_no_unexplained():
    for n in LIB.all_names():
        r = tag_card(LIB.get(n))
        if not r["needs_module"]:
            assert not any(x.startswith("unexplained") for x in r["notes"]), n


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for k, fn in tests:
        try:
            fn()
        except Exception as e:      # noqa: BLE001
            fails += 1
            print("FAIL", k, repr(e)[:300])
    print(f"{len(tests) - fails} passed, {fails} failed of {len(tests)}")
    sys.exit(1 if fails else 0)
