import sys
sys.argv = [sys.argv[0], "0"]
src = open("kykar_ramp.py", encoding="utf8").read().split(chr(10) + "V5 = load(")[0]
exec(src)
V5 = load("kykar_final_v5.txt")
C4 = ["Consider", "Arcane Denial", "Deflecting Palm", "Experimental Augury"]; C6 = C4 + ["Reflect Damage", "Brainstorm"]
F = {"turns": 0, "idle": 0, "acts": 0, "draws": 0}
fl_turn = K.Game.our_turn
def fl_turn2(s):
    h0 = len(s.lib); fl_turn(s)
    if s.round <= 12:
        F["turns"] += 1; n = s.spells_this_turn + s.creature_casts
        F["acts"] += n; F["idle"] += n == 0; F["draws"] += h0 - len(s.lib)
    s.creature_casts = 0
K.Game.our_turn = fl_turn2
fl_cast = K.Game.cast
def fl_cast2(s, name, sac_ok=False, x=0):
    ok = fl_cast(s, name, sac_ok, x)
    if ok and C[name][1] not in K.SPELL: s.creature_casts = getattr(s, "creature_casts", 0) + 1
    return ok
K.Game.cast = fl_cast2
fl_oi = K.Game.__init__
def fl_fi(s, *a, **k): s.creature_casts = 0; fl_oi(s, *a, **k)
K.Game.__init__ = fl_fi
VARS = [("v5 (current)", V5),
  ("control: Opt/Ponder/Preordain/Talisman", swap(V5, ["Opt", "Ponder", "Preordain", "Talisman of Creativity"], C4)),
  ("R3 draw: Whirlwind+Kindred+Seasoned Pyro+Windfall", swap(V5, ["Whirlwind of Thought", "Kindred Discovery", "Seasoned Pyromancer", "Unexpected Windfall"], C4)),
  ("R4 mix: Birgi+Whirlwind+Talisman+Seasoned Pyro", swap(V5, [BI, "Whirlwind of Thought", "Talisman of Creativity", "Seasoned Pyromancer"], C4)),
  ("FLOW: Whirlwind+Kindred+Birgi+Seasoned+Windfall+Talisman (cut 6)", swap(V5, ["Whirlwind of Thought", "Kindred Discovery", BI, "Seasoned Pyromancer", "Unexpected Windfall", "Talisman of Creativity"], C6)),
  ("FLOW-lite: Whirlwind+Kindred+Talisman+Opt (cut 4)", swap(V5, ["Whirlwind of Thought", "Kindred Discovery", "Talisman of Creativity", "Opt"], C4))]
N = 3000
print("random pods, 3000 games: win% | spells+permanents cast per turn | turns doing nothing | cards drawn per turn (rounds 1-12)")
for label, d in VARS:
    for k in F: F[k] = 0
    r = K.run(N, deck=d)
    t = F["turns"]
    print(f"  {label:66s} win {100*r['res']['win']/N:5.1f}  casts/turn {F['acts']/t:4.2f}  idle {100*F['idle']/t:4.1f}%  draws/turn {F['draws']/t:4.2f}", flush=True)
