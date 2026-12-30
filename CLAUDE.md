# CLAUDE.md (sim-suite)

- Treat this repo as publicly readable (visibility is the owner's call). Never print secrets (keys, tokens, passwords) in chat or files.
- Owner likes short, plain answers. Lead with the result, explain jargon in one line.
- Golden-master rule: no refactor before `golden/check_golden.py` passes; run it again after. Do not edit `golden/`.
- Tests stay at 217 (bonus tests) and 55 (audit tests). Run `python run_tests.py`.
- Sim noise is about +-0.5 points at N=5000: gaps under 1 point are noise, not evidence.
- The sim files in `src/` open each other by bare name from the working folder; keep them together. Changing any chain file changes the golden hashes: re-record only on purpose.
- Forge only runs on the owner's PC (Docker/Java + patched engine, not in this repo). Cloud sessions can run the Python sim, tests and golden check only.
- Never commit Forge source, the patched engine, logs, or `results/`.
