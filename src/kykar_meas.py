"""Kykar sim with an OPT-IN measured opponent pod ("MEAS": Urza, Party Time, Riders of Rohan from data/profiles/*.json).

Same usage and output as kykar_bonus.py (it runs that file's source, patched in memory; no other src file is edited):
  python kykar_meas.py eval N part nparts "decks/Kykar Flow.txt"                 -> default pods TTS + Top100, byte-identical to kykar_bonus.py
  SIM_POD=MEAS python kykar_meas.py eval ...   (or  --pod MEAS )                 -> only the measured pod
  SIM_POD=ALL  python kykar_meas.py eval ...   (or  --pod ALL )                  -> TTS, Top100 and MEAS
Output line: pod<TAB>label<TAB>win%, the MEAS pod name carries "opponent model: measured, n=15".
The pod is always the same 3 opponents. Parameters come from suite/profiles/to_sim.py (every number listed there with its
source and ASSUMPTION flag); see docs/PROFILES.md section 5.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.dont_write_bytecode = True

# ---- choose the pod (CLI flag wins over the env var); strip the flag so the sim's positional args are unchanged ----
_mode = os.environ.get("SIM_POD", "").strip().upper()
if "--pod" in sys.argv:
    _i = sys.argv.index("--pod")
    _mode = sys.argv[_i + 1].strip().upper()
    del sys.argv[_i:_i + 2]
if _mode not in ("", "MEAS", "ALL"):
    raise SystemExit("SIM_POD / --pod must be MEAS or ALL (or unset for the default TTS + Top100 pods)")


def MEAS_SELECT(default_pods, K):
    """Called from the patched `PODS = ...` line of kykar_unified. Unset -> the default tuple, untouched."""
    if not _mode:
        return default_pods
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from suite.profiles import to_sim
    opp, note = to_sim.pool()
    for name, params in opp.items():
        K.ARCH[name] = params
    meas = (f"MEAS [opponent model: {note}]", opp, None)
    return (meas,) if _mode == "MEAS" else tuple(default_pods) + (meas,)


_path = os.path.join(HERE, "kykar_bonus.py")
_text = open(_path, encoding="utf8").read()
_subs = [
    # after the unified source is read, make its PODS line go through MEAS_SELECT
    ('src = open(os.path.join(HERE, "kykar_unified.py"), encoding="utf8").read()',
     'src = open(os.path.join(HERE, "kykar_unified.py"), encoding="utf8").read()\n'
     'assert src.count(MEAS_PODS_OLD) == 1\n'
     'src = src.replace(MEAS_PODS_OLD, "PODS = MEAS_SELECT(" + MEAS_PODS_OLD[len("PODS = "):] + ", K)")'),
    ('"BXLAB_": BXLAB_}', '"BXLAB_": BXLAB_, "MEAS_SELECT": MEAS_SELECT}'),
]
for _old, _new in _subs:
    assert _text.count(_old) == 1, "kykar_bonus.py changed: cannot patch " + _old[:40]
    _text = _text.replace(_old, _new)
_g = {"__file__": _path, "__name__": "__main__", "MEAS_SELECT": MEAS_SELECT,
      "MEAS_PODS_OLD": 'PODS = (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))'}
exec(compile(_text, _path, "exec"), _g)
