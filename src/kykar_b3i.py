"""Kykar Flow, original vs Bracket-3 remake, against Blue's logged decks, the top 20 precons, and a mixed pool.
Usage: python kykar_b3.py N"""
import sys
N = int(sys.argv[1]); sys.argv = ["x", "1"]
exec(open("blue_pod.py", encoding="utf8").read().split("NOW = load(")[0])
from precons import PRECONS
LOGGED = dict(BLUE)

# ---- Anthropological Mission (already in the list) ----
AM = "Anthropological Mission"
K.card(AM, 3, "ench", "mission"); K.PRIO[AM] = K.PRIO.get("Whirlwind of Thought", 7); K.VALUE[AM] = 100 - K.PRIO[AM]

# ---- new cards ----
VIVI, MIZ, NORN, TAL = "Vivi Ornitier", "Mizzix's Mastery", "Elesh Norn, Mother of Machines", "Stormchaser's Talent"
K.card(VIVI, 3, "creature", "vivi"); K.card(MIZ, 4, "sorc", "mizzix"); K.card(NORN, 5, "creature", "norn"); K.card(TAL, 1, "ench", "talent")
for n, p in ((VIVI, 14), (NORN, 13), (TAL, 17), (MIZ, 99)): K.PRIO[n] = p; K.VALUE[n] = 100 - p

oc = K.Game.on_cast
def oc2(s, name, copy=False):
    oc(s, name, copy)
    if s.result or copy: return
    typ = K.C[name][1]
    if typ != "creature" and name != AM and s.bf[AM]:
        s.am_q = getattr(s, "am_q", 0) + 1; s.draw(1)
        if s.am_q < 3: s.discard_worst()
    v = 2 if (typ in K.SPELL and s.bf["Veyran, Voice of Duality"]) else 1
    if typ != "creature" and s.bf[VIVI]:
        s.vivi = getattr(s, "vivi", 0) + v; s.hurt_all(v, "vivi")
    if typ in K.SPELL and getattr(s, "tal", 0) >= 3 and s.bf[TAL]: s.tokens(v, 1, False)      # Class gone (removal/sweep) -> no more Otters (was: stale s.tal)
K.Game.on_cast = oc2

tk = K.Game.tokens
def tk2(s, n, power, fly):
    tk(s, n, power, fly)
    if s.bf[NORN] and n > 0:     # Elesh Norn: each token's Impact Tremors / Warleader's Call trigger happens twice
        t = (1 if s.bf["Impact Tremors"] else 0) + (1 if s.bf["Warleader's Call"] else 0)
        if t: s.hurt_all(n * s.mult() * t, "norn")
K.Game.tokens = tk2

ep = K.Game.enter_permanent
def ep2(s, name):
    ep(s, name)
    if name == TAL: s.tal = 1; s.tokens(1, 1, False)
    if name == VIVI: s.vivi = 0
K.Game.enter_permanent = ep2

def wants_wrap(f):
    def w(s, name):
        if name == MIZ: return False      # handled after the main phase
        return f(s, name)
    return w
K.Game.wants = wants_wrap(K.Game.wants)

GOOD = ("Time Warp", "Temporal Mastery", "Alchemist's Gambit", "Crackle with Power", "Whirlwind of Thought", "Expressive Iteration")
mp = K.Game.main_phase
def mp2(s):
    mp(s)
    if s.result: return
    again = False
    if s.bf[VIVI] and getattr(s, "vivi", 0):               # Vivi: once a turn, mana equal to its power
        s.pool += s.vivi; again = True
    lvl = getattr(s, "tal", 0)
    if s.bf[TAL] and lvl == 1 and s.avail() >= 4:
        back = next((g for g in GOOD if g in s.gy), None) or max((g for g in s.gy if K.C[g][1] in K.SPELL), key=lambda g: K.VALUE.get(g, 1), default=None)      # best spell, not the oldest
        if back: s.pay(4); s.gy.remove(back); s.hand.append(back); s.tal = 2; again = True
    elif s.bf[TAL] and lvl == 2 and s.avail() >= 6: s.pay(6); s.tal = 3; again = True
    if MIZ in s.hand and s.avail(True) >= 8:
        spells = [g for g in s.gy if K.C[g][1] in K.SPELL and g != "Crackle with Power"]
        if len(spells) >= 5:
            s.pay(8, True); s.hand.remove(MIZ); s.on_cast(MIZ); s.miz = getattr(s, "miz", 0) + 1
            for g in spells:
                s.gy.remove(g); s.on_cast(g); s.resolve(g)     # copies are cast: Kykar, Vivi, Young Pyro all trigger
                if s.result: return
            again = True
    if again: mp(s)
K.Game.main_phase = mp2

OJER, MYS = "Ojer Taq, Deepest Foundation", "Murmuring Mystic"
K.card(OJER, 6, "creature", "ojer"); K.card(MYS, 4, "creature", "mystic")
K.PRIO[OJER] = 12; K.PRIO[MYS] = 16
for n in (OJER, MYS): K.VALUE[n] = 100 - K.PRIO[n]
tk3 = K.Game.tokens
def tk4(s, n, power, fly):
    if s.bf[OJER] and n > 0: n *= 3
    tk3(s, n, power, fly)
K.Game.tokens = tk4
oc3 = K.Game.on_cast
def oc4(s, name, copy=False):
    oc3(s, name, copy)
    if s.result or copy: return
    if s.bf[MYS] and K.C[name][1] in K.SPELL:
        s.tokens(2 if s.bf["Veyran, Voice of Duality"] else 1, 1, True)
K.Game.on_cast = oc4

NOW = load(r"C:\Users\bruhm\Desktop\MTG\Decks\Kykar Flow.txt")
def sw(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
SWAPS = [("Mindsplice Apparatus", VIVI), ("Big Score", MIZ), ("Ral, Storm Conduit", NORN), ("Merchant Scroll", TAL)]
KR = "Krenko, Mob Boss"
K.card(KR, 4, "creature", "krenko"); K.PRIO[KR] = 12; K.VALUE[KR] = 88
ep7 = K.Game.enter_permanent
def ep8(s, name):
    ep7(s, name)
    if name == KR: s.gob = 1; s.kr_turn = s.turn
K.Game.enter_permanent = ep8
rs7 = K.Game.resolve
def rs8(s, name, copy=False):
    g0 = s.creatures(); rs7(s, name, copy)
    if name == "Empty the Warrens" and s.bf[KR]: s.gob = getattr(s, "gob", 1) + max(0, s.creatures() - g0)
K.Game.resolve = rs8
mp7 = K.Game.main_phase
def mp8(s):
    if s.bf[KR] and getattr(s, "kr_turn", 0) < s.turn:
        x = int(min(getattr(s, "gob", 1), 200)); c0 = s.creatures()
        s.tokens(x, 1, False); s.gob = x + (s.creatures() - c0); s.krenko = getattr(s, "krenko", 0) + 1
    mp7(s)
K.Game.main_phase = mp8
wp7 = K.Game.wipe
def wp8(s):
    r = wp7(s)
    if r is None: s.gob = 1 if s.bf[KR] else 0
    return r
K.Game.wipe = wp8
rm7 = K.Game.removal
def rm8(s):
    if s.bf[KR] and s.r.random() < .5:
        if s.answer("removal"): return
        s.bf[KR] = 0; s.to_gy(KR); s.gob = 0; return
    rm7(s)
K.Game.removal = rm8

BASE = NOW
PUR, DV, ASC, PHAN, STAR = "Purphoros, God of the Forge", "Divine Visitation", "Jeskai Ascendancy", "Supreme Phantom", "Starfield Mystic"
K.card(PUR, 4, "ench", "purph"); K.card(DV, 5, "ench", "dv"); K.card(ASC, 3, "ench", "asc")
K.card(PHAN, 2, "creature", "phantom"); K.card(STAR, 2, "creature", "starfield")
for n, p in ((PUR, 11), (DV, 12), (ASC, 12), (PHAN, 15), (STAR, 6)): K.PRIO[n] = p; K.VALUE[n] = 100 - p
tk9 = K.Game.tokens
def tk10(s, n, power, fly):
    if s.bf[DV] and n > 0: power, fly = 4, True        # Divine Visitation: every token is a 4/4 flying Angel
    tk9(s, n, power, fly)
    # Purphoros: handled ONLY by kykar_bonus.bx_tokens (this layer also dealt 2/token -> 4 per token; fixed 2026-12-28)
K.Game.tokens = tk10
oc9 = K.Game.on_cast
def oc10(s, name, copy=False):
    oc9(s, name, copy)
    return      # Jeskai Ascendancy trigger (+1 asc, loot) is handled ONLY by kykar_engine.en_on_cast (this layer doubled it; fixed 2026-12-28)
K.Game.on_cast = oc10
co9 = K.Game.cost
def co10(s, name):
    c = co9(s, name)
    if s.bf[STAR] and name in K.C and K.C[name][1] == "ench": c = max(0, c - 1)
    return c
K.Game.cost = co10
ot9 = K.Game.our_turn
def ot10(s):
    s.asc = 0; ot9(s)
K.Game.our_turn = ot10
cb9 = K.Game.combat
def cb10(s):
    extra = (1 if s.bf[PHAN] else 0)      # Ascendancy's +1/+1 per cast is applied ONLY via s.bonus in kykar_engine.en_combat2 (this layer pumped a second time; fixed 2026-12-28)
    if extra and s.fly[0]:
        s.fly[1] += extra * s.fly[0]
        cb9(s)
        if s.fly[0] >= 0: s.fly[1] = max(s.fly[0], s.fly[1] - extra * s.fly[0])
    else: cb9(s)
K.Game.combat = cb10

NOWL = NOW
MYS_ = "Murmuring Mystic"
V = [("Now: Murmuring Mystic", NOWL)] + [(n, sw(NOWL, [(MYS_, n)])) for n in
     (PUR, DV, ASC, "Mentor of the Meek", PHAN, STAR)]
POOLS = [("logged", LOGGED), ("precons", PRECONS), ("mixed", {**LOGGED, **PRECONS})]
print(f"{'':30s}" + "".join(f"{p:>10s}" for p, _ in POOLS), flush=True)
for label, d in V:
    row = []
    for pname, pool in POOLS:
        K.ARCH.clear(); K.ARCH.update(pool)
        r = K.run(N, deck=d); row.append(100 * r["res"]["win"] / N)
    print(f"{label:30s}" + "".join(f"{w:9.1f}%" for w in row), flush=True)
