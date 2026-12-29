"""Final v2 list + enchantment recursion / protection, in a normal meta and an enchantment-hate meta."""
import sys, statistics
sys.argv = [sys.argv[0], "0"]
exec(open("kykar_user_sim.py", encoding="utf8").read().split("N = int(sys.argv[1])")[0])
card("Replenish", 4, "sorc", "replenish")
card("Hall of Heliod's Generosity", 0, "land")
card("The Restoration of Eiganjo", 3, "ench", "eiganjo")
card("Greater Auramancy", 2, "ench", "auramancy")
for n, p in (("Replenish", 29), ("The Restoration of Eiganjo", 24), ("Greater Auramancy", 8)): K.PRIO[n] = p
K.VALUE.update({c: 100 - p for c, p in K.PRIO.items()})
ENCH = ["Arcane Bombardment", "Anointed Procession", "Impact Tremors", "Warleader's Call", "Rhystic Study",
        "Ghostly Prison", "Propaganda", "Intangible Virtue", "Tocasia's Welcome", "Mystic Remora", "Greater Auramancy",
        "The Restoration of Eiganjo"]
CHEAP = ["Impact Tremors", "Intangible Virtue", "Skullclamp", "Esper Sentinel", "Mind Stone", "Arcane Signet", "Fellwar Stone"]
w2 = K.Game.wants
def wants(s, name):
    if "replenish" in K.C[name][2]: return sum(n in s.gy for n in ENCH[:6]) >= 1
    return w2(s, name)
K.Game.wants = wants
r2 = K.Game.resolve
def resolve(s, name, copy=False):
    r2(s, name, copy)
    if "replenish" in K.C[name][2]:
        for n in [g for g in s.gy if g in ENCH and g != "Replenish"]:
            s.gy.remove(n); s.bf[n] += 1; s.enter_permanent(n); s.stats_rec += 1
K.Game.resolve = resolve
e2 = K.Game.enter_permanent
def enter(s, name):
    e2(s, name)
    if name == "The Restoration of Eiganjo":
        if "Basic" in s.lib: s.lib.remove("Basic"); s.hand.append("Basic")
        for n in CHEAP:
            if n in s.gy:
                s.gy.remove(n); s.bf[n] += 1; e2(s, n); s.stats_rec += 1
                if "mana" in str(K.C[n][2]): pass
                break
K.Game.enter_permanent = enter
es2 = K.Game.end_step
def end_step(s):
    es2(s)
    if s.result: return
    # Hall of Heliod's Generosity: {1}{W}, T: best enchantment from graveyard to top
    if s.hall_on and s.pool + s.treas >= 2:
        for n in ENCH[:6]:
            if n in s.gy: s.gy.remove(n); s.lib.append(n); s.pool = max(0, s.pool - 2); s.stats_rec += 1; break
K.Game.end_step = end_step
ot2 = K.Game.our_turn
def our_turn(s):
    ot2(s)
K.Game.our_turn = our_turn

HATE = False
REMOVE_ORDER = ["Impact Tremors", "Warleader's Call", "Arcane Bombardment", "Anointed Procession", "Rhystic Study",
                "Ghostly Prison", "Propaganda", "Intangible Virtue"]
oo = K.Game.opp_turn
def opp_turn(s, o):
    oo(s, o)
    if s.result or s.goldfish: return
    if HATE:
        # enchantment-hate meta: targeted enchantment removal, plus rare enchantment sweepers
        if s.r.random() < .12:
            for n in REMOVE_ORDER:
                if s.bf[n]:
                    if s.bf["Greater Auramancy"]: s.stats_blocked += 1; break
                    s.bf[n] = 0; s.to_gy(n); break
        if s.round >= 5 and s.r.random() < .015:
            for n in list(s.bf):
                if K.C[n][1] == "ench" and s.bf[n]: s.bf[n] = 0; s.to_gy(n)
K.Game.opp_turn = opp_turn
# Greater Auramancy also blanks the normal model's spot removal on our enchantments
orem = K.Game.removal
def removal(s):
    if s.bf["Greater Auramancy"] and not s.kykar:
        if s.answer("removal"): return
        for n in ["Veyran, Voice of Duality", "Jin-Gitaxias, Progress Tyrant", "Mondrak, Glory Dominus", "Talrand, Sky Summoner"]:
            if s.bf[n]: s.bf[n] = 0; s.to_gy(n); return
        if s.bf["Greater Auramancy"] and s.r.random() < .5: s.bf["Greater Auramancy"] = 0; s.to_gy("Greater Auramancy")
        return
    orem(s)
K.Game.removal = removal
oi = K.Game.__init__
def init(s, *a, **k):
    s.stats_rec = 0; s.stats_blocked = 0
    oi(s, *a, **k)
    s.hall_on = False
K.Game.__init__ = init
# Hall in play: track land drop of the Hall (lands are anonymous counts in this sim)
ot3 = K.Game.our_turn
def our_turn3(s):
    had = "Hall of Heliod's Generosity" in s.hand
    ot3(s)
    if had and "Hall of Heliod's Generosity" not in s.hand: s.hall_on = True
K.Game.our_turn = our_turn3

V2 = load("kykar_final_v2.txt")
VARS = [("Final v2", V2),
        ("+ Hall of Heliod's Generosity (cut a Plains)", swap(V2, ["Hall of Heliod's Generosity"], ["Basic"])),
        ("+ Replenish (cut Experimental Augury)", swap(V2, ["Replenish"], ["Experimental Augury"])),
        ("+ Restoration of Eiganjo (cut Consider)", swap(V2, ["The Restoration of Eiganjo"], ["Consider"])),
        ("+ Greater Auramancy (cut Wear // Tear)", swap(V2, ["Greater Auramancy"], ["Wear // Tear"])),
        ("+ Hall + Replenish", swap(V2, ["Hall of Heliod's Generosity", "Replenish"], ["Basic", "Experimental Augury"])),
        ("+ Hall + Replenish + Auramancy", swap(V2, ["Hall of Heliod's Generosity", "Replenish", "Greater Auramancy"],
                                                ["Basic", "Experimental Augury", "Wear // Tear"]))]
N = int(sys.argv_n) if hasattr(sys, "argv_n") else 3000
for hate in (False, True):
    HATE = hate
    print(("ENCHANTMENT-HATE META" if hate else "NORMAL META") + f", {N} games; win% random pods / popular pod / neutral targeting", flush=True)
    for label, d in VARS:
        assert len(d) == 99
        out = []
        for fair, pod in [(False, None), (False, ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]), (True, None)]:
            K.FAIR = fair; out.append(100 * K.run(N, pod=pod, deck=d)["res"]["win"] / N)
        K.FAIR = False
        print(f"  {label:46s} {out[0]:5.1f}  {out[1]:5.1f}  {out[2]:5.1f}", flush=True)
