# ---- FX layer (2026-12-28 sim audit fixes). Exec'd by kykar_bonus.py right after the bonus layers (same globals: K, BXS, bx_ext, ...).
#      All names here start fx_ / FX_. Each block says which audit item it fixes; see SIM_FIX_LOG.md.

# ---- item 3: creature-ENTER triggers (Impact Tremors 1, Warleader's Call 1, Purphoros 2 per creature entering) for every creature, not only tokens ----
def fx_etb_damage(s):
    """One nontoken creature entered under our control (cast creature, Kykar, Hullbreaker ...): the same pings tokens() gives per token."""
    if s.result or not s.alive_opps(): return
    t = p = 0
    for nm, dmg, c in (("Impact Tremors", 1, s.bf["Impact Tremors"]), ("Warleader's Call", 1, 1 if s.bf["Warleader's Call"] else 0),
                       ("Purphoros, God of the Forge", 2, s.bf["Purphoros, God of the Forge"])):
        if not c: continue
        d = dmg * c * (1 + bx_ext(s, nm))         # Adaptation-animated Wizard enchantments with Prodigy / Throne trigger again (bx_ext = extra triggers)
        if nm.startswith("Purphoros"): p += d
        else: t += d
    if t: s.hurt_all(t, "tremors"); BXS["creature-etb tremors dmg"] += t
    if p and not s.result: s.hurt_all(p, "purphoros"); BXS["creature-etb purphoros dmg"] += p

fx_ep0 = K.Game.enter_permanent
def fx_enter(s, name):
    fx_ep0(s, name)
    if K.C[name][1] == "creature" and name != "Kykar": fx_etb_damage(s)
K.Game.enter_permanent = fx_enter

fx_c0 = K.Game.cast
def fx_cast(s, name, sac_ok=False, x=0):
    was = s.kykar
    ok = fx_c0(s, name, sac_ok, x)
    if name == "Kykar" and ok and not was and s.kykar: fx_etb_damage(s)       # Kykar entering is a creature entering
    return ok
K.Game.cast = fx_cast

# ---- item 4: tutors. Idyllic Tutor (enchantment -> hand, shuffle), Enlightened Tutor (artifact or enchantment -> TOP of library after the shuffle; was: hand),
#      Gamble (shuffles; with Approach already cast once it fetches the second Approach). Solve the Equation: shuffle + Approach pick are in kykar_bonus.bx_resolve_solve. ----
FX_AP = "Approach of the Second Sun"
FX_ENCH = ["Arcane Bombardment", "Impact Tremors", "Anointed Procession", "Warleader's Call", "Purphoros, God of the Forge", "Cathars' Crusade",
           "Rhystic Study", "Jeskai Ascendancy", "Arcane Adaptation", "Starfield of Nyx", "Ghostly Prison"]       # Purphoros is a legendary ENCHANTMENT creature (Oracle): Idyllic/Enlightened can fetch it
def fx_fetch_ench(s, artifacts=False):
    nxt = s.lands + s.rock + 1                                   # mana available next turn (land drop included)
    if s.kykar: nxt += s.fly[0] + s.sfly[0]                      # Spirits can be sacrificed for R
    cand = [c for c in FX_ENCH if c in s.lib and not s.bf[c] and c not in s.hand]
    if s.creatures() >= 3 and "Cathars' Crusade" in cand: cand.remove("Cathars' Crusade"); cand.insert(1, "Cathars' Crusade")
    ok = [c for c in cand if K.C[c][0] <= nxt]
    if artifacts:
        if s.lands + s.rock <= 3 and "Sol Ring" in s.lib and not s.bf["Sol Ring"]: return "Sol Ring"
        if not (ok or cand):
            for a in ("Skullclamp", "Sol Ring", "Wizard's Staff", "Arcane Signet", "Mindsplice Apparatus"):
                if a in s.lib and not s.bf[a] and a not in s.hand: return a
    return (ok or cand or [None])[0]

fx_rs0 = K.Game.resolve
def fx_resolve(s, name, copy=False):
    if name in ("Idyllic Tutor", "Enlightened Tutor"):
        w = fx_fetch_ench(s, artifacts=(name == "Enlightened Tutor"))
        if w:
            s.lib.remove(w)
            if name == "Idyllic Tutor": s.hand.append(w); s.r.shuffle(s.lib)
            else: s.r.shuffle(s.lib); s.lib.append(w); BXS["enlightened tutor to top: " + w] += 1        # end of the list = top; the next draw takes it
        else: s.r.shuffle(s.lib)
        return
    if name == "Gamble" and FX_AP in s.lib and getattr(s, "ap_n", 0) == 1 and FX_AP not in s.hand:
        s.lib.remove(FX_AP); s.hand.append(FX_AP)               # the second Approach is the win: take it, discard at random (it can be the discard)
        d = s.r.choice(s.hand); s.hand.remove(d); s.to_gy(d); s.r.shuffle(s.lib); BXS["gamble fetched Approach"] += 1
        return
    if name == "Gamble" and not copy:
        # Gamble {R} sorcery: search for ANY card, put it in hand, then discard a card AT RANDOM (it can be the fetched one), then shuffle.
        # Pick order: second Approach (above) > Approach when 7 mana is coming > Crackle once the Spirit board is out > the best engine enchantment
        #             > Sol Ring when short on mana > a land when stuck on lands. Nothing useful = it fizzles into a plain shuffle.
        nxt = s.lands + s.rock + 1
        w = None
        if FX_AP in s.lib and FX_AP not in s.hand and getattr(s, "ap_n", 0) == 0 and nxt >= 7: w = FX_AP
        elif s.kykar and s.creatures() >= 3 and "Crackle with Power" in s.lib and "Crackle with Power" not in s.hand: w = "Crackle with Power"
        if w is None: w = fx_fetch_ench(s, artifacts=False)
        if w is None and s.lands + s.rock <= 3 and "Sol Ring" in s.lib and not s.bf["Sol Ring"]: w = "Sol Ring"
        if w is None and s.lands < 3:
            w = next((c for c in s.lib if K.C[c][1] == "land"), None)
        if w is not None and w in s.lib:
            s.lib.remove(w); s.hand.append(w)
            d = s.r.choice(s.hand); s.hand.remove(d); s.to_gy(d)
            BXS["gamble fetched " + w] += 1
        s.r.shuffle(s.lib)
        return
    r = fx_rs0(s, name, copy)
    if name == "Gamble": s.r.shuffle(s.lib)                      # Oracle: "...then shuffle"
    return r
K.Game.resolve = fx_resolve

# ---- item 6 (Mindsplice floor): FLOOR (coloured pips per card) is filled in kykar_sim.py from kykar_colors.json ----

# ---- item 5a: Frantic Search {2}{U}: draw two, discard two, untap up to three lands (tapped lands = mana spent this turn, capped at what we have) ----
def fx_frantic(s):
    s.draw(2)
    if s.result: return
    s.discard_worst(); s.discard_worst()
    refund = min(3, s.lands, max(0, s.lands + s.rock - s.pool))
    s.pool += refund; BXS["frantic untapped lands"] += refund

# ---- item 5b: Arcane Bombardment says "you MAY cast any number of the copies": decline the wipes (Akroma's Vengeance, Farewell-style) unless casting it is what we want ----
FX_WIPE_TAGS = {"akroma_v", "vengeance", "farewell"}
def fx_decline(s, name):
    if not getattr(s, "bx_in_bomb", False) or not (K.C[name][2] & FX_WIPE_TAGS): return False
    al = s.alive_opps(); big = max((o.P for o in al), default=0)
    mine = s.fly[1] + s.gr[1] + s.sfly[1] + s.sgr[1]
    return not (big >= 25 and mine < big * .5 and s.creatures() <= 3)       # same test as kykar_hp.hp_wants plus "we are behind": otherwise do not cast the copy
fx_oc0 = K.Game.on_cast
def fx_on_cast(s, name, copy=False):
    if fx_decline(s, name): BXS["bombardment declined " + name] += 1; s.fx_declined = name; return
    s.fx_declined = None
    return fx_oc0(s, name, copy)
K.Game.on_cast = fx_on_cast
fx_rs1 = K.Game.resolve
def fx_resolve2(s, name, copy=False):
    if getattr(s, "fx_declined", None) == name: s.fx_declined = None; return        # the copy was not cast
    if "frantic" in K.C[name][2]: fx_frantic(s); return
    return fx_rs1(s, name, copy)
K.Game.resolve = fx_resolve2

# ---- item 7: Kykar's "Sacrifice a Spirit: add {R}" may pay for ANY spell worth it (was a 13-card whitelist). Spells with MV >= 3 (not counters/protection/removal held for
#      opponents' turns) can be cast with Spirit mana; cheap spells keep using real mana so Spirits stay home to attack. ----
class FXSacSet(set):
    def __contains__(self, n):
        if set.__contains__(self, n): return True
        c = K.C.get(n)
        return bool(c) and c[1] != "land" and n != "Kykar" and c[0] >= 3 and not (c[2] & {"counter", "protect", "redirect", "slip", "removal", "crackle"})
K.SAC_OK = FXSacSet(K.SAC_OK)

# ---- item 9: Ral, Storm Conduit entering uses its one loyalty ability for the entry turn (the per-turn ones are in Game.our_turn) ----
# ---- The Wandering Emperor: loyalty 4 (was 3), flash: one ability on the turn she is cast (as if cast at instant speed in front of an attack) ----
fx_ep1 = K.Game.enter_permanent
def fx_enter2(s, name):
    fx_ep1(s, name)
    if s.result: return
    if name == "Ral, Storm Conduit":
        if s.ralsc >= 4 and any(K.C[c][2] & {"xturn", "crackle", "bigscore", "brass", "fof", "capstone", "burndown", "iter", "ritual"} for c in s.hand): s.ralsc -= 2; s.ralsc_copy = True; BXS["ral entry -2"] += 1
        else: s.ralsc += 2; BXS["ral entry +2"] += 1
    if name == "The Wandering Emperor":
        s.loy["emp"] = 4 if "emperor" in FG_OFF else 3          # FG fix 9: Forge script / Scryfall: starting loyalty 3
        big = max((o.P for o in s.alive_opps()), default=0)
        if big >= 15 and s.loy["emp"] >= 2 and not s.goldfish: s.loy["emp"] -= 2; max(s.alive_opps(), key=lambda o: o.P).P *= .88; s.life += 2     # -2: exile target tapped (attacking) creature, gain 2
        else: s.loy["emp"] -= 1; s.tokens(1, 2, False)                                                                                                  # -1: 2/2 Samurai
        BXS["emperor entry ability"] += 1
K.Game.enter_permanent = fx_enter2

# ---- item 9: Monastery Mentor / Monk tokens have prowess (+1/+1 per noncreature spell cast this turn), Mentor's 2/2 body attacks from the turn after it entered ----
fx_ot0 = K.Game.our_turn
def fx_our_turn(s):
    s.fx_nc = 0
    s.fx_monks = min(getattr(s, "fx_monks", 0), s.creatures())
    s.fx_monks_ready = s.fx_monks                    # Monks that exist now were made in earlier turns (the ones made this turn are summoning sick)
    s.fx_mentor_ready = bool(s.bf["Monastery Mentor"])
    return fx_ot0(s)
K.Game.our_turn = fx_our_turn
fx_oc1 = K.Game.on_cast
def fx_on_cast2(s, name, copy=False):
    if not copy and K.C[name][1] not in ("creature", "land"): s.fx_nc = getattr(s, "fx_nc", 0) + 1
    return fx_oc1(s, name, copy)
K.Game.on_cast = fx_on_cast2
fx_cb0 = K.Game.combat
def fx_combat(s):
    nc = getattr(s, "fx_nc", 0)
    mk = min(getattr(s, "fx_monks_ready", 0), s.gr[0]) if s.bf["Monastery Mentor"] or getattr(s, "fx_monks_ready", 0) else 0
    body = 1 if (s.bf["Monastery Mentor"] and getattr(s, "fx_mentor_ready", False)) else 0
    pw = mk * nc + body * (2 + nc)
    if not (mk or body) or (not pw and not body):
        return fx_cb0(s)
    s.gr[0] += body; s.gr[1] += pw
    try: return fx_cb0(s)
    finally: s.gr[0] = max(0, s.gr[0] - body); s.gr[1] = max(0.0, s.gr[1] - pw) if s.gr[0] else 0.0
K.Game.combat = fx_combat

# ---- item 9: Opt = scry 1 then draw; Consider = surveil 1 then draw; Brainstorm = draw 3, put back 2 (keeps the best) ----
def fx_junk(s, c):
    """is card c worth less than a fresh card from the top? (extra land with 5+ lands, or a very low-value spell)"""
    return (K.C[c][1] == "land" and s.lands >= 5) or (K.C[c][1] != "land" and K.VALUE.get(c, 50) <= 15)
fx_rs2 = K.Game.resolve
def fx_resolve3(s, name, copy=False):
    if name == "Opt" and s.lib and fx_junk(s, s.lib[-1]): s.lib.insert(0, s.lib.pop()); BXS["opt scry bottom"] += 1        # scry 1: bottom a dead top card
    elif name == "Consider" and s.lib and fx_junk(s, s.lib[-1]): s.to_gy(s.lib.pop()); BXS["consider surveil gy"] += 1        # surveil 1: graveyard (Bombardment / Snapcaster fodder)
    elif name == "Brainstorm" and len(s.lib) >= 3 and not copy:
        s.draw(3)
        if s.result: return
        for _ in range(2):
            if s.hand:
                c = min(s.hand, key=lambda x: (K.VALUE.get(x, 1) if K.C[x][1] != "land" else (5 if s.lands >= 5 else 60)))
                s.hand.remove(c); s.lib.append(c)
        return
    return fx_rs2(s, name, copy)
K.Game.resolve = fx_resolve3

# ---- item 10: Skullclamp: Equip {1}, unlimited, sorcery speed; a 1/1 equipped dies (+1/-1) -> draw two. Spend leftover mana in the second main phase, then look at the new cards ----
fx_mp0 = K.Game.main_phase
def fx_main(s):
    fx_mp0(s)
    if s.result or not s.bf["Skullclamp"]: return
    n = 0
    while s.pool >= 1 and s.creatures() > 2 and len(s.hand) < 9 and len(s.lib) > 12 and n < (4 if "clamp" in FG_OFF else 6) and fg_clamp_dies(s) and not s.result:
        s.pool -= 1; s.sac_tokens(1); s.draw(2); n += 1
    if n:
        BXS["skullclamp main-phase activations"] += n
        fx_mp0(s)                                                         # cast what we drew
K.Game.main_phase = fx_main
