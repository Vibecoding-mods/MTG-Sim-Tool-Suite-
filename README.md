# Sim Suite (Kykar sim + Forge tooling)

Check the repo's visibility on GitHub before adding anything sensitive: it may be public. A Python Monte Carlo sim of the "Kykar Flow" Commander deck (four-player pods), plus the scripts that compare it with real Forge games and the golden-master files that guard it against accidental behaviour changes.

Requirements: Python 3.14 (3.12+ should work). No packages to install.

## Quick start (run from anywhere; use full paths if your shell is not in the repo)

1. Run the tests (expect `217/217 passed` and `55 passed, 0 failed`):
   `python run_tests.py`
2. Run a sim on the deck (win % for the TTS pods and the Top100 pods; N=5000 is the normal size, noise about +-0.5 points):
   `python src/kykar_bonus.py eval 5000 0 1 ../decks/kykar_flow.txt`
   (The deck path is relative to `src/` because the sim changes into `src/` when it starts.)
3. Run the golden check (expect `PASS: all 8 cases identical`):
   `python golden/check_golden.py --sims src --deck "decks/Kykar Flow.txt"`
   (`decks/Kykar Flow.txt` is an identical copy of `decks/kykar_flow.txt`; the golden baseline recorded the deck by that file name.)

## Layout

- `src/` the sim: ~60 python/json/txt files that open each other by bare name, so keep them together. Entry point `kykar_bonus.py`.
- `tests/` the two test files (run them with `run_tests.py`, which sets the working folder to `src/`).
- `golden/` golden-master baseline, checker, determinism and timing notes. Do not edit.
- `forge/` Forge tooling (node scripts, replay checker data, 15 recorded Forge games in `forge/replay/`). Needs the owner's local Forge setup.
- `decks/` deck lists. `docs/` specs and manifest. `results/` output (git-ignored).

## What runs where

- Anywhere: the Python sim, `run_tests.py`, the golden check, the replay report (`src/kykar_replay.py`, `src/kykar_replay_report.py`, which read the stored game records).
- Only on the owner's PC: everything that starts Forge (`forge/*.js`, `forge/audit/*`, `forge/replay/RecServer.java`). Forge runs in Docker/Java with a patched engine and the `mtg-tts` project, neither of which is in this repo. Point the scripts at it with the env var `MTG_TTS_DIR`.

See `docs/SIM_SUITE_SPEC.md` for the plan and `docs/PATHS_TO_CHANGE.md` for leftover hard-coded paths.
