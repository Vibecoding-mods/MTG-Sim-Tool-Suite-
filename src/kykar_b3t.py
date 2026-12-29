"""Damage multipliers / threats in Kykar Flow (2026-11-23 list): Torbran, Twinflame Tyrant, Fiery Emancipation, Terror of the Peaks.
Torbran: +2 per damage event from red sources (Tremors/Warleader's pings, Guttersnipe, Crackle, Ral). Not combat.
Twinflame: x2 on all our damage to opponents. Fiery: x3. Terror: each token that enters deals its power to a target.
All four can be countered (they count as key spells) and draw half of the opponents' spot removal away from Kykar.
Usage: python kykar_b3t.py N"""
import sys
N = int(sys.argv[1])
src = open("kykar_b3l.py", encoding="utf8").read().split('SWI = "Swarm Intelligence"')[0]
a = 'NOW = load(r"C:\\Users\\bruhm\\Desktop\\MTG\\Decks\\Kykar Flow.txt")'
assert a in src
src = src.replace(a, 'exec(open("_b3o_new.py", encoding="utf8").read())\n' + a)
src = src.replace('assert AV in NOW and SV in NOW and RE in NOW and "Gamble" in NOW', 'pass')
sys.argv = ["x", str(N)]
exec(src)
TOR, TWI, FIE, TER = "Torbran, Thane of Red Fell", "Twinflame Tyrant", "Fiery Emancipation", "Terror of the Peaks"
K.card(TOR, 4, "creature", "doubler"); K.card(TWI, 5, "creature", "doubler"); K.card(FIE, 6, "ench", "doubler"); K.card(TER, 5, "creature", "doubler")
for n, p in ((TOR, 15), (TWI, 15), (FIE, 15), (TER, 15)): K.PRIO[n] = p; K.VALUE[n] = 100 - p
THREATS = (TOR, TWI, FIE, TER)
# events per point of damage, by source: tremors pings are 1 each, Guttersnipe 2 each, Crackle one per target
EV = {"tremors": 1.0, "pingers": 0.5, "crackle": None, "ral": 1.0}

t_hurt = K.Game.hurt
def t_hurt2(s, o, x, src):
    if x > 0 and o.alive:
        if s.bf[TOR] and src in EV:
            x += 2 * (1 if EV[src] is None else x * EV[src])
        if s.bf[TWI]: x *= 2
        if s.bf[FIE]: x *= 3
        if s.bf[TOR] or s.bf[TWI] or s.bf[FIE]: s.t_on = True
    t_hurt(s, o, x, src)
K.Game.hurt = t_hurt2

t_tok = K.Game.tokens
def t_tok2(s, n, power, fly):
    t_tok(s, n, power, fly)
    if s.bf[TER] and n > 0 and not s.result:
        tg = s.target()
        if tg: s.hurt(tg, n * s.mult() * power, "terror")
K.Game.tokens = t_tok2

t_rem = K.Game.removal
def t_rem2(s):
    hit = [t for t in THREATS if s.bf[t] and K.C[t][1] == "creature"]
    if hit and s.r.random() < .5:
        if s.answer("removal"): return
        s.bf[hit[0]] = 0; s.to_gy(hit[0]); s.t_bait = getattr(s, "t_bait", 0) + 1
        return
    t_rem(s)
K.Game.removal = t_rem2

def sw2(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
V = [("Your list", NOW)]
for add in THREATS:
    for cut in ("Guttersnipe", "Remove Enchantments", "Reiterate", "Akroma's Vengeance"):
        V.append((f"{add.split(',')[0]} for {cut}", sw2(NOW, [(cut, add)])))
print(f"{'':42s}{'mixed':>8s}  {'kill rd':>7s}   games with it online / removal it soaked", flush=True)
for label, d in V:
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N, deck=d); K.Game.play = pl
    W = [g for g in G if g.result == "win"]
    f = lambda k: sum(getattr(g, k, 0) for g in G) / N
    print(f"{label:42s}{100*r['res']['win']/N:7.2f}%  {sum(g.round for g in W)/max(1,len(W)):7.2f}   {f('t_on'):.2f} / {f('t_bait'):.2f}", flush=True)
