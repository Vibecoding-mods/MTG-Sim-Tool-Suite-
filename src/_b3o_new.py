# Cards new in the 2026-11-23 list, plus the three Wizards under test. Exec'd into the b3l globals before load().
ASH, SWAT, NAB, RSIL, TOP, VAN, REM = ("Ashling, Flame Dancer", "Deflecting Swat", "Naban, Dean of Iteration",
                                      "Render Silent", "Sensei's Divining Top", "Vanishing", "Remove Enchantments")
SEEK, SNAP = "Spellseeker", "Snapcaster Mage"
K.card(ASH, 4, "creature", "ashling"); K.card(SWAT, 3, "inst", "protect", "swat"); K.card(NAB, 2, "creature", "naban")
K.card(RSIL, 3, "inst", "counter"); K.card(TOP, 1, "art", "top"); K.card(VAN, 1, "ench", "vanish")
K.card(REM, 1, "inst", "slip")
K.card(SEEK, 3, "creature", "seeker"); K.card(SNAP, 2, "creature", "snap")
for n, p in ((ASH, 18), (NAB, 20), (TOP, 15), (VAN, 30), (SEEK, 24), (SNAP, 35), (REM, 99), (SWAT, 99), (RSIL, 99)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p
if "Harmonic Prodigy" not in K.C: K.card("Harmonic Prodigy", 2, "creature", "prodigy")
if "Guttersnipe" not in K.C: K.card("Guttersnipe", 3, "creature", "snipe")

def o_etb(s):
    """Triggers per Wizard ETB: Naban adds one, Harmonic Prodigy adds one, Roaming Throne (type Wizard) adds one (Throne added 2026-12-28)."""
    return 1 + min(1, s.bf[NAB]) + min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"])

SEEK_PICK_OLD = ["Gamble", "Reverberate", "Expressive Iteration", "Swords to Plowshares", "Counterspell",
             "Path to Exile", "Arcane Denial", "Brainstorm", "Consider", "Opt", "Wear // Tear"]
# FG fix 8: Spellseeker takes MV <= 2 only. Wear // Tear is MV 3 in the library (illegal); Crackle with Power (MV 2, X=0), Return the Favor (RR = MV 2), Enlightened Tutor (W) and Ponder (U) are legal.
SEEK_PICK_NEW = ["Gamble", "Enlightened Tutor", "Return the Favor", "Swords to Plowshares", "Counterspell",
                 "Path to Exile", "Arcane Denial", "Brainstorm", "Ponder", "Consider", "Opt"]
import os as _fgos
SEEK_PICK = SEEK_PICK_OLD if "seeker" in _fgos.environ.get("FG_OFF", "").split(",") else SEEK_PICK_NEW
def o_seek_pre(s):
    """Crackle with Power first once the Spirit board is out (it is the finisher and a legal MV-2 target)"""
    if SEEK_PICK is SEEK_PICK_NEW and s.kykar and s.creatures() >= 3 and "Crackle with Power" in s.lib and "Crackle with Power" not in s.hand: return ["Crackle with Power"]
    return []

def o_flash_pick(s):
    c = [g for g in sorted(set(s.gy)) if K.C[g][1] in K.SPELL and not (K.C[g][2] & {"crackle", "copy", "counter", "redirect"})
         and s.cost(g) <= s.avail(True) and s.wants(g)]
    return max(c, key=lambda g: K.VALUE.get(g, 1) + (60 if "xturn" in K.C[g][2] else 0), default=None)

o_ep = K.Game.enter_permanent
def o_enter(s, name):
    o_ep(s, name)
    if name == SEEK:
        for _ in range(o_etb(s)):
            want_ctr = s.kykar and not any("counter" in K.C[c][2] for c in s.hand)
            order = o_seek_pre(s) + (["Counterspell", "Arcane Denial"] if want_ctr else []) + SEEK_PICK
            pick = next((c for c in order if c in s.lib), None)
            if pick: s.lib.remove(pick); s.hand.append(pick); s.seek_n = getattr(s, "seek_n", 0) + 1; s.r.shuffle(s.lib)     # Oracle: "then shuffle"
    if name == SNAP:
        for _ in range(o_etb(s)):
            g = o_flash_pick(s)
            if not g: break
            s.gy.remove(g); s.hand.append(g)
            if s.cast(g, sac_ok=True):
                if g in s.gy: s.gy.reverse(); s.gy.remove(g); s.gy.reverse()   # flashback: exiled
                s.snap_n = getattr(s, "snap_n", 0) + 1
            else:
                s.hand.remove(g); s.gy.append(g)
            if s.result: return
    if name == TOP: s.top = True
K.Game.enter_permanent = o_enter

o_wn = K.Game.wants
def o_wants(s, name):
    if name == SNAP:
        g = o_flash_pick(s)
        return (g is not None and s.avail(True) >= 2 + s.cost(g)) or s.turn >= 9
    if name == VAN: return s.kykar
    return o_wn(s, name)
K.Game.wants = o_wants

o_oc = K.Game.on_cast
def o_on_cast(s, name, copy=False):
    o_oc(s, name, copy)
    if s.result: return
    if K.C[name][1] in K.SPELL and s.bf[ASH]:       # Ashling magecraft: loot; 2nd = 2 to each opp; 3rd = RRRR
        s.ash_t = getattr(s, "ash_t", 0) + 1
        if s.hand: s.discard_worst(); s.draw(1)
        if s.ash_t == 2: s.hurt_all(2, "ashling")
        if s.ash_t == 3: s.pool += 4
K.Game.on_cast = o_on_cast

o_ot = K.Game.our_turn
def o_turn(s):
    s.ash_t = 0
    o_ot(s)
K.Game.our_turn = o_turn

o_dr = K.Game.draw
def o_draw(s, n=1):
    o_dr(s, n)
    if s.bf[TOP] and n >= 1 and s.r.random() < .3 and s.hand:   # Top: some card selection, roughly a loot
        s.discard_worst(); o_dr(s, 1)
K.Game.draw = o_draw

o_an = K.Game.answer
def o_answer(s, kind, spell=True):
    c = o_an(s, kind, spell)
    if c: return c
    if RSIL in s.hand and s.open_mana >= 3:
        s.open_mana -= 3; s.hand.remove(RSIL); s.to_gy(RSIL); return RSIL
    if kind == "removal" and SWAT in s.hand and (s.kykar or s.open_mana >= 3):
        if not s.kykar: s.open_mana -= 3
        s.hand.remove(SWAT); s.to_gy(SWAT); return SWAT
    if kind == "removal" and s.bf[VAN] and s.kykar and s.open_mana >= 2:
        s.open_mana -= 2; return VAN
    return None
K.Game.answer = o_answer

o_wp = K.Game.wipe
def o_wipe(s):
    had = s.kykar
    r = o_wp(s)
    if had and not s.kykar and s.bf[VAN] and s.open_mana >= 2:     # Kykar phases out
        s.open_mana -= 2; s.kykar = True; s.tax -= 2
    return r
K.Game.wipe = o_wipe

# Naru Meha with Naban / Prodigy: each copy trigger happens 2-3 times
o_hc = sk_hand_copies
def o_hand_copies(s, n):
    before = s.hand.count(NARU)
    k = o_hc(s, n)
    used = before - s.hand.count(NARU)
    if used > 0:
        extra = used * (o_etb(s) - 1); s.sk_extra += extra; k += extra
        s.naru_n = getattr(s, "naru_n", 0) + used * o_etb(s)
    return k
sk_hand_copies = o_hand_copies; co_hand_copies = o_hand_copies
K.card("Hullbreaker Horror", 7, "creature", "hull"); K.PRIO["Hullbreaker Horror"] = 15; K.VALUE["Hullbreaker Horror"] = 85
K.card("Sapphire Medallion", 2, "art"); K.PRIO["Sapphire Medallion"] = 11; K.VALUE["Sapphire Medallion"] = 89
