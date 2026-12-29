"""Oracle-text checks for the kykar_bonus.py layers (Aggravated Assault, Approach, Full Throttle, Savage Beating, animated enchantments).  python kykar_bonus_tests.py"""
import sys, os, io, contextlib, random
HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"); os.chdir(HERE); sys.path.insert(0, HERE)
sys.argv = ["x", "cover", "kykar_cur3.txt"]
src = open("kykar_bonus.py", encoding="utf8").read()
G = {"__name__": "bxtest", "__file__": os.path.join(HERE, "kykar_bonus.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(src, G)
G = G["G_"]; K = G["K"]; FINAL = G["FINAL"]; PL_TTS = G["PL_TTS"]; BXS = G["BXS"]
def game(bf=(), hand=(), kykar=True, lands=12, gy=(), seed=1):
    s = K.Game(list(PL_TTS)[:3], 1.0, True, random.Random(seed), FINAL)
    s.hand = list(hand); s.gy = list(gy); s.bf.clear()
    for b in bf: s.bf[b] += 1
    s.kykar = kykar; s.lands = lands; s.pool = 30; s.turn = 5; s.treas = 0
    s.fly = [0, 0.0]; s.sfly = [0, 0.0]; s.gr = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0
    s.result = None; s.spells_this_turn = 0; s.pending_x = 0
    for o in s.opps: o.life = 1000; o.alive = True; o.P = 0.0
    return s
RES = []
def check(label, got, want):
    ok = abs(got - want) < 1e-6 if isinstance(want, (int, float)) else got == want
    RES.append(ok); print(("PASS " if ok else "FAIL ") + f"{label}: got {got}, expected {want}")
def total(s): return sum(s.dmg.values())
def combat_dmg(s):
    d0 = total(s); s.combat(); return total(s) - d0
def mk(bf, n=4, **kw):
    s = game(bf=bf, kykar=False, **kw); s.fly = [n, float(n)]; return s
for o in range(1):
    pass
# Full Throttle: two extra combats -> 3 combats total of the same attackers
s = mk([], 4); s.goldfish = True; base = combat_dmg(s)
s = mk([], 4); s.goldfish = True; s.hand.append("Full Throttle"); s.cast("Full Throttle"); d3 = combat_dmg(s)
check("Full Throttle = 3 combats", round(d3 / base, 3), 3.0)
# Jin copy: a copied Full Throttle (resolves twice) -> 5 combats
s = mk(["Jin-Gitaxias, Progress Tyrant"], 4); s.goldfish = True; s.hand.append("Full Throttle"); s.cast("Full Throttle"); d5 = combat_dmg(s)
check("Full Throttle + Jin copy = 5 combats", round(d5 / base, 3), 5.0)
# Savage Beating (entwined, 7 mana) = double strike in two combats = 4x one plain combat; only cast when it is lethal on the weakest target
s = mk([], 4); s.goldfish = True; s.hand.append("Savage Beating"); s.pool = 7; combat_dmg(s)
check("Savage Beating NOT cast when it cannot kill (life 1000)", "Savage Beating" in s.hand, True)
s = mk([], 4); s.goldfish = True
for o in s.opps: o.life = 16
s.hand.append("Savage Beating"); s.pool = 7; d = combat_dmg(s)
check("Savage Beating entwined deals 4x a plain combat", round(d / base, 3), 4.0)
check("...and leaves the hand", "Savage Beating" in s.hand, False)
s = mk([], 4); s.goldfish = True
for o in s.opps: o.life = 8
s.hand.append("Savage Beating"); s.pool = 5; d = combat_dmg(s)
check("Savage Beating with 5 mana (double strike only) deals 2x", round(d / base, 3), 2.0)
# Animated enchantments
s = game(bf=["Opalescence", "Impact Tremors", "Warleader's Call", "Arcane Adaptation", "Harmonic Prodigy"], kykar=False)
s.bx_seen = {n: 1 for n in ("Impact Tremors", "Warleader's Call", "Arcane Adaptation")}
d0 = total(s); s.tokens(1, 1, False)
check("Opalescence+Adaptation+Prodigy: Tremors 1 dmg x2 triggers x3 opps + Call same", total(s) - d0, 3 * 2 * 2)
s = game(bf=["Impact Tremors", "Warleader's Call", "Arcane Adaptation", "Harmonic Prodigy"], kykar=False)
d0 = total(s); s.tokens(1, 1, False)
check("No animator: Prodigy does nothing for Tremors (they are not creatures)", total(s) - d0, 3 * 2)
s = game(bf=["Starfield of Nyx", "Impact Tremors", "Warleader's Call", "Arcane Adaptation"], kykar=False)   # only 4 enchantments incl Starfield
d0 = total(s); s.tokens(1, 1, False)
check("Starfield with only 4 enchantments does not animate", G["bx_animated"](s), False)
s = game(bf=["Starfield of Nyx", "Impact Tremors", "Warleader's Call", "Arcane Adaptation", "Cathars' Crusade"], kykar=False)
check("Starfield with 5 enchantments animates", G["bx_animated"](s), True)
# animated bodies attack for their mana value and summoning-sick ones do not
s = game(bf=["Opalescence", "Cathars' Crusade", "Impact Tremors"], kykar=False); s.goldfish = True
s.bx_seen = {"Cathars' Crusade": 1, "Impact Tremors": 5}      # Tremors entered this turn (turn 5) -> sick
d0 = total(s); s.combat(); dd = total(s) - d0
s0 = game(kykar=False); s0.goldfish = True; s0.gr = [1, 5.0]; d1 = total(s0); s0.combat(); one = total(s0) - d1
check("Animated Crusade attacks as a 5-power ground creature (MV 5); sick Tremors does not", round(dd / one, 3), 1.0)
# wipe kills animated enchantments
s = game(bf=["Opalescence", "Cathars' Crusade", "Impact Tremors"], kykar=False)
s.answer = lambda kind, spell=True: None
s.wipe()
check("Creature wipe kills animated Crusade", s.bf["Cathars' Crusade"], 0); check("...but not Opalescence itself", s.bf["Opalescence"], 1)
# Starfield returns an enchantment at upkeep
s = game(bf=["Starfield of Nyx"], gy=["Cathars' Crusade"], kykar=False); s.lib = ["Basic"] * 30
G["bx_our_turn2"](s)
check("Starfield upkeep returns Cathars' Crusade", s.bf["Cathars' Crusade"], 1)
# Approach + Arcane Bombardment: the copy Bombardment casts counts as a cast but is not from hand and puts nothing in the library; it can never win
s = game(bf=["Arcane Bombardment"], kykar=False, gy=["Approach of the Second Sun"])
s.bomb_pool = []; s.lib = ["Basic"] * 30
s.bombardment(); s.bombardment()
check("Bombardment casting Approach twice never wins", s.result, None)
check("...and puts no Approach in the library", s.lib.count("Approach of the Second Sun"), 0)
check("...but it did count as casting Approach", s.ap_n, 2)
# ==== FX tests (2026-12-28 audit fixes; expectations from Oracle text in oracle_cur.json) ====
# 1. Crackle with Power {X}{X}{X}{R}{R}: 5X damage to each of up to X targets
for x in (1, 2, 3):
    s = game(hand=["Crackle with Power"], kykar=False, gy=[]); s.goldfish = True
    for o in s.opps: o.life = 1000
    p0 = s.pool; s.cast("Crackle with Power", sac_ok=True, x=x)
    check(f"Crackle X={x} costs 3X+2", p0 - s.pool, 3 * x + 2); check(f"Crackle X={x} deals 5X to each of X targets", total(s), 5 * x * x)
s = game(hand=["Crackle with Power"], kykar=False); s.goldfish = True; s.pool = 7
for o in s.opps: o.life = 1000
s.hand.append("x"); s.hand.remove("x")
check("Crackle with 7 mana: max X is 1 (X=2 costs 8)", (lambda: (s.try_finish(), s.pool)[1])(), 7)      # nothing kills at X<=1 (life 1000) -> not cast
s = game(hand=["Crackle with Power"], kykar=False); s.goldfish = True; s.pool = 8
for o in s.opps: o.life = 10
s.try_finish(); check("Crackle with 8 mana vs 10 life: X=2 kills two opponents (10 each)", (s.pool, sum(1 for o in s.opps if not o.alive)), (0, 2))
s = game(hand=["Crackle with Power"], kykar=False); s.goldfish = True; s.pool = 7
for o in s.opps: o.life = 10
s.try_finish(); check("Crackle with 7 mana vs 10 life: X=1 only 5 damage, kills nobody -> not cast", (s.pool, sum(1 for o in s.opps if not o.alive)), (7, 0))
s = game(bf=["Arcane Bombardment"], gy=["Crackle with Power"], kykar=False); s.goldfish = True; s.bomb_pool = []
for o in s.opps: o.life = 1000
s.bombardment(); check("Bombardment casts Crackle free: X = 0 -> 0 damage", total(s), 0)
s = game(kykar=False); s.goldfish = True; s.crackle(0); check("Crackle X=0 does nothing", total(s), 0)
# 2. double-counted handlers (one body / one trigger per event)
s = game(bf=["Jeskai Ascendancy"], kykar=False); s.hand = ["Opt", "Basic", "Basic"]; s.lib = ["Basic"] * 30; s.cast("Opt")
check("Jeskai Ascendancy: one noncreature cast = ONE trigger", s.asc, 1)
s = game(bf=["Jeskai Ascendancy"], kykar=False); s.fly = [1, 1.0]; s.asc = 1; a = combat_dmg(s)
s = game(kykar=False); s.fly = [1, 1.0]; b = combat_dmg(s)
check("Jeskai Ascendancy: one trigger pumps each creature by exactly +1 (one flier: +1 damage)", round(a - b, 6), 1.0)
s = game(kykar=False, hand=["Hullbreaker Horror"]); s.cast("Hullbreaker Horror")
check("Hullbreaker Horror: ONE 7-power body", (s.gr[0], s.gr[1]), (1, 7.0))
for o in s.opps: o.P = 100.0
s.hand = ["Opt"]; s.cast("Opt")
check("Hullbreaker Horror: one spell cast bounces once (biggest opposing board -10%)", sorted(round(o.P, 6) for o in s.opps), [90.0, 100.0, 100.0])
s = game(bf=["Purphoros, God of the Forge"], kykar=False); d0 = total(s); s.tokens(1, 1, False)
check("Purphoros: 2 damage to each of 3 opponents per creature entering (not 4)", total(s) - d0, 6)
for extra, want in (([], 1), (["Harmonic Prodigy"], 2), (["Roaming Throne"], 2), (["Harmonic Prodigy", "Roaming Throne"], 3)):
    s = game(bf=extra, kykar=False, hand=["Spellseeker"]); s.lib = ["Gamble", "Swords to Plowshares", "Path to Exile", "Opt", "Consider", "Expressive Iteration", "Brainstorm", "Basic"] + s.lib
    h0 = len(s.hand); s.cast("Spellseeker")
    check(f"Spellseeker ETB tutors {want} card(s) with {extra or 'no doublers'}", len(s.hand) - h0 + 1, want)
s = game(hand=["Akroma's Vengeance"], kykar=True)
for o in s.opps: o.P = 40.0
s.goldfish = False; s.cast("Akroma's Vengeance")
check("Akroma's Vengeance resolves ONCE: opposing boards x.15 (not x.015)", [round(o.P, 6) for o in s.opps], [6.0, 6.0, 6.0])
# 3. creature-enter triggers for cast creatures (Tremors 1 / Warleader's Call 1 / Purphoros 2 per creature, x3 opponents)
for cr in ("Monastery Mentor", "Jin-Gitaxias, Progress Tyrant", "Karlach, Fury of Avernus", "Third Path Iconoclast", "Snapcaster Mage", "Spellseeker", "Hullbreaker Horror", "Vraska, Soul of Stone"):
    got = []
    for bf in (["Impact Tremors"], ["Warleader's Call"], ["Purphoros, God of the Forge"]):
        s = game(bf=bf, kykar=False, hand=[cr]); s.lib = ["Basic"] * 40; s.gy = []; d0 = total(s); s.cast(cr); got.append(total(s) - d0)
    check(f"{cr} entering: Tremors 1, Warleader's Call 1, Purphoros 2 to each of 3 opponents", got, [3, 3, 6])
s = game(bf=["Impact Tremors"], kykar=False); d0 = total(s); s.cast("Kykar")
check("Kykar entering (commander) triggers Impact Tremors", total(s) - d0, 3)
# 4. tutors
tops = 0
for sd in range(20):
    s = game(kykar=False, hand=["Solve the Equation"], seed=sd); s.lib = ["Basic"] * 30 + ["Crackle with Power", "Akroma's Will"]; s.lib.reverse()
    s.cast("Solve the Equation"); tops += (s.lib[-1] == "Crackle with Power")
check("Solve the Equation shuffles: the cards held out of its search do not always come back on top", tops < 20, True)
s = game(kykar=True, hand=["Solve the Equation"]); s.ap_n = 1; s.lib = ["Basic"] * 30 + [FX_AP_ := "Approach of the Second Sun", "Crackle with Power"]
s.cast("Solve the Equation"); check("Solve the Equation fetches the second Approach of the Second Sun (default on)", FX_AP_ in s.hand, True)
s = game(kykar=True, hand=["Enlightened Tutor"]); s.lib = ["Basic"] * 30 + ["Impact Tremors", "Skullclamp"]; h0 = len(s.hand); s.cast("Enlightened Tutor")
check("Enlightened Tutor: card goes on TOP of the library, not into hand", (len(s.hand) - h0 + 1, s.lib[-1] in ("Impact Tremors", "Skullclamp")), (0, True))
s = game(kykar=False, hand=["Idyllic Tutor"]); s.lib = ["Basic"] * 30 + ["Cathars' Crusade"]; s.cast("Idyllic Tutor")
check("Idyllic Tutor can fetch Cathars' Crusade", "Cathars' Crusade" in s.hand, True)
s = game(kykar=False, hand=["Idyllic Tutor"]); s.lib = ["Basic"] * 30 + ["Purphoros, God of the Forge"]; s.cast("Idyllic Tutor")
check("Idyllic Tutor can fetch Purphoros (a legendary ENCHANTMENT creature per Oracle)", "Purphoros, God of the Forge" in s.hand, True)
s = game(kykar=False, hand=["Gamble"]); s.ap_n = 1; s.lib = ["Basic"] * 30 + ["Approach of the Second Sun"]; s.cast("Gamble")
check("Gamble takes the second Approach when the first was cast", "Approach of the Second Sun" in s.hand + s.gy, True)
# 5. Frantic Search {2}{U}: draw 2, discard 2, untap up to three lands. Arcane Bombardment copies are optional (no self-wipe)
s = game(kykar=False, hand=["Frantic Search", "Basic", "Basic", "Opt", "Consider"]); s.lib = ["Basic"] * 30; s.lands = 5; s.rock = 0; s.pool = 5; h0 = len(s.hand); g0 = len(s.gy); s.cast("Frantic Search")
check("Frantic Search costs MV 3 in the sim", K.C["Frantic Search"][0], 3)
check("Frantic Search: net hand -1 (Frantic out, +2 drawn, -2 discarded), 3 cards in the graveyard", (len(s.hand) - h0, len(s.gy) - g0), (-1, 3))
check("Frantic Search: pays 3 then untaps three lands (pool back to 5)", s.pool, 5)
s = game(bf=["Arcane Bombardment", "Impact Tremors"], gy=["Akroma's Vengeance"], hand=["Opt"], kykar=True); s.bomb_pool = []; s.piles = []; s.sfly = [4, 4.0]; s.goldfish = False
for o in s.opps: o.P = 5.0
s.cast("Opt")
check("Bombardment does NOT cast a copy of Akroma's Vengeance when we have the bigger board (Tremors survives)", (s.bf["Impact Tremors"], s.sfly[0]), (1, 5))
# 6. mana rocks enter untapped and tap the turn they land; Mindsplice costs 4 and only removes generic mana
for rk, net in (("Arcane Signet", -1), ("Talisman of Creativity", -1), ("Talisman of Progress", -1), ("Thought Vessel", -1), ("Izzet Signet", -1)):
    s = game(kykar=False, hand=[rk]); s.lands = 3; s.rock = 0; s.pool = 3; s.cast(rk)
    check(f"{rk}: cast (2) and tap the same turn -> net -1 mana (pool 2)", s.pool - 3, net)
s = game(kykar=False, hand=["Sol Ring"]); s.lands = 3; s.rock = 0; s.pool = 3; s.cast("Sol Ring"); check("Sol Ring: cast (1) and tap -> +1 net", s.pool - 3, 1)
check("Mindsplice Apparatus costs {3}{U} = 4", K.C["Mindsplice Apparatus"][0], 4)
s = game(bf=["Mindsplice Apparatus"], kykar=False); s.oil = 3
check("Mindsplice oil 3: Reiterate {1}{R}{R} -> 2 (RR stays)", s.cost("Reiterate"), 2)
check("Mindsplice oil 3: Render Silent {W}{U}{U} stays 3", s.cost("Render Silent"), 3)
check("Mindsplice oil 3: Approach {6}{W} -> 4", s.cost("Approach of the Second Sun"), 4)
check("Greater Auramancy costs {1}{W} = 2", K.C["Greater Auramancy"][0], 2)
# 7. Reiterate copies more than Crackle; Kykar's Spirit mana may pay for any worthwhile spell
for cardn, tag in (("Seething Song", "ritual"), ("Improvisation Capstone", "capstone"), ("Expressive Iteration", "iter"), ("Burn Down the House", "burndown")):
    check(f"{cardn} is a Reiterate-worthy copy target (key tag {tag})", tag in G["KEY"] and bool(K.C[cardn][2] & G["KEY"]), True)
s = game(kykar=False, hand=["Seething Song", "Reiterate"]); s.pool = 10; s.cast("Seething Song")
check("Reiterate copies Seething Song (a copy adds another {R}x5: pool well above a lone Song's 12)", s.pool > 12, True)
for cardn in ("Hullbreaker Horror", "Karlach, Fury of Avernus", "Approach of the Second Sun", "Replenish", "Burn Down the House", "Purphoros, God of the Forge"):
    check(f"Spirits may be sacrificed for {cardn}", cardn in K.SAC_OK, True)
check("...but a 1-mana cantrip (Opt) does not burn Spirits", "Opt" in K.SAC_OK, False)
# 8. Remove Enchantments answers an opposing enchantment sweep (GA_SWEEP model in kykar_aura)
G["GA_SWEEP"] = 1.0
s = game(bf=["Impact Tremors", "Cathars' Crusade"], hand=["Remove Enchantments"], kykar=False); s.open_mana = 3; s.round = 6; s.goldfish = True
s.opp_turn(s.opps[0])
check("Opposing enchantment sweep + Remove Enchantments + 1 mana: our enchantments return to hand", (s.bf["Impact Tremors"], "Impact Tremors" in s.hand, "Remove Enchantments" in s.hand), (0, True, False))
s = game(bf=["Impact Tremors", "Cathars' Crusade"], hand=[], kykar=False); s.open_mana = 3; s.round = 6; s.goldfish = True
s.opp_turn(s.opps[0])
check("...without Remove Enchantments the sweep puts them in the graveyard", (s.bf["Impact Tremors"], "Impact Tremors" in s.gy), (0, True))
G["GA_SWEEP"] = 0.01
# 9. Ral, Perch Protection, Monastery Mentor, Emperor, Opt
s = game(kykar=False, hand=["Ral, Storm Conduit", "Crackle with Power"]); s.cast("Ral, Storm Conduit")
check("Ral enters with 4 loyalty and uses ONE ability this turn: -2 with a key spell in hand (loyalty 2, copy armed)", (s.ralsc, s.ralsc_copy), (2, True))
pat = []; K.NULL = True
for t in range(4):
    s.hand = ["Crackle with Power"] if t % 2 == 0 else ["Basic"]; s.lib = ["Basic"] * 30; s.our_turn(); pat.append((s.ralsc, s.ralsc_copy))
K.NULL = False
check("Ral: one loyalty ability per turn (+2, +2, -2 only with a copy-worthy spell and loyalty 4, ...) never +2 and -2 on one turn", pat, [(4, False), (6, False), (4, True), (6, False)])
s = game(bf=["Impact Tremors", "Purphoros, God of the Forge"], kykar=False, hand=["Perch Protection"]); d0 = total(s); G["prt_birds"](s)
check("Perch Protection: four 2/2 FLYING Birds enter via Game.tokens (Tremors 4x3 + Purphoros 8x3 = 36) and sit in the NON-Spirit flier bucket (FG fix 12)", (s.sfly[0], s.nsf[2], s.nsf[3], total(s) - d0), (0, 4, 8.0, 36))
check("...and Perch Protection is exiled, not in the graveyard", "Perch Protection" in s.gy, False)
s = game(bf=["Monastery Mentor"], kykar=False); s.gr = [3, 3.0]; s.fx_monks = 3; s.fx_monks_ready = 3; s.fx_nc = 2; s.fx_mentor_ready = True
a = combat_dmg(s); s2 = game(kykar=False); s2.gr = [3, 3.0]; b = combat_dmg(s2)
check("Monastery Mentor + 3 Monks after 2 noncreature spells: prowess +2 each, Mentor 2/2 +2 -> 13 power vs 3", round(a / b, 6), round(13 / 3, 6))
s = game(kykar=False, hand=["The Wandering Emperor"]); s.cast("The Wandering Emperor")
check("The Wandering Emperor: loyalty 3 (Forge script / Scryfall; FG fix 9), flash -> one ability the turn she is cast (-1: 2/2 Samurai) -> loyalty 2", (s.loy["emp"], s.sgr[0]), (2, 1))
# 10. Cathars' Crusade counters leave with a sacrificed Spirit; Approach copy / life / counterable; Stormchaser's Talent gone
s = game(bf=["Cathars' Crusade"], kykar=True); s.fly = [4, 12.0]; s.pool = 0; s.pay(2, True)
check("Sacrificing 2 of 4 Spirits (3 power each with counters) removes 6 power", (s.fly[0], round(s.fly[1], 6)), (2, 6.0))
s = game(bf=["Jin-Gitaxias, Progress Tyrant"], hand=["Approach of the Second Sun"], kykar=False); s.lib = ["Basic"] * 30; l0 = s.life; s.cast("Approach of the Second Sun")
check("Approach + Jin copy: only ONE Approach goes to the library, 7 life per resolution (14)", (s.lib.count("Approach of the Second Sun"), s.life - l0), (1, 14))
check("Approach is a counterable key spell", "approach" in K.C["Approach of the Second Sun"][2], True)
s = game(kykar=False); s.tal = 3; n0 = s.creatures(); s.hand = ["Opt"]; s.cast("Opt")
check("Stormchaser's Talent level 3 Otters stop when the Class is gone", s.creatures() - n0, 0)
s = game(bf=["Stormchaser's Talent"], kykar=False); s.tal = 3; n0 = s.creatures(); s.hand = ["Opt"]; s.cast("Opt")
check("Stormchaser's Talent level 3: one Otter per instant/sorcery", s.creatures() - n0, 1)
# ==== FG tests (2026-12-29 Forge-script audit fixes; expectations from forge/audit/scripts/all_scripts.txt) ====
def land_game(hand, bf_lands=(), lands_n=None, pool=0, opps=3):
    s = game(kykar=False, hand=list(hand)); G["fg_state"](s); s.fg_lands = []
    for nm, ty, tp in bf_lands:
        s.fg_lands.append({"name": nm, "cols": "".join(sorted(G["FG_LAND"][nm][0])) if nm in G["FG_LAND"] else {"I": "U", "P": "W", "M": "R"}[ty], "rule": G["FG_LAND"][nm][1] if nm in G["FG_LAND"] else "u",
                           "x": G["FG_LAND"][nm][2] if nm in G["FG_LAND"] else "", "types": ty, "tapped": tp, "turn": 0})
    s.lands = len(bf_lands) if lands_n is None else lands_n; s.pool = pool; s.turn = 5
    return s
# 1. lands (fix id: lands)
for nm in ("Mystic Monastery", "Path of Ancestry", "Raugrin Triome"):
    s = land_game([nm]); s.play_land()
    check(f"{nm} enters tapped (Forge script): counts as a land, adds no mana this turn", (s.lands, s.pool), (1, 0))
s = land_game(["Clifftop Retreat"]); s.play_land(); check("Clifftop Retreat with no Mountain/Plains enters tapped", (s.lands, s.pool), (1, 0))
s = land_game(["Clifftop Retreat"], [("Plains", "P", False)]); s.play_land(); check("Clifftop Retreat with a Plains enters untapped", (s.lands, s.pool), (2, 1))
s = land_game(["Glacial Fortress"], [("Mountain", "M", False)]); s.play_land(); check("Glacial Fortress with only a Mountain enters tapped", s.pool, 0)
s = land_game(["Sulfur Falls"], [("Island", "I", False)]); s.play_land(); check("Sulfur Falls with an Island enters untapped", s.pool, 1)
s = land_game(["Inspiring Vantage"], [("Plains", "P", False)] * 2); s.play_land(); check("Inspiring Vantage with 2 other lands enters untapped", s.pool, 1)
s = land_game(["Seachrome Coast"], [("Plains", "P", False)] * 3); s.play_land(); check("Seachrome Coast with 3 other lands enters tapped", s.pool, 0)
s = land_game(["Training Center"]); s.play_land(); check("Training Center with 3 opponents enters untapped", s.pool, 1)
s = land_game(["Hallowed Fountain"], pool=1); s.hand.append("Impact Tremors"); s.play_land()
check("Shockland with a 2-mana play waiting pays 2 life and enters untapped", (s.pool, s.life), (2, 38))
s = land_game(["Steam Vents"], pool=5); s.play_land(); check("Shockland with nothing to enable enters tapped (no life paid)", (s.pool, s.life), (5, 40))
s = land_game(["Reliquary Tower"]); s.play_land(); check("Reliquary Tower sets the no-maximum-hand-size flag", s.bf["Reliquary Tower"], 1)
s = land_game(["Raugrin Triome"], [("Plains", "P", False)] * 5, pool=3); s.lib = ["Basic"] * 20; s.hand = ["Raugrin Triome"]; s.lands = 5; G["fg_main"](s)
check("Raugrin Triome cycling {3} when flooded: card to graveyard, one card drawn", ("Raugrin Triome" in s.gy, s.hand, s.pool), (True, ["Basic"], 0))
# colours (fix id: colors)
s = land_game([], [("Island", "I", False)] * 4); s.pool = 4; s.hand = ["Kykar"]
check("Kykar {1}{U}{R}{W}: 4 Islands cannot pay it (no R, no W)", s.colors_ok("Kykar"), False)
s = land_game([], [("Island", "I", False), ("Plains", "P", False), ("Mountain", "M", False), ("Island", "I", False)]); s.pool = 4
check("Kykar with Island + Plains + Mountain + 1 more: castable", s.colors_ok("Kykar"), True)
s = land_game([], [("Island", "I", False), ("Plains", "P", False), ("Island", "I", False), ("Mystic Monastery", "", True)]); s.pool = 3; s.turn = 0
check("a land that entered tapped this turn gives no colour (Monastery would be the only R)", s.colors_ok("Kykar"), False)
s = land_game([], [("Island", "I", False)] * 2 + [("Plains", "P", False)]); s.pool = 3; s.hand = ["Counterspell"]
check("Counterspell {U}{U}: castable with 2 Islands; a second blue spell the same turn is not (pips already spent)", (s.colors_ok("Counterspell"), (s.cast("Counterspell"), s.colors_ok("Counterspell"))[1]), (True, False))
# 2. Jin-Gitaxias under Arcane Adaptation: ActivationLimit blocks Panharmonicon
s = game(bf=["Jin-Gitaxias, Progress Tyrant", "Arcane Adaptation", "Harmonic Prodigy", "Roaming Throne"], kykar=False, hand=["Opt"]); s.lib = ["Basic"] * 30; h0 = len(s.hand); s.cast("Opt")
check("Jin + Arcane Adaptation + Prodigy + Throne: exactly ONE copy of Opt (draw 1 + 1)", len(s.hand) - h0 + 1, 2)
# 3. Starfield: an enchantment entering as a creature fires creature-enter triggers
s = game(bf=["Starfield of Nyx", "Impact Tremors", "Warleader's Call", "Rhystic Study"], kykar=False, hand=["Anointed Procession"]); d0 = total(s); s.cast("Anointed Procession")
check("Starfield + 4 enchantments: the 5th enchantment entering is a creature -> Tremors 1 + Warleader's Call 1 to each of 3 opponents", total(s) - d0, 6)
s = game(bf=["Starfield of Nyx", "Impact Tremors", "Warleader's Call"], kykar=False, hand=["Replenish"], gy=["Rhystic Study", "Arcane Adaptation"]); d0 = total(s); s.cast("Replenish")
check("Replenish returning 2 enchantments (5 total after the batch): each enters as a creature -> 2 x (1+1) x 3", total(s) - d0, 12)
s = game(bf=["Impact Tremors", "Warleader's Call", "Rhystic Study"], kykar=False, hand=["Anointed Procession"]); d0 = total(s); s.cast("Anointed Procession")
check("without Starfield/Opalescence an entering enchantment is not a creature (no pings)", total(s) - d0, 0)
# 4. Caretaker's Talent
s = mk(["Caretaker's Talent"], 5); s.goldfish = True; s.nw_tl3 = True; a = combat_dmg(s); s = mk(["Caretaker's Talent"], 5); s.goldfish = True; b = combat_dmg(s)
check("Caretaker's Talent level 3: five 1/1 tokens get +2/+2 (3x the power of the same board without level 3, within the sim's combat model)", round(a / b, 6) > 2.9, True)
s = mk(["Caretaker's Talent"], 5); s.goldfish = True; s.nw_tl3 = True; s.bf["Caretaker's Talent"] = 0; a = combat_dmg(s)
check("...and not once the Class is gone", round(a / b, 6), 1.0)
s = game(kykar=False); s.fly = [1, 1.0]; s.gr = [2, 4.0]; G["nw_copy_token"](s)
check("Caretaker's Talent level 2 copies the BEST token (a 2-power ground token, not a 1/1 Spirit)", (s.sgr[0], s.sgr[1], s.sfly[0]), (1, 2.0, 0))
# 5. Vraska
s = game(bf=["Vraska, Soul of Stone"], kykar=False, hand=["Opt", "Consider"]); s.lib = ["Basic"] * 30; n0 = s.creatures(); t0 = s.treas; s.cast("Opt"); s.cast("Consider")
check("Vraska: EVERY noncreature spell makes a Sculpture token (2 spells = 2 tokens), no instant mana", (s.creatures() - n0, s.treas - t0, s.fg_vr), (2, 0, 2))
s = game(bf=["Vraska, Soul of Stone", "Impact Tremors"], kykar=False, hand=["Opt"]); s.lib = ["Basic"] * 30; d0 = total(s); s.cast("Opt")
check("Vraska token entering triggers Impact Tremors (3 opponents)", total(s) - d0, 3)
s = game(kykar=False, hand=["Impact Tremors", "Basic"]); s.lib = ["Basic"] * 30; s.lands = 1; s.rock = 0; s.gr = [2, 2.0]; s.fg_vr = 2; K.NULL = True; s.our_turn(); K.NULL = False
check("Sculptures made last turn: cashed in for mana (2 treasures, 2 tokens sacrificed) when we lack mana", (s.treas, s.gr[0]), (2, 0))
# 6. Rhystic Study
def rhy(rnd):
    s = game(bf=["Rhystic Study"], kykar=False); s.lib = ["Basic"] * 3000; s.round = rnd; h0 = len(s.hand)
    for _ in range(2000): s.rhystic(s.opps[0])
    return (len(s.hand) - h0) / 2000
check("Rhystic Study round 3: ~0.9 spells x 75% unpaid = 0.675 draws per opponent turn", 0.60 < rhy(3) < 0.75, True)
check("Rhystic Study round 8: ~0.5 spells x 30% unpaid = 0.15 draws per opponent turn", 0.11 < rhy(8) < 0.20, True)
# 7. Swords / Path / Wear // Tear
s = game(kykar=False, hand=["Swords to Plowshares"]); s.goldfish = False
for o in s.opps: o.P = 100.0
s.cast("Swords to Plowshares"); big = max(s.opps, key=lambda o: o.life)
check("Swords to Plowshares: exile their biggest board share (P x0.7) and they gain life (+8 cap)", (sorted(round(o.P, 6) for o in s.opps), round(big.life, 6)), ([70.0, 100.0, 100.0], 1008.0))
s = game(kykar=False, hand=["Path to Exile"])
for o in s.opps: o.P = 100.0
s.cast("Path to Exile"); check("Path to Exile: P x0.8", sorted(round(o.P, 6) for o in s.opps), [80.0, 100.0, 100.0])
check("Wear // Tear: MV 3 in the library, cast as Wear for {1}{R} = 2", (K.C["Wear // Tear"][0], game(kykar=False).cost("Wear // Tear")), (3, 2))
check("Return the Favor: MV 2 in the library, +{1} copy mode when cast = 3", (K.C["Return the Favor"][0], game(kykar=False).cost("Return the Favor")), (2, 3))
# 8. Spellseeker picks only MV <= 2 spells
s = game(kykar=False, hand=["Spellseeker"]); s.lib = ["Basic"] * 20 + ["Wear // Tear", "Return the Favor"]; s.cast("Spellseeker")
check("Spellseeker never fetches Wear // Tear (MV 3); Return the Favor (MV 2) is legal", ("Wear // Tear" in s.hand, "Return the Favor" in s.hand), (False, True))
s = game(kykar=True, hand=["Spellseeker"]); s.fly = [4, 4.0]; s.lib = ["Basic"] * 20 + ["Crackle with Power", "Gamble"]; s.cast("Spellseeker")
check("Spellseeker with a Spirit board takes Crackle with Power (MV 2 in the library)", "Crackle with Power" in s.hand, True)
# 10. Approach: the winning cast must come from the hand
s = game(kykar=False, hand=["Approach of the Second Sun"]); s.ap_n = 1; s.lib = ["Basic"] * 30; s.cast("Approach of the Second Sun")
check("Approach cast from hand after one earlier cast wins", s.result, "win")
s = game(kykar=False, hand=[]); s.ap_n = 1; s.lib = ["Basic"] * 30; G["sv_free"](s, "Approach of the Second Sun")
check("Approach cast free from exile (Improvisation Capstone) as the second cast does NOT win; it goes 7th from the top", (s.result, s.lib.count("Approach of the Second Sun"), s.ap_n), (None, 1, 2))
# 11. Purphoros is an enchantment creature: a creature spell when cast
s = game(kykar=True, hand=["Purphoros, God of the Forge", "Opt"]); s.lib = ["Basic"] * 30; n0 = s.creatures(); s.cast("Purphoros, God of the Forge")
check("Casting Purphoros makes no Kykar Spirit (creature spell) but casting Opt does", (s.creatures() - n0, (s.cast("Opt"), s.creatures() - n0)[1]), (0, 1))
check("Purphoros stays an enchantment for tutors / Replenish (type unchanged)", K.C["Purphoros, God of the Forge"][1], "ench")
# 12. Perch Birds are not Spirits
s = game(kykar=True); s.pool = 0; G["prt_birds"](s)
check("Kykar can sacrifice only the one Spirit from the Perch cast trigger, never the 4 Birds", (s.avail(True), s.nsf[2]), (1, 4))
# 14. Hullbreaker Horror under Arcane Adaptation, Artist's Talent, Skullclamp, Bombardment, Karlach
s = game(bf=["Hullbreaker Horror", "Arcane Adaptation", "Harmonic Prodigy", "Roaming Throne"], kykar=False, hand=["Opt"])
for o in s.opps: o.P = 100.0
s.cast("Opt"); check("Hullbreaker Horror is a Wizard under Adaptation: Prodigy + Throne make 3 bounces per cast (one per opponent board, each x0.9)", sorted(round(o.P, 6) for o in s.opps), [90.0, 90.0, 90.0])
s = game(bf=["Artist's Talent", "Impact Tremors"], kykar=False); s.nw_al3 = True; d0 = total(s); s.tokens(2, 1, False)
check("Artist's Talent level 3: two Tremors triggers = two damage events: (1+2) x 2 x 3 opponents = 18", total(s) - d0, 18)
s = game(bf=["Artist's Talent"], kykar=False); s.nw_al2 = True
check("Artist's Talent level 2 only removes generic mana: Counterspell {U}{U} stays 2, Seething Song {2}{R} -> 2", (s.cost("Counterspell"), s.cost("Seething Song")), (2, 2))
s = game(bf=["Skullclamp"], kykar=False); s.gr = [5, 5.0]; s.pool = 5; s.lib = ["Basic"] * 40; s.hand = []; G["fx_main"](s); a = len(s.hand)
s = game(bf=["Skullclamp"], kykar=False); s.gr = [5, 5.0]; s.pool = 5; s.bonus = 1; s.lib = ["Basic"] * 40; s.hand = []; G["fx_main"](s)
check("Skullclamp: a 1/1 token dies (draw 2 each) but a token with a +1/+1 counter or an anthem survives (no draw)", (a > 0, len(s.hand)), (True, 0))
s = game(bf=["Skullclamp"], kykar=False); s.gr = [4, 4.0]; s.pool = 3; s.lib = ["Basic"] * 40; s.hand = []; s.end_step(); check("no legacy end-step Skullclamp loop (main phase handles it)", len(s.hand), 0)
s = game(bf=["Arcane Bombardment"], kykar=False); s.bomb_pool = ["Opt"]; s.bf["Arcane Bombardment"] = 0; s.bf["Arcane Bombardment"] += 1; s.enter_permanent("Arcane Bombardment")
check("a re-entering Arcane Bombardment starts with an empty exiled pile", s.bomb_pool, [])
s = game(bf=["Karlach, Fury of Avernus"], kykar=False); s.goldfish = True; s.sgr = [3, 3.0]; k0 = BXS["karlach extra combat"]; s.combat()
check("Karlach: no attacker (only summoning-sick tokens) -> no extra combat", BXS["karlach extra combat"] - k0, 0)
s = game(bf=["Karlach, Fury of Avernus"], kykar=False); s.goldfish = True; s.gr = [1, 1.0]; k0 = BXS["karlach extra combat"]; s.combat()
check("Karlach with an attacker -> one extra combat", BXS["karlach extra combat"] - k0, 1)
# 13. Reiterate needs a spell on the stack: never cast on its own in the main phase
s = game(kykar=False, hand=["Reiterate"]); s.pool = 10; s.main_phase()
check("Reiterate is held (copies a spell on the stack only): not cast by the main phase", "Reiterate" in s.hand, True)

s = game(kykar=False, hand=["Confounding Riddle"]); s.lib = ["Basic"] * 30; l0 = len(s.lib); g0 = len(s.gy); h0 = len(s.hand); s.cast("Confounding Riddle")
check("Confounding Riddle cast for its dig mode (FG, matches Forge): library -4, hand 0 (Riddle out, 1 in), graveyard +4", (l0 - len(s.lib), len(s.hand) - h0, len(s.gy) - g0), (4, 0, 4))
# ---- POL tests (kykar_pol.py: policy fixes 2026-12-29; each fix is also run with its switch OFF to show the old behaviour) ----
import subprocess
def pol(off=()):
    G["POL_OFF"] = set(off)
OFF_ALL = set(G["POL_IDS"])
# 1 discard table
hand8 = ["Counterspell", "Arcane Denial", "Crackle with Power", "Akroma's Will", "Remove Enchantments", "Render Silent", "Approach of the Second Sun", "Seething Song"]
pol(); s = game(kykar=False, hand=hand8, lands=3); s.discard_worst(); check("POL1 discard: the real dead card (Seething Song) goes, not a counterspell / Crackle / Approach", s.gy[-1], "Seething Song")
pol(["discard"]); s = game(kykar=False, hand=hand8, lands=3); s.discard_worst(); check("POL1 discard OFF: old behaviour = first value-1 card (Counterspell)", s.gy[-1], "Counterspell")
pol(); s = game(kykar=False, hand=["Counterspell", "Basic"], lands=5); s.discard_worst(); check("POL1 extra land with 5 lands in play is still the first thing discarded", s.gy[-1], "Basic")
s = game(kykar=False, hand=["Counterspell", "Basic"], lands=4); s.discard_worst(); check("POL1 land with 4 lands in play goes before Counterspell", s.gy[-1], "Basic")
s = game(kykar=False, hand=["Counterspell", "Basic"], lands=2); s.discard_worst(); check("POL1 land is kept when short of lands", s.gy[-1], "Counterspell")
s = game(kykar=False, hand=["Approach of the Second Sun", "Seething Song", "Opt"], lands=3); s.ap_n = 1; s.discard_worst(); check("POL1 Approach is never discarded over Seething Song / Opt", s.gy[-1], "Seething Song")
# 2 second mulligan
def final_hands(n):
    bad = six = 0
    for sd in range(n):
        g_ = K.Game(list(PL_TTS)[:3], 1.0, True, random.Random(sd), FINAL)
        nl = sum(1 for c in g_.hand if K.C[c][1] == "land"); six += len(g_.hand) == 6; bad += (nl <= 1 or nl >= 6)
        assert len(g_.hand) + len(g_.lib) == 99, (len(g_.hand), len(g_.lib))
    return bad, six
pol(); b_on, six_on = final_hands(3000); pol(["mull2"]); b_off, six_off = final_hands(3000); pol()
check("POL2 second mulligan: fewer kept 0-1 / 6+ land hands (on < off / 3)", b_on < b_off / 3, True)
check("POL2 second mulligan: some hands have 6 cards (London bottom 1), none with it OFF", (six_on > 0, six_off), (True, 0))
# 3 Kykar recast cap
pol(); s = game(kykar=False); s.tax = 6; s.pool = 30; s.hand = []; s.main_phase(); check("POL3 kcap: Kykar is not recast at total cost 10", s.kykar, False)
s = game(kykar=False); s.tax = 4; s.pool = 30; s.hand = []; s.main_phase(); check("POL3 kcap: Kykar IS recast at total cost 8", s.kykar, True)
pol(["kcap"]); s = game(kykar=False); s.tax = 6; s.pool = 30; s.hand = []; s.main_phase(); check("POL3 kcap OFF: old behaviour recasts at cost 10", s.kykar, True); pol()
# 4 defence mode
def dfn(life=3):
    s = game(kykar=True, hand=["Mindsplice Apparatus", "Swords to Plowshares", "Path to Exile"]); s.goldfish = False; s.life = life; s.pool = 4
    for o in s.opps: o.P = 40.0
    s.main_phase(); return s
pol(); s = dfn(); check("POL4 defence: at life 3 Swords + Path are cast first, Mindsplice waits", (s.bf["Mindsplice Apparatus"], "Swords to Plowshares" in s.gy, "Path to Exile" in s.gy), (0, True, True))
pol(["defence"]); s = dfn(); check("POL4 defence OFF: Mindsplice is cast, the removal stays in hand", (s.bf["Mindsplice Apparatus"], "Swords to Plowshares" in s.hand), (1, True)); pol()
s = dfn(life=12); check("POL4 defence not active at life 12 (Mindsplice cast as before)", s.bf["Mindsplice Apparatus"], 1)
# 5 Replenish
pol(); s = game(kykar=False, gy=["Impact Tremors"]); check("POL5 Replenish not wanted with 1 enchantment in the graveyard", s.wants("Replenish"), False)
s = game(kykar=False, gy=["Impact Tremors", "Rhystic Study"]); check("POL5 Replenish wanted with 2", s.wants("Replenish"), True)
s = game(kykar=True, gy=["Impact Tremors"]); check("POL5 Replenish wanted with 1 enchantment while Kykar is out", s.wants("Replenish"), True)
s = game(kykar=True, gy=[]); check("POL5 Replenish not wanted with an empty graveyard", s.wants("Replenish"), False)
pol(["replenish"]); s = game(kykar=False, gy=["Impact Tremors"]); check("POL5 Replenish OFF: old behaviour wants it with 1 enchantment and no Kykar", s.wants("Replenish"), True); pol()
# 6 Gamble
def gmb(off=(), lands=2):
    pol(off); s = game(kykar=False, hand=["Gamble", "Counterspell", "Counterspell"], lands=lands); s.turn = 5; s.rock = 0
    s.lib = ["Basic"] * 10 + ["Impact Tremors", "Arcane Bombardment"]; s.cast("Gamble"); pol()
    return sum(1 for c in s.hand + s.gy if c == "Basic")
check("POL6 Gamble stuck on 2 lands fetches a land (it can be the random discard, but it is fetched)", gmb(), 1)
check("POL6 Gamble OFF: fetches an enchantment instead", gmb(["gamble"]), 0)
check("POL6 Gamble with 5 lands does not fetch a land", gmb(lands=5), 0)
pol(); check("POL6 Gamble alone in hand is held", game(kykar=False, hand=["Gamble"]).wants("Gamble"), False)
check("POL6 Gamble with 2 other cards is cast", game(kykar=False, hand=["Gamble", "Counterspell", "Arcane Denial"]).wants("Gamble"), True)
check("POL6 Gamble with 1 other card that is not castable (counter) = the only play", game(kykar=False, hand=["Gamble", "Counterspell"]).wants("Gamble"), True)
check("POL6 Gamble with 1 other card that is castable is held (cast the other first)", game(kykar=False, hand=["Gamble", "Opt"]).wants("Gamble"), False)
pol(["gamble"]); check("POL6 Gamble OFF: cast alone (old)", game(kykar=False, hand=["Gamble"]).wants("Gamble"), True); pol()
# 7 Rooms second door
ROOM = "Dollmaker's Shop // Porcelain Gallery"
def room(off=()):
    pol(off); s = game(kykar=False, hand=[ROOM]); s.pool = 9; s.turn = 5; s.gr = [4, 4.0]; s.main_phase(); pol(); return s
s = room(); check("POL7 rooms: Kykar (4) comes first, the 6-mana door is not paid before him", (s.kykar, G["rm_open"](s, "gallery")), (True, False))
s = room(["rooms"]); check("POL7 rooms OFF: the door is paid first and Kykar is stuck", (s.kykar, G["rm_open"](s, "gallery")), (False, True))
pol(); s = game(kykar=False, hand=[ROOM]); s.pool = 12; s.turn = 5; s.gr = [4, 4.0]; s.main_phase(); check("POL7 rooms: with 12 mana Kykar AND the door (paid after him)", (s.kykar, G["rm_open"](s, "gallery")), (True, True))
# 8 land after cantrip
def late(off=()):
    pol(off); s = game(kykar=False, hand=["Opt"], lands=8); s.turn = 5; s.lib = ["Basic"] * 30; s.main_phase(); pol(); return s.lands
check("POL8 landlate: Opt draws a land and it is played the same turn", late(), 9)
check("POL8 landlate OFF: the land stays in hand", late(["landlate"]), 8)
# 9 Spirit reserve at low life
def spi(life, pool=2, opp_p=20.0, n=6, hand=(), cur=None, bf=()):
    s = game(kykar=True, hand=hand, bf=bf); s.goldfish = False; s.life = life; s.pool = pool; s.fly = [n, float(n)]
    for o in s.opps: o.P = opp_p
    s.pol_cur = cur; return s
pol(); check("POL9 spirit: life 8 + big opposing boards: all 6 Spirits stay home (avail = pool only)", spi(8).avail(True), 2)
check("POL9 spirit: life 20: all Spirits can be sacrificed", spi(20).avail(True), 8)
pol(["spirit"]); check("POL9 spirit OFF at life 8", spi(8).avail(True), 8); pol()
s = spi(8, opp_p=4.0); s.opps[1].alive = False; s.opps[2].alive = False; check("POL9 reserve = 1 attacker -> 1 Spirit kept (5 can be sacrificed)", (G["pol_spirit_reserve"](s), s.avail(True)), (1, 7))
s.opps[0].trample = True; check("POL9 trample: power-4 trampler needs 4 more Spirits (1/1 blockers) -> reserve 5", G["pol_spirit_reserve"](s), 5)
s = spi(8, cur="Akroma's Vengeance"); check("POL9 exception (a): board-wipe play may sacrifice everything", s.avail(True), 8)
s = spi(8, cur="Opt"); check("POL9 a cheap spell gets no exception", s.avail(True), 2)
s = spi(8, hand=["Crackle with Power", "Opt", "Brainstorm", "Ponder"], cur="Crackle with Power", pool=2); check("POL9 exception (b) fails: Crackle needs 3 Spirits, only 1 replaceable this turn (< half)", s.avail(True), 2)
s = spi(8, hand=["Crackle with Power", "Opt", "Brainstorm", "Ponder"], cur="Crackle with Power", pool=2, bf=["Veyran, Voice of Duality"]); check("POL9 exception (b) holds with Veyran (2 per spell = 2 >= half of 3)", s.avail(True), 8)
# determinism: the same game in processes with different string-hash seeds (the tracer's own 'castable' display is a set; it is filtered out)
def tr(h):
    o = subprocess.run([sys.executable, "kykar_trace.py", "trace", "TTS", "1248", "TTS", "5", "Top100", "300"], env=dict(os.environ, PYTHONHASHSEED=str(h)), capture_output=True, text=True, cwd=HERE).stdout
    return [l for l in o.splitlines() if "castable:" not in l and " over: " not in l and not l.lstrip().startswith("BX")]
a_, b_ = tr(1), tr(23)
check("POL determinism: 3 traced games identical under PYTHONHASHSEED 1 and 23", (len(a_) > 100, a_ == b_), (True, True))
pol()

# ---- RR tests (kykar_rr.py: rule fixes from the Forge replay, 2026-12-29d; each fix is also run with its switch OFF to show the old behaviour) ----
def rr(off=()):
    G["RR_OFF"] = set(off); G["rr_set_draw1"]()
RR_ALL = set(G["RR_IDS"])
def lands_board(s, spec, rocks=()):
    """spec = [(land name, colours)], tapped=False; rocks = names of mana rocks in play"""
    G["fg_state"](s); s.fg_lands = []; s.fg_spent = []
    for nm, cols in spec: s.fg_lands.append({"name": nm, "cols": cols, "rule": "u", "x": "", "types": "", "tapped": False, "turn": 0})
    s.lands = len(spec); s.rock = len(rocks)
    for r in rocks: s.bf[r] = 1
    s.pool = 10; s.life = 40; s.turn = 5
    return s
# 1 first-turn draw
def first_turn_draws(n, off=()):
    rr(off); c = 0
    for sd in range(n):
        s = K.Game(list(PL_TTS)[:3], 1.0, True, random.Random(sd), FINAL); s.turn = 0
        h0 = len(s.hand); s.main_phase = lambda: None; s.combat = lambda: None; s.end_step = lambda: None; s.play_land = lambda: None
        s.our_turn(); c += (len(s.hand) - h0 == 1)
    rr(); return c
check("RR1 draw1: the first turn always draws (200 of 200 games)", first_turn_draws(200), 200)
c_old = first_turn_draws(400, ["draw1"]); check("RR1 draw1 OFF: old behaviour, the first draw is skipped about 25% of the time (between 65% and 85% draw)", .65 * 400 < c_old < .85 * 400, True)
# 2 painland / Talisman damage
rr(); s = lands_board(game(kykar=False, hand=["Opt"]), [("Adarkar Wastes", "UW")]); s.cast("Opt")
check("RR2 pain: Opt ({U}) paid by Adarkar Wastes (the only blue source): 1 damage", s.life, 39)
s = lands_board(game(kykar=False, hand=["Opt"]), [("Adarkar Wastes", "UW"), ("Island", "U")]); s.cast("Opt")
check("RR2 pain: Opt with an Island also available: no damage (the fewest pain taps)", s.life, 40)
s = lands_board(game(kykar=False, hand=["Counterspell"]), [("Adarkar Wastes", "UW"), ("Island", "U")]); s.cast("Counterspell")
check("RR2 pain: Counterspell {U}{U} needs both Island and the painland: 1 damage", s.life, 39)
s = lands_board(game(kykar=False, hand=["Sol Ring"]), [("Adarkar Wastes", "UW"), ("Plains", "W")]); s.cast("Sol Ring")
check("RR2 pain: a generic cost (Sol Ring {1}) tapped from the painland for {C} costs no life", s.life, 40)
s = lands_board(game(kykar=False, hand=["Opt"]), [("Plains", "W")], rocks=["Talisman of Creativity"]); s.cast("Opt")
check("RR2 pain: Talisman of Creativity tapped for {U}: 1 damage", s.life, 39)
s = lands_board(game(kykar=False, hand=["Opt"]), [("Plains", "W")], rocks=["Izzet Signet"]); s.cast("Opt")
check("RR2 pain: Izzet Signet has no damage", s.life, 40)
s = lands_board(game(kykar=False, hand=["Opt", "Brainstorm"]), [("Adarkar Wastes", "UW")]); s.cast("Opt"); s.pool = 10; s.cast("Brainstorm")
check("RR2 pain: a land is tapped once, but two blue spells in one turn need two blue mana (here only 1 blue source -> second spell refused, 1 damage total)", (s.life, "Brainstorm" in s.hand), (39, True))
s = lands_board(game(kykar=False, hand=["Opt", "Brainstorm"]), [("Adarkar Wastes", "UW"), ("Shivan Reef", "UR")]); s.cast("Opt"); s.cast("Brainstorm")
check("RR2 pain: two painlands pay two blue spells: 2 damage", s.life, 38)
rr(["pain"]); s = lands_board(game(kykar=False, hand=["Opt"]), [("Adarkar Wastes", "UW")]); s.cast("Opt")
check("RR2 pain OFF: old behaviour, no damage", s.life, 40); rr()
# 3 monarch
def mon_game(seed=1, hand=(), lib=40, **kw):
    s = game(hand=hand, kykar=False, seed=seed, **kw); s.goldfish = False; s.lib = ["Basic"] * lib; s.pool = 0; s.open_mana = 0; return s
rr(); s = mon_game(); s.rr_mon = "us"; h0 = len(s.hand); s.end_step(); check("RR3 monarch: we are monarch -> draw a card at our end step", len(s.hand) - h0, 1)
s = mon_game(); h0 = len(s.hand); s.end_step(); check("RR3 monarch: nobody is monarch -> no draw", len(s.hand) - h0, 0)
s = mon_game(); s.rr_mon = s.opps[0]; h0 = len(s.hand); s.end_step(); check("RR3 monarch: an opponent is monarch -> no draw for us", len(s.hand) - h0, 0)
s = mon_game(); s.rr_mon_script = {5}; s.turn = 5; h0 = len(s.hand); s.end_step(); a = len(s.hand) - h0; s.turn = 6; h0 = len(s.hand); s.end_step(); check("RR3 monarch replay script: draws on the recorded own turn only", (a, len(s.hand) - h0), (1, 0))
rr(["monarch"]); s = mon_game(); s.rr_mon = "us"; h0 = len(s.hand); s.end_step(); check("RR3 monarch OFF: no draw", len(s.hand) - h0, 0); rr()
s = mon_game(); s.fly = [4, 4.0]; t = s.target(); s.rr_mon = t; s.combat(); check("RR3 monarch: our combat damage to the monarch's controller takes the crown", s.rr_mon, "us")
s = mon_game(); s.fly = [4, 4.0]; other = [o for o in s.opps if o is not s.target()][0]; s.rr_mon = other; s.combat(); check("RR3 monarch: hitting a player who is NOT the monarch does not take it", s.rr_mon is other, True)
lost = ok_ = 0
for sd in range(60):
    s = mon_game(seed=sd); s.rr_mon = "us"; o = s.opps[0]; o.P = 45.0; s.round = 6; l0 = s.life; G["RR_MON_P"] = 0.0
    s.opp_turn(o)
    if not s.result and s.life < l0: lost += 1; ok_ += (s.rr_mon is o)
G["RR_MON_P"] = 0.06
check("RR3 monarch: when an opponent's combat damage hits us we lose the crown to that opponent (all cases consistent, some cases happen)", (lost > 0, ok_ == lost), (True, True))
G["RR_MON_P"] = 1.0; s = mon_game(seed=3); o = s.opps[0]; s.round = 2; s.opp_turn(o); G["RR_MON_P"] = 0.06
check("RR3 monarch: an opponent's monarch card (probability 1 here) makes that opponent the monarch", (s.rr_mon is o) or bool(s.result), True)
# 4 Arcane Denial: the draw is at the next upkeep
rr(); s = mon_game(hand=["Arcane Denial"]); s.open_mana = 2; r = s.answer("wipe"); h0 = len(s.hand); s.rr_upkeep(); a = len(s.hand) - h0; h1 = len(s.hand); s.rr_upkeep()
check("RR4 denial: Arcane Denial used as an answer -> exactly one card at the next upkeep, none the turn after", (r, a, len(s.hand) - h1), ("Arcane Denial", 1, 0))
s = mon_game(hand=["Arcane Denial"]); s.pool = 5; s.cast("Arcane Denial"); h0 = len(s.hand); s.rr_upkeep(); check("RR4 denial: a cast of Arcane Denial also draws at the next upkeep", len(s.hand) - h0, 1)
s = mon_game(hand=["Counterspell"]); s.open_mana = 2; s.answer("wipe"); h0 = len(s.hand); s.rr_upkeep(); check("RR4 denial: Counterspell does not draw", len(s.hand) - h0, 0)
rr(["denial"]); s = mon_game(hand=["Arcane Denial"]); s.open_mana = 2; s.answer("wipe"); h0 = len(s.hand); s.rr_upkeep(); check("RR4 denial OFF: no draw", len(s.hand) - h0, 0); rr()
s = mon_game(hand=["Arcane Denial"]); s.open_mana = 2; s.answer("wipe"); s.turn = 0; s.main_phase = lambda: None; s.combat = lambda: None; s.end_step = lambda: None; s.play_land = lambda: None; h0 = len(s.hand); s.our_turn()
check("RR4 denial: our own turn start pays it too (draw step + denial = 2 cards)", len(s.hand) - h0, 2)
# 4b Rumor Gatherer: Kykar entering is Alliance trigger 1, the next entering creature is trigger 2 -> draw
rr(); s = game(bf=["Rumor Gatherer"], hand=["Kykar", "Opt"], kykar=False); s.lib = ["Basic"] * 40; s.turn = 5; s.cast("Kykar"); h0 = len(s.hand); s.cast("Opt")
check("RR4 rumor: Kykar entering + the Spirit from Opt = 2 Alliance triggers -> Rumor Gatherer draws (Opt's own draw + 1)", len(s.hand) - h0, 1)
rr(["rumor"]); s = game(bf=["Rumor Gatherer"], hand=["Kykar", "Opt"], kykar=False); s.lib = ["Basic"] * 40; s.turn = 5; s.cast("Kykar"); h0 = len(s.hand); s.cast("Opt")
check("RR4 rumor OFF: Kykar's entry is not counted, only 1 trigger -> no Rumor draw (Opt only: -1 +1)", len(s.hand) - h0, 0); rr()
# 5 Akroma's Will lifelink
def will_game(off=(), n=4):
    rr(off); s = game(kykar=False, hand=["Akroma's Will"]); s.fly = [n, float(n)]; s.life = 20; s.goldfish = True; s.cast("Akroma's Will"); l0 = s.life; d0 = total(s); s.combat(); rr(); return s.life - l0, total(s) - d0, s
g_, d_, _ = will_game(); check("RR5 lifelink: creatures that were in play when Akroma's Will resolved gain life equal to the combat damage they deal", (d_ > 0, round(g_, 6), ), (True, round(d_, 6)))
g_, d_, _ = will_game(["lifelink"]); check("RR5 lifelink OFF: no life gain", g_, 0)
rr(); s = game(kykar=False, hand=["Akroma's Will"]); s.fly = [4, 4.0]; s.life = 20; s.goldfish = True; s.rr_will_mode = "fly"; s.cast("Akroma's Will"); l0 = s.life; s.combat(); check("RR5 lifelink: the flying / double strike mode gives no life", s.life - l0, 0)
rr(); s = game(kykar=False, hand=["Akroma's Will"]); s.fly = [2, 2.0]; s.life = 20; s.goldfish = True; s.cast("Akroma's Will"); s.fly = [4, 4.0]; l0 = s.life; d0 = total(s); s.combat(); dd = total(s) - d0
check("RR5 lifelink: only the creatures present at resolution gain lifelink (2 of 4 attackers -> half of the damage)", round(s.life - l0, 6), round(dd / 2, 6))
rr()

print(f"\n{sum(RES)}/{len(RES)} passed"); sys.exit(len(RES) - sum(RES))
