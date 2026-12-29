"""Current Kykar list vs the user's real playgroup archetypes (estimates, not measured):
Ur-Dragon (big damage), wolves (go-wide), enchantments (pillow fort), plus generic midrange, interaction, voltron."""
import sys
GP_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
exec(open("kykar_captain.py", encoding="utf8").read().split("CUR = load(")[0])

GROUP = {
    "The Ur-Dragon (big damage)": dict(g1=0.8, g2=4.5, ev=.85, fb=.45, wipe=.04, rem=.10, ctr=.03, combo=.02, ct=9, gain=0, burn=3),
    "Wolves (go-wide)":           dict(g1=1.3, g2=2.6, ev=.10, fb=.05, wipe=.01, rem=.10, ctr=.00, combo=.01, ct=10, gain=0, exp=.15),
    "Enchantress (pillow fort)":  dict(g1=0.5, g2=1.2, ev=.50, fb=.20, wipe=.05, rem=.12, ctr=.02, combo=.03, ct=10, gain=1, fort=1),
    "Midrange":                   dict(g1=1.2, g2=2.6, ev=.35, fb=.25, wipe=.04, rem=.16, ctr=.03, combo=.02, ct=9, gain=0),
    "Interaction":                dict(g1=0.8, g2=1.8, ev=.40, fb=.20, wipe=.07, rem=.22, ctr=.15, combo=.03, ct=9, gain=0),
    "Voltron":                    dict(g1=1.2, g2=2.8, ev=.80, fb=.15, wipe=.01, rem=.12, ctr=.02, combo=.00, ct=99, gain=0, volt=1),
}
K.ARCH.clear(); K.ARCH.update(GROUP)
KNOWN = ["The Ur-Dragon (big damage)", "Interaction", "Wolves (go-wide)"]   # logged pod: Ur-Dragon, Niv-Mizzet Visionary, Tovolar
KNOWN2 = ["Enchantress (pillow fort)", "Midrange", "Interaction"]   # logged pod: Sythis, Toph, Silverquill

# Pillow fort: attacking into it is taxed, so our combat damage against it is cut
GP_FORT = .4
gp_combat = K.Game.combat
def gp_combat2(s):
    t = s.target()
    if t and t.a.get("fort"):
        s.fly[1] *= GP_FORT; s.gr[1] *= GP_FORT
        try: return gp_combat(s)
        finally: s.fly[1] /= GP_FORT; s.gr[1] /= GP_FORT
    return gp_combat(s)
K.Game.combat = gp_combat2

# Voltron: most of its damage to us is commander damage; 21 from it kills
gp_opp = K.Game.opp_turn
def gp_opp2(s, o):
    before = s.life
    gp_opp(s, o)
    if o.a.get("volt") and s.result is None and s.life < before:
        s.gp_cmd = getattr(s, "gp_cmd", 0) + (before - s.life) * .85
        if s.gp_cmd >= 21: s.result, s.cause = "loss", f"commander dmg:{o.name}"
K.Game.opp_turn = gp_opp2

CUR = load(r"C:\Users\bruhm\Desktop\MTG\Kykar FLOW-lite.txt")
VARS = [("current list (Captain)", CUR)]
N = GP_N
print(f"{N} games each. Columns: win% random 3 of your 6 archetypes / win% vs Ur-Dragon+Niv+Tovolar / win% vs Sythis+Toph+Silverquill", flush=True)
for label, d in VARS:
    gp_a = K.run(N, deck=d); gp_b = K.run(N, deck=d, pod=KNOWN); gp_c = K.run(N, deck=d, pod=KNOWN2)
    print(f"\n  {label:44s} {100*gp_a['res']['win']/N:5.1f}  {100*gp_b['res']['win']/N:5.1f}  {100*gp_c['res']['win']/N:5.1f}", flush=True)
    print("    pod 2 losses: " + ", ".join(f"{k} {100*v/N:.1f}%" for k, v in gp_c["causes"].most_common() if k and k != "timeout"))
    wt = sorted(gp_b["win_turns"])
    if wt: print(f"    known pod: median win round {wt[len(wt)//2]}, timeouts {100*gp_b['res']['timeout']/N:.1f}%")
    print("    known pod losses: " + ", ".join(f"{k} {100*v/N:.1f}%" for k, v in gp_b["causes"].most_common() if k and k != "timeout"))
    print("    random pods, win% when this archetype is at the table: " +
          ", ".join(f"{o.split(' (')[0]} {100*v[1]/v[0]:.0f}" for o, v in sorted(gp_a["vs"].items()) if v[0]))
    tot = sum(gp_b["dmg"].values()) or 1
    print("    known pod damage share: " + ", ".join(f"{k} {100*v/tot:.0f}%" for k, v in gp_b["dmg"].most_common(6)))
