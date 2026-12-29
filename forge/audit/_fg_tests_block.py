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
s = land_game(["Hallowed Fountain"], pool=1); s.hand.append("Opt"); s.play_land(); l0 = s.life
check("Shockland with a 2-mana play waiting pays 2 life and enters untapped", (s.pool, l0), (2, 38))
s = land_game(["Steam Vents"], pool=5); s.play_land(); check("Shockland with nothing to enable enters tapped (no life paid)", (s.pool, s.life), (5, 40))
s = land_game(["Reliquary Tower"]); s.play_land(); check("Reliquary Tower sets the no-maximum-hand-size flag", s.bf["Reliquary Tower"], 1)
s = land_game(["Raugrin Triome"], [("Plains", "P", False)] * 5, pool=3); s.lib = ["Basic"] * 20; s.hand = ["Raugrin Triome"]; s.lands = 5; G["fg_main"](s)
check("Raugrin Triome cycling {3} when flooded: card to graveyard, one card drawn", ("Raugrin Triome" in s.gy, s.hand, s.pool), (True, ["Basic"], 0))
# colours (fix id: colors)
s = land_game([], [("Island", "I", False)] * 4); s.pool = 4; s.hand = ["Kykar"]
check("Kykar {1}{U}{R}{W}: 4 Islands cannot pay it (no R, no W)", s.colors_ok("Kykar"), False)
s = land_game([], [("Island", "I", False), ("Plains", "P", False), ("Mountain", "M", False), ("Island", "I", False)]); s.pool = 4
check("Kykar with Island + Plains + Mountain + 1 more: castable", s.colors_ok("Kykar"), True)
s = land_game([], [("Island", "I", False), ("Plains", "P", False), ("Mountain", "M", False), ("Mystic Monastery", "", True)]); s.pool = 3; s.turn = 0
check("a land that entered tapped this turn gives no colour", s.colors_ok("Kykar"), False)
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
s = mk(["Caretaker's Talent"], 5); s.goldfish = True; s.nw_tl3 = True; a = combat_dmg(s); s = mk([], 5); s.goldfish = True; b = combat_dmg(s)
check("Caretaker's Talent level 3: five 1/1 tokens deal 15 instead of 5 (+2/+2)", round(a / b, 6), 3.0)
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
check("Kykar cannot sacrifice Perch Protection's Birds for mana", s.avail(True), 0)
# 14. Hullbreaker Horror under Arcane Adaptation, Artist's Talent, Skullclamp, Bombardment, Karlach
s = game(bf=["Hullbreaker Horror", "Arcane Adaptation", "Harmonic Prodigy", "Roaming Throne"], kykar=False, hand=["Opt"])
for o in s.opps: o.P = 100.0
s.cast("Opt"); check("Hullbreaker Horror is a Wizard under Adaptation: Prodigy + Throne make 3 bounces per cast (x0.9^3)", sorted(round(o.P, 6) for o in s.opps), [72.9, 100.0, 100.0])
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
