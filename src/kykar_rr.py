# ---- RR layer (2026-12-29d rule fixes from forge/replay/RESULTS.md, discrepancy list A.1-A.6). Exec'd by kykar_bonus.py right after the POL layer
#      (same globals: K, BXS, fg_*, nw_*, pol_*, ...).  Names start rr_ / RR_.  Each fix has an id; RR_OFF=id1,id2 (env) or "all" switches it off.
#      ids (RESULTS.md item):
#        draw1     [1] every player draws on its first turn (Forge: 60 of 60 seats incl. the starting player).  Sets K.FIRST_DRAW = 1.0 (old: .75).
#        pain      [2] painlands (Adarkar Wastes, Battlefield Forge, Shivan Reef) and Talisman of Creativity / Progress deal 1 damage to us when tapped for COLOURED mana.
#                      Charged per spell: the fewest pain sources that can pay the spell's coloured pips together with the pips already paid this turn
#                      (colourless / generic mana from them is free; Signets, Arcane Signet, basics, shock / check / fast lands, Treasures and Spirit-sacrifice mana never hurt).
#        monarch   [3] the Monarch: at the beginning of the monarch's end step that player draws a card.  Holder: None / "us" / an opposing Opp.
#                      * a creature that deals combat damage to the monarch's controller takes the crown: our combat damage to the holder's Opp -> us; an opponent's
#                        combat damage to us (opp_turn: our life dropped while we held it) -> that opponent;
#                      * the Kykar list has no monarch card, only opponents' decks do (Palace Jailer, Court of Ire, Fealty to the Realm, Eomer, Throne of the High City ...):
#                        each opposing turn one of them makes itself monarch with probability RR_MON_P (default .06 = 27 monarch makers over 452 opposing turns in the 15
#                        recorded Forge games; ASSUMPTION, the sim's opponents are abstract archetypes without a card list).
#                      * replay: s.rr_mon_script = set of own turns on which Forge drew for the monarch; the record decides, the free-play rule is not used.
#        denial    [4] Arcane Denial: "You draw a card at the beginning of the next turn's upkeep."  The draw happens at the upkeep of the next turn (ours or an opponent's:
#                      Game.rr_upkeep, called by our_turn / opp_turn, and by the replay harness on opposing turns).  The opponent's "up to two cards" are ignored (abstract opps).
#        rumor     [4] Rumor Gatherer: Kykar entering is "another creature enters" -> an Alliance trigger (the sim only counted tokens and cast creatures).  The 2nd resolution
#                      of the turn draws (this was already right for tokens).
#        lifelink  [5] Akroma's Will, lifelink mode (the mode Forge used in the recorded game and the mode the sim's held Will uses to save the board): creatures that are on the
#                      battlefield when it resolves gain lifelink until end of turn; the part of our combat damage dealt by those creatures is gained as life.
#                      s.rr_will_mode = "fly" (replay, from the Forge log) turns the lifelink part off for that cast.
#        tal       [7] (replay harness only, kykar_replay.py) forces Stormchaser's Talent level-ups to the recorded level (the sim levels it itself in free play)
#      Not touched (owner / task): policy differences, Burn Down the House mode, Approach timing.
RR_IDS = "draw1 pain monarch denial rumor lifelink tal".split()
RR_OFF = set(x for x in os.environ.get("RR_OFF", "").split(",") if x)
if "all" in RR_OFF: RR_OFF = set(RR_IDS)
def rr_on(k): return k not in RR_OFF
RR_MON_P = float(os.environ.get("RR_MON_P", "0"))   # owner 2026-12-29: free-play opponent monarch OFF by default (set RR_MON_P=0.06 to re-enable); the replay script path is unaffected
import itertools as rr_it
K.FIRST_DRAW = 1.0 if rr_on("draw1") else .75
def rr_set_draw1():           # the tests switch RR_OFF at run time; the draw rule reads K.FIRST_DRAW
    K.FIRST_DRAW = 1.0 if rr_on("draw1") else .75

# ------------------------------------------------------------------ fix pain: painland / Talisman damage for coloured mana
RR_PAIN_LANDS = {"Adarkar Wastes", "Battlefield Forge", "Shivan Reef"}
RR_PAIN_ROCKS = {"Talisman of Creativity", "Talisman of Progress"}
def rr_sources(s):
    """(free sources, pain sources) as colour sets, same availability rules as fg_sources (lands tapped on entry this turn are not usable)"""
    L = fg_state(s); types = fg_types(s); free = []; pain = []
    for l in L:
        if l["tapped"] and l["turn"] == s.turn: continue
        c = fg_cols(l, types)
        if not c: continue
        (pain if l["name"] in RR_PAIN_LANDS else free).append(frozenset(c))
    free += [frozenset("WUR")] * max(0, s.lands - len(L))
    for r, c in FG_ROCK.items():
        if s.bf[r]: (pain if r in RR_PAIN_ROCKS else free).extend([frozenset(c)] * 1)
    free += [frozenset("WUR")] * min(8, int(s.treas))
    if s.kykar: free += [frozenset("R")] * min(8, int(s.fly[0] + s.sfly[0]))
    return free, pain
RR_PAIN_MODE = os.environ.get("RR_PAIN_MODE", "min")        # "min": fewest pain taps possible | "pref": a pain source is used for a coloured pip whenever it can be (what the Forge AI does, see RULE_FIX_PROGRESS.md)
def rr_pain_needed(s, pips, mode=None):
    """number of pain-source taps for coloured mana when paying `pips`.
    min : the fewest taps that still pay every pip.
    pref: the most taps: every pain source that can be matched to a distinct pip while the rest of the pips are still payable (the Forge AI does not avoid painlands)."""
    if not pips: return 0
    mode = mode or RR_PAIN_MODE
    free, pain = rr_sources(s)
    if mode == "min":
        for k in range(len(pain) + 1):
            for comb in rr_it.combinations(range(len(pain)), k):
                if fg_match(list(pips), free + [pain[i] for i in comb]): return k
        return len(pain)
    pips = list(pips)
    if mode == "ai":
        # Forge AI payment: sources that produce FEWER colours are used first (a painland {W/U} before a tri-land / Command Tower), pain is not avoided.  Pips are paid scarcest colour first
        # and a source is only taken if the pips still to be paid can be matched with what is left.
        allsrc = [(c, False) for c in free] + [(c, True) for c in pain]
        used = []; n = 0; todo = sorted(pips, key=lambda p_: sum(1 for c, _ in allsrc if p_ in c))
        for i, p_ in enumerate(todo):
            left = [x for j, x in enumerate(allsrc) if j not in used]
            cand = [j for j, x in enumerate(allsrc) if j not in used and p_ in x[0]]
            cand.sort(key=lambda j: (len(allsrc[j][0]), allsrc[j][1]))
            pick = None
            for j in cand:
                rest = [x[0] for jj, x in enumerate(allsrc) if jj not in used and jj != j]
                if fg_match(todo[i + 1:], rest): pick = j; break
            if pick is None: return n
            used.append(pick); n += 1 if allsrc[pick][1] else 0
        return n
    if not fg_match(pips, free + pain): return len(pain)          # unpayable with known sources (a hand-built board): charge nothing special
    best = 0
    for k in range(min(len(pain), len(pips)), 0, -1):
        for comb in rr_it.combinations(range(len(pain)), k):
            for pa in rr_it.permutations(range(len(pips)), k):          # pain source comb[j] pays pip pa[j]
                if all(pips[pa[j]] in pain[comb[j]] for j in range(k)):
                    rest = [pips[i] for i in range(len(pips)) if i not in pa]
                    if fg_match(rest, free): return k
    return best
rr_c0 = K.Game.cast
def rr_cast(s, name, sac_ok=False, x=0):
    if not rr_on("pain") or s.__dict__.get("fg_free") or s.pool >= 60 or not (fg_on("colors") and fg_on("lands")):
        return rr_c0(s, name, sac_ok, x)
    fg_state(s); dp = s.__dict__.get("rr_depth", 0)
    if dp: return rr_c0(s, name, sac_ok, x)            # nested cast: the outermost cast charges for all pips paid inside it
    spent0 = list(s.fg_spent); s.rr_depth = 1
    try: ok = rr_c0(s, name, sac_ok, x)
    finally: s.rr_depth = 0
    spent1 = list(s.fg_spent)
    if ok and len(spent1) > len(spent0):
        d = rr_pain_needed(s, spent1) - rr_pain_needed(s, spent0)
        if d > 0:
            s.life -= d; BXS["rr pain damage"] += d
            if s.life <= 0 and s.result is None: s.result, s.cause = "loss", "pain"
    return ok
K.Game.cast = rr_cast

# ------------------------------------------------------------------ fix monarch
def rr_mon_hold(s):
    return s.__dict__.get("rr_mon")
rr_et0 = K.Game.end_step
def rr_end_step(s):
    if rr_on("monarch") and not s.result:
        sc = s.__dict__.get("rr_mon_script")
        mine = (s.turn in sc) if sc is not None else (rr_mon_hold(s) == "us")
        if mine: s.draw(1); BXS["rr monarch draw"] += 1
    return rr_et0(s)
K.Game.end_step = rr_end_step
rr_cb0 = K.Game.combat
def rr_combat(s):
    on_m = rr_on("monarch") and s.__dict__.get("rr_mon_script") is None and not s.goldfish
    on_l = rr_on("lifelink") and s.__dict__.get("rr_ll") and s.rr_ll[0] == s.turn
    if not (on_m or on_l): return rr_cb0(s)
    tgt = s.target(); d0 = s.dmg["combat"]
    n_att = s.fly[0] + s.gr[0] + (1 if (s.kykar and s.kykar_ready) else 0)
    r = rr_cb0(s)
    dealt = s.dmg["combat"] - d0
    if on_m and dealt > 0 and tgt is not None and rr_mon_hold(s) is tgt: s.rr_mon = "us"; BXS["rr monarch taken"] += 1
    if on_l and dealt > 0 and n_att > 0:
        g = dealt * min(1.0, s.rr_ll[1] / n_att); s.life += g; BXS["rr lifelink life"] += g
    return r
K.Game.combat = rr_combat
rr_ot0 = K.Game.opp_turn
def rr_opp_turn(s, o):
    if rr_on("denial"): s.rr_upkeep()
    if not rr_on("monarch") or s.result: return rr_ot0(s, o)
    l0 = s.life; had = rr_mon_hold(s) == "us"
    r = rr_ot0(s, o)
    if s.result: return r
    if had and s.life < l0 and o.alive and not s.__dict__.get("rr_mon_script"): s.rr_mon = o; BXS["rr monarch lost"] += 1
    if not s.goldfish and o.alive and RR_MON_P > 0 and s.r.random() < RR_MON_P and s.__dict__.get("rr_mon_script") is None:
        s.rr_mon = o; BXS["rr monarch made by opponent"] += 1
    return r
K.Game.opp_turn = rr_opp_turn

# ------------------------------------------------------------------ fix denial: the upkeep draw
def rr_upkeep(s):
    n = s.__dict__.get("rr_den", 0)
    if n and rr_on("denial") and not s.result:
        s.rr_den = 0
        for _ in range(n):
            if s.result: break
            s.draw(1); BXS["rr arcane denial draw"] += 1
K.Game.rr_upkeep = rr_upkeep
rr_ot1 = K.Game.our_turn
def rr_our_turn(s):
    if rr_on("denial") and s.__dict__.get("rr_den", 0): s.rr_upkeep()
    return rr_ot1(s)
K.Game.our_turn = rr_our_turn
rr_an0 = K.Game.answer
def rr_answer(s, kind, spell=True):
    r = rr_an0(s, kind, spell)
    if r == "Arcane Denial" and rr_on("denial"): s.rr_den = s.__dict__.get("rr_den", 0) + 1
    return r
K.Game.answer = rr_answer
rr_c1 = K.Game.cast
def rr_cast_denial(s, name, sac_ok=False, x=0):
    ok = rr_c1(s, name, sac_ok, x)
    if ok and name == "Arcane Denial" and rr_on("denial"): s.rr_den = s.__dict__.get("rr_den", 0) + 1
    return ok
K.Game.cast = rr_cast_denial

# ------------------------------------------------------------------ fix rumor: Kykar entering is an Alliance trigger
rr_c2 = K.Game.cast
def rr_cast_kykar(s, name, sac_ok=False, x=0):
    was = s.kykar
    ok = rr_c2(s, name, sac_ok, x)
    if name == "Kykar" and ok and not was and s.kykar and rr_on("rumor") and not s.result and s.bf["Rumor Gatherer"]:
        nw_entry(s, 1, 3, "Kykar"); BXS["rr rumor kykar entry"] += 1
    return ok
K.Game.cast = rr_cast_kykar

# ------------------------------------------------------------------ fix lifelink: Akroma's Will resolving
rr_rs0 = K.Game.resolve
def rr_resolve(s, name, copy=False):
    if name == "Akroma's Will" and rr_on("lifelink") and not copy and s.__dict__.get("rr_will_mode") != "fly":
        n = s.fly[0] + s.gr[0] + (1 if (s.kykar and s.kykar_ready) else 0)        # creatures that can attack this turn and are on the battlefield now
        s.rr_ll = (s.turn, n); BXS["rr will lifelink"] += 1
    return rr_rs0(s, name, copy)
K.Game.resolve = rr_resolve
