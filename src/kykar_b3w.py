"""Cost reducers, cascade and discover in Kykar Flow. Base = 2026-11-23 list with Adeline for Guttersnipe (blockable model).
Cost reducers cut generic mana only (Scryfall mana costs): Starfield Mystic (enchantments -1), Ruby/Sapphire/Pearl Medallion
(red/blue/white -1), Cloud Key (instants -1), Mana Matrix (instants and enchantments -2).
Cascade: Ardent Plea (3), Stormcaller's Boon (4), Throes of Chaos (4, retrace by discarding a land). A hit we can't use
(counterspell, protection, held copy spell, Crackle) is wasted.
Discover: Etali's Favor (aura, 3), Geological Appraiser (3), Trumpeting Carnosaur (5), Hit the Mother Lode (10, + Treasure).
A hit we wouldn't cast now goes to hand instead.
Usage: python kykar_b3w.py N part nparts"""
import sys, json
N, PART, NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.argv = ["x", str(N)]
exec(open("kykar_b3v.py", encoding="utf8").read().rsplit("def sw2(d, pairs):", 1)[0])
ADE_MODE[0] = "blockable"
COL = json.load(open("kykar_colors.json", encoding="utf8"))
def w_col(n):
    if n == "Kykar": n = "Kykar, Wind's Fury"
    if n in COL: return COL[n]
    for k in COL:
        if k.startswith(n) or n.startswith(k): return COL[k]
    return {"colors": [], "generic": 0}

STAR, MAT, W_CKEY, RUBY, SAPH, PEARL = ("Starfield Mystic", "Mana Matrix", "Cloud Key", "Ruby Medallion", "Sapphire Medallion", "Pearl Medallion")
PLEA, BOON, THROES = "Ardent Plea", "Stormcaller's Boon", "Throes of Chaos"
ETALI, APPR, CARNO, LODE = "Etali's Favor", "Geological Appraiser", "Trumpeting Carnosaur", "Hit the Mother Lode"
K.card(STAR, 2, "creature"); K.card(MAT, 6, "art"); K.card(W_CKEY, 3, "art")
for m in (RUBY, SAPH, PEARL): K.card(m, 2, "art")
K.card(PLEA, 3, "ench"); K.card(BOON, 4, "ench"); K.card(THROES, 4, "sorc")
K.card(ETALI, 3, "ench"); K.card(APPR, 4, "creature"); K.card(CARNO, 6, "creature"); K.card(LODE, 7, "sorc")
for n, p in ((STAR, 12), (MAT, 20), (W_CKEY, 14), (RUBY, 11), (SAPH, 11), (PEARL, 11), (PLEA, 19), (BOON, 19), (THROES, 19),
             (ETALI, 19), (APPR, 19), (CARNO, 19), (LODE, 21)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p

w_cost0 = K.Game.cost
def w_cost(s, name):
    c = w_cost0(s, name)
    typ = K.C[name][1]; info = w_col(name)
    gen = info["generic"] + (s.tax if name == "Kykar" else 0)
    red = 0
    if s.bf[STAR] and typ == "ench": red += s.bf[STAR]
    if s.bf[MAT] and typ in ("inst", "ench"): red += 2 * s.bf[MAT]
    if s.bf[W_CKEY] and typ == "inst": red += s.bf[W_CKEY]
    for m, col in ((RUBY, "R"), (SAPH, "U"), (PEARL, "W")):
        if s.bf[m] and col in info["colors"]: red += s.bf[m]
    if red: s.w_saved = getattr(s, "w_saved", 0) + min(red, gen, c)
    return max(0, c - min(red, gen))
K.Game.cost = w_cost

def w_usable(s, c):
    t = K.C[c][2]
    return not (t & {"counter", "protect", "redirect", "slip", "crackle"}) and not ("copy" in t and "flashcopy" not in t)

def w_free(s, c):
    """Cast c from exile without paying its mana cost."""
    s.hand.append(c); need = s.cost(c); s.pool += need
    if not s.cast(c): s.pool -= need; s.hand.remove(c); return False
    return True

def w_reveal(s, ok):
    seen = []
    while s.lib:
        c = s.lib.pop()
        if K.C[c][1] != "land" and ok(c): return c, seen
        seen.append(c)
    return None, seen

def w_cascade(s, mv):
    c, seen = w_reveal(s, lambda c: K.C[c][0] < mv)
    for x in seen: s.lib.insert(0, x)
    if not c: return
    s.casc_n = getattr(s, "casc_n", 0) + 1
    if w_usable(s, c) and w_free(s, c): return
    s.casc_miss = getattr(s, "casc_miss", 0) + 1; s.lib.insert(0, c)

def w_discover(s, n):
    c, seen = w_reveal(s, lambda c: K.C[c][0] <= n)
    for x in seen: s.lib.insert(0, x)
    if not c: return None
    s.disc_n = getattr(s, "disc_n", 0) + 1
    if w_usable(s, c) and s.wants(c) and w_free(s, c): return c
    s.hand.append(c); s.disc_hand = getattr(s, "disc_hand", 0) + 1
    return c

CASC = {PLEA: 3, BOON: 4, THROES: 4}
w_oc = K.Game.on_cast
def w_on_cast(s, name, copy=False):
    w_oc(s, name, copy)
    if s.result or copy: return
    if name in CASC: w_cascade(s, CASC[name])
    if name == LODE:
        c = w_discover(s, 10)
        if c: s.treas += max(0, 10 - K.C[c][0])
K.Game.on_cast = w_on_cast

w_ep = K.Game.enter_permanent
def w_enter(s, name):
    w_ep(s, name)
    if name in (ETALI, APPR): w_discover(s, 3)
    if name == CARNO: w_discover(s, 5)
K.Game.enter_permanent = w_enter

w_wn = K.Game.wants
def w_wants(s, name):
    if name == ETALI: return s.kykar or s.creatures() > 0
    return w_wn(s, name)
K.Game.wants = w_wants

w_mp = K.Game.main_phase
def w_main(s):
    w_mp(s)
    while not s.result and THROES in s.gy and s.avail() >= s.cost(THROES) and s.lands >= 5 \
            and any(K.C[c][1] == "land" for c in s.hand):                       # retrace: discard a land
        land = next(c for c in s.hand if K.C[c][1] == "land")
        s.hand.remove(land); s.to_gy(land); s.gy.remove(THROES); s.hand.append(THROES)
        if not s.cast(THROES): break
        s.retrace = getattr(s, "retrace", 0) + 1
        w_mp(s)
K.Game.main_phase = w_main

def sw2(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
BASE = sw2(NOW, [("Guttersnipe", ADE)])
ADDS = [STAR, RUBY, SAPH, PEARL, W_CKEY, MAT, PLEA, BOON, THROES, ETALI, APPR, CARNO, LODE]
V = [("Your list (Guttersnipe)", NOW), ("+ Adeline for Guttersnipe (new base)", BASE)]
for add in ADDS:
    for cut in ("Remove Enchantments", "Akroma's Vengeance"):
        V.append((f"{add} for {cut}", sw2(BASE, [(cut, add)])))
V = [v for i, v in enumerate(V) if i % NP == PART]
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
for label, d in V:
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N, deck=d); K.Game.play = pl
    f = lambda k: sum(getattr(g, k, 0) for g in G) / N
    print(f"{label}\t{100*r['res']['win']/N:.2f}\tsaved {f('w_saved'):.1f}  cascade {f('casc_n'):.2f} miss {f('casc_miss'):.2f}  "
          f"discover {f('disc_n'):.2f} to-hand {f('disc_hand'):.2f}  retrace {f('retrace'):.2f}", flush=True)
