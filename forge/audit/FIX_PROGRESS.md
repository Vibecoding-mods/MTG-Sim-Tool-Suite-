# FIX_PROGRESS: how far each Forge-audit correction moved the Kykar Flow.txt win rate

10000 games per pod, `python kykar_bonus.py eval 10000 <part> 2 "Kykar Flow.txt"` (2 processes). Noise about +-0.5 points per cell.
Each fix has an id and can be switched off with `FG_OFF=id1,id2` (or `FG_OFF=all`), so every row is reproducible (`forge/audit/run_stages.sh`, results in `eval_*.txt`).

| Stage (cumulative) | TTS pod win % | Top100 pod win % | change vs previous |
|---|---|---|---|
| Baseline (sim before 2026-12-29, backup_2026-12-29) | 37.37 | 56.48 | |
| New code, every fix OFF (noise check) | 37.13 | 56.15 | -0.2 / -0.3 (noise) |
| 1a Lands enter tapped / check / fast / shock rules (tapped lands only) | 34.93 | 53.30 | -2.2 / -2.9 |
| 1b + colour availability (W/U/R pips, Kykar needs U+R+W, Counterspell UU, Crackle RR ...) | 32.70 | 50.77 | -2.2 / -2.5 |
| 2-5 Jin single copy, Starfield-animated enchantment entering, Caretaker L2/L3, Vraska tokens | 32.89 | 50.61 | +0.2 / -0.2 (noise) |
| 6-8 Rhystic per-spell, Swords/Path/Wear effects, Spellseeker list | 32.05 | 50.20 | -0.8 / -0.4 |
| Rest (9-15: Emperor 3, Approach from hand, Purphoros creature spell, Perch Birds, Return the Favor / Wear MV, Hullbreaker x Adaptation, Artist's Talent, Skullclamp, Triome cycling, Bombardment reset, Karlach attacker) | 30.44 | 48.40 | -1.6 / -1.8 |
| Total | -6.9 | -8.1 | |

Biggest movers: lands (-4.4 / -5.4 together), then the "rest" group (Artist's Talent L3 per-event bonus is positive; Skullclamp no longer drawing off pumped tokens, Karlach needing a real attacker, Approach not winning from Capstone, Emperor loyalty and Perch Birds cost points).

## Fix list (id, status, where, test in kykar_bonus_tests.py "FG tests")
1 lands/colors DONE: kykar_fg.py fg_play_land / fg_colors_ok / fg_cast (hooks play_land, colors_ok in kykar_sim.py). Painland 1 damage NOT charged (negligible at 40 life); colour check ignores which exact land paid generic mana.
2 jin DONE: kykar_wiz.py wz_cast loop disabled (Forge ActivationLimit blocks Panharmonicon). 3 starfield DONE: kykar_fg.py fg_enter + Replenish batch in fg_resolve. 4 talent DONE: fg_combat (+2 per creature for the combat), kykar_new.py nw_copy_token (L2 copies best token).
5 vraska DONE: kykar_fg.py fg_vraska, kykar_sokka.py / kykar_unified.py call it; mana only from next turn (cashed in when mana-starved). 6 rhystic DONE: kykar_sim.py rhystic() + kykar_fg.py fg_rhystic. 7 removal DONE (Swords x0.7 + life, Path x0.8, Wear//Tear x0.95; still cast at sorcery timing via wants(), no new instant-speed use). 8 seeker DONE: _b3o_new.py SEEK_PICK_NEW / o_seek_pre.
9 emperor DONE: kykar_fx.py loyalty 3. 10 approach DONE: kykar_fg.py (sv_free flag, Snapcaster flag, fg_resolve). 11 purph DONE (fg_on_cast). 12 perch DONE (prt_birds -> non-Spirit bucket). 13 Reiterate held-only (verified by test); Remove Enchantments already returns own enchantments (matches Forge); Confounding Riddle dig on a direct cast now matches Forge (libDelta -4); the held-counter use still digs at next turn start.
14 hz, artist (floor + per-event +2 + Class-alive), rtf (MV 2 library / 3 cast), clamp (survives counters/anthem, legacy end-step loop off, cap 6), triome cycling, bomb pile reset, karlach attacker: DONE.
