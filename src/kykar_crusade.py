"""Cathars' Crusade and similar token payoffs on the DeckCheck Kykar list (2026-11-30, Hullbreaker, Akroma's Vengeance).
Cathars' Crusade (3WW ench): exact counters. Whenever a creature enters (token, Kykar, or a nontoken creature) every
  creature we control, the new one included, gets a +1/+1 counter. Counters live on the token: a Spirit sacrificed to
  Kykar for R loses them, a wipe loses them. Kykar's own counters add to its attack.
Coat of Arms (5 art): each Spirit gets +1/+1 for each other Spirit (flying Spirit bucket only).
Shared Animosity (2R ench): each attacking Spirit +1/+0 per other attacking Spirit (same as Coat in our combat model).
Intangible Virtue, Anointed Procession, Impact Tremors: the base sim's models.
Usage: python kykar_crusade.py N part nparts"""
import sys
CR_N, CR_PART, CR_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.argv = ["x", "1", "0", "1"]
exec(open("kykar_hp.py", encoding="utf8").read().split("V = [", 1)[0])

CRU, COAT, SHA, IV, AP, IT = ("Cathars' Crusade", "Coat of Arms", "Shared Animosity", "Intangible Virtue",
                              "Anointed Procession", "Impact Tremors")
K.card(COAT, 5, "art", "coat"); K.card(SHA, 3, "ench", "coat")
for n, p in ((CRU, 16), (COAT, 16), (SHA, 14), (IV, 14), (AP, 12), (IT, 10)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p

def cr_counters(s, n):
    """n creatures just entered: every creature (incl. them) gets +n counters (one trigger each)."""
    k = s.bf[CRU] * n
    if not k: return
    for b in (s.fly, s.gr, s.sfly, s.sgr): b[1] += k * b[0]
    if s.kykar: s.kc = getattr(s, "kc", 0) + k
    s.cr_ctr = getattr(s, "cr_ctr", 0) + k * s.creatures()

cr_tok = K.Game.tokens
def cr_tokens(s, n, power, fly):
    c = s.bf[CRU]; s.bf[CRU] = 0                 # switch off the base sim's rough Crusade model
    before = s.creatures()
    cr_tok(s, n, power, fly)
    s.bf[CRU] = c
    cr_counters(s, s.creatures() - before)
K.Game.tokens = cr_tokens

cr_ep = K.Game.enter_permanent
def cr_enter(s, name):
    cr_ep(s, name)
    if K.C[name][1] == "creature": cr_counters(s, 1)
K.Game.enter_permanent = cr_enter

cr_cast = K.Game.cast
def cr_c(s, name, sac_ok=False, x=0):
    was = s.kykar
    r = cr_cast(s, name, sac_ok, x)
    if name == "Kykar" and r and not was: s.kc = 0; cr_counters(s, 1)
    return r
K.Game.cast = cr_c

cr_cb = K.Game.combat
def cr_combat(s):
    add = 0.0
    if s.kykar and s.kykar_ready: add += getattr(s, "kc", 0)
    nsp = s.fly[0]
    if nsp > 1: add += (s.bf[COAT] + s.bf[SHA]) * nsp * (nsp - 1)
    s.fly[1] += add
    cr_cb(s)
    if s.fly[0]: s.fly[1] = max(0.0, s.fly[1] - add * s.fly[0] / max(1, nsp))
    else: s.fly[1] = 0.0
K.Game.combat = cr_combat

cr_wp = K.Game.wipe
def cr_wipe(s):
    r = cr_wp(s)
    if not s.kykar: s.kc = 0
    return r
K.Game.wipe = cr_wipe

CUTS = ["Gamble", "Reiterate", "Spellseeker"]
NEW = [CRU, COAT, SHA, IV, AP, IT]
for c in CUTS: assert c in DC, c
V = [("DeckCheck list", "", DC)] + [(n, c, [x for x in DC if x != c] + [n]) for n in NEW for c in CUTS]
J = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in V]
for i, ((pn, pool, w8), (lab, cut, d)) in enumerate(J):
    if i % CR_NP != CR_PART: continue
    assert len(d) == 99
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = pl_run(CR_N, d, pool, w8)[0]; K.Game.play = pl
    cast = sum(1 for g in G if g.bf[lab] or lab in g.gy) / CR_N if lab != "DeckCheck list" else 0
    ctr = sum(getattr(g, "cr_ctr", 0) for g in G) / CR_N
    print(f"{pn}\t{lab}\t{cut}\t{100*r['win']/CR_N:.2f}\tin play/used {100*cast:.0f}%\tcrusade counters/game {ctr:.1f}",
          flush=True)
