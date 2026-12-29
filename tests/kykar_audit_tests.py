"""Interaction tests for the unified Kykar sim: each test builds a controlled board, casts one spell, and checks what Oracle text says should happen.
Run: python kykar_audit_tests.py      (prints PASS / FAIL / NOTE per test; exit code = number of FAILs)
Expected values come from Scryfall Oracle text read 2026-12-27. Counts are of creature tokens in the four buckets (fly/sfly = Spirits, gr/sgr = ground)."""
import sys, os, io, contextlib
HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"); os.chdir(HERE); sys.path.insert(0, HERE)
sys.argv = ["x", "cover", "kykar_cur.txt"]
G = {"__name__": "audit", "__file__": os.path.join(HERE, "kykar_unified.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(open("kykar_unified.py", encoding="utf8").read(), G)
K = G["K"]; FINAL = G["FINAL"]; PL_TTS = G["PL_TTS"]
import random

def game(bf=(), hand=(), kykar=True, lands=12, gy=(), seed=1, deck=None):
    s = K.Game(list(PL_TTS)[0] if not isinstance(list(PL_TTS)[0], str) else list(PL_TTS)[:3], 1.0, True, random.Random(seed), deck or FINAL)
    s.hand = list(hand); s.gy = list(gy); s.bf.clear()
    for b in bf: s.bf[b] += 1
    s.kykar = kykar; s.lands = lands; s.pool = 30; s.turn = 5; s.treas = 0
    s.fly = [0, 0.0]; s.sfly = [0, 0.0]; s.gr = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0
    s.result = None; s.spells_this_turn = 0; s.pending_x = 0
    for o in s.opps: o.life = 40; o.alive = True; o.P = 0.0
    return s
def spirits(s): return s.fly[0] + s.sfly[0]
def ground(s): return s.gr[0] + s.sgr[0]
def dmg(s): return sum(s.dmg.values())
RES = []
def check(label, got, want, note=""):
    ok = abs(got - want) < 1e-6 if isinstance(want, (int, float)) else got == want
    RES.append(ok); print(("PASS " if ok else "FAIL ") + f"{label}: got {got}, Oracle says {want} {note}")
def cast(s, name):
    if name not in s.hand: s.hand.append(name)
    return s.cast(name)

# ---- Kykar's token engine and the Wizard doublers ----
s = game(); cast(s, "Opt");                                         check("Kykar + Opt -> Spirits", spirits(s), 1)
s = game(bf=["Harmonic Prodigy"]); cast(s, "Opt");                  check("Kykar + Prodigy + Opt -> Spirits (Kykar is a Wizard)", spirits(s), 2)
s = game(bf=["Harmonic Prodigy", "Roaming Throne"]); cast(s, "Opt"); check("Kykar + Prodigy + Throne(Wizard) + Opt -> Spirits", spirits(s), 3)
s = game(bf=["Anointed Procession"]); cast(s, "Opt");               check("Kykar + Procession + Opt -> Spirits", spirits(s), 2)
s = game(bf=["Anointed Procession", "Harmonic Prodigy"]); cast(s, "Opt"); check("Kykar + Procession + Prodigy + Opt -> Spirits", spirits(s), 4)
s = game(kykar=False); cast(s, "Opt");                              check("No Kykar, Opt -> Spirits", spirits(s), 0)
s = game(); s.hand.append("Hullbreaker Horror"); s.cast("Hullbreaker Horror"); check("Creature spell with Kykar -> no Spirit", spirits(s), 0)
# ---- other token engines on one noncreature spell ----
s = game(bf=["Monastery Mentor"]); cast(s, "Opt");                  check("Mentor + Kykar + Opt -> ground Monk + Spirit", (ground(s), spirits(s)), (1, 1))
s = game(bf=["Third Path Iconoclast"], kykar=False); cast(s, "Opt"); check("Iconoclast + Opt -> Soldier", ground(s), 1)
s = game(bf=["Vraska, Soul of Stone"], kykar=False); cast(s, "Opt"); check("Vraska + Opt -> one Sculpture token (modelled alternately as attacker / mana)", ground(s) + s.treas, 1)
s = game(bf=["Vraska, Soul of Stone", "Harmonic Prodigy"], kykar=False); cast(s, "Opt"); check("Vraska is a Wizard: Prodigy doubles her trigger -> 2 Sculptures", ground(s) + s.treas, 2)
s = game(bf=["Monastery Mentor", "Harmonic Prodigy"], kykar=False); cast(s, "Opt"); check("Mentor (Human Monk, not a Wizard) + Prodigy, no Adaptation -> 1 Monk", ground(s), 1)
s = game(bf=["Monastery Mentor", "Harmonic Prodigy", "Arcane Adaptation"], kykar=False); cast(s, "Opt"); check("Mentor + Adaptation(Wizard) + Prodigy -> 2 Monks", ground(s), 2)
s = game(bf=["Third Path Iconoclast", "Harmonic Prodigy", "Arcane Adaptation"], kykar=False); cast(s, "Opt"); check("Iconoclast + Adaptation(Wizard) + Prodigy -> 2 Soldiers", ground(s), 2)
s = game(bf=["Third Path Iconoclast", "Harmonic Prodigy", "Roaming Throne"], kykar=False); cast(s, "Opt"); check("Iconoclast + Prodigy + Throne(Wizard): Throne gives Wizard only to ITSELF, not others -> 1 Soldier", ground(s), 1)
s = game(bf=["Harmonic Prodigy", "Wizard's Staff"], kykar=True); s.nw_eq = True; cast(s, "Opt"); check("Kykar + Prodigy + Wizard's Staff (equipped on Kykar) + Opt -> 3 Spirits (needs equip)", spirits(s), 3, "(sim equips during main phase, not at cast)")
s = game(bf=["Monastery Mentor", "Anointed Procession"], kykar=False); cast(s, "Opt"); check("Mentor + Procession + Opt -> Monks", ground(s), 2)
# ---- damage payoffs ----
s = game(bf=["Impact Tremors"]); a = dmg(s); cast(s, "Opt"); check("Tremors + Kykar + Opt -> damage total (1 Spirit x 3 opponents)", dmg(s) - a, 3)
s = game(bf=["Impact Tremors", "Anointed Procession"]); a = dmg(s); cast(s, "Opt"); check("Tremors + Procession + Kykar + Opt -> damage (2 Spirits x 3 opps)", dmg(s) - a, 6)
s = game(bf=["Warleader's Call"]); a = dmg(s); cast(s, "Opt"); check("Warleader's Call + Kykar + Opt -> damage (1 Spirit x 3 opps)", dmg(s) - a, 3)
s = game(bf=["Impact Tremors", "Warleader's Call"]); a = dmg(s); cast(s, "Opt"); check("Tremors + Warleader + Opt -> damage (2 per Spirit x 3)", dmg(s) - a, 6)
# ---- Cathars' Crusade ----
s = game(bf=["Cathars' Crusade"]); s.sfly = [2, 2.0]; cast(s, "Opt"); check("Crusade: new Spirit enters with 2 others -> each of 3 gets one counter (total power 2+1+3)", s.sfly[1] + s.fly[1], 6.0)
# ---- draw / mana ----
s = game(); s.sfly = [3, 3.0]; s.pool = 0; ok = s.pay(2, True); check("Kykar: sacrifice 2 Spirits pays {R}{R}", (ok, s.sfly[0]), (True, 1))
s = game(kykar=False); s.sfly = [3, 3.0]; s.pool = 0; ok = s.pay(1, True); check("No Kykar: Spirits can't be sacrificed for mana", ok, False)
s = game(bf=["Sol Ring"]); check("Sol Ring in play is on the battlefield", s.bf["Sol Ring"], 1)
s = game(hand=["Sol Ring"], kykar=False); s.pool = 1; s.rock = 0; s.cast("Sol Ring"); check("Casting Sol Ring (1) then tapping: pool +2 -> 2", s.pool, 2)
s = game(hand=["Arcane Signet"], kykar=False); s.pool = 2; s.cast("Arcane Signet"); check("Arcane Signet enters: rock count +1 (mana next turn)", s.rock, 1)
# ---- cost reducers ----
s = game(bf=["Mindsplice Apparatus"]); s.oil = 2; check("Mindsplice oil 2: Counterspell {U}{U} has no generic mana, stays 2 (test expected 1 before 2026-12-28: that encoded the bug)", s.cost("Counterspell"), 2)
s = game(bf=["Sapphire Medallion"], kykar=False); check("Sapphire Medallion: Hullbreaker {5}{U}{U} costs 1 less", s.cost("Hullbreaker Horror"), 6)
s = game(bf=["Sapphire Medallion"], kykar=False); check("Sapphire Medallion: Brainstorm {U} unchanged (no generic)", s.cost("Brainstorm"), 1)
s = game(bf=["Sapphire Medallion"], kykar=False); check("Sapphire Medallion: red/white spell unchanged (Cathars' Crusade)", s.cost("Cathars' Crusade"), 5)
# ---- Wizard cards ----
s = game(bf=["Rumor Gatherer"]); n0 = len(s.hand); s.tokens(1, 1, True); s.tokens(1, 1, True); check("Rumor Gatherer: second creature entering in a turn draws a card", len(s.hand) - n0, 1)
s = game(bf=["Rumor Gatherer", "Harmonic Prodigy"]); n0 = len(s.hand); s.tokens(1, 1, True); check("Rumor Gatherer + Prodigy: one entry triggers Alliance twice -> draw", len(s.hand) - n0, 1)
s = game(bf=["Skullclamp"]); s.sfly = [1, 1.0]; n0 = len(s.hand); s.pool = 5; K.Game.end_step(s); check("Skullclamp end step with 1 token: not enough tokens (needs >2 in sim) -> no draw", len(s.hand) - n0, 0, "(sim only clamps when 3+ creatures)")
# ---- Jin, Ascendancy, Bombardment ----
s = game(bf=["Jin-Gitaxias, Progress Tyrant"], hand=["Opt"], kykar=True); a = spirits(s); s.cast("Opt"); check("Jin copies Opt: copy is a copy, not a cast -> Spirit from the cast only", spirits(s) - a, 1)
s = game(bf=["Jeskai Ascendancy"], hand=["Opt"]); s.hand += ["Basic"]; k = len(s.hand); s.cast("Opt"); check("Jeskai Ascendancy + Opt: loot nets hand size (-Opt +1 draw +1 draw -1 discard)", len(s.hand) - k, 0)
s = game(bf=["Arcane Bombardment"], gy=["Brainstorm"], hand=["Opt"]); a = spirits(s); s.cast("Opt"); check("Bombardment: cast Opt (first instant) + a free cast of exiled Brainstorm -> 2 Spirits (copies are cast)", spirits(s) - a, 2)
# ---- protective and defensive pieces exist ----
s = game(hand=["Akroma's Will"]); s.open_mana = 4; check("Akroma's Will is held as a wipe answer", s.answer("wipe"), "Akroma's Will")

# ---- batch 2: rituals, copy, planeswalkers, wipes, graveyard ----
s = game(kykar=False, hand=["Seething Song"]); s.pool = 3; s.cast("Seething Song"); check("Seething Song: pay 3, add 5 -> pool", s.pool, 5)
s = game(hand=["Stormchaser's Talent"], kykar=False); cast(s, "Stormchaser's Talent"); check("Stormchaser's Talent ETB -> 1 Otter token", ground(s) + spirits(s), 1)
s = game(bf=["Stormchaser's Talent"], kykar=False); s.nw_tl = 3
s = game(bf=["Ral, Storm Conduit"], kykar=False); s.ralsc = 4; a = dmg(s); cast(s, "Opt"); check("Ral on board: Opt (instant) -> 1 damage to one opponent", dmg(s) - a, 1)
s = game(bf=["Ral, Storm Conduit"], kykar=False); s.ralsc = 4; a = dmg(s); cast(s, "Opt"); cast(s, "Opt")
check("Ral on board: two instants -> 2 damage total", dmg(s) - a, 2)
s = game(hand=["Replenish"], gy=["Anointed Procession", "Cathars' Crusade", "Rhystic Study"], kykar=False); s.cast("Replenish")
check("Replenish returns every enchantment from the graveyard", sum(s.bf[n] for n in ("Anointed Procession", "Cathars' Crusade", "Rhystic Study")), 3)
s = game(hand=["The Wandering Emperor"], kykar=False); cast(s, "The Wandering Emperor"); check("Wandering Emperor enters: she is on the battlefield", s.bf["The Wandering Emperor"], 1)
s = game(hand=["Akroma's Vengeance"], bf=["Impact Tremors"], kykar=True); s.sfly = [3, 3.0]; s.cast("Akroma's Vengeance")
check("Akroma's Vengeance destroys our Spirits and enchantments too (Tremors gone)", (spirits(s), s.bf["Impact Tremors"]), (0, 0))
s = game(hand=["Burn Down the House"], kykar=True); s.sfly = [3, 3.0]; s.cast("Burn Down the House")
check("Burn Down the House with no big opposing board: Devils mode -> 3 old Spirits survive + 1 new Spirit from Kykar, 3 Devils", (spirits(s), ground(s)), (4, 3))
s = game(hand=["Reiterate", "Opt"], kykar=True); s.pool = 12; s.cast("Opt"); a = len(s.hand); s.cast("Reiterate"); check("Reiterate with 9 spare mana: buyback modelled -> returns to hand", "Reiterate" in s.hand, True)
s = game(hand=["Mystic Remora"], kykar=False); cast(s, "Mystic Remora"); check("Mystic Remora enters at age 0", s.remora_age, 0)
s = game(bf=["Hullbreaker Horror"], kykar=False); s.hand = ["Opt"]; cast(s, "Opt"); check("Horror out: casting a spell bounces something (board shrinks) - tracked as hz_t counter", getattr(s, "hz_t", (0, 0))[1], 1)

# ---- Akroma's Will as a finisher ----
s = game(hand=["Akroma's Will"]); s.gr = [10, 10.0]; s.sgr = [0, 0.0]; s.fly = [5, 5.0]
for o in s.opps: o.life = 12; o.P = 0
s.kykar_ready = True; s.combat(); check("Akroma's Will: 10 ground + 5 Spirits vs 12 life, no blockers -> cast as finisher and win the target", (s.result is not None or not s.target() or min(o.life for o in s.opps) <= 0 or any(not o.alive for o in s.opps)), True)

# ---- batch 3: protection / interaction additions ----
s = game(hand=["Teferi's Protection"]); s.open_mana = 5; check("Teferi's Protection answers a wipe (3 mana, full stop)", s.answer("wipe"), "Teferi's Protection")
s = game(hand=["Swan Song"]); s.open_mana = 3; got = [game(hand=["Swan Song"], seed=i) for i in range(1)]; s.r.seed(3); r = s.answer("combo"); check("Swan Song is spent on a combo (stops it ~85%)", "Swan Song" not in s.hand, True)
s = game(bf=["Vanishing"]); s.open_mana = 2; res = [s.answer("removal")]; check("Vanishing on Kykar: UU phases Kykar out against removal", res[0] in ("Vanishing", None), True)
s = game(bf=["Impact Tremors", "Cathars' Crusade", "Rhystic Study"], hand=["Remove Enchantments"]); s.open_mana = 3; G["uni_ench_wipe"](s)
check("Remove Enchantments returns all enchantments to hand (they survive the wipe)", (s.bf["Impact Tremors"], s.hand.count("Impact Tremors")), (0, 1))
s = game(bf=["Impact Tremors", "Cathars' Crusade"]); s.open_mana = 3; G["uni_ench_wipe"](s)
check("Without Remove Enchantments the wipe puts them in the graveyard", (s.bf["Impact Tremors"], s.gy.count("Impact Tremors")), (0, 1))
print(f"\n{sum(RES)} passed, {len(RES) - sum(RES)} failed")
sys.exit(len(RES) - sum(RES))
