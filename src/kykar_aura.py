"""Newest Kykar list (Sanar + Skypainter) + Greater Auramancy (1WW: other enchantments you control have shroud).
Opponents get targeted enchantment removal (Disenchant / Vindicate style) at a per-archetype rate; shroud blanks it
unless they hit Auramancy itself first. Untargeted enchantment sweeps still go through."""
import sys
GA_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
exec(open("kykar_prepared.py", encoding="utf8").read().split(chr(10) + "CUR = load(")[0])

GA = "Greater Auramancy"
K.card(GA, 2, "ench", "auramancy")      # Oracle {1}{W} = 2
K.PRIO[GA] = 14; K.VALUE[GA] = 70

# chance per opponent turn of a targeted hit on one of our enchantments (estimates)
GA_RATE = {"The Ur-Dragon (big damage)": .02, "Wolves (go-wide)": .03, "Enchantress (pillow fort)": .05,
           "Midrange": .05, "Interaction": .07, "Voltron": .03}
GA_ORDER = ["Arcane Bombardment", "Anointed Procession", "Impact Tremors", "Warleader's Call", "Rhystic Study",
            "Propaganda", "Ghostly Prison", "Kindred Discovery", "Intangible Virtue", "Mystic Remora"]
GA_HATE = 1.0     # multiplier on GA_RATE (0 = only the base model's removal)
GA_SWEEP = .01    # per opp turn from round 5: all enchantments die (Back to Nature, Farewell)

ga_init = K.Game.__init__
def ga_init2(s, *a, **k):
    s.ga_blocked = 0; s.ga_lost = 0
    ga_init(s, *a, **k)
K.Game.__init__ = ga_init2

ga_opp = K.Game.opp_turn
def ga_opp2(s, o):
    ga_opp(s, o)
    if s.result: return
    if s.r.random() < GA_RATE.get(o.name, .04) * GA_HATE:
        hit = next((n for n in GA_ORDER if s.bf[n]), None)
        if hit:
            if s.bf[GA]:
                if s.r.random() < .5: s.bf[GA] = 0; s.to_gy(GA)      # they kill Auramancy first
                else: s.ga_blocked += 1
            elif not s.answer("removal"):
                s.bf[hit] = 0; s.to_gy(hit); s.ga_lost += 1
    if GA_HATE and s.round >= 5 and s.r.random() < GA_SWEEP:
        uni_ench_wipe(s)        # kykar_unified: Remove Enchantments (1 open mana) returns every enchantment to hand instead of losing them (was a plain wipe; the card was dead)
K.Game.opp_turn = ga_opp2

# The base spot-removal model also shoots enchantments when no key creature is out: shroud blanks that too
ga_rem = K.Game.removal
def ga_rem2(s):
    if s.bf[GA] and not s.kykar and not any(s.bf[c] for c in ("Veyran, Voice of Duality", "Jin-Gitaxias, Progress Tyrant",
            "Mondrak, Glory Dominus", "Hellrider", "Talrand, Sky Summoner") + tuple(PP)):
        if s.answer("removal"): return
        if s.r.random() < .5: s.bf[GA] = 0; s.to_gy(GA)
        else: s.ga_blocked += 1
        return
    ga_rem(s)
K.Game.removal = ga_rem2

BASE = load("kykar_prepared_sim.txt")
VARS = [("newest list (no Auramancy)", BASE)]
for cut in ["Mindsplice Apparatus", "Reflect Damage", "Clever Concealment", "Fateful Absence"]:
    VARS.append((f"+ Auramancy, cut {cut}", swap(BASE, [GA], [cut])))
N = GA_N
for hate, label_m in [(1.0, "TARGETED ENCHANTMENT REMOVAL ON (estimated rates)"), (2.0, "DOUBLE RATE (enchantment-hate table)")]:
    GA_HATE = hate
    print(f"\n{label_m}, {N} games each: win% random pods / Ur-Dragon+Niv+Tovolar / Sythis+Toph+Silverquill | "
          "enchantments lost to targeted removal per game | hits blanked by shroud per game", flush=True)
    for label, d in VARS:
        assert len(d) == 99, (label, len(d))
        tot = [0, 0]
        ga_play = K.Game.play
        def ga_play2(s, _p=ga_play):
            g = _p(s); tot[0] += s.ga_lost; tot[1] += s.ga_blocked; return g
        K.Game.play = ga_play2
        a = K.run(N, deck=d); b = K.run(N, deck=d, pod=KNOWN); c = K.run(N, deck=d, pod=KNOWN2)
        K.Game.play = ga_play
        print(f"  {label:40s} {100*a['res']['win']/N:5.1f}  {100*b['res']['win']/N:5.1f}  {100*c['res']['win']/N:5.1f}   "
              f"lost {tot[0]/(3*N):4.2f}   blanked {tot[1]/(3*N):4.2f}", flush=True)
