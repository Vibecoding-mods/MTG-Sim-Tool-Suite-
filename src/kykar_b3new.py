"""Kykar Flow under the 2026-12-14 Bracket rules: at most 1 extra-turn card (Expropriate, Temporal Mastery, Time Warp).
Base model = kykar_rooms.py (Rooms incl. Dollmaker's Shop). Deck = user's DeckCheck list (scratchpad dk_NRpQ8TQSYS77.json).
Usage: python kykar_b3new.py N part nparts [list]"""
import sys, json
from collections import Counter
A = sys.argv[:]
sys.argv = ["x", "1", "0", "1", "q"]
exec(open("kykar_rooms.py", encoding="utf8").read().split('if __name__ == "__main__" or True:', 1)[0])
J = json.load(open(r"C:/Users/bruhm/AppData/Local/Temp/claude/a22485c421927d1b/5781cd58-00e4-4fe6-a7d1-72401ddf5333/scratchpad/dk_NRpQ8TQSYS77.json", encoding="utf8"))
CUR = []
for k, v in J["cards"].items():
    n = v["card"]["name"] if isinstance(v.get("card"), dict) else k
    if n == "Kykar, Wind's Fury": continue
    CUR += [n] * v.get("quantity", 1)
K.card("Pyroblast", 1, "inst", "counter")   # counts as a cheap counterspell (only blue spells in reality)
CUR = ["Basic" if n in ("Island", "Plains", "Mountain") else n for n in CUR]
miss = sorted(set(n for n in CUR if n not in K.C))
if len(A) > 4 and A[4] == "list":
    print(len(CUR), "missing:", miss)
    print("defined, not in deck:", sorted(n for n in K.C if n not in CUR and K.C[n][1] != "land"))
    sys.exit()
assert not miss, miss
N, P, NP = int(A[1]), int(A[2]), int(A[3])
TW, TM, EX = "Time Warp", "Temporal Mastery", "Expropriate"
FURN_, MIRR_ = FURN, MIRR
def sw(cuts, adds):
    d = list(CUR)
    for c in cuts: d.remove(c)
    return d + adds
V = [("Current (3 extra turns, Bracket 4)", CUR),
     ("Keep Time Warp: Furnace + Mirror for TM, EX", sw([TM, EX], [FURN_, MIRR_])),
     ("Keep Temporal Mastery: Furnace + Mirror for TW, EX", sw([TW, EX], [FURN_, MIRR_])),
     ("Keep Expropriate: Furnace + Mirror for TW, TM", sw([TW, TM], [FURN_, MIRR_]))]
for x in ("Fact or Fiction", "Whirlwind of Thought", "Storm-Kiln Artist", "Settle the Wreckage", "Galvanic Iteration",
          "Lightning Bolt", "Reverberate", "Thousand-Year Storm"):
    V.append((f"Keep Time Warp: Furnace + {x} for TM, EX", sw([TM, EX], [FURN_, x])))
    V.append((f"Keep Temporal Mastery: Furnace + {x} for TW, EX", sw([TW, EX], [FURN_, x])))
JJ = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in V]
for i, ((pn, pool, w8), (lab, d)) in enumerate(JJ):
    if i % NP != P: continue
    assert len(d) == 99, (lab, len(d))
    r = pl_run(N, d, pool, w8)[0]
    print(f"{pn}\t{lab}\t{100*r['win']/N:.2f}", flush=True)
