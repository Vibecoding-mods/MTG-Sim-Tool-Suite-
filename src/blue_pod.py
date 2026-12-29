"""Kykar Flow (current list) in 4-player pods against Blue's logged decks (3 random of 8 each game).
Opponent numbers are estimates from the table log, not measured. Usage: python blue_pod.py N"""
import sys, io, contextlib
VERBOSE = len(sys.argv) > 2
BP_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
sys.argv = ["x", "1", "random", "0.01"]
with contextlib.redirect_stdout(io.StringIO()):
    exec(open("kykar_copiers.py", encoding="utf8").read().split(chr(10) + "DECK0 = DECK")[0])

# ---- new cards ----
K.card("Settle the Wreckage", 4, "inst", "redirect")      # held for an opponent's attack
K.card("Generous Gift", 3, "inst", "removal")
K.card("Empty the Warrens", 4, "sorc", "warrens")
K.PRIO["Generous Gift"] = 54; K.PRIO["Empty the Warrens"] = 70   # Warrens goes last in the turn
for n in ("Generous Gift", "Empty the Warrens"): K.VALUE[n] = 100 - K.PRIO[n]

bp_resolve = K.Game.resolve
def bp_resolve2(s, name, copy=False):
    r = bp_resolve(s, name, copy)
    if name == "Empty the Warrens": s.tokens(2 * max(1, s.spells_this_turn), 1, False)
    return r
K.Game.resolve = bp_resolve2

bp_answer = K.Game.answer
def bp_answer2(s, kind, spell=True):
    c = bp_answer(s, kind, spell)
    if c or kind != "combo": return c
    for n in ("Generous Gift", "Swords to Plowshares", "Path to Exile", "Wear // Tear"):   # kill Vito / Exquisite Blood
        if n in s.hand and s.cost(n) <= s.open_mana and s.r.random() < .6:
            s.open_mana -= s.cost(n); s.hand.remove(n); s.to_gy(n); return n
    return None
K.Game.answer = bp_answer2

SETTLE_AT = 8
bp_opp = K.Game.opp_turn
def bp_opp2(s, o):
    life0, cmd0 = s.life, getattr(s, "gp_cmd", 0)
    mana0 = s.open_mana
    bp_opp(s, o)
    lost = life0 - s.life
    combat_kill = s.result == "loss" and (s.cause or "").startswith(("combat", "commander"))
    if (combat_kill or lost >= SETTLE_AT or (lost >= 4 and s.life <= 15)) and "Settle the Wreckage" in s.hand and s.cost("Settle the Wreckage") <= mana0:
        s.hand.remove("Settle the Wreckage"); s.to_gy("Settle the Wreckage"); s.open_mana = max(0, s.open_mana - 4)
        s.life = life0; s.gp_cmd = cmd0; o.P *= .25; s.settles += 1
        if combat_kill: s.result = s.cause = None
K.Game.opp_turn = bp_opp2
bp_init = K.Game.__init__
def bp_init2(s, *a, **k):
    s.settles = 0; bp_init(s, *a, **k)
K.Game.__init__ = bp_init2

# ---- Blue's decks (estimates from the table log) ----
BLUE = {
    "Sythis (enchantress)":   dict(g1=0.6, g2=2.6, ev=.35, fb=.20, wipe=.03, rem=.12, ctr=.02, combo=.02, ct=10, gain=2, fort=1),
    "Edgar Markov (vampires)": dict(g1=2.0, g2=3.2, ev=.30, fb=.15, wipe=.015, rem=.12, ctr=.00, combo=.00, ct=99, gain=1, burn=1),
    "Y'shtola (Esper control)": dict(g1=0.6, g2=1.6, ev=.40, fb=.20, wipe=.08, rem=.20, ctr=.25, combo=.06, ct=8, gain=1),
    "Eriette (auras, Vito)":  dict(g1=0.8, g2=2.0, ev=.40, fb=.20, wipe=.03, rem=.15, ctr=.02, combo=.05, ct=8, gain=1, fort=1, burn=2),
    "Thurid (horses)":        dict(g1=1.0, g2=2.6, ev=.30, fb=.15, wipe=.04, rem=.14, ctr=.00, combo=.02, ct=10, gain=0, fort=1),
    "Adrix and Nev (tokens)": dict(g1=1.3, g2=3.0, ev=.15, fb=.05, wipe=.02, rem=.12, ctr=.05, combo=.01, ct=10, gain=0, exp=.20),
    "Kaalia (Mardu)":         dict(g1=1.2, g2=3.8, ev=.70, fb=.30, wipe=.03, rem=.14, ctr=.00, combo=.00, ct=99, gain=0),
    "T'Challa (W/U)":         dict(g1=1.0, g2=2.4, ev=.40, fb=.20, wipe=.04, rem=.15, ctr=.10, combo=.02, ct=10, gain=0),
}
K.ARCH.clear(); K.ARCH.update(BLUE)

def load(p):
    d = []
    for l in open(p, encoding="utf8"):
        l = l.strip()
        if not l: continue
        n, name = l.split(" ", 1)
        if name == "Kykar, Wind's Fury": continue
        name = {"Island": "Basic", "Mountain": "Basic", "Plains": "Basic",
                "Sanar, Unfinished Genius // Wild Idea": "Sanar, Unfinished Genius",
                "Inspired Skypainter // Maestro's Gift": "Inspired Skypainter"}.get(name, name)
        d += [name] * int(n)
    miss = sorted(set(x for x in d if x not in K.C)); assert not miss, miss
    assert len(d) == 99, len(d)
    return d

NOW = load(r"C:\Users\bruhm\Desktop\MTG\Decks\Kykar Flow.txt")
OLD = load("kykar_flow_pre_storm.txt")
def sw(d, add, cut):
    d = d[:]
    for c in cut: d.remove(c)
    return d + add
VARS = [("Before (Archer, Mind Stone, Kindred, Sentinel)", OLD), ("Now (Settle, Gift, Warrens, Consider)", NOW),
        ("Now, Esper Sentinel back for Consider", sw(NOW, ["Esper Sentinel"], ["Consider"])),
        ("Now, Kindred Discovery back for Warrens", sw(NOW, ["Kindred Discovery"], ["Empty the Warrens"])),
        ("Now, Mind Stone back for Generous Gift", sw(NOW, ["Mind Stone"], ["Generous Gift"])),
        ("Now, Firebrand Archer back for Settle", sw(NOW, ["Firebrand Archer"], ["Settle the Wreckage"]))]
for label, d in VARS:
    G = []
    pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    F0 = dict(F); r = K.run(BP_N, deck=d)
    K.Game.play = pl
    N = BP_N
    idle = 100 * (F["idle"] - F0["idle"]) / max(1, F["turns"] - F0["turns"])
    print(f"\n== {label}: win {100*r['res']['win']/N:.1f}%  loss {100*r['res']['loss']/N:.1f}%  timeout {100*r['res']['timeout']/N:.1f}%  "
          f"idle turns {idle:.1f}%  Settles/game {sum(g.settles for g in G)/N:.2f}", flush=True)
    if not VERBOSE: continue
    for o, (n, w) in sorted(r["vs"].items(), key=lambda kv: kv[1][1] / kv[1][0]):
        print(f"   with {o:26s} at the table: win {100*w/n:5.1f}%   ({n} games)")
    if not VERBOSE: continue
    tot = {}
    for k, v in r["causes"].items():
        if k and k != "timeout": tot[k] = v
    print("   losses: " + ", ".join(f"{k} {100*v/N:.1f}%" for k, v in sorted(tot.items(), key=lambda kv: -kv[1])[:10]))
