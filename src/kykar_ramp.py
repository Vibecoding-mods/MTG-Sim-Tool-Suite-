"""Kykar v5 + ramp / treasure / draw engines (built on kykar_engine.py's hooks)."""
import sys
_src = open("kykar_engine.py", encoding="utf8").read()
_head, _tail = _src.split("V5 = load(")
exec(_head)
BI = "Birgi, God of Storytelling // Harnfel, Horn of Bounty"
card(BI, 3, "creature", "birgi")
card("Whirlwind of Thought", 4, "ench", "whirl")
card("Seasoned Pyromancer", 3, "creature", "seasoned")
card("Unexpected Windfall", 4, "inst", "windfall")
card("Seize the Spoils", 3, "sorc", "spoils")
card("Pyretic Ritual", 2, "inst", "ritual"); card("Desperate Ritual", 2, "inst", "ritual")
card("Talisman of Conviction", 2, "rock", "mana1"); card("Boros Signet", 2, "rock", "mana1"); card("Thought Vessel", 2, "rock", "mana1")
for n, p in ((BI, 6), ("Whirlwind of Thought", 7), ("Seasoned Pyromancer", 20), ("Unexpected Windfall", 40), ("Seize the Spoils", 41),
             ("Pyretic Ritual", 8), ("Desperate Ritual", 8), ("Talisman of Conviction", 2), ("Boros Signet", 3), ("Thought Vessel", 2)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p
rp_cast = K.Game.on_cast
def rp_on_cast(s, name, copy=False):
    rp_cast(s, name, copy)
    if s.result or copy: return
    if s.bf[BI]: s.pool += 1
    if C[name][1] != "creature" and s.bf["Whirlwind of Thought"]: s.draw(1)
K.Game.on_cast = rp_on_cast
rp_res = K.Game.resolve
def rp_resolve(s, name, copy=False):
    rp_res(s, name, copy)
    t = C[name][2]
    if "ritual" in t: s.pool += 3
    if "windfall" in t: s.discard_worst(); s.draw(2); s.treasure(2)
    if "spoils" in t: s.discard_worst(); s.draw(2); s.treasure(1)
K.Game.resolve = rp_resolve
rp_ent = K.Game.enter_permanent
def rp_enter(s, name):
    rp_ent(s, name)
    if name == "Seasoned Pyromancer":
        nl = 0
        for _ in range(2):
            if not s.hand: break
            before = set(s.hand); h0 = list(s.hand); s.discard_worst()
            gone = s.gy[-1]
            if C[gone][1] != "land": nl += 1
        s.draw(2)
        if nl: s.tokens(nl, 1, False)
K.Game.enter_permanent = rp_enter
V5 = load("kykar_final_v5.txt")
C4 = ["Consider", "Arcane Denial", "Deflecting Palm", "Experimental Augury"]; C6 = C4 + ["Reflect Damage", "Brainstorm"]
VARS = [("v5 (current)", V5)] + [(f"+ {n.split(' //')[0]} (cut Consider)", swap(V5, [n], ["Consider"])) for n in
        (BI, "Whirlwind of Thought", "Kindred Discovery", "Seasoned Pyromancer", "Unexpected Windfall", "Seize the Spoils", "Pyretic Ritual", "Talisman of Conviction")] + [
  ("R1 rocks: 2 Talismans+Boros Signet+Thought Vessel", swap(V5, ["Talisman of Creativity", "Talisman of Conviction", "Boros Signet", "Thought Vessel"], C4)),
  ("R2 rituals: Birgi+Pyretic+Desperate+Windfall", swap(V5, [BI, "Pyretic Ritual", "Desperate Ritual", "Unexpected Windfall"], C4)),
  ("R3 draw: Whirlwind+Kindred+Seasoned Pyro+Windfall", swap(V5, ["Whirlwind of Thought", "Kindred Discovery", "Seasoned Pyromancer", "Unexpected Windfall"], C4)),
  ("R4 mix: Birgi+Whirlwind+Talisman+Seasoned Pyro", swap(V5, [BI, "Whirlwind of Thought", "Talisman of Creativity", "Seasoned Pyromancer"], C4)),
  ("R5: R4 + Opt + Ponder (cut 6)", swap(V5, [BI, "Whirlwind of Thought", "Talisman of Creativity", "Seasoned Pyromancer", "Opt", "Ponder"], C6)),
  ("control: Opt/Ponder/Preordain/Talisman", swap(V5, ["Opt", "Ponder", "Preordain", "Talisman of Creativity"], C4))]
WHICH = "x"
exec("import statistics\n" + _tail.split("N = ARGN", 1)[1].join(["N = ARGN", ""]) if False else "N = ARGN" + _tail.split("N = ARGN", 1)[1])
