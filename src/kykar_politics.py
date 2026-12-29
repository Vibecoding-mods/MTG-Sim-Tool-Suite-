"""Kykar Flow vs (a) the decks actually loaded on the TTS table, weighted by how often each was loaded, and
(b) playgroup.gg's top 100 precons (ranks 1-94 by win rate + 6 EDHREC precons), with an optional table-politics layer:
  - archenemy: when our board/engines/extra turns lead the table, opponents attack us more, aim more removal and
    wipes at us, and counter more; when an opponent leads, the table turns on them instead.
  - counterspells: each opponent can counter at most one spell per round, also hits Kykar and creature engines
    (Throne, Prodigy, Jin, Talent...), and we fight back with a counter or protection spell we hold open.
Full Hullbreaker loop counted, Roaming Throne + Arcane Adaptation modelled (kykar_wiz.py).
Usage: python kykar_politics.py N part nparts"""
import sys, os, random, builtins
from collections import Counter
N_PL, PL_PART, PL_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
wsrc = open("kykar_wiz.py", encoding="utf8").read().split("def wz_sw", 1)[0]
wsrc = wsrc.replace("N_WZ, WZ_PART, WZ_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])\n", "")
N_WZ = N_PL; sys.argv = ["x", str(N_PL), "0", "1"]
pl_real_open = builtins.open
PL_BK = os.path.abspath("Kykar_Flow_pre_throne.txt")       # the list before today's swaps: sims load it, then swap
def pl_open(f, *a, **k):
    if isinstance(f, str) and f.endswith("Kykar Flow.txt"): f = PL_BK
    return pl_real_open(f, *a, **k)
builtins.open = pl_open
exec(wsrc)
builtins.open = pl_real_open

PL_OLD = NOW
PL_NEWL = [x for x in NOW if x not in ("Archmage Emeritus", "Sanar, Unfinished Genius")] + [THR, ADA]
assert len(PL_NEWL) == len(PL_OLD)

# ---------------- opponent pools ----------------
def pl_pa(g1, g2, ev, fb, wipe, rem, ctr, combo=0., ct=99, gain=0, **x):
    d = dict(g1=g1, g2=g2, ev=ev, fb=fb, wipe=wipe, rem=rem, ctr=ctr, combo=combo, ct=ct, gain=gain); d.update(x); return d
PL_TTSN = {   # estimates from commander + seat history, not decklists
    "Omnath, Locus of the Void (Red)": pl_pa(.7, 3.0, .30, .15, .03, .12, .03),
    "Exdeath, Void Warlock (White)":   pl_pa(.7, 2.6, .25, .15, .04, .14, .02),
    "Omnath, Locus of Creation (Yellow)": pl_pa(.7, 3.0, .25, .15, .03, .10, .04, burn=2),
    "Sephiroth, Fabled SOLDIER (Red)": pl_pa(.8, 2.4, .30, .15, .03, .14, .00, gain=1, burn=2),
    "Morska, Undersea Sleuth (Yellow)": pl_pa(.6, 2.0, .35, .20, .03, .11, .05),
    "Gishath, Sun's Avatar (Red)":     pl_pa(.6, 3.2, .10, .05, .01, .08, .00),
    "Zurgo, Thunder's Decree (Blue)":  pl_pa(1.2, 2.6, .20, .10, .02, .11, .00, burn=1),
    "Zur the Enchanter (Blue)":        pl_pa(.6, 1.8, .80, .40, .05, .15, .08, volt=1),
    "Winter Soldier, Icy Assassin (Blue)": pl_pa(.8, 2.2, .50, .25, .03, .14, .06),
    "Oloro, Ageless Ascetic (Blue)":   pl_pa(.5, 1.8, .30, .15, .06, .14, .06, gain=3, burn=1),
    "Darien, King of Kjeldor (Blue)":  pl_pa(.8, 2.4, .10, .05, .02, .10, .00, gain=1, exp=.08),
    "Mairsil, the Pretender (White)":  pl_pa(.6, 2.0, .30, .15, .04, .12, .10, combo=.06, ct=9),
}
PL_TTS = {**LOGGED, **PL_TTSN,
       "Giada (Calling All Angels)": PRECONS["Giada (Calling All Angels)"],
       "Pantlaza (Veloci-Ramp-Tor)": PRECONS["Pantlaza (Veloci-Ramp-Tor)"],
       "Krenko, Mob Boss": K.ARCH.get("Krenko, Mob Boss") or pl_pa(1.0, 1.8, .05, .05, .02, .10, .00, combo=.03, ct=7, exp=.25)}
PL_TTSW = {"Sythis (enchantress)": 33, "Thurid (horses)": 9, "Omnath, Locus of the Void (Red)": 6,
         "Exdeath, Void Warlock (White)": 5, "Omnath, Locus of Creation (Yellow)": 4, "Giada (Calling All Angels)": 4,
         "Adrix and Nev (tokens)": 4, "Sephiroth, Fabled SOLDIER (Red)": 3, "Pantlaza (Veloci-Ramp-Tor)": 3,
         "Morska, Undersea Sleuth (Yellow)": 2, "Krenko, Mob Boss": 2, "Gishath, Sun's Avatar (Red)": 2,
         "Zurgo, Thunder's Decree (Blue)": 2, "Zur the Enchanter (Blue)": 2, "Y'shtola (Esper control)": 2,
         "Winter Soldier, Icy Assassin (Blue)": 2, "Oloro, Ageless Ascetic (Blue)": 2, "T'Challa (W/U)": 2,
         "Kaalia (Mardu)": 2, "Eriette (auras, Vito)": 2, "Edgar Markov (vampires)": 2, "Darien, King of Kjeldor (Blue)": 2,
         "Mairsil, the Pretender (White)": 1}
assert set(PL_TTSW) <= set(PL_TTS), set(PL_TTSW) - set(PL_TTS)

# top 100: (name, win rate %, archetype); archetype templates scaled by win rate
PL_TPL = {"tokens": pl_pa(.8, 2.4, .20, .10, .03, .10, .00, gain=1, exp=.07), "aggro": pl_pa(1.0, 2.4, .30, .15, .02, .11, .00, burn=1),
       "big": pl_pa(.6, 2.8, .25, .15, .02, .09, .00), "fly": pl_pa(.7, 2.4, .70, .40, .02, .10, .00),
       "spells": pl_pa(.6, 1.9, .30, .15, .03, .11, .05, burn=1), "ctrl": pl_pa(.5, 1.8, .35, .20, .06, .14, .12),
       "value": pl_pa(.6, 2.2, .30, .15, .04, .12, .04), "sac": pl_pa(.7, 2.0, .25, .15, .03, .14, .00, gain=1, burn=2),
       "arti": pl_pa(.7, 2.2, .40, .20, .03, .10, .03), "volt": pl_pa(.6, 1.9, .40, .20, .02, .12, .02, volt=1)}
PL_TOP = [("Guff",37.2,"value"),("Dihada",33.5,"value"),("Kasla",31.6,"fly"),("Omo",29.8,"big"),("Nelly Borca",29.7,"aggro"),
 ("Quintorius",29.6,"tokens"),("Emmara/Trostani",29.3,"tokens"),("Ureni",28.9,"big"),("Jace/Nissa",28.3,"value"),
 ("Zhulodok",27.7,"big"),("Zndrsplt/Okaun",27.4,"spells"),("Fantastic Four",27.3,"value"),("Pantlaza",26.4,"big"),
 ("Nalia",26.4,"tokens"),("Shiko and Narset",26.2,"spells"),("Stella Lee",26.2,"spells"),("Satya",26.1,"value"),
 ("Aminatou",26.0,"value"),("Giada",26.0,"fly"),("Mirko",25.9,"value"),("Ghalta",25.7,"big"),("Sidar Jabari",25.6,"aggro"),
 ("Anhelo",25.5,"spells"),("Rootha",25.4,"spells"),("Teval",25.0,"value"),("Hakbal",24.7,"big"),("Valgavoth",24.7,"sac"),
 ("Gimbal",24.7,"arti"),("Ashling",24.4,"value"),("Zimone (Jump Scare)",24.0,"value"),("Ms. Bumbleflower",23.9,"value"),
 ("Kardur/Kaervek",23.8,"aggro"),("Sliver Gravemother",23.8,"tokens"),("Yuma",23.5,"big"),("Y'shtola",23.4,"ctrl"),
 ("Lathliss",23.3,"fly"),("Anikthea",23.3,"value"),("Ulalek",23.2,"big"),("Kitt Kanto",23.0,"tokens"),("Frodo/Sam",22.8,"tokens"),
 ("Disa",22.8,"value"),("Hazel",22.7,"sac"),("Winter",22.6,"sac"),("Eowyn/Aragorn",22.5,"aggro"),("Felothar",22.5,"volt"),
 ("Bello",22.5,"tokens"),("Captain America",22.3,"value"),("T'Challa",22.3,"value"),("Zinnia",22.3,"value"),
 ("Tidus/Yuna",22.0,"ctrl"),("Krenko (Goblin Storm)",22.0,"tokens"),("Caesar",22.0,"aggro"),("Zurgo/Neriv",21.9,"aggro"),
 ("Hearthhull",21.9,"tokens"),("Terra/Celes",21.8,"value"),("Atarka",21.8,"fly"),("Faldorn",21.7,"big"),("Morophon",21.7,"value"),
 ("Sauron/Saruman",21.5,"tokens"),("Kamiz",21.4,"spells"),("Zimone/Primo",21.4,"big"),("Picard",21.3,"value"),
 ("Trostani (Miku)",21.3,"tokens"),("Dogmeat",20.9,"tokens"),("Gisa and Geralf",20.9,"value"),("Borg Queen",20.7,"tokens"),
 ("Morska",20.7,"value"),("Admiral Brass",19.8,"aggro"),("Cloud/Tifa",19.7,"volt"),("Clavileno",19.6,"sac"),("Worf",19.6,"aggro"),
 ("Doctor Doom/Loki",19.4,"ctrl"),("Bright-Palm",19.2,"tokens"),("Killian/Scriv",19.2,"sac"),("Isperia/Kangee",19.0,"fly"),
 ("Dina/Gorma",19.0,"sac"),("Jared Carthalion",18.8,"value"),("Sai",17.9,"arti"),("Inspirit/Kilo",17.8,"ctrl"),
 ("Olivia",17.7,"aggro"),("Madison Li",17.6,"arti"),("Henzie",17.5,"value"),("Leonardo/Splinter",17.4,"value"),
 ("Firkraag",17.3,"fly"),("Spock",17.2,"value"),("Ghoulcaller Gisa",16.7,"tokens"),("Kaust",16.7,"value"),
 ("Auntie Ool",16.6,"sac"),("Mothman/Master",16.5,"value"),("N'ghathrod",16.1,"value"),("Galadriel/Gandalf",16.0,"value"),
 ("Brimaz",14.9,"tokens"),("Gonti",14.6,"value"),("Perrie",10.5,"arti"),
 ("Yennett",18.0,"value"),("Temmet",18.0,"tokens"),("Saheeli (Living Energy)",18.0,"arti"),("Go-Shintai",18.0,"value"),
 ("Rin and Seri",18.0,"tokens"),("Fourth Doctor",18.0,"value")]   # last 6: EDHREC, no win rate shown, set to 18%
assert len(PL_TOP) == 100
PL_T100 = {}
for pl_nm, pl_wr, pl_kind in PL_TOP:
    d = dict(PL_TPL[pl_kind]); f = (pl_wr / 25.0) ** .5             # a 25% precon = template; 37% grows ~22% faster, 16% ~20% slower
    d["g1"] *= f; d["g2"] *= f; PL_T100[f"{pl_nm} [{pl_kind}]"] = d
K.ARCH.update(PL_TTS); K.ARCH.update(PL_T100)

# ---------------- table politics ----------------
PL_POL = [False]
PL_ENG = ("Jin-Gitaxias, Progress Tyrant", "Arcane Bombardment", "Jeskai Ascendancy", "Hullbreaker Horror", THR,
       "Harmonic Prodigy", "Rhystic Study", "Stormchaser's Talent", "Impact Tremors", "Warleader's Call",
       "Anointed Procession", "Monastery Mentor", "Third Path Iconoclast", "Guttersnipe", "Storm-Kiln Artist", "Mystic Remora")
PL_CTRX = {"Kykar", THR, "Harmonic Prodigy", "Rhystic Study", "Stormchaser's Talent", "Jeskai Ascendancy",
             "Monastery Mentor", "Third Path Iconoclast", "Impact Tremors", "Warleader's Call", "Anointed Procession",
             "Arcane Bombardment", "Jin-Gitaxias, Progress Tyrant", ADA}
def pl_threat(s):
    return s.fly[1] + s.gr[1] + 6 * s.kykar + 3 * sum(1 for n in PL_ENG if s.bf[n]) + 4 * s.xturns
def pl_state(s, o=None):
    """(f_me, leader): f_me >= 1 how far we lead the table; leader = an opponent who clearly leads everyone."""
    me = pl_threat(s)
    rivals = [p for p in s.alive_opps()]
    top = max((p.P for p in rivals), default=0)
    f_me = max(1.0, min(2.5, me / (top + 4)))
    lead = max(rivals, key=lambda p: p.P, default=None)
    if lead is not None and lead.P > 1.3 * max(me, max((p.P for p in rivals if p is not lead), default=0)) + 3:
        if lead is not o: return f_me, lead
    return f_me, None
K.pl_state = pl_state; K.PL_POL = PL_POL

def pl_counter_check(s, name):
    if s.goldfish: return False
    tags = K.C[name][2]
    key = bool(tags & {"xturn", "jin", "tys", "bombard", "crackle", "sands", "doubler", "approach"})
    if PL_POL[0] and not key: key = name in PL_CTRX
    if not key: return False
    if not PL_POL[0]:
        p = 1.0
        for o in s.alive_opps(): p *= (1 - o.a["ctr"] * o.k)
        return s.r.random() > p
    f_me, lead = pl_state(s)
    mult = f_me ** .5 * (.7 if lead else 1.0)
    opps = s.alive_opps()[:]; s.r.shuffle(opps)
    for o in opps:
        if getattr(o, "pl_ctr_round", -1) == s.round: continue          # one counter pl_per opponent pl_per round
        if s.r.random() < o.a["ctr"] * o.k * mult * 1.6:              # 1.6: offsets the new once-pl_per-round cap
            o.pl_ctr_round = s.round
            if s.answer("combo"):                                     # counter war: we hold up a counter/protection
                s.pl_fought = getattr(s, "pl_fought", 0) + 1; continue
            s.pl_ctrd = getattr(s, "pl_ctrd", 0) + 1
            return True
    return False
K.Game.counter_check = pl_counter_check

# swap the code of the innermost opp_turn (every wrapper in the chain still runs around it)
pl_base = None
for pl_v in list(globals().values()):
    if callable(pl_v) and getattr(pl_v, "__name__", "") == "opp_turn" and pl_v.__code__.co_filename == "kykar_sim2": pl_base = pl_v
assert pl_base is not None, "base opp_turn not found"
pl_ksrc = open("kykar_sim.py", encoding="utf8").read()
pl_body = pl_ksrc.split("    def opp_turn(s, o):", 1)[1].split("    # ---------- game loop ----------", 1)[0]
pl_body = "    def opp_turn(s, o):" + pl_body
pl_reps = [('a = o.a; t = s.round\n', 'a = o.a; t = s.round\n        f_me, lead = (pl_state(s, o) if PL_POL[0] else (1.0, None))\n        pr = (f_me ** .6) * (.75 if lead else 1.0)\n'),
        ('a["wipe"] * o.k', 'a["wipe"] * o.k * (f_me ** .5 if PL_POL[0] else 1)'),
        ('a["rem"] * o.k * min', 'a["rem"] * o.k * pr * min'),
        ('weights[0] *= .7 ** (s.bf["Ghostly Prison"] + s.bf["Propaganda"])\n',
         'weights[0] *= .7 ** (s.bf["Ghostly Prison"] + s.bf["Propaganda"])\n'
         '        if PL_POL[0]:\n'
         '            weights[0] *= f_me * (.6 if lead else 1.0)\n'
         '            for wi in range(1, len(others)):\n'
         '                if others[wi][1] is lead: weights[wi] *= 2.5\n'
         '            if f_me > 1.2: s.pl_arch = getattr(s, "pl_arch", 0) + 1\n')]
for pl_a, pl_b in pl_reps:
    assert pl_body.count(pl_a) == 1, pl_a; pl_body = pl_body.replace(pl_a, pl_b)
import textwrap as pl_tw
pl_ns = {}; exec(compile(pl_tw.dedent(pl_body), "kykar_sim2", "exec"), K.__dict__, pl_ns)
pl_base.__code__ = pl_ns["opp_turn"].__code__

# ---------------- runner ----------------
def pl_run(n, deck, pl_pool, weights=None, seed=1):
    rng = random.Random(seed); names = list(pl_pool); w = [weights.get(x, 0) if weights else 1 for x in names]
    pl_res = Counter(); pl_per = Counter(); pl_perw = Counter(); pl_st = Counter()
    for _ in range(n):
        pod = []
        while len(pod) < 3:
            c = rng.choices(names, w)[0]
            if c not in pod: pod.append(c)
        g = K.Game(pod, 1.0, False, random.Random(rng.random()), deck).play()
        pl_res[g.result] += 1
        for c in pod:
            pl_per[c] += 1; pl_perw[c] += g.result == "win"
        pl_st["ctrd"] += getattr(g, "pl_ctrd", 0); pl_st["fought"] += getattr(g, "pl_fought", 0)
        pl_st["arch"] += getattr(g, "pl_arch", 0) > 0
    return pl_res, pl_per, pl_perw, pl_st

PL_RUNS = []
for pl_pname, pl_pool, pl_wts in (("TTS decks (weighted by loads)", PL_TTS, PL_TTSW), ("Top 100 precons", PL_T100, None)):
    for pl_pol in (False, True):
        for pl_lname, d in (("Old list (Archmage, Sanar)", PL_OLD), ("New list (Throne, Adaptation)", PL_NEWL)):
            PL_RUNS.append((pl_pname, pl_pol, pl_lname, d, pl_pool, pl_wts))
for i, (pl_pname, pl_pol, pl_lname, d, pl_pool, pl_wts) in enumerate(PL_RUNS):
    if i % PL_NP != PL_PART: continue
    PL_POL[0] = pl_pol
    pl_res, pl_per, pl_perw, pl_st = pl_run(N_PL, d, pl_pool, pl_wts)
    print(f"RUN\t{pl_pname}\t{'politics' if pl_pol else 'no politics'}\t{pl_lname}\t{100*pl_res['win']/N_PL:.2f}\t"
          f"countered/game {pl_st['ctrd']/N_PL:.2f}\tcounter wars won/game {pl_st['fought']/N_PL:.2f}\tarchenemy games {100*pl_st['arch']/N_PL:.0f}%", flush=True)
    if pl_pol and pl_lname.startswith("New"):
        for c in sorted(pl_per, key=lambda c: pl_perw[c] / pl_per[c]):
            print(f"PER\t{pl_pname}\t{c}\t{pl_per[c]}\t{100*pl_perw[c]/pl_per[c]:.1f}", flush=True)
