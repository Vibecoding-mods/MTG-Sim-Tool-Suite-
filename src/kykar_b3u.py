"""Every threat suggestion in one run (mixed pool), each for Guttersnipe; Hullbreaker also for the other weak slots.
Adds on top of kykar_b3t.py (Torbran, Twinflame, Fiery, Terror):
  Hullbreaker Horror: 7 mana, can't be countered, 7/8 on the ground. Any spell we cast bounces one of their spells:
    on their turn a cheap instant from hand (Opt, Consider, Swords...) bounces their wipe, removal or combo spell.
    On our turn each spell bounces a permanent from the biggest board (that board -10%, up to 4 a turn).
  Dictate of the Twin Gods: x2 on our damage AND on every attack, including the ones at us.
  Adeline: her attack makes a 1/1 per opponent (Tremors pings) and she hits for half our creature count.
  Moonshaker Cavalry: 8 mana, cast with 4+ creatures; that combat the team flies with +X/+X (X = creatures).
  Cathars' Crusade: base model (+1/+1 per creature entering). Sigil of the Empty Throne: a 4/4 flying Angel per enchantment cast.
Usage: python kykar_b3u.py N"""
import sys
N = int(sys.argv[1])
exec(open("kykar_b3t.py", encoding="utf8").read().split("def sw2(d, pairs):")[0])
HB, DIC, ADE, MOO, CRU, SIG = ("Hullbreaker Horror", "Dictate of the Twin Gods", "Adeline, Resplendent Cathar",
                               "Moonshaker Cavalry", "Cathars' Crusade", "Sigil of the Empty Throne")
K.card(HB, 7, "creature", "hull"); K.card(DIC, 5, "ench", "doubler"); K.card(ADE, 3, "creature", "adeline")
K.card(MOO, 8, "creature", "moon"); K.card(SIG, 5, "ench", "sigil")
for n, p in ((HB, 15), (DIC, 15), (ADE, 18), (MOO, 15), (CRU, 16), (SIG, 16)): K.PRIO[n] = p; K.VALUE[n] = 100 - p
CHEAP = ("Opt", "Consider", "Brainstorm", "Swords to Plowshares", "Path to Exile", "Reverberate", "Wear // Tear",
         "Frantic Search", "Remove Enchantments", "Arcane Denial", "Counterspell", "Render Silent", "Clever Concealment")

def u_bounce_spell(s):
    """Hullbreaker on their turn: cast the cheapest instant we can afford to bounce their spell."""
    return False      # Hullbreaker Horror is modelled ONLY by kykar_hz.py (hz_*, switched by UNI_HORROR); this older copy gave a second body and a second bounce (fixed 2026-12-28)
    for c in sorted((c for c in s.hand if c in CHEAP), key=lambda c: s.cost(c)):
        if s.cost(c) <= s.open_mana:
            s.open_mana -= s.cost(c); s.hand.remove(c); s.to_gy(c)
            if "cantrip" in K.C[c][2]: s.draw(1)
            s.hb_n = getattr(s, "hb_n", 0) + 1
            return True
    return False

u_wp = K.Game.wipe
def u_wipe(s):
    if u_bounce_spell(s): s.wipes += 1; s.wipes_saved += 1; return "countered"
    return u_wp(s)
K.Game.wipe = u_wipe
u_an = K.Game.answer
def u_answer(s, kind, spell=True):
    if kind in ("removal", "combo") and u_bounce_spell(s): return HB
    return u_an(s, kind, spell)
K.Game.answer = u_answer

u_wn = K.Game.wants
def u_wants(s, name):
    if name == MOO: return s.creatures() >= 4
    return u_wn(s, name)
K.Game.wants = u_wants

u_ep = K.Game.enter_permanent
def u_enter(s, name):
    u_ep(s, name)
    # (Hullbreaker body: kykar_hz.hz_enter only)
    if name == MOO: s.moon = s.turn; s.moon_n = getattr(s, "moon_n", 0) + 1
K.Game.enter_permanent = u_enter

u_oc = K.Game.on_cast
def u_on_cast(s, name, copy=False):
    u_oc(s, name, copy)
    if s.result or copy: return
    # (Hullbreaker bounce per spell: kykar_hz.hz_on_cast only)
    if s.bf[SIG] and K.C[name][1] == "ench": s.tokens(1, 4, True)
K.Game.on_cast = u_on_cast

u_cb = K.Game.combat
def u_combat(s):
    tgt = s.target()
    if s.bf[ADE] and tgt:
        s.tokens(len(s.alive_opps()), 1, False)
        s.hurt(tgt, s.creatures() * .5, "adeline")
        if s.result: return
    if getattr(s, "moon", -1) != s.turn: return u_cb(s)
    X = s.creatures()
    g0, g1 = s.sgr[:], s.gr[:]
    s.sfly[0] += g0[0]; s.sfly[1] += g0[1]; s.sgr[0] = 0; s.sgr[1] = 0.0
    s.fly[0] += g1[0]; s.fly[1] += g1[1]; s.gr[0] = 0; s.gr[1] = 0.0
    s.sfly[1] += s.sfly[0] * X; s.fly[1] += s.fly[0] * X
    u_cb(s)
    s.sfly[1] = max(s.sfly[0], s.sfly[1] - s.sfly[0] * X); s.fly[1] = max(s.fly[0], s.fly[1] - s.fly[0] * X)
    for b, g in ((s.sfly, g0), (s.fly, g1)):
        k = min(b[0], g[0]); p = (g[1] / g[0]) * k if g[0] else 0
        b[0] -= k; b[1] -= p
    s.sgr[0] += g0[0]; s.sgr[1] += g0[1]; s.gr[0] += g1[0]; s.gr[1] += g1[1]
K.Game.combat = u_combat

u_hurt = K.Game.hurt
def u_hurt2(s, o, x, src):
    if s.bf[DIC] and x > 0: x *= 2; s.t_on = True
    u_hurt(s, o, x, src)
K.Game.hurt = u_hurt2
u_ot = K.Game.opp_turn
def u_opp(s, o):
    if not s.bf[DIC]: return u_ot(s, o)
    me = s.life; lives = {id(p): p.life for p in s.opps if p.alive}
    u_ot(s, o)
    s.life -= (me - s.life) if s.life < me else 0           # Dictate doubles the attack, on us too
    if s.life <= 0 and not s.result: s.result, s.cause = "loss", f"combat:{o.name}"
    for p in s.opps:
        if p.alive and id(p) in lives and p.life < lives[id(p)]:
            p.life -= lives[id(p)] - p.life
            if p.life <= 0: p.alive = False
    if not s.alive_opps() and s.result is None: s.result = "win"
K.Game.opp_turn = u_opp

def sw2(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
V = [("Your list", NOW)]
for add in (HB, TOR, TWI, FIE, DIC, TER, MOO, ADE, CRU, SIG):
    V.append((f"{add.split(',')[0]} for Guttersnipe", sw2(NOW, [("Guttersnipe", add)])))
for cut in ("Remove Enchantments", "Reiterate", "Akroma's Vengeance"):
    V.append((f"Hullbreaker Horror for {cut}", sw2(NOW, [(cut, HB)])))
print(f"{'':42s}{'mixed':>8s}  {'kill rd':>7s}   Hullbreaker saves / Moonshaker casts", flush=True)
for label, d in V:
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N, deck=d); K.Game.play = pl
    W = [g for g in G if g.result == "win"]
    f = lambda k: sum(getattr(g, k, 0) for g in G) / N
    print(f"{label:42s}{100*r['res']['win']/N:7.2f}%  {sum(g.round for g in W)/max(1,len(W)):7.2f}   {f('hb_n'):.2f} / {f('moon_n'):.2f}", flush=True)
