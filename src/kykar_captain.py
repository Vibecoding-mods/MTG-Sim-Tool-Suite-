"""Current Kykar list (FLOW-lite w/ Arcane Denial) with Drogskol Captain replacing each creature in turn."""
import sys
ARGN_CAP = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
src = open("kykar_flow.py", encoding="utf8").read().split("VARS = [")[0]
exec(src)

CAP = "Drogskol Captain"
K.card(CAP, 3, "creature", "captain")
K.PRIO[CAP] = 17; K.VALUE[CAP] = 83          # cast like the token makers

# Other Spirits +1/+1: Kykar's Spirits are the only 1-power flying tokens here (no Talrand)
cp_combat = K.Game.combat
def cp_combat2(s):
    if s.bf[CAP]:
        n = s.fly[0]; s.fly[1] += n
        try: return cp_combat(s)
        finally:
            s.fly[1] -= s.fly[0] if s.fly[0] < n else n   # undo the pump on survivors
            s.fly[1] = max(s.fly[1], 0.0)
    return cp_combat(s)
K.Game.combat = cp_combat2

# Captain is a removal target: same priority as Mondrak (after Kykar, Veyran, Jin)
cp_rem = K.Game.removal
def cp_rem2(s):
    if s.bf[CAP] and not s.kykar and not s.bf["Veyran, Voice of Duality"] and not s.bf["Jin-Gitaxias, Progress Tyrant"] \
            and not s.bf["Mondrak, Glory Dominus"]:
        if s.answer("removal"): return
        s.bf[CAP] = 0; s.to_gy(CAP); return
    cp_rem(s)
K.Game.removal = cp_rem2

CUR = load(r"C:\Users\bruhm\Desktop\MTG\Kykar FLOW-lite.txt")
CREATURES = sorted({c for c in CUR if C[c][1] == "creature"} | {"Esper Sentinel"})
VARS = [("current list", CUR)] + [(f"Captain for {c}", swap(CUR, [CAP], [c])) for c in CREATURES]
N = ARGN_CAP
POP = ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]
print(f"random pods, {N} games: win% random / popular pod | casts per turn | idle turns | combat dmg per game")
for label, d in VARS:
    for cp_k in F: F[cp_k] = 0
    cp_r = K.run(N, deck=d)
    cp_pop = K.run(N, deck=d, pod=POP)
    t = F["turns"]
    cd = cp_r["dmg"]["combat"] / N
    print(f"  {label:44s} win {100*cp_r['res']['win']/N:5.1f} / {100*cp_pop['res']['win']/N:5.1f}  casts {F['acts']/t:4.2f}  idle {100*F['idle']/t:4.1f}%  combat/game {cd:5.1f}", flush=True)
