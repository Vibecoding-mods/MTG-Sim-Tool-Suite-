# RULE_FIX_PROGRESS: rule discrepancies 1-6 from forge/replay/RESULTS.md (item 7 verified and forced in the replay)

Status 2026-12-29d: ALL PHASES DONE. Full numbers and the remaining divergences are in `RESULTS_after_fixes.md`.

| Phase | What | Status |
|---|---|---|
| 0 | Read RESULTS.md, SCHEMA.md, forge/audit/FIX_PROGRESS.md and POLICY_FIX_PROGRESS.md (note: the two progress files live in `forge/audit/`, not in `forge/replay/`); back up to `backup_2026-12-29d/` | done |
| 1 | `kykar_rr.py` (new layer, `rr_` / `RR_` prefix, no collision found), loaded by `kykar_bonus.py` after the POL layer; `RR_OFF=draw1,pain,monarch,denial,rumor,lifelink,tal \| all` | done |
| 2 | Fix 1 draw1: `FIRST_DRAW` constant in `kykar_sim.py` (1 line), set to 1.0 by the layer | done |
| 3 | Fix 2 pain: painlands + Talismans charged per spell (fewest taps) after scanning all 93 deck names' oracle text on Scryfall | done |
| 4 | Fix 3 monarch: end-step draw, combat takeover both ways, opponent makers at p=.06 per opposing turn (from the record), replay script from the record | done (assumption flagged) |
| 5 | Fix 4 draws: Arcane Denial upkeep draw, Rumor Gatherer (Kykar entry), Humble Defector / Undercity as opponent input, Jeskai checked (no sim bug) | done |
| 6 | Fix 5 Akroma's Will lifelink | done (rule modelled and tested; the one recorded case needs creature bodies as attackers) |
| 7 | Item 6 trace of 5 cannot-afford cases: 4 harness / pilot-rule causes fixed, 1 knock-on (405) | done |
| 8 | Item 7 Stormchaser's Talent: verified from the log (Level 2 T24, Level 3 T28 in game 400), forced in the replay | done |
| 9 | Tests: "RR tests" block in `kykar_bonus_tests.py` (31 checks, each fix also run switched OFF); 217/217, audit 55/55 | done |
| 10 | Replay Test A + B re-run: 84 of 139 own turns clean (60.4%), was 71 (51.1%) | done |
| 11 | Win rate by stage, 10000 games per pod, 2 processes: baseline 30.90 / 48.53 -> 35.03 / 52.95 (+4.13 / +4.42; monarch is +3.3 / +4.2 of it and depends on the assumed opponent monarch rate) | done |

## Files
- New: `kykar_rr.py`, `forge/replay/run_rr_stages.sh`, `forge/replay/RESULTS_after_fixes.md`, this file, stage outputs `forge/replay/rr_*.txt`, backups of the first-report results `forge/replay/rp_A_before_rr.json`, `rp_B_before_rr.json`.
- Edited (originals in `backup_2026-12-29d/`): `kykar_bonus.py` (loads the layer), `kykar_sim.py` (`FIRST_DRAW`), `kykar_replay.py` (harness corrections, listed in RESULTS_after_fixes.md), `kykar_bonus_tests.py` (RR tests). `kykar_fg.py`, `kykar_pol.py`, `kykar_replay_report.py` were backed up but not changed. Deck file and mtg-tts untouched; no git.
- Old behaviour: `RR_OFF=all` gives 30.90 / 48.53 (the POL result was 30.90 / 48.54).

## Reproduce
- Test A: `python kykar_replay.py A` (raw and tuned in one run), Test B: `python kykar_replay.py B 500`.
- Stages: `sh forge/replay/run_rr_stages.sh 10000` (about 40 minutes: 16 runs, 2 processes each).
- Pain rule variants: env `RR_PAIN_MODE=min` (default) | `ai` | `pref`. Monarch rate: env `RR_MON_P` (default 0.06).
