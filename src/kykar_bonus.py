"""Kykar unified sim + Bonus Round and Increasing Vengeance (Thousand-Year Storm was already in the base engine: copies = spells cast earlier this turn).
Usage is the same as kykar_unified.py:  python kykar_bonus.py add N part nparts list.txt slots.txt cards.txt
Bonus Round {1}{R}{R} sorcery: until end of turn every instant/sorcery WE cast is copied once more (opponents' copies ignored).
Increasing Vengeance {R}{R} instant: held, copies one of our valuable spells once; flashback {3}{R}{R} copies twice (then exiled).
"""
import os, sys, atexit
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "kykar_unified.py"), encoding="utf8").read()

LAYER = r'''
# ---- layer 8 (kykar_bonus): Bonus Round, Increasing Vengeance ----
K.card("Bonus Round", 3, "sorc", "bonus"); K.card("Increasing Vengeance", 2, "inst", "copy", "ivg")
K.PRIO["Bonus Round"] = 14; K.VALUE["Bonus Round"] = 86
K.PRIO["Increasing Vengeance"] = 40; K.VALUE["Increasing Vengeance"] = 60
BX_GOOD_TAGS = {"crackle", "bigscore", "fof", "brass", "xturn"}
BX_GOOD = {"Burn Down the House", "Ajani's Anguish", "Improvisation Capstone", "Generous Gift", "Anthropological Mission",
           "Expressive Iteration", "Solve the Equation", "Seething Song", "Expropriate"}
bx_c0 = K.Game.cast
def bx_copy_once(s, name, x):
    s.on_cast(name, copy=True)
    if "crackle" in K.C[name][2]: s.crackle(x)
    else: s.resolve(name, copy=True)
def bx_cast(s, name, sac_ok=False, x=0):
    n0 = s.spells_this_turn
    had_br = getattr(s, "br_turn", -1) == s.turn
    ok = bx_c0(s, name, sac_ok, x)
    if not ok or name == "Kykar" or s.spells_this_turn == n0 or K.C[name][1] not in K.SPELL: return ok
    BXS["cast " + name] += 1
    if getattr(s, "countered", False): return ok
    tags = K.C[name][2]
    if name == "Bonus Round": s.br_turn = s.turn
    elif had_br: bx_copy_once(s, name, x); BXS["bonus copy"] += 1
    IV = "Increasing Vengeance"
    if name != IV and name != "Bonus Round" and ("ivg" not in tags) and (tags & BX_GOOD_TAGS or name in BX_GOOD):
        if IV in s.hand and s.avail(True) >= s.cost(IV):
            s.pay(s.cost(IV), True); s.hand.remove(IV); s.on_cast(IV); s.to_gy(IV)
            bx_copy_once(s, name, x); BXS["IV from hand"] += 1
        elif IV in s.gy and s.avail(True) >= 5:
            s.pay(5, True); s.gy.remove(IV); s.on_cast(IV)
            bx_copy_once(s, name, x); bx_copy_once(s, name, x); BXS["IV flashback"] += 1
    return ok
K.Game.cast = bx_cast
# ---- Return the Favor {R}{R} instant, spree: +{1} copy target instant/sorcery spell, activated or triggered ability; +{1} change a target.
#      Modelled with the first mode (total {1}{R}{R} = 3): held like Increasing Vengeance (no flashback), copies one of our good spells once.
#      With Kykar out it is also used on the Spirit trigger of the spell it copies: +1 Spirit (approximation of "copy a triggered ability"). Retarget mode not modelled. ----
RTF = "Return the Favor"
K.card(RTF, 3, "inst", "copy", "rtf"); K.PRIO[RTF] = 40; K.VALUE[RTF] = 60
rtf_c0 = K.Game.cast
def bx_cast_rtf(s, name, sac_ok=False, x=0):
    n0 = s.spells_this_turn
    ok = rtf_c0(s, name, sac_ok, x)
    if not ok or name == "Kykar" or s.spells_this_turn == n0 or K.C[name][1] not in K.SPELL or s.result: return ok
    tags = K.C[name][2]
    if getattr(s, "countered", False) or "rtf" in tags or "ivg" in tags or name == "Bonus Round": return ok
    if (tags & BX_GOOD_TAGS or name in BX_GOOD) and RTF in s.hand and s.avail(True) >= s.cost(RTF):
        s.pay(s.cost(RTF), True); s.hand.remove(RTF); s.on_cast(RTF); s.to_gy(RTF)
        bx_copy_once(s, name, x); BXS["RTF copy"] += 1
        if s.kykar and K.C[name][1] != "creature": s.tokens(1, 1, True); BXS["RTF trigger copy"] += 1
    return ok
K.Game.cast = bx_cast_rtf
bx_w0 = K.Game.wants
def bx_wants(s, name):
    if name == "Bonus Round":
        if getattr(s, "br_turn", -1) == s.turn: return False
        oc = sorted(s.cost(n) for n in s.hand if n != name and K.C[n][1] in K.SPELL and "counter" not in K.C[n][2])
        return len(oc) >= 2 and s.avail() >= 3 + oc[0] + oc[1]
    return bx_w0(s, name)
K.Game.wants = bx_wants

K.card("Purphoros, God of the Forge", 4, "ench", "purph"); K.PRIO["Purphoros, God of the Forge"] = 12; K.VALUE["Purphoros, God of the Forge"] = 88
bx_tk0 = K.Game.tokens
def bx_tokens(s, n, power, fly):
    k = n * s.mult()
    bx_tk0(s, n, power, fly)
    if k > 0 and s.bf["Purphoros, God of the Forge"] and not s.result:
        s.hurt_all(2 * k * s.bf["Purphoros, God of the Forge"], "purphoros")      # 2 damage to each opponent per creature entering (Purphoros ability +1/+0 not modelled)
        BXS["purphoros dmg"] += 2 * k
K.Game.tokens = bx_tokens

# Niv-Mizzet, Visionary {4}{U}{R} 5/5 flyer: whenever a source we control deals NONCOMBAT damage to an opponent, draw that many cards (capped at 10 per hit).
VIS = "Niv-Mizzet, Visionary"
K.card(VIS, 6, "creature", "visionary"); K.PRIO[VIS] = 30; K.VALUE[VIS] = 70
bx_ep0 = K.Game.enter_permanent
def bx_enter(s, name):
    bx_ep0(s, name)
    if name == VIS: s.fly[0] += 1; s.fly[1] += 5        # the 5/5 flying body joins the flyers (dies to wipes with the rest)
K.Game.enter_permanent = bx_enter
bx_h0 = K.Game.hurt
BXW = {}; BXT = {}
BXLAB = BXLAB_
def bx_hurt(s, o, x, src):
    was_alive = o.alive and x > 0
    bx_h0(s, o, x, src)
    if was_alive and s.bf[VIS] and src != "combat" and not getattr(s, "_in_vis", False):
        s._in_vis = True
        try: s.draw(min(int(x), 10)); BXS["visionary cards"] += min(int(x), 10)
        finally: s._in_vis = False
    if s.result == "win" and not getattr(s, "win_src", None):
        s.win_src = src; k = (BXLAB[0], src); BXW[k] = BXW.get(k, 0) + 1; BXT.setdefault(BXLAB[0], []).append(s.turn)
K.Game.hurt = bx_hurt

# ---- Aggravated Assault {2}{R} enchantment: {3}{R}{R}: untap all creatures, extra combat (sorcery speed, repeatable). Used with leftover mana after the main combat. ----
AA = "Aggravated Assault"; AP = "Approach of the Second Sun"
K.card(AA, 3, "ench", "aassault"); K.PRIO[AA] = 25; K.VALUE[AA] = 75
bx_cb0 = K.Game.combat
def bx_combat(s):
    bx_cb0(s)
    n = 0
    while s.bf[AA] and not s.result and n < 3 and s.avail(False) >= 5 and s.creatures() > 0:
        s.pay(5); n += 1; BXS["assault extra combat"] += 1
        bx_cb0(s)
K.Game.combat = bx_combat

# ---- Approach of the Second Sun {6}{W}: cast it twice (second from hand) = win. First resolution: 7th from the top of the library. Copies are not cast (Scryfall ruling), so they never count. ----
K.card(AP, 7, "sorc", "approach"); K.PRIO[AP] = 60; K.VALUE[AP] = 40
bx_oc0 = K.Game.on_cast
def bx_on_cast(s, name, copy=False):
    if name == AP and not copy: s.ap_n = getattr(s, "ap_n", 0) + 1
    bx_oc0(s, name, copy)
K.Game.on_cast = bx_on_cast
bx_rs0 = K.Game.resolve
def bx_resolve(s, name, copy=False):
    if name == AP:
        if copy or getattr(s, "bx_in_bomb", False): s.life += 7; return        # (the copy still gains 7 life) a copy never wins and is not a card (Bombardment's copy IS cast, but from exile, and the card itself stays exiled)
        if getattr(s, "ap_n", 0) >= 2:
            s.result = "win"; s.win_src = "approach"; BXW[(BXLAB[0], "approach")] = BXW.get((BXLAB[0], "approach"), 0) + 1; BXT.setdefault(BXLAB[0], []).append(s.turn)
            return
        s.lib.insert(max(0, len(s.lib) - 6), AP); s.ap_in_lib = True; s.life += 7; BXS["approach first cast"] += 1        # "...and you gain 7 life"
        return
    bx_rs0(s, name, copy)
K.Game.resolve = bx_resolve
bx_bm0 = K.Game.bombardment
def bx_bombardment(s):
    s.bx_in_bomb = True
    try: return bx_bm0(s)
    finally: s.bx_in_bomb = False
K.Game.bombardment = bx_bombardment
bx_c1 = K.Game.cast
def bx_cast2(s, name, sac_ok=False, x=0):
    ok = bx_c1(s, name, sac_ok, x)
    if name == AP and getattr(s, "ap_in_lib", False):
        s.ap_in_lib = False
        if AP in s.gy: s.gy.remove(AP)                            # cast() files the card in the graveyard; it is in the library instead
    return ok
K.Game.cast = bx_cast2
bx_w1 = K.Game.wants
def bx_wants2(s, name):
    if name == AP: return s.avail() >= 7 and len(s.lib) > 8
    return bx_w1(s, name)
K.Game.wants = bx_wants2


# ---- layer 11: Full Throttle, Savage Beating, animated enchantments (Opalescence / Starfield of Nyx) ----
KAR = "Karlach, Fury of Avernus"
K.card(KAR, 5, "creature", "karlach"); K.PRIO[KAR] = 30; K.VALUE[KAR] = 70
FT = "Full Throttle"; SB = "Savage Beating"; OP = "Opalescence"; SF = "Starfield of Nyx"; ADAPT = "Arcane Adaptation"
K.card(FT, 6, "sorc", "fthrottle"); K.PRIO[FT] = 30; K.VALUE[FT] = 70
K.card(SB, 5, "inst", "sbeat", "copy"); K.PRIO[SB] = 40; K.VALUE[SB] = 60          # "copy" tag = held in hand, cast by the combat hook
K.card(OP, 4, "ench", "opal"); K.PRIO[OP] = 35; K.VALUE[OP] = 65
K.card(SF, 5, "ench", "starf"); K.PRIO[SF] = 35; K.VALUE[SF] = 65
BX_NOANIM = {OP, SF, "Vanishing"}
def bx_nench(s): return sum(s.bf[n] for n in list(s.bf) if s.bf[n] and K.C[n][1] == "ench")
def bx_animated(s): return bool(s.bf[OP]) or (bool(s.bf[SF]) and bx_nench(s) >= 5)
def bx_alist(s): return [n for n in list(s.bf) if s.bf[n] and K.C[n][1] == "ench" and n not in BX_NOANIM]
def bx_ext(s, name):
    """extra times an animated WIZARD enchantment's trigger happens: Harmonic Prodigy +1, Roaming Throne +1 (Arcane Adaptation makes it a Wizard; Staff stays on Kykar)"""
    if not (s.bf[ADAPT] and bx_animated(s) and s.bf[name]): return 0
    return min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"])
bx_ep1 = K.Game.enter_permanent
def bx_enter2(s, name):
    bx_ep1(s, name)
    if K.C[name][1] == "ench":
        if not hasattr(s, "bx_seen"): s.bx_seen = {}
        s.bx_seen[name] = s.turn
K.Game.enter_permanent = bx_enter2

# extra triggers on tokens entering: Impact Tremors, Warleader's Call, Purphoros, Cathars' Crusade
bx_tk1 = K.Game.tokens
def bx_tokens2(s, n, power, fly):
    k = n * s.mult()
    bx_tk1(s, n, power, fly)
    if k <= 0 or s.result: return
    for nm, dmg in (("Impact Tremors", 1), ("Warleader's Call", 1), ("Purphoros, God of the Forge", 2)):
        e = bx_ext(s, nm)
        if e:
            s.hurt_all(dmg * k * e * s.bf[nm], "animated " + nm.split(",")[0].split("'")[0].lower()); BXS["animated trigger " + nm] += k * e
    e = bx_ext(s, "Cathars' Crusade")
    if e: s.bonus = min(30, s.bonus + k * e * 1.0); BXS["animated crusade"] += k * e
K.Game.tokens = bx_tokens2

# Arcane Bombardment as a Wizard: extra copies of its first-spell trigger
bx_c3 = K.Game.cast
def bx_cast3(s, name, sac_ok=False, x=0):
    n0 = s.spells_this_turn
    ok = bx_c3(s, name, sac_ok, x)
    if ok and n0 == 0 and s.spells_this_turn == 1 and K.C[name][1] in K.SPELL and not getattr(s, "countered", False) and not s.result:
        for _ in range(bx_ext(s, "Arcane Bombardment")): s.bombardment(); BXS["animated bombardment"] += 1
    return ok
bx_c4 = bx_cast3
def bx_cast4(s, name, sac_ok=False, x=0):
    ok = bx_c4(s, name, sac_ok, x)
    if ok and name in BX_NEWC: BXS["played"] += 1
    return ok
K.Game.cast = bx_cast4

# Full Throttle: two extra combats per resolution (copies from Jin / Reiterate / Bonus Round resolve again and add two more)
bx_rs1 = K.Game.resolve
def bx_resolve2(s, name, copy=False):
    if name == FT:
        if not hasattr(s, "bx_xc"): s.bx_xc = {}
        s.bx_xc[s.turn] = s.bx_xc.get(s.turn, 0) + 2; BXS["full throttle resolved"] += 1
    return bx_rs1(s, name, copy)
K.Game.resolve = bx_resolve2

def bx_anth(s): return (1 if s.bf["Intangible Virtue"] else 0) + (1 if s.bf["Warleader's Call"] else 0)
def bx_double(s):
    c = bx_anth(s)
    s.fly[1] = 2 * s.fly[1] + s.fly[0] * c; s.gr[1] = 2 * s.gr[1] + s.gr[0] * c; s.bonus *= 2
def bx_undouble(s):
    c = bx_anth(s)
    s.fly[1] = max(s.fly[0], (s.fly[1] - s.fly[0] * c) / 2); s.gr[1] = max(s.gr[0], (s.gr[1] - s.gr[0] * c) / 2); s.bonus /= 2

bx_cb1 = K.Game.combat
def bx_combat2(s):
    # animated enchantments attack as ground creatures (power = mana value); the ones that entered this turn are summoning sick
    nb = pb = 0
    if bx_animated(s):
        seen = getattr(s, "bx_seen", {})
        for nm in bx_alist(s):
            if seen.get(nm, -1) < s.turn:
                c = s.bf[nm]; nb += c; pb += c * K.C[nm][0]
        s.gr[0] += nb; s.gr[1] += pb
    will_held = False
    if nb and "Akroma's Will" in s.hand: s.hand.remove("Akroma's Will"); will_held = True      # its finisher shuffles the ground bucket; keep the temporary bodies out of that
    sb_on = False
    if SB in s.hand and not s.result and s.creatures() > 0 and s.avail(False) >= 5:
        tgt = s.target()
        if tgt:
            ent = s.avail(False) >= 7
            base = s.fly[1] + s.gr[1] + (s.fly[0] + s.gr[0]) * (bx_anth(s) + s.bonus)
            fb = 0 if s.goldfish else tgt.a["fb"]
            if base * (1 - fb) * (4 if ent else 2) >= tgt.life:                     # lethal check, like the Akroma's Will finisher
                s.pay(7 if ent else 5); s.hand.remove(SB); s.on_cast(SB); s.to_gy(SB); sb_on = True
                BXS["savage beating entwined" if ent else "savage beating double strike"] += 1
                bx_double(s)
                if ent:
                    if not hasattr(s, "bx_xc"): s.bx_xc = {}
                    s.bx_xc[s.turn] = s.bx_xc.get(s.turn, 0) + 1
    bx_cb1(s)
    extra = getattr(s, "bx_xc", {}).pop(s.turn, 0)
    if s.bf[KAR] and not s.result and ((s.fly[0] + s.gr[0] > 0 or (s.kykar and getattr(s, "kykar_ready", False))) if "karlach" not in FG_OFF else (s.creatures() > 0 or s.kykar)):      # FG fix 15: "Whenever you attack" needs a real (non-summoning-sick) attacker
        # Karlach: "Whenever you attack, if it's the first combat phase of the turn, untap attackers... After this phase, there is an additional combat phase."  Triggered ability:
        # as a Wizard (Arcane Adaptation) Harmonic Prodigy and Roaming Throne each add one more trigger = one more extra combat (Staff stays on Kykar)
        k = 1 + (min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"]) if s.bf[ADAPT] else 0)
        extra += k; BXS["karlach extra combat"] += k
    for _ in range(extra):
        if s.result: break
        BXS["extra combat (throttle/entwine)"] += 1
        bx_cb1(s)
    if sb_on: bx_undouble(s)
    s.gr[0] = max(0, s.gr[0] - nb); s.gr[1] = max(0.0, s.gr[1] - pb)
    if will_held: s.hand.append("Akroma's Will")
K.Game.combat = bx_combat2

# Creature wipes kill animated enchantments too (a spent Replenish / Starfield can bring them back)
bx_wp1 = K.Game.wipe
def bx_wipe2(s):
    anim = bx_animated(s); lst = bx_alist(s) if anim else []
    r = bx_wp1(s)
    if anim and r is None:
        for nm in lst:
            s.gy += [nm] * s.bf[nm]; s.bf[nm] = 0
        BXS["wipe killed animated enchantments"] += len(lst)
    return r
K.Game.wipe = bx_wipe2

# Starfield of Nyx: at upkeep return an enchantment card from the graveyard (entered "next turn" for summoning sickness)
BX_RET = ["Cathars' Crusade", "Impact Tremors", "Purphoros, God of the Forge", "Warleader's Call", "Arcane Bombardment", "Anointed Procession", "Rhystic Study", "Arcane Adaptation"]
bx_ot1 = K.Game.our_turn
def bx_our_turn2(s):
    if s.bf[SF] and not s.result:
        c = [g for g in s.gy if K.C[g][1] == "ench" and g != "Vanishing"]
        if c:
            pick = next((g for g in BX_RET if g in c), c[0]); s.gy.remove(pick); s.bf[pick] += 1; s.enter_permanent(pick)
            s.bx_seen[pick] = s.turn + 1; BXS["starfield return"] += 1
    return bx_ot1(s)
K.Game.our_turn = bx_our_turn2

bx_w2 = K.Game.wants
def bx_wants3(s, name):
    if name == OP: return len(bx_alist(s)) >= 3
    if name == SF: return bx_nench(s) >= 3 or any(K.C[g][1] == "ench" for g in s.gy)
    return bx_w2(s, name)
K.Game.wants = bx_wants3


# ---- layer 12: Jin-Gitaxias // The Great Synthesis (MOM) {3}{U}{U} 5/5 ward 2: noncreature spell with MV>=3 -> draw 1 (Wizard via Arcane Adaptation: Prodigy / Throne add triggers).
#      {3}{U} sorcery, needs 7+ cards in hand: becomes the saga: I draw cards = hand size; II bounce all non-Phyrexian creatures (our Spirits die, Kykar to hand); III cast every spell in hand free, then Jin returns.
JM = "Jin-Gitaxias // The Great Synthesis"
K.card(JM, 5, "creature", "jinmom"); K.PRIO[JM] = 28; K.VALUE[JM] = 72
bx_oc1 = K.Game.on_cast
def bx_on_cast2(s, name, copy=False):
    bx_oc1(s, name, copy)
    if s.bf[JM] and not copy and K.C[name][1] != "creature" and K.C[name][1] != "land" and K.C[name][0] >= 3 and not s.result:
        n = 1 + (min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"]) if s.bf[ADAPT] else 0)
        s.draw(n); BXS["jin MOM draws"] += n
K.Game.on_cast = bx_on_cast2
# ---- Deekah, Fractal Theorist {4}{U} Human Wizard: magecraft (cast OR copy an instant/sorcery) = a Fractal token with MV +1/+1 counters.
#      She is a Wizard natively, so Harmonic Prodigy / Roaming Throne retrigger her (no Adaptation needed). MV-0 spells make a 0/0 that dies.
#      Her {3}{U} unblockable ability is NOT modelled (conservative). ----
DK = "Deekah, Fractal Theorist"
K.card(DK, 5, "creature", "deekah"); K.PRIO[DK] = 28; K.VALUE[DK] = 72
bx_oc2 = K.Game.on_cast
def bx_on_cast3(s, name, copy=False):
    bx_oc2(s, name, copy)
    if s.bf[DK] and K.C[name][1] in ("sorc", "inst") and not s.result:
        mv = K.C[name][0]
        if mv > 0:
            n = 1 + min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"])
            s.tokens(n, mv, False); BXS["deekah fractals"] += n
K.Game.on_cast = bx_on_cast3
# ---- Clones: Sakashima of a Thousand Faces / Chameleon, Master of Disguise {3}{U} creature: enters as a copy of another creature we control
#      (legend rule is off for Sakashima; Chameleon's name changes, so neither is ever a legend problem). Chameleon's Mayhem recast is NOT modelled.
#      Copy target (best present when it enters): Monastery Mentor > Third Path Iconoclast > Deekah > Harmonic Prodigy.
#      Each noncreature cast then gets the copied creature's trigger one more time. No target = a vanilla body (no engine value). ----
SK, CH = "Sakashima of a Thousand Faces", "Chameleon, Master of Disguise"
for _c in (SK, CH): K.card(_c, 4, "creature", "clone"); K.PRIO[_c] = 30; K.VALUE[_c] = 70
CLONES = (SK, CH)
BX_CLPICK = ["Monastery Mentor", "Third Path Iconoclast", DK, "Harmonic Prodigy"]
bx_cs0 = K.Game.cast
def bx_cast_clone(s, name, sac_ok=False, x=0):
    ok = bx_cs0(s, name, sac_ok, x)
    if ok and name in CLONES and not getattr(s, "countered", False):
        pick = next((c for c in BX_CLPICK if s.bf[c]), None)
        s.cl_picks = getattr(s, "cl_picks", []) + [pick]
        BXS["clone copies " + (pick or "nothing")] += 1
    return ok
K.Game.cast = bx_cast_clone
bx_oc3 = K.Game.on_cast
def bx_on_cast4(s, name, copy=False):
    bx_oc3(s, name, copy)
    picks = getattr(s, "cl_picks", None)
    if not picks or s.result: return
    typ = K.C[name][1]; v = 2 if (typ in K.SPELL and s.bf["Veyran, Voice of Duality"]) else 1
    for p in picks:
        if p is None: continue
        if p == "Monastery Mentor" and not copy and typ != "creature": s.monks(v)
        elif p == "Third Path Iconoclast" and not copy and typ != "creature": s.tokens(v, 1, False)
        elif p == DK and typ in K.SPELL and K.C[name][0] > 0:
            s.tokens(1 + min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"]), K.C[name][0], False)
        elif p == "Harmonic Prodigy":       # one more retrigger for our other Wizards (Mentor, Deekah)
            if s.bf["Monastery Mentor"] and not copy and typ != "creature": s.monks(v)
            if s.bf[DK] and typ in K.SPELL and K.C[name][0] > 0: s.tokens(1, K.C[name][0], False)
K.Game.on_cast = bx_on_cast4
# ---- Confounding Riddle {2}{U} / Supreme Will {2}{U} instants, modal:
#      (a) counter target spell unless its controller pays 4 / 3 (modelled as a hard counter, same as Arcane Denial in this sim: opponents are abstract)
#      (b) look at the top 4, one to hand, the rest to the graveyard (Riddle) / bottom of the library (Will).
#      Held as a counter (answer() fallback, after the other counters). If mana is left over when our next turn starts (= end of the opponents' turns), cast it for mode (b). ----
RID, SWL = "Confounding Riddle", "Supreme Will"
for _c in (RID, SWL): K.card(_c, 3, "inst", "counter", "dig4"); K.PRIO[_c] = K.PRIO.get("Arcane Denial", 40); K.VALUE[_c] = K.VALUE.get("Arcane Denial", 60)
bx_ans0 = K.Game.answer
def bx_answer(s, kind, spell=True):
    r = bx_ans0(s, kind, spell)
    if r is not None: return r
    for c in (SWL, RID):                                  # Riddle's tax is 4 (the better counter) but Will's dig keeps the library: Riddle first
        pass
    for c in (RID, SWL):
        if c in s.hand and s.cost(c) <= s.open_mana:
            s.open_mana -= s.cost(c); s.hand.remove(c); s.to_gy(c)
            BXS[c + " countered"] += 1
            return c
    return r
K.Game.answer = bx_answer
def bx_dig4(s, c):
    """mode (b): top 4 cards (END of s.lib is the top); best one to hand"""
    n = min(4, len(s.lib)); top = [s.lib.pop() for _ in range(n)]
    if not top: return
    lands = [x for x in top if K.C[x][1] == "land"]
    non = [x for x in top if K.C[x][1] != "land"]
    pick = lands[0] if (lands and s.lands < 5) or not non else max(non, key=lambda x: K.VALUE.get(x, 1))
    top.remove(pick); s.hand.append(pick)
    if c == RID: s.gy += top
    else: s.lib[:0] = top
    BXS[c + " dig"] += 1
bx_ot3 = K.Game.our_turn
def bx_our_turn_dig(s):
    if not s.result:
        for c in (SWL, RID):
            if c in s.hand and s.cost(c) <= s.open_mana and s.lib:
                s.open_mana -= s.cost(c); s.hand.remove(c); s.to_gy(c)
                s.on_cast(c); bx_dig4(s, c)
                if s.result: return
    return bx_ot3(s)
K.Game.our_turn = bx_our_turn_dig
bx_mp1 = K.Game.main_phase
def bx_main2(s):
    gs = getattr(s, "bx_gs", 0)
    if gs:                                                       # saga chapters happen after our draw step
        gs += 1; s.bx_gs = gs
        if gs == 2:                                              # II: return all non-Phyrexian creatures to hands (tokens cease to exist)
            s.fly = [0, 0.0]; s.gr = [0, 0.0]; s.sfly = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0; s.kykar = False
            for n in list(s.bf):
                if s.bf[n] and K.C[n][1] == "creature" and n != JM: s.hand += [n] * s.bf[n]; s.bf[n] = 0
            BXS["great synthesis II (bounce)"] += 1
        elif gs == 3:                                            # III: cast any number of spells from hand free
            pool0, treas0 = s.pool, s.treas; s.pool += 500
            for c in list(s.hand):
                if c in s.hand and K.C[c][1] != "land" and c != "Kykar" and not s.result: s.cast(c)
            s.pool = pool0; s.treas = treas0
            s.bx_gs = 0; s.bf[JM] += 1; BXS["great synthesis III (free casts)"] += 1
    elif s.bf[JM] and len(s.hand) >= 7 and s.avail(False) >= 4 and not s.result:
        s.pay(4); s.bf[JM] = 0; s.bx_gs = 1; n = len(s.hand); s.draw(n); BXS["great synthesis I (flip)"] += 1
    return bx_mp1(s)
K.Game.main_phase = bx_main2
# Thought Vessel / Reliquary Tower: no maximum hand size (the base end_step only knew Reliquary Tower)
bx_es0 = K.Game.end_step
def bx_end_step(s):
    tv = s.bf["Thought Vessel"] and not s.bf["Reliquary Tower"]
    if tv: s.bf["Reliquary Tower"] = 1
    try: return bx_es0(s)
    finally:
        if tv: s.bf["Reliquary Tower"] = 0
K.Game.end_step = bx_end_step


# ---- Solve the Equation: situational pick (the base model only ever fetched Crackle/Time Warp/Big Score) ----
bx_sv0 = K.Game.resolve
def bx_solve_pick(s):
    L = s.lib; H = s.hand
    ench_gy = sum(1 for g in s.gy if K.C[g][1] == "ench")
    order = []
    if os.environ.get("BX_SOLVE_AP", "1") == "1" and getattr(s, "ap_n", 0) == 1: order.append(AP)       # Approach + Solve: second cast from hand = win
    if ench_gy >= 2: order.append("Replenish")                                                          # recover after an enchantment wipe
    order += ["Crackle with Power", "Akroma's Will", "Reiterate", "Burn Down the House"] if s.kykar else ["Akroma's Will", "Reiterate", "Crackle with Power", "Burn Down the House"]
    order += ["Swords to Plowshares", "Counterspell", "Path to Exile"]
    for w in order:
        if w in L and w not in H: return w
    return None
def bx_resolve_solve(s, name, copy=False):
    if name == "Solve the Equation":
        w = bx_solve_pick(s)
        if w:
            s.lib.remove(w); s.hand.append(w); BXS["solve fetched " + w] += 1
        hold = [c for c in ("Crackle with Power", "Big Score", "Time Warp", "Temporal Manipulation") if c in s.lib]
        for c in hold: s.lib.remove(c)
        try: return bx_sv0(s, name, copy)
        finally: s.lib += hold; s.r.shuffle(s.lib)          # Oracle: "...put it into your hand, then shuffle" (the held-out cards used to go back on TOP, so the draw after Solve was Crackle)
    return bx_sv0(s, name, copy)
K.Game.resolve = bx_resolve_solve
BX_NEWC = [KAR, JM, SF, AA, AP, "Increasing Vengeance", FT, SB, "Bonus Round", "Thousand-Year Storm", OP, DK, SK, CH, RID, SWL, RTF]
bx_pr0 = pl_run
def pl_run(N_, d_, pool_, w8_=None):
    tag = next((c for c in BX_NEWC if c in d_), "list")
    BXLAB[0] = ("TTS" if pool_ is PL_TTS else "Top100") + " " + tag + (" +Visionary" if VIS in d_ else "")
    BXGAMES[BXLAB[0]] += N_
    return bx_pr0(N_, d_, pool_, w8_)
'''
import collections
BXLAB_ = ["?"]
class LabCounter(collections.Counter):
    """BXS[key] += v is stored under (current deck label, key), so every card-effect counter is split per variant"""
    def __getitem__(self, k): return super().get((BXLAB_[0], k), 0)
    def __setitem__(self, k, v): super().__setitem__((BXLAB_[0], k), v)
BXS = LabCounter(); BXGAMES = collections.Counter()
import json
def _dump():
    g = globals_ref[0]
    print("BXL", json.dumps({"games": dict(g["BXGAMES"]), "cnt": {"|".join(k): v for k, v in g["BXS"].items()}}), file=sys.stderr)
    print("BXW", json.dumps({"|".join(k): v for k, v in g["BXW"].items()}), file=sys.stderr)
    print("BXT", json.dumps({k: [sum(v), len(v)] for k, v in g["BXT"].items()}), file=sys.stderr)
globals_ref = [None]
atexit.register(_dump)
marker = "# ---- deck helpers ----"
assert marker in src
G_ = {"__file__": os.path.join(HERE, "kykar_unified.py"), "__name__": "__main__", "BXS": BXS, "BXGAMES": BXGAMES, "BXLAB_": BXLAB_}
globals_ref[0] = G_
FX_LAYER = open(os.path.join(HERE, "kykar_fx.py"), encoding="utf8").read()      # audit fixes 2026-12-28 (see SIM_FIX_LOG.md)
FG_LAYER = open(os.path.join(HERE, "kykar_fg.py"), encoding="utf8").read()      # Forge-script audit fixes 2026-12-29 (see forge/audit/FIX_PROGRESS.md)
POL_LAYER = open(os.path.join(HERE, "kykar_pol.py"), encoding="utf8").read()      # policy fixes 2026-12-29 (see forge/audit/POLICY_FIX_PROGRESS.md); POL_OFF=id,id|all switches them off
RR_LAYER = open(os.path.join(HERE, "kykar_rr.py"), encoding="utf8").read()      # rule fixes 2026-12-29d (see forge/replay/RULE_FIX_PROGRESS.md); RR_OFF=id,id|all switches them off
exec(compile(src.replace(marker, LAYER + "\n" + FX_LAYER + "\n" + FG_LAYER + "\n" + POL_LAYER + "\n" + RR_LAYER + "\n" + marker, 1), os.path.join(HERE, "kykar_unified.py"), "exec"), G_)
