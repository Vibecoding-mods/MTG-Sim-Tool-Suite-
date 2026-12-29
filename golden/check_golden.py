"""Re-run every golden-master case and print PASS only if every number (wins, counters, output lines) is identical to golden_baseline.json.
Usage: python check_golden.py [--sims DIR] [--deck FILE]      exit code 0 = PASS.   (Sim files are only read, never modified.)"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import golden_master as gm
if __name__ == "__main__":
    a = sys.argv[1:]
    sims = a[a.index("--sims") + 1] if "--sims" in a else gm.SIMS_DEFAULT
    deck = a[a.index("--deck") + 1] if "--deck" in a else gm.DECK_DEFAULT
    sys.exit(gm.cmd_check(os.path.join(HERE, "golden_baseline.json"), os.path.abspath(sims), os.path.abspath(deck)))
