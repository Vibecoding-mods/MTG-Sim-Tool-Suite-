# ---- POL layer (2026-12-29 policy fixes from forge/audit/DECISION_AUDIT.md). Exec'd by kykar_bonus.py right after the FG layer (same globals: K, BXS, fg_*, rm_*, ...).
#      Names start pol_ / POL_. Each fix has an id; POL_OFF=id1,id2 (or "all") switches it off, so the old behaviour is reproducible and every fix can be A/B tested.
#      ids (audit item number in brackets):
#        discard   [1] discard_worst value table: Counterspell, Arcane Denial, Crackle, Akroma's Will, Remove Enchantments, Render Silent, Clever Concealment, Approach are no longer value 1 / 40
#        mull2     [2] second mulligan (London: draw 7, bottom 1) when the free-mulligan hand still has 0-1 or 6+ lands
#        defence   [4] life <= 5 and threatened: cast removal / Ghostly Prison / Propaganda / token-engine blockers first; Capstone / Mindsplice / Sapphire wait while one of those is still in hand
#        replenish [5] Replenish only with >= 2 enchantments in the graveyard (or exactly 1 while Kykar is out)
#        gamble    [6] Gamble fetches a land / Sol Ring when stuck on lands and short of mana; Gamble is cast only with >= 2 other cards in hand (or 1 other card and nothing else to cast)
#        rooms     [7] the second Room door (5+ mana) is not paid before Kykar while Kykar is castable this turn; it is paid after the main phase if Kykar came out
#        landlate  [8] a land drawn by a cantrip / draw spell in the main phase is played right after that spell (no land drop lost)
#        kcap      [3] owner decision: Kykar is not recast when its total cost (4 + tax) is above 8 mana
#        spirit    [9] owner decision: at life <= 10 Kykar's Spirit-sacrifice mana keeps a reserve of Spirits as blockers (see pol_spirit_reserve), exceptions (a) wipe / phase-out play, (b) real threat or win AND >= half the sacrificed Spirits replaceable this turn
#      NOT touched (owner's decision): 10 Approach timing (left exactly as it was).
#      The reproducibility fix (tie-break order over a set of card names) is not switchable: kykar_sim.main_phase and fg_answer now iterate sorted(set(hand)).
POL_IDS = "discard mull2 kcap defence spirit replenish gamble rooms landlate".split()
POL_OFF = set(x for x in os.environ.get("POL_OFF", "").split(",") if x)
if "all" in POL_OFF: POL_OFF = set(POL_IDS)
def pol_on(k): return k not in POL_OFF

# ------------------------------------------------------------------ fix 1: discard_worst
POL_VAL = {"Approach of the Second Sun": 90, "Crackle with Power": 75, "Counterspell": 62, "Akroma's Will": 58, "Arcane Denial": 56,
           "Render Silent": 47, "Remove Enchantments": 47, "Clever Concealment": 47}
def pol_card_value(s, c, lands_in_play=None, hand_lands=None):
    """higher = keep. Cards with a K.VALUE entry keep it (the old behaviour); the table holes are filled by POL_VAL."""
    n = s.lands if lands_in_play is None else lands_in_play
    if K.C[c][1] == "land":
        if hand_lands is not None: return -1 if hand_lands >= 5 else (100 if hand_lands <= 2 else 60)      # mulligan bottom: keep lands when light
        return 95 if n < 4 else (30 if n == 4 else -1)           # 5+ lands in play: the land is the first card to go (the old rule also took it first)
    if c == "Approach of the Second Sun": return 100 if getattr(s, "ap_n", 0) >= 1 else POL_VAL[c]       # the second Approach is the win
    v = POL_VAL.get(c)
    if v is None: return K.VALUE.get(c, 1)
    if c == "Crackle with Power" and s.kykar and s.creatures() >= 3: v = 85
    if c == "Remove Enchantments" and sum(s.bf[n_] for n_ in list(s.bf) if s.bf[n_] and K.C[n_][1] == "ench") >= 2: v += 15
    return v
pol_dw0 = K.Game.discard_worst
def pol_discard_worst(s):
    if not pol_on("discard"): return pol_dw0(s)
    if not s.hand: return
    lands = [c for c in s.hand if K.C[c][1] == "land"]
    c = lands[0] if lands and s.lands >= 5 else min(s.hand, key=lambda c: pol_card_value(s, c))
    s.hand.remove(c); s.to_gy(c)
K.Game.discard_worst = pol_discard_worst

# ------------------------------------------------------------------ fix 2: second mulligan (London style: draw 7, bottom 1)
pol_mu0 = K.Game.mulligan
def pol_mull(s):
    first = list(s.hand)
    pol_mu0(s)                                   # the base free mulligan (one redraw of 7 when lands < 2 or > 5)
    if not pol_on("mull2") or s.result or s.hand == first: return        # only after a first mulligan
    nl = sum(1 for c in s.hand if K.C[c][1] == "land")
    if 2 <= nl <= 5: return
    s.lib += s.hand; s.hand = []; s.r.shuffle(s.lib); s.draw(7)
    if s.result or not s.hand: return
    nl = sum(1 for c in s.hand if K.C[c][1] == "land")
    c = min(s.hand, key=lambda c: pol_card_value(s, c, 0, nl))          # London mulligan: put one card on the bottom (index 0 = bottom of s.lib)
    s.hand.remove(c); s.lib.insert(0, c)
    BXS["pol second mulligan"] += 1
K.Game.mulligan = pol_mull

# ------------------------------------------------------------------ fix 4: defence mode at low life
POL_BLOCK = {"Improvisation Capstone", "Mindsplice Apparatus", "Sapphire Medallion"}
def pol_threat(s):
    """life <= 5 and an opponent's board is big enough that an attack can take what is left (power >= 1.5 x life, at least 4)"""
    return (not s.goldfish) and s.life <= 5 and any(o.P >= max(4.0, 1.5 * s.life) for o in s.alive_opps())
def pol_defensive_in_hand(s):
    for c in s.hand:
        t = K.C[c][2]
        if "removal" in t or ("prison" in t and not s.bf[c]): return True
        if K.C[c][1] == "creature" and (t & {"pyro", "icon", "mentor", "talrand"}): return True
    return False
def pol_defence(s):
    s.pol_block = False
    if not pol_threat(s): return
    n = 0
    while n < 6 and not s.result and pol_threat(s):                  # removal on the biggest board (its resolution hits max P), cheapest first
        did = False
        for c in sorted((c for c in set(s.hand) if "removal" in K.C[c][2]), key=lambda c: (s.cost(c), c)):
            if s.cost(c) <= s.avail(False) and s.colors_ok(c) and s.cast(c):
                did = True; BXS["pol defence cast " + c] += 1; break
        if not did: break
        n += 1
    if s.result: return
    for c in sorted(set(s.hand)):                                    # Ghostly Prison / Propaganda, then token engines that leave blockers
        if "prison" in K.C[c][2] and not s.bf[c] and s.cost(c) <= s.avail(False) and s.colors_ok(c) and c in s.hand:
            if s.cast(c): BXS["pol defence cast " + c] += 1
        if s.result: return
    for c in sorted(set(s.hand), key=lambda c: (s.cost(c), c)):
        if K.C[c][1] == "creature" and (K.C[c][2] & {"pyro", "icon", "mentor", "talrand"}) and c in s.hand and s.cost(c) <= s.avail(False) and s.colors_ok(c):
            if s.cast(c): BXS["pol defence cast " + c] += 1
        if s.result: return
    s.pol_block = pol_threat(s) and pol_defensive_in_hand(s)          # a defensive card is still held: do not spend the turn on the three non-defensive cards

# ------------------------------------------------------------------ wants(): fix 4 block list, fix 5 Replenish, fix 6 Gamble
def pol_only_play(s, skip):
    if s.__dict__.get("pol_in_only"): return False      # some wants() layers ask about every card in hand (o_flash_pick): do not recurse; the nested answer = "not the only play" = hold Gamble
    a = s.avail() - s.cost(skip)
    s.pol_in_only = True
    try:
        for c in sorted(set(s.hand)):
            if c == skip or K.C[c][1] == "land": continue
            if s.cost(c) <= a and s.wants(c) and s.colors_ok(c): return False
    finally: s.pol_in_only = False
    return True
pol_w0 = K.Game.wants
def pol_wants(s, name):
    if name in POL_BLOCK and s.__dict__.get("pol_block") and pol_on("defence"): return False
    if pol_on("replenish") and "replenish" in K.C[name][2]:
        n = sum(1 for g in s.gy if K.C[g][1] == "ench")
        if not (n >= 2 or (n == 1 and s.kykar)): return False
    if pol_on("gamble") and name == "Gamble":
        others = len(s.hand) - 1                 # the random discard hits any card in hand, the fetched one included
        if not (others >= 2 or (others == 1 and pol_only_play(s, name))): return False
    return pol_w0(s, name)
pol_wants_inner = pol_wants
def pol_wants(s, name):
    r = pol_wants_inner(s, name)
    s.pol_cur = name                             # the spell the main loop is about to price (read by pol_avail, fix 9); set last so nested wants() calls cannot leave another name
    return r
K.Game.wants = pol_wants

# ------------------------------------------------------------------ fix 6: Gamble fetches a land / Sol Ring when stuck on lands and short of mana
def pol_stuck(s):
    return s.turn >= 3 and s.lands <= 3 and s.lands + s.rock < 5 and not any(K.C[c][1] == "land" for c in s.hand)
def pol_pick_land(s):
    fl = globals().get("FG_LAND", {}); have = fg_have_cols(s) if "fg_have_cols" in globals() else set(); best = None
    for c in sorted(set(x for x in s.lib if K.C[x][1] == "land")):
        info = fl.get(c)
        if c == "Basic": sc = 2.5
        elif info: sc = len(info[0]) * 1.0 + 3 * len(set(info[0]) - have) - (3 if info[1] in ("tap", "chk", "opp") else 0) - (2 if not info[0] else 0)
        else: sc = 1.0
        if best is None or sc > best[0]: best = (sc, c)
    return best[1] if best else None
pol_rs0 = K.Game.resolve
def pol_resolve(s, name, copy=False):
    if name == "Gamble" and not copy and pol_on("gamble") and not s.result and pol_stuck(s) \
            and not (FX_AP in s.lib and getattr(s, "ap_n", 0) == 1 and FX_AP not in s.hand):
        w = "Sol Ring" if (s.lands + s.rock <= 3 and "Sol Ring" in s.lib and not s.bf["Sol Ring"]) else pol_pick_land(s)
        if w is not None:
            s.lib.remove(w); s.hand.append(w)
            d = s.r.choice(s.hand); s.hand.remove(d); s.to_gy(d)           # Oracle: discard a card at random (the fetched one can go)
            BXS["gamble fetched " + w] += 1; BXS["pol gamble stuck fetch"] += 1
            s.r.shuffle(s.lib)
            return
    return pol_rs0(s, name, copy)
K.Game.resolve = pol_resolve

# ------------------------------------------------------------------ fix 7: Rooms second door not before Kykar (rm_main calls the global rm_try)
pol_rm_try0 = rm_try
def pol_kykar_castable(s): return (not s.kykar) and s.avail() >= s.cost("Kykar") and s.colors_ok("Kykar")
def rm_try(s, early):
    if early and pol_on("rooms") and pol_kykar_castable(s):
        s.pol_rm_def = True; BXS["pol room door deferred"] += 1; return
    return pol_rm_try0(s, early)

# ------------------------------------------------------------------ fix 8: land drop after cantrips (play_land / cast / main_phase hooks)
pol_pl0 = K.Game.play_land
def pol_play_land(s):
    l0 = s.lands; pol_pl0(s)
    if s.lands > l0: s.pol_landed = s.turn
K.Game.play_land = pol_play_land
pol_c0 = K.Game.cast
def pol_cast(s, name, sac_ok=False, x=0):
    ok = pol_c0(s, name, sac_ok, x)
    if ok and pol_on("landlate") and s.__dict__.get("pol_in_main") and not s.result and s.__dict__.get("pol_landed", -1) != s.turn \
            and K.C[name][1] != "land" and any(K.C[c][1] == "land" for c in s.hand):
        pol_play_land(s); BXS["pol late land drop"] += 1
    return ok
K.Game.cast = pol_cast

pol_mp0 = K.Game.main_phase
def pol_main(s):
    s.pol_in_main = True; s.pol_rm_def = False
    try:
        if pol_on("defence") and not s.result: pol_defence(s)
        pol_mp0(s)
        if s.__dict__.get("pol_rm_def") and not s.result and pol_on("rooms") and (s.kykar or not pol_kykar_castable(s)):
            pol_rm_try0(s, True)                 # the deferred second door, with what is left of the mana, once Kykar is out
    finally:
        s.pol_in_main = False; s.pol_block = False
K.Game.main_phase = pol_main

# ------------------------------------------------------------------ fix 3 (owner): Kykar recast cap
pol_co0 = K.Game.colors_ok
def pol_colors_ok(s, name, sac_ok=False):
    if name == "Kykar" and pol_on("kcap") and s.cost("Kykar") > 8: return False      # the base main loop tests colors_ok("Kykar") before casting him
    return pol_co0(s, name, sac_ok)
K.Game.colors_ok = pol_colors_ok
pol_c1 = K.Game.cast
def pol_cast_kcap(s, name, sac_ok=False, x=0):
    if name == "Kykar" and pol_on("kcap") and s.cost("Kykar") > 8: return False
    s.pol_cur = name
    try: return pol_c1(s, name, sac_ok, x)
    finally: s.pol_cur = None
K.Game.cast = pol_cast_kcap

# ------------------------------------------------------------------ fix 9 (owner): keep Spirits back as blockers at low life
import math as pol_math
POL_LOW_LIFE = 10                  # life <= 10 turns the reserve on
POL_RES_CAP = 6                    # "a few": never reserve more than 6 Spirits
POL_WIPE_PLAY = {"Akroma's Vengeance", "Akroma's Will", "Perch Protection", "Teferi's Protection", "Vanishing", "Settle the Wreckage"}       # exception (a): board wipe / phase-out plays (the Spirits would die or phase anyway)
POL_THREAT_TAGS = {"approach", "crackle", "xturn", "capstone", "burndown", "jin", "tys", "bombard", "doubler", "hull", "sands"}
def pol_spirits(s): return s.fly[0] + s.sfly[0]
def pol_spirit_power(s): return 1 + (1 if s.bf["Intangible Virtue"] else 0) + (1 if s.bf["Warleader's Call"] else 0) + s.bonus
def pol_spirit_reserve(s):
    """Spirits to keep. Attackers that can hit us: each living opponent with board power P is estimated at ceil(P/5) attackers (the sim only has an aggregate P);
    every attacker needs one chump-blocking Spirit (Spirits fly, so they can block everything). An opponent flagged trample (o.a['trample'] or o.trample: no ARCH entry has it today,
    so this only fires if an archetype is given the flag) has toughness ~ P/attackers; we keep ceil(toughness / Spirit power) extra Spirits so the blockers' total power kills it."""
    if s.goldfish or s.life > POL_LOW_LIFE: return 0
    r = 0
    for o in s.alive_opps():
        if o.P <= 0: continue
        n = max(1, pol_math.ceil(o.P / 5.0)); r += n
        if o.a.get("trample") or o.__dict__.get("trample"): r += pol_math.ceil((o.P / n) / pol_spirit_power(s))
    return min(POL_RES_CAP, r)
def pol_replaceable(s, cur, spent_mana):
    """Spirits we can still make this turn: (cur if noncreature) + other noncreature spells in hand that fit in the mana left after cur (cheapest first), each x Kykar triggers
    (Veyran 2 for spells, Prodigy / Throne via wz_k, Procession / Mondrak via mult())"""
    left = max(0, s.pool + s.treas - spent_mana); n = 1 if K.C[cur][1] != "creature" else 0
    for c in sorted((c for c in s.hand if c != cur and K.C[c][1] not in ("land", "creature") and not (K.C[c][2] & {"counter", "protect", "redirect", "slip", "copy"})), key=lambda c: (s.cost(c), c)):
        if s.cost(c) <= left: left -= s.cost(c); n += 1
    per = (2 if s.bf["Veyran, Voice of Duality"] else 1) * s.mult() * (wz_k(s) if "wz_k" in globals() else 1)
    return n * per
def pol_sac_allowed(s, cur, n):
    """number of Spirits that may be sacrificed for `cur` (exceptions a and b), else n - reserve"""
    keep = pol_spirit_reserve(s)
    if keep <= 0: return n
    if cur is None or cur not in K.C: return max(0, n - keep)
    if cur in POL_WIPE_PLAY: return n                                         # (a)
    t = K.C[cur][2]; mv = K.C[cur][0]
    threat = bool(t & POL_THREAT_TAGS) or (mv >= 6 and not (t & {"counter", "protect", "redirect", "slip", "removal"}))
    if threat:                                                                # (b) needs half of the sacrificed Spirits back this turn
        need = s.cost(cur) + (3 if "crackle" in t else 0)
        k = max(1, need - s.pool - s.treas)
        if pol_replaceable(s, cur, need) >= pol_math.ceil(k / 2.0): return n
    return max(0, n - keep)
pol_av0 = K.Game.avail
def pol_avail(s, sac_ok=False):
    a = pol_av0(s, sac_ok)
    if sac_ok and s.kykar and pol_on("spirit") and s.life <= POL_LOW_LIFE and not s.goldfish:
        n = pol_spirits(s)
        if n: a -= n - pol_sac_allowed(s, s.__dict__.get("pol_cur"), n)
    return a
K.Game.avail = pol_avail
pol_tf0 = K.Game.try_finish
def pol_try_finish(s):
    s.pol_cur = "Crackle with Power" if "Crackle with Power" in s.hand else None      # a Crackle that kills is the "win" case of exception (b)
    try: return pol_tf0(s)
    finally: s.pol_cur = None
K.Game.try_finish = pol_try_finish
pol_mp1 = K.Game.main_phase
def pol_main2(s):
    try: return pol_mp1(s)
    finally: s.pol_cur = None
K.Game.main_phase = pol_main2
