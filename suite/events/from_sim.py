"""Sim game (recorded by src/kykar_trace.py) -> common format.

    from suite.events.from_sim import run_sim
    games = run_sim(500, pod="TTS")                 # list of games in the common format
    python -m suite.events.from_sim 5 [TTS|Top100]  # prints one JSON game per line

The sim runs in a child process with PYTHONHASHSEED=0 (kykar_trace needs that, and it changes folder and globals).
kykar_trace records decisions, not tokens or damage, so the child adds four more READ-ONLY wrappers on top of its own: Game.tokens, Game.hurt,
Game.our_turn and Game.opp_turn. They only look at the state before and after; they never use the game's random generator.
`check=True` replays every game untraced and stops if a result differs.
"""
import collections
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from suite.events.schema import SCHEMA, event      # noqa: E402

DECK = os.path.join(ROOT, "forge", "replay", "kykar_base_0929.txt")     # the list the recorded Forge games were played with
KYKAR = "Kykar, Wind's Fury"
MISSING = [
    {"field": "trigger, ability, resolve, block, damage_card, counters, attach, scry, shuffle events", "why": "the sim resolves these inside its rules code and records none of them"},
    {"field": "opponents' cards, draws, casts, tokens, hands and boards", "why": "sim opponents are abstract: a life total and a power number"},
    {"field": "source and combat flag of damage we take", "why": "an opponent's turn is one combined swing"},
    {"field": "commander damage", "why": "not modelled"},
    {"field": "attackers", "why": "only the combat damage total is known"},
    {"field": "token names", "why": "the sim keeps counts of flying and ground tokens; Treasure and other noncreature tokens are not listed"},
    {"field": "what caused a draw, and draw step or effect", "why": "the tracer does not record it"},
    {"field": "total_power", "why": "the sim adds team bonuses only during combat"},
    {"field": "which basic land", "why": "all basics are called Basic"},
    {"field": "real table seats", "why": "seat 0 is always our deck, 1-3 are the opponents in pod order; first_seat and turn order are real"},
    {"field": "instants and sorceries cast for free by Improvisation Capstone, copies and flashback", "why": "the tracer sees no cast; permanents are inferred from the battlefield"},
    {"field": "phase", "why": "not recorded"},
    {"field": "winner_seat of games we lose", "why": "the sim stops when our player dies"},
]
DROP = {
    "main": "decision snapshot, nothing happens", "main_end": "decision snapshot (cards it lists as played by layer code become inferred casts)",
    "pay0": "mana payment detail", "turn_end": "snapshot, replaced by the end-of-turn state", "end_discard": "repeats the discard events",
    "opening draws": "part of opening_hand", "failed cast": "nothing was cast", "no land": "no land was played", "empty draw": "no card was drawn",
    "board snapshot": "stored in states (the snapshot of the final turn is left out, as in Forge)",
    "selection spell": "Ponder / Opt etc.: its cards are in the draw events", "no effect": "nothing changed zones",
}
SEARCH = {"Gamble", "Enlightened Tutor", "Idyllic Tutor", "Spellseeker"}
Counter = collections.Counter


def _name(n):
    return KYKAR if n == "Kykar" else n


# ------------------------------------------------------------------ converter (parent or child, no sim needed)
class _Conv:
    def __init__(self, g):
        self.g = g
        self.ev, self.states, self.turns = [], [], []
        self.turn = self.seat_turn = 0
        self.active = None
        self.count = Counter()
        self.dropped = Counter()
        self.hand = Counter()
        self.lands = 0
        self.zones = {}

    def add(self, type_, seat, src, **kw):
        self.ev.append(event(len(self.ev), type_, self.turn, self.active, self.seat_turn, seat, src, **kw))

    def drop(self, why):
        self.dropped[why] += 1

    def out(self, card):
        if self.hand[card] > 0:
            self.hand[card] -= 1

    def cast(self, card, src, countered=False, **kw):
        if card != "Kykar":
            self.out(card)
        self.add("cast", 0, src, actor=0, card=_name(card), countered=countered, commander=card == "Kykar", **kw)

    def settle(self, st, src):
        """Compare our running hand with the recorded one; every difference becomes an event, so no card move is lost."""
        now = Counter(st["hand"])
        gone, came = (self.hand - now), (now - self.hand)
        new_lands = max(0, st["lands"] - self.lands)
        old_bf, old_gy = self.zones.get("bf", Counter()), self.zones.get("gy", Counter())
        bf, gy = Counter(st["bf"]), Counter(st["gy"])
        cast_bf = Counter(e["card"] for e in self.ev if e["turn"] == self.turn and e["type"] == "cast")
        for c in gone.elements():
            if c in st["land_names"] and new_lands > 0:
                new_lands -= 1
                self.add("land", 0, src, actor=0, inferred=True, card=c)
            elif bf[c] > old_bf[c] and not cast_bf[c]:
                self.cast(c, src, inferred=True)
            else:
                self.add("zone_move", 0, src, inferred=True, card=c, to="Graveyard" if gy[c] > old_gy[c] else None,
                         cause="not recorded by the tracer", **{"from": "Hand"})
        for c in came.elements():
            self.add("zone_move", 0, src, inferred=True, card=c, to="Hand", cause="not recorded by the tracer", **{"from": None})
        self.hand = now
        self.lands = st["lands"]
        self.zones = {"bf": bf, "gy": gy}

    def run(self):
        g = self.g
        src_ev = g["ev"]
        opened = False
        opening, mulls = [], 0
        for i, e in enumerate(src_ev):
            k = e["k"]
            mark = (len(self.ev), sum(self.dropped.values()))
            self.count[k] += 1
            if k == "x_begin":
                self.turn += 1
                self.active, self.seat_turn = e["seat"], e["seat_turn"]
                self.turns.append({"turn": self.turn, "seat": e["seat"], "seat_turn": e["seat_turn"]})
                self.add("turn_begin", e["seat"], i)
            elif k == "x_state":
                self.settle(e["me"], i)
                me = e["me"]
                players = [{"seat": 0, "life": me["life"], "lost": e["lost"], "hand_size": len(me["hand"]), "hand": me["hand"],
                            "library_size": me["lib"], "graveyard_size": len(me["gy"]), "lands": me["lands"], "creatures": me["creatures"],
                            "creature_tokens": me["tokens"], "total_power": None,
                            "permanents": ([KYKAR] if me["kykar"] else []) + me["bf"]}]
                for n, (life, alive) in enumerate(e["opps"], 1):
                    players.append({"seat": n, "life": life, "lost": not alive, "hand_size": None, "hand": None, "library_size": None,
                                    "graveyard_size": None, "lands": None, "creatures": None, "creature_tokens": None,
                                    "total_power": None, "permanents": None})
                if not e["over"]:                       # like Forge: no end-of-turn state for the turn the game ends in
                    self.states.append({"turn": self.turn, "active": self.active, "seat_turn": self.seat_turn, "players": players})
            elif k == "open":
                opened = True
                opening = e["h1"]
                self.hand = Counter(opening)
                mulls = int(e["mull"])
                if e["mull"]:
                    self.add("mulligan", 0, i)
                else:
                    self.drop("no effect")
            elif k == "draw":
                if not opened:
                    self.drop("opening draws")
                    continue
                if not e["cards"]:
                    self.drop("empty draw")
                for c in e["cards"]:
                    self.hand[c] += 1
                    self.add("draw", 0, i, card=c, cause=None, **{"from": "Library", "to": "Hand"})
            elif k == "land":
                if e["played"]:
                    self.out(e["played"])
                    self.lands += 1
                    self.add("land", 0, i, actor=0, card=e["played"])
                else:
                    self.drop("no land")
            elif k == "cast":
                if e["ok"]:
                    self.cast(e["name"], i, countered=bool(e["countered"]))
                else:
                    self.drop("failed cast")
            elif k == "main_end":
                for c in e["unlogged"]:
                    if self.hand[c] > 0:
                        self.cast(c, i, inferred=True)
                if len(self.ev) == mark[0]:
                    self.drop("main_end")
            elif k == "answer":
                if e["used"]:
                    self.cast(e["used"], i)
                self.add("interaction", 0, i, actor=self.active if self.active else None, kind=e["kind"] + " attempt",
                         result="answered" if e["used"] else "not answered", card=e["used"])
            elif k == "discard":
                self.out(e["card"])
                self.add("discard", 0, i, card=e["card"], cause=None)
            elif k == "sac":
                self.add("sacrifice", 0, i, actor=0, card="Spirit Token", amount=e["n"], token=True, cause="mana")
            elif k == "removal":
                lost = (["Kykar"] if e["kykar_before"] and not e["kykar_after"] else []) + e["lost"]
                self.add("interaction", 0, i, actor=self.active, kind="removal", result="lost " + ", ".join(map(_name, lost)) if lost else "nothing lost")
                for c in lost:
                    self.add("zone_move", 0, i, actor=self.active, card=_name(c), how="removed", cause="opponent removal",
                             **{"from": "Battlefield", "to": "Command" if c == "Kykar" else "Graveyard"})
            elif k == "wipe":
                hit = e["result"] is None
                n = e["spirits"] + e["gr"]
                self.add("interaction", 0, i, actor=self.active, kind="wipe", result="board lost" if hit else e["result"], amount=n if hit else 0)
                if hit and n:
                    self.add("zone_move", 0, i, actor=self.active, card="Creature Token", token=True, amount=n, how="wiped", cause="opponent wipe",
                             **{"from": "Battlefield", "to": "Graveyard"})
                if hit and e["kykar"]:
                    self.add("zone_move", 0, i, actor=self.active, card=KYKAR, how="wiped", cause="opponent wipe", **{"from": "Battlefield", "to": "Command"})
            elif k in ("resolve", "enter"):
                self.resolve(e, i, src_ev)
            elif k == "combat":
                self.add("attack", 0, i, actor=0, attackers=None, amount=round(sum(e["dmg"].values()), 1))
            elif k == "x_token":
                self.add("token", 0, i, actor=0, card="Flying Token" if e["fly"] else "Ground Token", amount=e["n"], power=e["power"], cause=_name(e["cause"]) if e["cause"] else None)
            elif k == "x_hurt":
                self.add("damage", e["seat"], i, actor=0, amount=e["amount"], combat=e["source"] == "combat", source=e["source"])
            elif k == "x_oppdmg":
                self.add("damage", e["seat"], i, actor=self.active, amount=e["amount"], combat=None, source=None)
            elif k == "x_life":
                self.add("life", e["seat"], i, old=e["old"], new=e["new"], cause="total of this turn")
            elif k == "opp":
                self.drop("opponent turn summary")
            elif k == "turn_begin":
                self.drop("turn start snapshot")
            elif k in DROP:
                self.drop(k)
            else:
                raise ValueError(f"unknown sim event {k!r}: add it to suite/events/from_sim.py")
            if k == "x_state" and len(self.ev) == mark[0]:
                self.drop("board snapshot")
            if (len(self.ev), sum(self.dropped.values())) == mark:       # every source event is converted or counted as left out
                raise ValueError(f"sim event {i} ({k}) was lost")
        why = dict(DROP, **{"opponent turn summary": "replaced by the damage and life events", "turn start snapshot": "repeats the turn_begin event"})
        res, cause = g["result"], g["cause"]
        return {"schema": SCHEMA, "source": "sim", "game_id": f"sim-{g['pod']}-{g['idx']}", "hero_seat": 0,
                "seats": [{"seat": 0, "deck": g["deck"], "commander": KYKAR, "opening_hand": opening, "mulligans": mulls}]
                + [{"seat": n, "deck": o, "commander": None, "opening_hand": None, "mulligans": None} for n, o in enumerate(g["podlist"], 1)],
                "first_seat": self.turns[0]["seat"] if self.turns else None,
                "winner_seat": 0 if res == "win" else None, "hero_won": res == "win", "end_cause": cause,
                "turns": self.turns, "events": self.ev, "states": self.states, "missing": list(MISSING),
                "not_converted": {w: {"count": n, "why": why[w]} for w, n in sorted(self.dropped.items())},
                "source_event_count": len(src_ev), "source_event_types": dict(self.count)}

    def resolve(self, e, i, src_ev):
        nm = e["name"]
        taken = Counter(e.get("lib_taken") or [])
        for f in src_ev[i + 1:]:                        # cards drawn while it resolved are draw events of their own
            if f["k"] == "draw":
                taken -= Counter(f["cards"])
            elif f["k"] not in ("discard", "sac", "x_token", "x_hurt"):
                break
        n0 = len(self.ev)
        if nm in SEARCH:
            if e.get("tutored_top"):
                self.add("tutor", 0, i, actor=0, card=e["tutored_top"], to="Library", cause=nm)
            for c in taken.elements():
                self.hand[c] += 1
                self.add("tutor", 0, i, actor=0, card=c, to="Hand", cause=nm)
            if nm == "Gamble":
                for c in e.get("gy_add", []):
                    self.out(c)
                    self.add("discard", 0, i, card=c, cause=nm)
        elif nm == "Improvisation Capstone":
            for c in taken.elements():
                self.add("zone_move", 0, i, card=c, to="Exile", cause=nm, action="exile_from_library", **{"from": "Library"})
            for c in e.get("bf_add", []):
                self.add("cast", 0, i, actor=0, inferred=True, card=c, countered=False, commander=False, cause=nm)
        elif nm == "Replenish" or e.get("kind") == "starfield":
            for c in (Counter(e.get("gy_rem", [])) & Counter(e.get("bf_add", []))).elements():
                self.add("zone_move", 0, i, card=c, to="Battlefield", cause=nm, action="reanimate", **{"from": "Graveyard"})
        elif nm == "Snapcaster Mage":
            for c in e.get("gy_rem", []):
                self.add("zone_move", 0, i, card=c, to=None, cause=nm, **{"from": "Graveyard"})
        else:
            self.drop("selection spell")
            return
        if len(self.ev) == n0:
            self.drop("no effect")


def convert(raw):
    return _Conv(raw).run()


# ------------------------------------------------------------------ child process: the real sim
def _install(T):
    K = T.C_.K
    G = K.Game

    def on(s):
        return s.__dict__.get("_ev") is not None

    def r1(x):
        return round(float(x), 1)

    def bodies(s):
        q = s.__dict__.get("nsf")
        return s.creatures() + ((q[0] + q[2]) if q else 0)
    o_tok, o_hurt, o_our, o_opp = G.tokens, G.hurt, G.our_turn, G.opp_turn

    def tokens(s, n, power, fly, *a, **k):
        if not on(s) or s.__dict__.get("_xt"):
            return o_tok(s, n, power, fly, *a, **k)
        s._xt = True
        b, at = bodies(s), len(s._ev)
        try:
            return o_tok(s, n, power, fly, *a, **k)
        finally:
            s._xt = False
            d = bodies(s) - b
            if d > 0:
                s._ev.insert(at, dict(k="x_token", n=int(d), power=r1(power), fly=bool(fly), cause=(s._ctx or {}).get("card")))

    def hurt(s, o, x, src, *a, **k):
        if not on(s) or s.__dict__.get("_xh"):
            return o_hurt(s, o, x, src, *a, **k)
        s._xh = True
        l0 = [p.life for p in s.opps]
        try:
            return o_hurt(s, o, x, src, *a, **k)
        finally:
            s._xh = False
            for n, p in enumerate(s.opps, 1):
                if l0[n - 1] - p.life > 1e-9:
                    s._ev.append(dict(k="x_hurt", seat=n, amount=float(l0[n - 1] - p.life), source=str(src)))

    def state(s):
        C = K.C
        bf = [n for n in sorted(s.bf) if s.bf[n] > 0 for _ in range(int(s.bf[n])) if n not in C or C[n][1] != "land"]
        cre = sum(1 for n in bf if n in C and C[n][1] == "creature")
        tok = int(bodies(s))
        s._ev.append(dict(k="x_state", over=s.result is not None, lost=s.result == "loss", opps=[[r1(o.life), bool(o.alive)] for o in s.opps],
                          me=dict(life=r1(s.life), hand=list(s.hand), lib=len(s.lib), gy=list(s.gy), lands=int(s.lands), kykar=bool(s.kykar), bf=bf,
                                  tokens=tok, creatures=tok + cre + int(bool(s.kykar)),
                                  land_names=sorted({c for c in list(s.hand) + s._lands_seen if c in C and C[c][1] == "land"}))))

    def lives(s, i0, l0, me0, seat):
        """whatever changed that no x_hurt event explains; one total per player and turn"""
        hurt_ = Counter()
        for e in s._ev[i0:]:
            if e["k"] == "x_hurt":
                hurt_[e["seat"]] += e["amount"]
        new = [s.life] + [o.life for o in s.opps]
        old = [me0] + l0
        for n in range(len(new)):
            d = new[n] - (old[n] - hurt_[n])
            if d < -0.05 and seat and n != seat:
                s._ev.append(dict(k="x_oppdmg", seat=n, amount=r1(-d)))
            elif abs(d) > 0.05:
                s._ev.append(dict(k="x_life", seat=n, old=r1(new[n] - d), new=r1(new[n])))

    def our_turn(s, *a, **k):
        if not on(s):
            return o_our(s, *a, **k)
        s._lands_seen = [c for c in T.C_.deck if K.C[c][1] == "land"]
        i0, l0, me0 = len(s._ev), [o.life for o in s.opps], s.life
        s._ev.append(dict(k="x_begin", seat=0, seat_turn=int(s.turn) + 1))
        try:
            return o_our(s, *a, **k)
        finally:
            lives(s, i0, l0, me0, 0)
            state(s)

    def opp_turn(s, o, *a, **k):
        if not on(s):
            return o_opp(s, o, *a, **k)
        s.__dict__.setdefault("_lands_seen", [c for c in T.C_.deck if K.C[c][1] == "land"])
        seat = s.opps.index(o) + 1
        s.__dict__.setdefault("_xturn", Counter())[seat] += 1
        i0, l0, me0 = len(s._ev), [p.life for p in s.opps], s.life
        s._ev.append(dict(k="x_begin", seat=seat, seat_turn=s._xturn[seat]))
        try:
            return o_opp(s, o, *a, **k)
        finally:
            lives(s, i0, l0, me0, seat)
            state(s)
    G.tokens, G.hurt, G.our_turn, G.opp_turn = tokens, hurt, our_turn, opp_turn


def _outcome(s):
    return (s.result, s.cause, s.round, s.turn, s.xturns, round(sum(s.dmg.values()), 6), len(s.hand), len(s.lib), round(float(s.life), 6))


def _child(n, pod, start, deck, check):
    import random
    out = sys.stdout
    sys.stdout = sys.stderr                                 # the sim may print; only JSON games go to the real stdout
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import kykar_trace as T
    T.init(deck)
    _install(T)
    pool, w8 = T.C_.pools[pod]                              # same game stream as kykar_trace.stream_game, walked once
    names = list(pool)
    w = [w8.get(x, 0) if w8 else 1 for x in names]
    rng = random.Random(1)
    G = T.C_.K.Game
    for idx in range(start + n):
        p = []
        while len(p) < 3:
            c = rng.choices(names, w)[0]
            if c not in p:
                p.append(c)
        seed = rng.random()
        if idx < start:
            continue
        outs = []
        for rec in ((False, True) if check else (True,)):
            G._ktr_record = rec
            try:
                s = G(p, 1.0, False, random.Random(seed), T.C_.deck)
            finally:
                G._ktr_record = False
            s.play()
            outs.append(_outcome(s))
        if check and outs[0] != outs[1]:
            raise SystemExit(f"recording changed game {pod} {idx}: {outs}")
        raw = {"pod": pod, "idx": idx, "deck": os.path.basename(deck), "podlist": p, "result": s.result, "cause": s.cause,
               "dmg": {k: float(v) for k, v in s.dmg.items()}, "final_opps": [[r, bool(o.alive)] for o in s.opps for r in (round(float(o.life), 1),)],
               "ev": [e for e in s._ev]}
        game = convert(json.loads(json.dumps(raw, default=list)))
        game["sim_damage_total"] = round(sum(raw["dmg"].values()), 4)
        out.write(json.dumps(game) + "\n")


def iter_sim(n, pod="TTS", start=0, deck=None, check=False):
    """Yield n sim games in the common format, one at a time."""
    deck = os.path.abspath(deck or DECK)
    if not os.path.isfile(deck):
        raise FileNotFoundError(deck)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("UNI_", "FG_", "POL_", "RR_", "BX_", "NW", "W2", "WZ", "HBF"))}
    env.update(PYTHONHASHSEED="0", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    with tempfile.TemporaryFile("w+", encoding="utf-8") as err:
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--child", str(n), pod, str(start), deck, str(int(check))],
                             stdout=subprocess.PIPE, stderr=err, text=True, encoding="utf-8", env=env)
        got = 0
        try:
            for line in p.stdout:
                got += 1
                yield json.loads(line)
        finally:
            p.stdout.close()
            if got < n and p.poll() is None and got:        # the caller stopped early
                p.kill()
            code = p.wait()
        if code or got != n:
            err.seek(0)
            raise RuntimeError(f"sim process ended with code {code} after {got} of {n} games:\n{err.read()[-1500:]}")


def run_sim(n, **kw):
    return list(iter_sim(n, **kw))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--child":
        _child(int(a[1]), a[2], int(a[3]), a[4], a[5] == "1")
    else:
        for g_ in iter_sim(int(a[0]) if a else 1, pod=a[1] if len(a) > 1 else "TTS"):
            print(json.dumps(g_))
