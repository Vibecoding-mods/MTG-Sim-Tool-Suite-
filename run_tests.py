"""Runs both Kykar test files from the repo's src/ folder and prints the totals.
Usage: python run_tests.py      (exit code 0 = all tests pass; needs Python 3.12+, no packages)
The sim files open each other by bare name, so each test runs with src/ as the working directory."""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
TESTS = [("kykar_bonus_tests.py", "bonus/oracle tests"), ("kykar_audit_tests.py", "audit/interaction tests")]

bad = 0
for fn, label in TESTS:
    os.chdir(SRC)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", fn)], cwd=SRC, capture_output=True, text=True, encoding="utf8", errors="replace")
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    fails = [l for l in lines if l.startswith("FAIL")]
    print(f"{fn}  ({label}): {lines[-1] if lines else '(no output)'}   exit={r.returncode}")
    for l in fails[:20]:
        print("   ", l[:200])
    if r.returncode:
        bad += 1
        if not lines: print(r.stderr[-1500:])
# Suite tests (card library, deck loader, auto-tagger): plain-assert scripts run from the repo root with the repo on PYTHONPATH.
SUITE = [("test_library.py", "card library"), ("test_deckio.py", "deck loader"), ("test_tagger.py", "auto-tagger"), ("test_profiles.py", "opponent profiles"), ("test_events.py", "events and reports"), ("test_to_sim.py", "profile mapping")]
for fn, label in SUITE:
    env = dict(os.environ, PYTHONPATH=ROOT)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "suite", fn)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf8", errors="replace")
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    print(f"{fn}  ({label}): {lines[-1] if lines else '(no output)'}   exit={r.returncode}")
    if r.returncode:
        bad += 1
        print((r.stdout + r.stderr)[-1500:])

print("ALL PASS" if not bad else f"{bad} test file(s) FAILED")
sys.exit(1 if bad else 0)
