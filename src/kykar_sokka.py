"""Kykar 2026-12-22: add Sokka, Tenacious Tactician and/or Vraska, Soul of Stone to the owner's list
(Kykar Flow.txt: Ajani's Anguish + Guttersnipe, no Samut, no Fact or Fiction). Model = kykar_b3new.py.
Sokka {1}{U}{R}{W}: each noncreature spell makes a 1/1 Ally (ground; menace + prowess not modelled, so a little low).
Vraska {U}{R}{W}: each noncreature spell makes a 1/1 Sculpture Treasure; modelled as alternating: one ground 1/1, then one Treasure
  (in play you either attack with it or sac it for mana). Neither body attacks in the sim.
Ajani's Anguish {X}{R}: cast for X = 3, 3 damage to the lowest-life opponent.
Never name a global NEW here (kykar_crusade uses it). Usage: python kykar_sokka.py N part nparts [done.txt to skip finished lines]"""
import sys
A0 = sys.argv[:]
src = open("kykar_b3new.py", encoding="utf8").read()
sys.argv = ["x", "1", "0", "1"]
exec(src.split("N, P, NP = ", 1)[0])
N, P, NP = int(A0[1]), int(A0[2]), int(A0[3])

SOK, VRA, ANG = "Sokka, Tenacious Tactician", "Vraska, Soul of Stone", "Ajani's Anguish"
K.card(SOK, 4, "creature", "sokka")
K.card(VRA, 3, "creature", "vraska")
K.card(ANG, 4, "ench", "anguish")
for n, p in ((SOK, 16), (VRA, 16)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p

_oc = K.Game.on_cast
def sk_on_cast(s, name, copy=False):
    _oc(s, name, copy)
    if copy or K.C[name][1] == "creature": return
    v = 2 if (K.C[name][1] in K.SPELL and s.bf["Veyran, Voice of Duality"]) else 1
    if s.bf[SOK]: s.tokens(v * s.bf[SOK], 1, False)
    if s.bf[VRA]:
        for _ in range(v * s.bf[VRA]):
            if "fg_vraska" in globals() and "vraska" not in globals().get("FG_OFF", ()): fg_vraska(s); continue      # FG fix 5 (kykar_fg.py): every trigger = a summoning-sick Sculpture token, mana only from next turn
            s.vr_n = getattr(s, "vr_n", 0) + 1                  # old model: alternate one Sculpture that attacks, one spent as mana
            if s.vr_n % 2: s.tokens(1, 1, False)
            else: s.treasure(1)
K.Game.on_cast = sk_on_cast

_ep = K.Game.enter_permanent
def sk_enter(s, name):
    _ep(s, name)
    if "anguish" in K.C[name][2]:
        al = s.alive_opps()
        if al: s.hurt(min(al, key=lambda o: o.life), 3, "anguish")
K.Game.enter_permanent = sk_enter

def swap(base, cuts, adds):
    d = list(base)
    for c in cuts: d.remove(c)
    return d + adds
# Kykar Flow.txt = the sim's DeckCheck list minus the 2 extra turns, plus Akroma's Will and Ajani's Anguish
SK_BASE = swap(CUR, ["Time Warp", "Temporal Mastery"], ["Akroma's Will", ANG])
assert "Guttersnipe" in SK_BASE and "Fact or Fiction" not in SK_BASE
CUTS = [ANG, "Remove Enchantments", "Mindsplice Apparatus", "Akroma's Vengeance", "Render Silent"]
V = [("Your list", SK_BASE)]
for add in (SOK, VRA):
    for c in CUTS: V.append((f"+{add.split(',')[0]} -{c}", swap(SK_BASE, [c], [add])))
V += [("+Vraska -Guttersnipe", swap(SK_BASE, ["Guttersnipe"], [VRA]))]
V += [(f"+Sokka +Vraska -{ANG} -Remove Enchantments", swap(SK_BASE, [ANG, "Remove Enchantments"], [SOK, VRA]))]
JJ = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in V]
DONE = set(tuple(l.split("\t")[:2]) for l in A0[4:5] and open(A0[4], encoding="utf8").read().splitlines() if l.strip())
JJ = [j for j in JJ if (j[0][0], j[1][0]) not in DONE]
for i, ((pn, pool, w8), (lab, d)) in enumerate(JJ):
    if i % NP != P: continue
    assert len(d) == 99, (lab, len(d))
    r = pl_run(N, d, pool, w8)[0]
    print(f"{pn}\t{lab}\t{100*r['win']/N:.2f}", flush=True)
