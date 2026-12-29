"""KYKAR UNIFIED SIM: one entry point on top of every earlier Kykar model.

Layers (each exec'd from the real source file, so there is ONE copy of every rule; fixing a rule in its file fixes it here):
  1 kykar_sim -> kykar_rooms -> kykar_b3new -> kykar_sokka   base engine, Rooms, Perch, Cathars' Crusade, Sokka, Bracket-3 rules
  2 kykar_wizsim                                            Wizard-trigger stacking (Prodigy / Throne / Veyran), first Wizard batch
  3 kykar_new                                               Wizard's Staff, Rumor Gatherer, 4 Talents, Innocence, Shark, Fiery, Balmor, Mysidian Elder,
                                                            Drogskol, Terror of the Peaks, Archangel of Thune
  4 kykar_wizsim2 (hooks only)                              Hermes, Archmage of Runes, Tellah, Deekah, Tomik, Jori En, Gandalf, Poppet Stitcher, Talrand
  5 kykar_hz (hooks only)                                   Hullbreaker Horror as an expensive card: 7/8 body, bounces the biggest board, counters their
                                                            wipe/removal on their turn. NO infinite loop counted. Off with  UNI_HORROR=0
Colour-blind: lands are generic mana. Bodies are mostly not modelled (only tokens, a few listed creatures). Noise ~ +-0.7 pts at N=5000, ~0.35 at N=20000.

Usage (python kykar_unified.py MODE N part nparts [files...]); part/nparts split the work across processes:
  eval  N p np list.txt [list2.txt ...]       win % for each DeckCheck-format list (100 lines "1 Card", commander included or not)
  cut   N p np list.txt                       every non-protected nonland card replaced by a Basic, one at a time (the weakest-slot scan)
  add   N p np list.txt slots.txt cards.txt   each card in cards.txt (+ Basic as the control) swapped into each slot in slots.txt
  cover list.txt                              which cards the sim models, which are generic, which are unknown (no run)
Add  --no-horror  to turn the Horror model off.  Output: pod<TAB>label<TAB>win%   (pods: TTS = real table pods weighted, Top100 = top-100 commanders)."""
import sys, os
from collections import Counter
UNI_STAT = Counter()
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
UARGV = [a for a in sys.argv if a != "--no-horror"]
UHORROR = "--no-horror" not in sys.argv and os.environ.get("UNI_HORROR", "1") != "0"
UMODE = UARGV[1]
if UMODE == "cover": UN, UP, UNP = 0, 0, 1
else: UN, UP, UNP = int(UARGV[2]), int(UARGV[3]), int(UARGV[4])

# ---- layers 1-3: the whole chain through kykar_new (its own CLI is switched off with mode "none") ----
sys.argv = ["x", str(max(UN, 1)), "0", "1", "none"]
exec(open("kykar_new.py", encoding="utf8").read())
UNI_BASE_FINAL = list(FINAL)

# ---- layer 4: second Wizard batch, hooks only ----
_w2 = open("kykar_wizsim2.py", encoding="utf8").read()
exec("W2 = {" + _w2.split("W2 = {", 1)[1].split("def swap(base", 1)[0])

# ---- layer 5: Hullbreaker Horror as a plain expensive card ----
if UHORROR:
    _hz = open("kykar_hz.py", encoding="utf8").read()
    exec("HZ = " + _hz.split("HZ = ", 1)[1].split("HZ_G = []", 1)[0])

# Hullbreaker Horror + Sol Ring/Skullclamp/Top infinite (kykar_b3x COMBO flag) is OFF by default: the owner says that is not how the deck wins. UNI_COMBO=1 turns it back on.
COMBO[0] = os.environ.get("UNI_COMBO", "0") == "1"
if "HBF_MODE" in globals(): HBF_MODE[0] = "full" if os.environ.get("UNI_COMBO", "0") == "1" else "none"     # kykar_hbfull: the second loop check, default "full"

# Sapphire Medallion: already handled by the kykar_b3w cost hook (loads kykar_colors.json); a second copy here double-counted it, so none is added.

# ---- layer 6: audit fixes (found by kykar_audit_tests.py) ----
# Vraska, Soul of Stone is a Gorgon WIZARD: Harmonic Prodigy / Roaming Throne make her cast trigger happen (k-1) extra times (x2 with Veyran-style doubling n/a here).
UNI_VRA = "Vraska, Soul of Stone"
uni_oc0 = K.Game.on_cast
def uni_on_cast(s, name, copy=False):
    uni_oc0(s, name, copy)
    if s.result or copy or K.C[name][1] == "creature" or not s.bf[UNI_VRA]: return
    extra = (wz_k(s) - 1) * s.bf[UNI_VRA]
    for _ in range(extra):                       # same alternate model as the single trigger: one Sculpture attacks, the next is spent as mana
        if "fg_vraska" in globals() and "vraska" not in globals().get("FG_OFF", ()): fg_vraska(s); continue      # FG fix 5 (kykar_fg.py)
        s.vr_n = getattr(s, "vr_n", 0) + 1
        if s.vr_n % 2: s.tokens(1, 1, False)
        else: s.treasure(1)
K.Game.on_cast = uni_on_cast


# Seething Song {2}{R}: adds {R}{R}{R}{R}{R}. Two old layers (kykar_ramp: +3 for any ritual, kykar_seven: +5 for Seething Song) both fired -> +8. Clamp to the Oracle +5.
uni_rs0 = K.Game.resolve
def uni_resolve(s, name, copy=False):
    p0 = s.pool
    uni_rs0(s, name, copy)
    if name == "Seething Song" and s.pool - p0 > 5: s.rit_mana = getattr(s, "rit_mana", 0) - (s.pool - p0 - 5); s.pool = p0 + 5
    if "replenish" in K.C[name][2] and not copy:   # Oracle: ALL enchantment cards in the graveyard (the old layers used a fixed list of 6-12 names)
        for g in [g for g in s.gy if K.C[g][1] == "ench" and g != name]:
            s.gy.remove(g); s.bf[g] += 1; s.enter_permanent(g)
K.Game.resolve = uni_resolve
uni_wn0 = K.Game.wants
def uni_wants(s, name):
    if "replenish" in K.C[name][2]: return uni_wn0(s, name) or sum(1 for g in s.gy if K.C[g][1] == "ench") >= 2
    return uni_wn0(s, name)
K.Game.wants = uni_wants


# Akroma's Will {3}{W} (Kykar is our commander -> BOTH modes): flying + vigilance + double strike for every creature, lifelink + indestructible + protection.
# The old layers only used it as a wipe answer. Here: before combat, if it makes the attack lethal on the weakest-life target (all creatures fly, power x2), cast it.
uni_cb0 = K.Game.combat
def uni_combat(s):
    W = "Akroma's Will"
    if W in s.hand and s.kykar and not s.result and s.avail(False) >= s.cost(W):
        tgt = s.target()
        if tgt:
            anth = (1 if s.bf["Intangible Virtue"] else 0) + (1 if s.bf["Warleader's Call"] else 0) + s.bonus
            base = s.fly[1] + s.gr[1] + (s.fly[0] + s.gr[0]) * anth + (3 if getattr(s, "kykar_ready", False) else 0)
            fb = 0 if s.goldfish else tgt.a["fb"]
            if 2 * base * (1 - fb) >= tgt.life and s.cast(W) and not s.countered:
                UNI_STAT["will finisher"] += 1
                g0, f0, b0 = s.gr[:], s.fly[:], s.bonus
                s.fly = [f0[0] + g0[0], f0[1] + g0[1]]; s.gr = [0, 0.0]
                s.fly[1] = s.fly[1] * 2 + s.fly[0] * s.bonus; s.bonus = s.bonus * 2    # double strike: base power and counters count twice
                uni_cb0(s)
                if s.result: return
                s.bonus = b0; s.fly[1] = max(s.fly[0], (s.fly[1] - s.fly[0] * b0) / 2)
                k = min(s.fly[0], g0[0])
                if k and g0[0]: p_ = g0[1] / g0[0] * k; s.fly[0] -= k; s.fly[1] -= p_; s.gr[0] += k; s.gr[1] += p_
                return
    return uni_cb0(s)
K.Game.combat = uni_combat

# ---- layer 7: protection / interaction cards and the mass-enchantment-removal event ----
# Opponents destroying all enchantments never happened in the old model, so Remove Enchantments / Replenish could not show their value.
# UNI_ENCHWIPE = chance per opponent turn (after round 3) that an opponent destroys ALL enchantments; default 0 (off). Remove Enchantments answers it (returns them to hand).
UNI_EW = float(os.environ.get("UNI_ENCHWIPE", "0"))
K.card("Cyclonic Rift", 2, "inst", "rift"); K.card("Teferi's Protection", 3, "inst", "teferi"); K.card("Swan Song", 1, "inst", "swan")
K.card("Vanishing", 1, "ench", "vanish")
if "Pyroblast" not in K.C: K.card("Pyroblast", 1, "inst", "counter")
for _n, _p in (("Cyclonic Rift", 25), ("Teferi's Protection", 30), ("Swan Song", 99), ("Vanishing", 17)):
    K.PRIO[_n] = _p; K.VALUE[_n] = 100 - _p
K.C["Pyroblast"][2].add("pyro_blue")
UNI_ANS = {   # card -> (kinds it answers, cost, chance it really stops it)
    "Swan Song": ({"wipe", "combo"}, 1, .85),                     # sorcery/instant/enchantment only
    "Pyroblast": ({"wipe", "removal", "combo"}, 1, .20),          # only blue spells: assume 1 in 5
    "Cyclonic Rift": ({"wipe", "removal", "combo"}, 2, .60),      # bounce the spell; they may recast (so not a full stop)
    "Teferi's Protection": ({"wipe", "removal"}, 3, 1.0),         # protection + phase out
}
uni_an0 = K.Game.answer
def uni_answer(s, kind, spell=True):
    r = uni_an0(s, kind, spell)
    if r: return r
    if kind in ("wipe", "removal") and s.bf["Vanishing"] and s.kykar and s.open_mana >= 2 and s.r.random() < .9:
        s.open_mana -= 2; UNI_STAT["vanishing phase-out"] += 1; return "Vanishing"        # UU: phase Kykar out (Aura stays with it)
    for c, (kinds, cost, p) in UNI_ANS.items():
        if kind in kinds and c in s.hand and s.cost(c) <= s.open_mana and (c != "Pyroblast" or kind != "wipe" or True):
            s.open_mana -= s.cost(c); s.hand.remove(c); s.to_gy(c)
            if s.r.random() < p: UNI_STAT[c + " stopped it"] += 1; return c
            UNI_STAT[c + " fizzled"] += 1; return None
    return None
K.Game.answer = uni_answer
K.C["Cyclonic Rift"][2].add("counter"); K.C["Teferi's Protection"][2].add("protect"); K.C["Swan Song"][2].add("counter")   # held for opponents' turns like other interaction

uni_wp0 = K.Game.wipe
def uni_wipe(s):
    k0, t0 = s.kykar, s.tax
    r = uni_wp0(s)
    if r is None and k0 and s.bf["Vanishing"] and s.open_mana >= 2 and s.r.random() < .9:    # Kykar phased out in response: he survives, tokens do not
        s.open_mana -= 2; s.kykar = True; s.tax = t0; UNI_STAT["vanishing saved Kykar from wipe"] += 1
    return r
K.Game.wipe = uni_wipe

uni_wn1 = K.Game.wants
def uni_wants2(s, name):
    if name == "Vanishing": return s.kykar and not s.bf["Vanishing"] and s.avail() >= 1
    if name == "Cyclonic Rift":                                   # overload {6}{U} on our turn when an opponent has a big board
        return False
    return uni_wn1(s, name)
K.Game.wants = uni_wants2

uni_cb1 = K.Game.combat
def uni_combat2(s):
    R = "Cyclonic Rift"
    if R in s.hand and s.avail(False) >= 7 and not s.result:                # overload: every nonland permanent they control returns to hand
        al = s.alive_opps()
        if al and max(o.P for o in al) >= 12:
            s.pay(7); s.hand.remove(R); s.on_cast(R); s.to_gy(R); UNI_STAT["rift overload"] += 1
            for o in al: o.P *= .1
    return uni_cb1(s)
K.Game.combat = uni_combat2

def uni_ench_wipe(s):
    ench = [n for n in list(s.bf) if s.bf[n] and K.C[n][1] == "ench"]
    if not ench: return
    UNI_STAT["enchantment wipes faced"] += 1
    RE = "Remove Enchantments"
    if RE in s.hand and s.open_mana >= s.cost(RE):
        s.open_mana -= s.cost(RE); s.hand.remove(RE); s.to_gy(RE); UNI_STAT["Remove Enchantments saved them"] += 1
        for n in ench: s.hand += [n] * s.bf[n]; s.bf[n] = 0
    else:
        for n in ench: s.gy += [n] * s.bf[n]; s.bf[n] = 0
uni_ot1 = K.Game.opp_turn
def uni_opp_turn(s, o):
    uni_ot1(s, o)
    if UNI_EW > 0 and not s.result and s.round >= 3 and s.r.random() < UNI_EW: uni_ench_wipe(s)
K.Game.opp_turn = uni_opp_turn

# ---- deck helpers ----
BASICS = ("Island", "Plains", "Mountain", "Swamp", "Forest", "Snow-Covered Island", "Snow-Covered Plains", "Snow-Covered Mountain")
def uni_read(path):
    d, cmd = [], 0
    for ln in open(path, encoding="utf8").read().splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("#", "//")): continue
        q, _, n = ln.partition(" ")
        if not q.isdigit(): raise SystemExit(f"bad line: {ln}")
        q = int(q)
        if n.startswith("Kykar"): cmd += q; continue
        d += ["Basic" if n in BASICS else n] * q
    return d
def uni_deck(path):
    d = uni_read(path)
    bad = sorted(set(n for n in d if n not in K.C))
    if bad: raise SystemExit(f"cards not in the sim (add them first): {bad}")
    if len(d) != 99: raise SystemExit(f"{path}: {len(d)} cards besides Kykar, need 99")
    return d
PODS = (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))
UNI_KEEP = set(NW_KEEP)
def uni_run(jobs):
    jj = [(p, v) for v in jobs for p in PODS]
    for i, ((pn, pool, w8), (lab, d)) in enumerate(jj):
        if i % UNP != UP: continue
        try: r = pl_run(UN, d, pool, w8)[0]
        except Exception as e: print(f"{pn}\t{lab}\tERR {type(e).__name__}: {e}", flush=True); continue
        print(f"{pn}\t{lab}\t{100*r['win']/UN:.2f}", flush=True)

if UMODE == "cover":
    d = uni_read(UARGV[2]); import collections
    names = sorted(set(d)); unk = [n for n in names if n not in K.C]
    gen = [n for n in names if n in K.C and K.C[n][1] != "land" and not K.C[n][2]]
    mod = [n for n in names if n in K.C and K.C[n][1] != "land" and K.C[n][2]]
    print(f"{len(d)} cards, {sum(1 for n in d if n in K.C and K.C[n][1]=='land')} count as lands")
    print(f"modelled with a rule ({len(mod)}): " + ", ".join(mod))
    print(f"(no tags but handled by a cost hook: Sapphire Medallion)")
    print(f"generic, no special rule ({len(gen)}): " + ", ".join(gen))
    print(f"NOT in the sim ({len(unk)}): " + ", ".join(unk))
elif UMODE == "eval":
    uni_run([(os.path.basename(f), uni_deck(f)) for f in UARGV[5:]])
elif UMODE == "cut":
    base = uni_deck(UARGV[5])
    cuts = sorted(set(n for n in base if K.C[n][1] != "land" and n not in UNI_KEEP))
    uni_run([("list", base)] + [(f"CUT {c}", swap(base, [c], ["Basic"])) for c in cuts])
elif UMODE == "add":
    base = uni_deck(UARGV[5])
    slots = [l.strip() for l in open(UARGV[6], encoding="utf8") if l.strip()]
    cards = [l.strip() for l in open(UARGV[7], encoding="utf8") if l.strip()]
    bad = [c for c in cards if c not in K.C]
    if bad: raise SystemExit(f"cards not in the sim: {bad}")
    uni_run([("list", base)] + [(f"{w} for {c}", swap(base, [c], [w])) for w in cards + ["Basic"] for c in slots])
else:
    raise SystemExit('modes: eval | cut | add | cover (see the top of kykar_unified.py)')
