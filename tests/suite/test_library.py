"""Run: python tests/suite/test_library.py  (plain asserts; network tests skip when offline)."""
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from suite.library import CardLibrary, parse_deck_names, check_record  # noqa: E402

lib = CardLibrary()
passed = 0


def ok(cond, msg):
    global passed
    assert cond, msg
    passed += 1


# integrity
ok(len(lib) >= 100, "cache has >= 100 cards")
bad = {n: check_record(lib.cards[n]) for n in lib.all_names() if check_record(lib.cards[n])}
ok(not bad, "records missing schema fields: %s" % list(bad.items())[:3])
for n in lib.all_names():
    r = lib.cards[n]
    assert isinstance(r["cmc"], float) and isinstance(r["colors"], list) and r["faces"], n
ok(True, "types")

# every Kykar card resolves
names = parse_deck_names(os.path.join(ROOT, "decks", "kykar_flow.txt"))
ok(len(names) == 93, "93 lines")
missing = [n for n in names if not lib.has(n)]
ok(not missing, "unresolved: %s" % missing)

# lookup behaviour
r = lib.get("dollmaker's shop // porcelain gallery")
ok(r is not None and r["name"] == "Dollmaker's Shop // Porcelain Gallery", "full MDFC name")
ok(lib.get("Dollmaker's Shop") is r, "front face")
ok(lib.get("Porcelain Gallery") is r, "back face")
ok(" // " in r["oracle_text"] and len(r["faces"]) == 2, "faces joined")
w = lib.get("Wear")
ok(w is not None and w is lib.get("Tear") and w is lib.get("Wear // Tear") and w["layout"] == "split", "split")
s = lib.get("Sink into Stupor")
ok(s is not None and s is lib.get("Soporific Springs") and s["layout"] == "modal_dfc", "mdfc")
ok(s["is_land"] is False and lib.get("Island")["is_land"] is True, "is_land front face")
ok(lib.get("Kykar, Wind's Fury")["is_commander_legal"] is True, "commander legal")
ok(lib.get("Kykar, Wind\u2019s Fury") is not None, "curly apostrophe")
ok(lib.get("No Such Card Zzz") is None and not lib.has("nope"), "unknown")
ok(lib.get("Rhystic Study") is None or lib.get("Rhystic Study")["cmc"] == 3.0, "cmc float")

# round trip save/load in temp dir
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "x.json")
    l2 = CardLibrary(p)
    l2._put(lib.get("Wear"))
    l2.save()
    l3 = CardLibrary(p)
    ok(l3.has("Tear") and len(l3) == 1, "round trip")

# network (skipped offline)
try:
    import socket
    socket.create_connection(("api.scryfall.com", 443), timeout=3).close()
    online = True
except OSError:
    online = False
if online:
    with tempfile.TemporaryDirectory() as d:
        l4 = CardLibrary(os.path.join(d, "n.json"))
        failed = l4.add_from_scryfall(["Sol Ring", "Wear // Tear", "Definitely Not A Card Qq"])
        ok(failed == ["Definitely Not A Card Qq"], "failed list: %s" % failed)
        ok(l4.has("Sol Ring") and l4.has("Tear"), "fetched")
        ok(l4.get("Sol Ring")["produced_mana"] == ["C"], "produced_mana")
else:
    print("offline: network tests skipped")

print("OK: %d checks passed" % passed)
