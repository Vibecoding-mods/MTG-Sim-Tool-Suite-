# Hard-coded paths still in the repo

Already made configurable or relative: `forge/*.js` and `forge/audit/forge_audit.js` (env `MTG_TTS_DIR`), `forge/audit/{quickdiff,_dump_kc,_g,_extract}.py`, `forge/replay/crosscheck.py`, `src/kykar_replay.py` (reads `../forge/replay`), `src/kykar_trace.py` (deck `../decks/kykar_flow.txt`, output `../results/decision_traces`), the two test files (use `../src`), and paths inside the three docs/specs.

Left as is on purpose (changing them alters the golden source hashes, or they are recorded data):

| File | Why it still has a `C:/Users/bruhm` path |
|---|---|
| src/blue_pod.py, kykar_b3i.py, kykar_b3l.py, kykar_b3s.py, kykar_b3t.py, kykar_wizsim.py | load the deck from `C:\Users\bruhm\Desktop\MTG\Decks\Kykar Flow.txt`, but the unified sim overrides the deck from the command line, so it does not matter for normal runs (`kykar_b3s/b3t` hold the path as a text pattern to rewrite) |
| src/kykar_captain.py, kykar_group2.py | `C:\Users\bruhm\Desktop\MTG\Kykar FLOW-lite.txt` (old deck; file not in repo) |
| src/kykar_b3new.py | one temp-file path to a deck json in an old scratch folder (not needed; not in repo) |
| golden/*.json, golden/*.txt, golden/*.md, golden/golden_master.py | golden/ is frozen; `golden_master.py` default `GM_SIMS`/`GM_DECK` can be overridden by env vars or `--sims/--deck` |

Do these in one commit together with a golden re-record (`golden_master.py record`), after the owner agrees the baseline may change.
