"""Perch Protection (4WW instant, Gift an extra turn) on the DeckCheck Kykar list, one cut at a time.
Held like a protection spell. When an opponent wipes and our board is worth saving (Kykar out or 3+ creatures)
and we have 6 open: cast with the gift -> our board phases out (wipe saved), four 2/2 flying Birds, and the
weakest opponent takes an extra turn right after the current one. Late (turn 7+) with no board worth saving and
6+ spare mana on our turn: cast for the four Birds without the gift.
Birds are not Spirits: kept in the ground bucket so Kykar can't sacrifice them (understates their evasion a bit).
Usage: python kykar_perch.py N part nparts"""
import sys, os
PRT_BEST = os.environ.get("PERCH_BEST") == "1"   # best case: always held mana for it
PRT_N, PRT_PART, PRT_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.argv = ["x", "1", "0", "1"]
exec(open("kykar_hp.py", encoding="utf8").read().split("V = [", 1)[0])
PRT = "Perch Protection"
K.card(PRT, 6, "inst", "protect"); K.PRIO[PRT] = 30; K.VALUE[PRT] = 70

def prt_birds(s):
    s.on_cast(PRT)                                  # Kykar Spirit, Guttersnipe, etc.
    s.tokens(4, 2, True)                            # four 2/2 FLYING Birds through Game.tokens (Procession x, Tremors/Warleader's/Purphoros/Crusade/Gatherer all see them)
    # Oracle: "Exile Perch Protection" -> not put in the graveyard (caller already took it out of the hand)

prt_wp = K.Game.wipe
def prt_wipe(s):
    sp = (s.fly[0] + s.sfly[0]) if s.kykar else 0          # Kykar: sac Spirits for the generic part (WW from lands)
    if PRT in s.hand and (PRT_BEST or (s.open_mana >= 2 and s.open_mana + min(4, sp) >= 6)) and (s.kykar or s.creatures() >= 3) \
            and not s.goldfish:
        # try the cheaper answers first, as the base sim would
        s.hand.remove(PRT)
        c = s.answer("wipe")
        if c:
            s.hand.append(PRT)
            s.wipes += 1; s.wipes_saved += 1
            return "countered" if "counter" in K.C[c][2] else "protected"
        s.wipes += 1; s.wipes_saved += 1
        k = max(0, 6 - s.open_mana); s.open_mana = max(0, s.open_mana - 6)
        for b in (s.sfly, s.fly):
            while k and b[0]:
                avgp = b[1] / b[0]; b[0] -= 1; b[1] -= avgp; k -= 1
        prt_birds(s)
        al = s.alive_opps()
        if al: s.prt_gift = min(al, key=lambda o: o.P)
        s.prt_used = getattr(s, "prt_used", 0) + 1
        return "protected"
    return prt_wp(s)
K.Game.wipe = prt_wipe

prt_ot = K.Game.opp_turn
def prt_opp(s, o):
    r = prt_ot(s, o)
    g = getattr(s, "prt_gift", None)
    if g is not None and s.result is None:
        s.prt_gift = None
        if g.alive: prt_ot(s, g)
    return r
K.Game.opp_turn = prt_opp

prt_mp = K.Game.main_phase
def prt_main(s):
    prt_mp(s)
    if s.result: return
    if PRT in s.hand and s.turn >= 7 and not s.kykar and s.creatures() < 3 and s.avail() >= 10:
        s.pay(6); s.hand.remove(PRT); prt_birds(s); s.prt_birds = getattr(s, "prt_birds", 0) + 1
K.Game.main_phase = prt_main

CUTS = ["Gamble", "Reiterate", "Spellseeker", "Anthropological Mission", "Stormchaser's Talent", "Akroma's Vengeance",
        "Brainstorm", "Warleader's Call"]
CUTS = [c for c in CUTS if c in DC]
V = [("DeckCheck list", DC)] + [(c, [x for x in DC if x != c] + [PRT]) for c in CUTS]
J = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in V]
for i, ((pn, pool, w8), (lab, d)) in enumerate(J):
    if i % PRT_NP != PRT_PART: continue
    assert len(d) == 99
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = pl_run(PRT_N, d, pool, w8)[0]; K.Game.play = pl
    gift = sum(1 for g in G if getattr(g, "prt_used", 0)) / PRT_N
    birds = sum(1 for g in G if getattr(g, "prt_birds", 0)) / PRT_N
    print(f"{pn}\tPerch for {lab}\t{100*r['win']/PRT_N:.2f}\tsaved a wipe {100*gift:.1f}%\tcast for birds {100*birds:.1f}%",
          flush=True)
