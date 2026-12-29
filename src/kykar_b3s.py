"""Spirit support in Kykar Flow (2026-11-23 list): Geistlight Snare, Supreme Phantom, Mausoleum Wanderer. Mixed pool.
Snare: counter, costs 1 less with a Spirit (Kykar or a token) and 1 less with an enchantment; they pay 3 about 30% of the time.
Phantom: other Spirits +1/+1 (Kykar's tokens) in combat. Wanderer: on their turn its power is 1, so they pay 1 about 70% of the time.
Usage: python kykar_b3s.py N"""
import sys
N = int(sys.argv[1])
src = open("kykar_b3l.py", encoding="utf8").read().split('SWI = "Swarm Intelligence"')[0]
a = 'NOW = load(r"C:\\Users\\bruhm\\Desktop\\MTG\\Decks\\Kykar Flow.txt")'
assert a in src
src = src.replace(a, 'exec(open("_b3o_new.py", encoding="utf8").read())\n' + a)
src = src.replace('assert AV in NOW and SV in NOW and RE in NOW and "Gamble" in NOW', 'pass')
sys.argv = ["x", str(N)]
exec(src)
GS, SP, MW = "Geistlight Snare", "Supreme Phantom", "Mausoleum Wanderer"
K.card(GS, 3, "inst", "counter"); K.card(SP, 2, "creature", "phantom"); K.card(MW, 1, "creature", "wanderer")
for n, p in ((GS, 99), (SP, 22), (MW, 30)): K.PRIO[n] = p; K.VALUE[n] = 100 - p

def s_spirits(s): return s.fly[0] + s.sfly[0] + (1 if s.kykar else 0)
def s_snare_cost(s):
    return 3 - (1 if s_spirits(s) else 0) - (1 if any(s.bf[n] and K.C[n][1] == "ench" for n in s.bf) else 0)

s_an = K.Game.answer
def s_answer(s, kind, spell=True):
    c = s_an(s, kind, spell)
    if c: return c
    if GS in s.hand and s.open_mana >= s_snare_cost(s):
        s.open_mana -= s_snare_cost(s); s.hand.remove(GS); s.to_gy(GS); s.gs_n = getattr(s, "gs_n", 0) + 1
        if s.r.random() < .7: s.gs_ok = getattr(s, "gs_ok", 0) + 1; return GS
        return None
    if spell and s.bf[MW] and kind in ("wipe", "combo"):
        s.bf[MW] -= 1; s.to_gy(MW); s.mw_n = getattr(s, "mw_n", 0) + 1
        if s.r.random() < .3: s.mw_ok = getattr(s, "mw_ok", 0) + 1; return MW
    return None
K.Game.answer = s_answer

s_cb = K.Game.combat
def s_combat(s):
    if not s.bf[SP]: return s_cb(s)
    k = s.bf[SP]
    a0, b0 = s.fly[0], s.sfly[0]
    s.fly[1] += a0 * k; s.sfly[1] += b0 * k
    s_cb(s)
    s.fly[1] -= min(a0, s.fly[0]) * k; s.sfly[1] -= min(b0, s.sfly[0]) * k
    s.fly[1] = max(s.fly[1], s.fly[0]); s.sfly[1] = max(s.sfly[1], s.sfly[0])
    s.sp_n = getattr(s, "sp_n", 0) + 1
K.Game.combat = s_combat

def sw2(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
V = [("Your list", NOW)]
for add in (GS, SP, MW):
    for cut in ("Guttersnipe", "Remove Enchantments", "Reiterate", "Akroma's Vengeance") + (("Render Silent",) if add == GS else ()):
        V.append((f"{add} for {cut}", sw2(NOW, [(cut, add)])))
print(f"{'':44s}{'mixed':>8s}   per game: Snare cast/worked, Phantom combats, Wanderer sac/worked", flush=True)
for label, d in V:
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N, deck=d); K.Game.play = pl
    f = lambda k: sum(getattr(g, k, 0) for g in G) / N
    print(f"{label:44s}{100*r['res']['win']/N:7.2f}%   {f('gs_n'):.2f}/{f('gs_ok'):.2f}  {f('sp_n'):.2f}  {f('mw_n'):.2f}/{f('mw_ok'):.2f}", flush=True)
