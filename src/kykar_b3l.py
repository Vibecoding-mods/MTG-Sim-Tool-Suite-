"""Kykar Flow: Farewell vs Akroma's Vengeance, then Teferi's Protection / Mystical Tutor in the open Game Changer slot.
Builds on kykar_b3i.py (Ascendancy, Talent, Krenko...) and adds Reiterate, Supreme Verdict, Akroma's Vengeance, Teferi's.
Usage: python kykar_b3j.py N"""
import sys, builtins
N = int(sys.argv[1])
_open = builtins.open
class _S:
    def __init__(s, t): s.t = t
    def read(s): return s.t
    def __enter__(s): return s
    def __exit__(s, *a): pass
def op(p, *a, **k):
    f = _open(p, *a, **k)
    if str(p).endswith("kykar_sim.py"):                # Swarm Intelligence: copy every instant/sorcery we cast
        t = f.read(); f.close()
        old = "if s.ralsc_copy: s.ralsc_copy = False; copies += 1"
        assert old in t
        t = t.replace(old, old + '\n            if s.bf["Swarm Intelligence"]: copies += s.bf["Swarm Intelligence"]; s.sw = getattr(s, "sw", 0) + 1')
        old2 = '"Warleader\'s Call", "Rhystic Study", "Ghostly Prison"]'
        assert old2 in t
        t = t.replace(old2, '"Warleader\'s Call", "Rhystic Study", "Swarm Intelligence", "Ghostly Prison"]')
        return _S(t)
    if str(p).endswith("kykar_user_sim.py"):          # Reiterate holds up a copy like Galvanic does
        t = f.read(); f.close()
        old = '"Expansion // Explosion","Galvanic Iteration"):'
        assert old in t; return _S(t.replace(old, '"Expansion // Explosion","Galvanic Iteration","Reiterate"):'))
    if str(p).endswith("kykar_copiers.py"):
        t = f.read(); f.close()
        old = 'COPIERS = ("Reverberate", "Galvanic Iteration",'
        assert old in t; return _S(t.replace(old, 'COPIERS = ("Reverberate", "Galvanic Iteration", "Reiterate",'))
    return f
builtins.open = op
src = _open("kykar_b3i.py", encoding="utf8").read()
head, tail = src.split('NOW = load(r"', 1)
tail = tail.split("\n", 1)[1].split("NOWL = NOW")[0]
sys.argv = ["x", str(N)]
exec(head)
builtins.open = _open

RE, SV, AV, TP, MT = "Reiterate", "Supreme Verdict", "Akroma's Vengeance", "Teferi's Protection", "Mystical Tutor"
K.card(RE, 3, "inst", "copy")
K.card(SV, 4, "sorc", "farewell")
K.card(AV, 6, "sorc", "vengeance")
K.card(TP, 3, "inst", "protect")
for n, p in ((RE, 40), (SV, 33), (AV, 33), (TP, 30)): K.PRIO[n] = p; K.VALUE[n] = 100 - p
tgJ = K.Game.to_gy
def tg2J(s, name):
    if name == RE and s.avail(True) >= 3 and getattr(s, "rb_turn", -1) != s.turn:   # buyback, once a turn
        s.rb_turn = s.turn; s.pay(3, True); s.hand.append(name); s.rb = getattr(s, "rb", 0) + 1; return
    return tgJ(s, name)
K.Game.to_gy = tg2J

def mineJ(s): return s.fly[1] + s.gr[1] + s.sfly[1] + s.sgr[1]
def bigJ(s): return max((o.P for o in s.alive_opps()), default=0)
def enginesJ(s): return sum(1 for n in s.bf if s.bf[n] and K.C[n][1] in ("ench", "art"))
wnJ = K.Game.wants
def wantsJ(s, name):
    if name == AV:   # no modes: only when the table is far ahead and we have little to lose
        return not s.goldfish and bigJ(s) >= 20 and mineJ(s) < bigJ(s) * .4 and enginesJ(s) <= 2
    return wnJ(s, name)
K.Game.wants = wantsJ
rsJ = K.Game.resolve
def resolveJ(s, name, copy=False):
    if name == SV:          # creatures only: their artifacts/enchantments stay (Farewell's modes take more)
        rsJ(s, name, copy)
        for o in s.alive_opps(): o.P = o.P / .15 * .25
        return
    rsJ(s, name, copy)
    # Akroma's Vengeance resolution (wipe of our own board, opp P x.15, Kykar tax) lives ONLY in kykar_hp.hp_resolve (tag akroma_v);
    # this older branch applied the wipe a second time with P x.1 (opp board x.015 in total; fixed 2026-12-28)
K.Game.resolve = resolveJ
mpJ = K.Game.main_phase
def mp2J(s):
    mpJ(s)
    if s.result: return
    # (Vengeance cycling {3}: kykar_hp.hp_main only; this layer had a second cycle rule)
K.Game.main_phase = mp2J
anJ = K.Game.answer
def answerJ(s, kind, spell=True):
    c = anJ(s, kind, spell)
    if c: return c
    if kind == "wipe" and TP in s.hand and s.open_mana >= 3:
        s.open_mana -= 3; s.hand.remove(TP); s.to_gy(TP); s.tp = getattr(s, "tp", 0) + 1
        return TP
    return None
K.Game.answer = answerJ

GA = "Gamble"
K.card(GA, 1, "sorc", "gamble"); K.PRIO[GA] = 27; K.VALUE[GA] = 73
ENG = ["Arcane Bombardment", "Impact Tremors", "Anointed Procession", "Warleader's Call", "Jeskai Ascendancy"]
FIN = ["Time Warp", "Alchemist's Gambit", "Crackle with Power", "Empty the Warrens"]
wnK = K.Game.wants
def wantsK(s, name):
    if name == GA: return len(s.hand) <= 4 or not any(s.bf[e] for e in ENG[:3])   # small hand: less to lose to the random discard
    return wnK(s, name)
K.Game.wants = wantsK
rsK = K.Game.resolve
def resolveK(s, name, copy=False):
    rsK(s, name, copy)
    if name == GA:
        pick = next((e for e in ENG if e in s.lib and not s.bf[e] and e not in s.hand), None) if sum(s.bf[e] for e in ENG) < 2 \
            else next((f for f in FIN if f in s.lib), None)
        pick = pick or next((e for e in ENG if e in s.lib), None)
        if pick: s.lib.remove(pick); s.hand.append(pick)
        if s.hand:
            d = s.r.choice(s.hand); s.hand.remove(d); s.to_gy(d)
            s.gl = getattr(s, "gl", 0) + (d == pick)
K.Game.resolve = resolveK
NOW = load(r"C:\Users\bruhm\Desktop\MTG\Decks\Kykar Flow.txt")
exec(tail)
assert AV in NOW and SV in NOW and RE in NOW and "Gamble" in NOW

SWI = "Swarm Intelligence"
K.card(SWI, 7, "ench", "swarm"); K.PRIO[SWI] = 14; K.VALUE[SWI] = 86
assert GA in NOW
V = [("Now (no Swarm)", NOW), ("Swarm for Consider", sw(NOW, [("Consider", SWI)])),
     ("Swarm for Mindsplice Apparatus", sw(NOW, [("Mindsplice Apparatus", SWI)]))]
POOLS = [("logged", LOGGED), ("precons", PRECONS), ("mixed", {**LOGGED, **PRECONS})]
print(f"{'':34s}" + "".join(f"{p:>10s}" for p, _ in POOLS) + "   Swarm copies/game", flush=True)
for label, d in V:
    row = []; extra = ""
    for pname, pool in POOLS:
        K.ARCH.clear(); K.ARCH.update(pool)
        G = []; pl = K.Game.play
        def pl2(s, _p=pl):
            g = _p(s); G.append(g); return g
        K.Game.play = pl2
        r = K.run(N, deck=d); K.Game.play = pl
        row.append(100 * r["res"]["win"] / N)
        if pname == "mixed": extra = f"   {sum(getattr(g,'sw',0) for g in G)/N:6.2f}"
    print(f"{label:34s}" + "".join(f"{w:9.1f}%" for w in row) + extra, flush=True)
