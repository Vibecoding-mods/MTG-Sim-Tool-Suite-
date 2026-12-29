"""Palinchron on the CURRENT list (Throne, Adaptation, Brought Back), politics on.
Palinchron (5UU creature, flash, 4/5 flier): ETB untap up to 7 lands; {2}{U}{U}: return to hand.
  untap triggers = 1 + (Adaptation out: Prodigy + Throne each add one).
  Own loop (cast 7 + bounce 4): infinite when triggers * min(7, lands) > 11.
  Hullbreaker loop: Hullbreaker out + a cheap rock/Top/Clamp piece (hand or battlefield): infinite when
    triggers * min(7, lands) + piece mana > 7 + piece cost; each loop is a noncreature cast (Kykar Spirit etc.).
Infinite mana wins if: Crackle in hand; Solve the Equation / Gamble in hand and Crackle in library;
  Reiterate + another instant/sorcery in hand with a cast payoff (Guttersnipe, or Kykar/Mentor/Iconoclast + Tremors/Warleader's);
  Reiterate + an extra turn spell; Hullbreaker loop with Kykar/Mentor/Iconoclast + Tremors/Warleader's, or Guttersnipe? (no: rocks).
  Otherwise: +60 mana this turn (cast the hand, Blue Sun X, ...).
Not infinite: cast it in our main phase when the untap refunds >= 5 or turn >= 8; it becomes a 4/5 flier.
Usage: python kykar_palin.py scan|top N part nparts"""
import sys
PA_MODE = sys.argv[1]; N_PA, PA_PART, PA_NP = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
sys.argv = ["x", str(N_PA), "0", "1"]
pa_src = open("kykar_recur.py", encoding="utf8").read().split("def rc_sw", 1)[0]
exec(pa_src)
assert "Reverberate" in PL_NEWL
PA_CUR = [x for x in PL_NEWL if x != "Reverberate"] + [RC_BB]
PAL = "Palinchron"
K.card(PAL, 7, "creature", "palin"); K.PRIO[PAL] = 30; K.VALUE[PAL] = 80
PA_PIECES = {"Sol Ring": (1, 2), "Sensei's Divining Top": (1, 0), "Skullclamp": (1, 0), "Arcane Signet": (2, 1),
             "Izzet Signet": (2, 1), "Talisman of Creativity": (2, 1), "Talisman of Progress": (2, 1), "Thought Vessel": (2, 1)}
PA_IS = ("Brainstorm", "Opt", "Consider", "Frantic Search", "Expressive Iteration", "Path to Exile", "Swords to Plowshares",
         "Gamble", "Solve the Equation", "Counterspell", "Arcane Denial", "Time Warp", "Temporal Mastery")
PA_XT = ("Time Warp", "Temporal Mastery")

pa_wants = K.Game.wants
def pa_w(s, name):
    if name == PAL: return False
    return pa_wants(s, name)
K.Game.wants = pa_w

def pa_trig(s): return 1 + ((min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf[THR])) if s.bf[ADA] else 0)

def pa_finish(s):
    """We have infinite mana (all colours). Return how we win, or None."""
    h = s.hand
    tremor = s.bf["Impact Tremors"] or s.bf["Warleader's Call"]
    maker = s.kykar or s.bf["Monastery Mentor"] or s.bf["Third Path Iconoclast"]
    if "Crackle with Power" in h: return "crackle"
    if ("Solve the Equation" in h or "Gamble" in h) and "Crackle with Power" in s.lib: return "tutor crackle"
    if "Reiterate" in h:
        if any(c in h for c in PA_XT): return "turns"
        if any(c in h for c in PA_IS) and (s.bf["Guttersnipe"] or (maker and tremor)): return "reiterate"
    if s.bf[HB] and maker and tremor: return "hullbreaker"
    return None

def pa_try(s):
    if PAL not in s.hand or s.result: return
    L = min(7, s.lands); t = pa_trig(s); gain = t * L
    hb_inf = False
    if s.bf[HB]:
        for p, (c, m) in PA_PIECES.items():
            if (s.bf[p] or p in s.hand) and gain + m > 7 + c: hb_inf = True
    inf = gain > 11 or hb_inf
    if s.avail() < 7: return
    if not inf and not (gain >= 5 or s.turn >= 8): return
    s.pay(7); s.hand.remove(PAL)
    s.countered = False
    if s.counter_check(PAL):
        s.countered = True; s.to_gy(PAL); s.pa_ctr = getattr(s, "pa_ctr", 0) + 1; return
    s.pool += gain
    if inf:
        how = pa_finish(s)
        s.pa_inf = getattr(s, "pa_inf", 0) + 1
        if how:
            s.pa_how = how; s.pa_round = s.round
            for o in s.alive_opps(): s.hurt(o, 999, "palinchron")
            return
        s.pool += 60
        if s.bf[HB] and s.kykar: s.tokens(20, 1, True)      # 20 Spirits from the Hullbreaker loop, no damage payoff
    s.bf[PAL] += 1; s.sfly[0] += 1; s.sfly[1] += 4
    s.pa_cast = getattr(s, "pa_cast", 0) + 1

pa_mp = K.Game.main_phase
def pa_main(s):
    pa_try(s)
    if s.result: return
    pa_mp(s)
    if s.result: return
    pa_try(s)
    if s.result: return
    if s.pool >= 10: pa_mp(s)
K.Game.main_phase = pa_main

PA_KEEP = {"Jin-Gitaxias, Progress Tyrant", "Arcane Bombardment", "Vanishing", "Opt", "Remove Enchantments", "Guttersnipe",
           "Greater Auramancy", "Hullbreaker Horror", "Sol Ring", "Kykar", "Kykar, Wind's Fury", THR, ADA,
           "Storm-Kiln Artist", "Harmonic Prodigy", "Counterspell", "Render Silent", "Blue Sun's Twilight", RC_BB}
if PA_MODE == "scan":
    pa_cuts = sorted({c for c in PA_CUR if K.C[c][1] != "land" and c not in PA_KEEP})
    PA_V = [("(Current list)", PA_CUR)] + [(c, [x for x in PA_CUR if x != c] + [PAL]) for c in pa_cuts]
    PA_J = [(("TTS", PL_TTS, PL_TTSW), v) for v in PA_V]
else:
    pa_cuts = open("pa_cuts.txt", encoding="utf8").read().strip().splitlines()
    PA_V = [("(Current list)", PA_CUR)] + [(c, [x for x in PA_CUR if x != c] + [PAL]) for c in pa_cuts]
    PA_J = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in PA_V]
for pa_i, ((pa_pn, pa_pool, pa_w8), (pa_l, pa_d)) in enumerate(PA_J):
    if pa_i % PA_NP != PA_PART: continue
    assert len(pa_d) == len(PA_CUR)
    PA_G = []; pa_pl = K.Game.play
    def pa_pl2(s, _p=pa_pl):
        g = _p(s); PA_G.append(g); return g
    K.Game.play = pa_pl2
    pa_r = pl_run(N_PA, pa_d, pa_pool, pa_w8)[0]; K.Game.play = pa_pl
    cast = sum(1 for g in PA_G if getattr(g, "pa_cast", 0) or getattr(g, "pa_inf", 0)) / N_PA
    inf = sum(1 for g in PA_G if getattr(g, "pa_inf", 0)) / N_PA
    won = [g for g in PA_G if getattr(g, "pa_how", None)]
    hows = {}
    for g in won: hows[g.pa_how] = hows.get(g.pa_how, 0) + 1
    print(f"{pa_pn}\t{pa_l}\t{100*pa_r['win']/N_PA:.2f}\tcast {100*cast:.1f}%\tinfinite {100*inf:.1f}%\t"
          f"combo win {100*len(won)/N_PA:.1f}% {hows}", flush=True)
