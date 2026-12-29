"""Kykar v4 + planeswalkers. New walkers can be attacked off the board (15% per opponent turn)."""
import sys, statistics
sys.argv_n = 0
exec(open("kykar_ench.py", encoding="utf8").read().split("V2 = load(")[0])
card("Ral, Crackling Wit", 4, "pw", "ralcw")
card("The Wandering Emperor", 4, "pw", "emperor")
card("Narset, Parter of Veils", 3, "pw", "narset")
card("Jaya Ballard", 5, "pw", "jaya")
# Saheeli, Sublime Artificer is already in the base sim (servo per noncreature spell)
for n, p in (("Ral, Crackling Wit", 14), ("The Wandering Emperor", 14), ("Narset, Parter of Veils", 17), ("Jaya Ballard", 18)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p
NEW = ("Ral, Crackling Wit", "The Wandering Emperor", "Narset, Parter of Veils", "Jaya Ballard", "Saheeli, Sublime Artificer")
pw_oc = K.Game.on_cast
def pw_on_cast(s, name, copy=False):
    pw_oc(s, name, copy)
    if not copy and K.C[name][1] != "creature" and s.bf["Ral, Crackling Wit"] and name != "Ral, Crackling Wit":
        s.loy["ral"] += 1
K.Game.on_cast = pw_on_cast
pw_oe = K.Game.enter_permanent
def pw_enter(s, name):
    pw_oe(s, name)
    if name == "Ral, Crackling Wit": s.loy["ral"] = 4
    if name == "Narset, Parter of Veils": s.loy["narset"] = 5
    if name == "The Wandering Emperor": s.loy["emp"] = 3
K.Game.enter_permanent = pw_enter
pw_ot = K.Game.our_turn
def pw_our_turn(s):
    if s.bf["Jaya Ballard"]: s.jaya = True
    pw_ot(s)
    if s.result: return
    if s.bf["Ral, Crackling Wit"]:
        if s.loy["ral"] >= 6: s.loy["ral"] -= 3; s.draw(3); s.discard_worst(); s.discard_worst(); s.draw(0)
        else: s.loy["ral"] += 1; s.tokens(1, 1, False)
    if s.bf["The Wandering Emperor"]:
        big = max((o.P for o in s.alive_opps()), default=0)
        if big >= 15 and s.loy["emp"] >= 2: s.loy["emp"] -= 2; max(s.alive_opps(), key=lambda o: o.P).P *= .88; s.life += 2
        elif s.loy["emp"] >= 2: s.loy["emp"] -= 1; s.tokens(1, 2, False)
        else: s.loy["emp"] += 1
    if s.bf["Narset, Parter of Veils"] and s.loy["narset"] >= 2:
        s.loy["narset"] -= 2
        if s.r.random() < .85: s.draw(1)
K.Game.our_turn = pw_our_turn
# Jaya: +RRR for instants/sorceries each turn (added to the pool at the start of the main phase)
pw_om = K.Game.main_phase
def pw_main_phase(s):
    if s.bf["Jaya Ballard"]: s.pool += 3
    pw_om(s)
K.Game.main_phase = pw_main_phase
pw_oo = K.Game.opp_turn
def pw_opp_turn(s, o):
    pw_oo(s, o)
    if s.result or s.goldfish: return
    if s.bf["Narset, Parter of Veils"]: o.P = max(0, o.P - .15)      # fewer cards for them
    for n in NEW:
        if s.bf[n] and s.r.random() < .15: s.bf[n] = 0; s.to_gy(n); break
K.Game.opp_turn = pw_opp_turn
pw_oi = K.Game.__init__
def pw_init(s, *a, **k):
    from collections import Counter as Ct
    s.loy = Ct(); s.jaya = False; pw_oi(s, *a, **k)
K.Game.__init__ = pw_init

V4 = load("kykar_final_v4.txt")
CUT = "Guardian of Faith"
VARS = [("v4 (current)", V4)] + [(f"+ {n.split(',')[0]} (cut {CUT})", swap(V4, [n], [CUT]))
        for n in ("Saheeli, Sublime Artificer", "Ral, Crackling Wit", "The Wandering Emperor", "Narset, Parter of Veils", "Jaya Ballard")] + [
        ("+ Saheeli + Ral CW (cut Guardian, Fellwar Stone)", swap(V4, ["Saheeli, Sublime Artificer", "Ral, Crackling Wit"], [CUT, "Fellwar Stone"])),
        ("+ Saheeli + Ral CW + Emperor (cut 3)", swap(V4, ["Saheeli, Sublime Artificer", "Ral, Crackling Wit", "The Wandering Emperor"], [CUT, "Fellwar Stone", "Consider"]))]
N = 3000
print(f"{N} games; win% random pods / popular pod / neutral targeting", flush=True)
for label, d in VARS:
    assert len(d) == 99
    out = []
    for fair, pod in [(False, None), (False, ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]), (True, None)]:
        K.FAIR = fair; out.append(100 * K.run(N, pod=pod, deck=d)["res"]["win"] / N)
    K.FAIR = False
    g = K.run(N // 2, goldfish=True, deck=d); gw = sorted(g["win_turns"])
    print(f"  {label:48s} {out[0]:5.1f}  {out[1]:5.1f}  {out[2]:5.1f}   goldfish kill rnd {statistics.median(gw)}  by rnd 9 {100*sum(x<=9 for x in gw)/len(gw):4.1f}%", flush=True)
