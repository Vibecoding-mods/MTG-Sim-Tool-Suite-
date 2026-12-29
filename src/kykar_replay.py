"""kykar_replay.py - REPLAY / HOLD-OUT conformance test of the Python Kykar sim against 15 recorded real Forge pod games
(forge/replay/game_400..414.json, schema in forge/replay/SCHEMA.md).  NEW FILE: no existing sim file is edited; everything here is rp_ / RP_.

What it does
  TEST A  forced replay : the sim gets Kykar's exact opening hand and library order (every draw / mill / exile-from-top in Forge order, other cards filler),
          is FORCED to make the same plays (land, casts incl. instant-speed casts on opponents' turns, tutor targets, discards, countered / not countered),
          and is fed the opponents as a recorded timeline (damage to us, our permanents removed, lands destroyed, Rhystic-type draws, opponent life / board power).
          After every global turn it compares the sim with Forge's end-of-turn state (life, lands, hand size, library size, creatures / tokens / token power,
          noncreature permanents).  The FIRST turn they differ is written down with the card / interaction.
  TEST B  free play     : same opening hand and draw order, the sim plays itself with its own policy against its own abstract opponents
          (random TTS pods, N sim games per recorded game).  Compared with Forge: cards used, tutor targets, Kykar landing turn, tokens, damage,
          pairs of spells cast in the same turn, loss causes.
  HOLD-OUT: for test game N the replay-layer calibration (which self-damage sources are injected as 'unmodelled input') is derived ONLY from games N-1 and N+1
          (rp_tune).  Nothing is fitted on game N.  Test A is run twice for N: raw (no calibration) and tuned (neighbour calibration).

Usage (never cd; abs path):  python kykar_replay.py A [400 401 ...]   |  B [games] [nsim]  |  static  |  report
Outputs: forge/replay/rp_A.json, rp_B.json, rp_static.json, RESULTS.md (report)
"""
import sys, os, json, random, collections, re, time, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kykar_trace as T                      # re-launches this script with PYTHONHASHSEED=0 when needed (same game = same play in every process)
ROOT = os.path.dirname(HERE)
REPLAY = os.path.join(ROOT, "forge", "replay")
RP_DECK = os.path.join(REPLAY, "kykar_base_0929.txt")        # the deck the 15 games were played with (Caretaker's Talent, NOT Sink into Stupor)
RP_GAMES = list(range(400, 415))
RP_CTX = None

def rp_init():
    global RP_CTX
    if RP_CTX is None:
        RP_CTX = T.init(RP_DECK)
        rp_install(RP_CTX.K, RP_CTX.G)
    return RP_CTX

# ---------------------------------------------------------------------------------------------- names
RP_BASICS = {"Plains", "Island", "Mountain", "Swamp", "Forest"}
def rp_nm(n):
    """Forge card name -> sim card name"""
    if n in RP_BASICS: return "Basic"
    if n == "Kykar, Wind's Fury": return "Kykar"
    if n in ("Wear", "Tear"): return "Wear // Tear"
    if n in ("Dollmaker's Shop", "Porcelain Gallery"): return "Dollmaker's Shop // Porcelain Gallery"
    return n
def rp_base(n):
    return n.split(" // ")[0].strip()
RP_PAIN = {"Battlefield Forge", "Adarkar Wastes", "Shivan Reef", "Talisman of Creativity", "Talisman of Progress"}   # 1 damage per coloured mana tapped; the sim does NOT charge it (FIX_PROGRESS.md)
RP_SHOCK_SRC = {"Hallowed Fountain", "Sacred Foundry", "Steam Vents"}
RP_SHOCK_NAMES = RP_SHOCK_SRC | {"Sink into Stupor // Soporific Springs"}
RP_OPP_DRAW = {"Rhystic Study", "Mystic Remora", "Esper Sentinel", "Humble Defector", "Undercity"}      # draws decided by an opponent paying / not paying: opponent input, not our decision

# ---------------------------------------------------------------------------------------------- Forge game
class RPF:
    """one parsed Forge record"""
    def __init__(s, n):
        s.n = n
        g = s.g = json.load(open(os.path.join(REPLAY, f"game_{n}.json"), encoding="utf8"))
        s.k = g["kykar_seat"]; s.ev = g["events"]; s.turns = g["turns"]; s.first = g["first_player_seat"]
        s.ts = {t["turn"]: t for t in g["turn_states"]}
        s.opp_seats = [x for x in range(4) if x != s.k]
        s.open = [rp_nm(c) for c in g["seats"][s.k]["opening_hand"]]
        s.won = g["winner"]["seat"] == s.k
        s.by_turn = collections.defaultdict(list)
        for i, e in enumerate(s.ev): s.by_turn[e["turn"]].append(i)
        s.own_no = {}                                     # global turn -> K's own turn number
        c = 0
        for t in s.turns:
            if t["seat"] == s.k: c += 1; s.own_no[t["turn"]] = c
        s._queue()
        s.will_ll = False                                  # RR: did any Akroma's Will resolve in lifelink mode? (Forge text log; the event record has no modal choice)
        try:
            for ln in open(os.path.join(REPLAY, f"game_{n}.forgelog.txt"), encoding="utf8"):
                if ln.startswith("STACK_RESOLVE|Akroma's Will") and "lifelink" in ln: s.will_ll = True
        except OSError: pass
        s.mon_turns = set(); s.opp_gift_draws = collections.defaultdict(int)           # own turns with a Monarch end-step draw; own-turn draws caused by opponents' permanents (Humble Defector, Undercity)
        for d in g["seats"][s.k]["draws"]:
            c_ = d.get("cause") or ""
            if c_.startswith("The Monarch") and d["turn"] in s.own_no: s.mon_turns.add(s.own_no[d["turn"]])
            if (c_.startswith("Humble Defector") or c_.startswith("Undercity")) and d["active"] == s.k: s.opp_gift_draws[d["turn"]] += 1
        s.draws_by_turn = collections.defaultdict(list)
        for d in g["seats"][s.k]["draws"]: s.draws_by_turn[d["turn"]].append((rp_nm(d["card"]), d.get("cause"), d.get("kind")))
    def _queue(s):
        """library cards leaving from the TOP, in order: draws, mills, exile-from-top.  Everything else that leaves the library (tutors) is not positional.
        A card put back on top (Brainstorm, Ponder ...: Hand>Library) is drawn again later in the record; that second draw is NOT a fresh library card, so it is skipped
        (the sim's own Brainstorm puts back its own choice)."""
        q = []; k = s.k; back = collections.Counter(); s.returns = []
        for e in s.ev:
            if e["type"] != "zone_move" or e.get("owner") != k: continue
            if e.get("from") == "Hand" and e.get("to") == "Library":
                back[e["card"]] += 1; s.returns.append((e["turn"], e["card"])); continue
            if e.get("from") != "Library": continue
            if e.get("draw") or e.get("action") in ("draw", "mill", "exile_from_library") or "Confounding Riddle" in (e.get("cause") or ""):
                if back[e["card"]] > 0: back[e["card"]] -= 1; continue
                q.append(rp_nm(e["card"]))
        s.queue = q
    def resolved_after(s, i):
        """was the spell cast at event i countered? (no matching 'resolved' before it goes Stack>Graveyard)"""
        e = s.ev[i]; cid = e.get("card_id")
        for j in range(i + 1, min(len(s.ev), i + 400)):
            f = s.ev[j]
            if f.get("card_id") != cid and f.get("card") != e["card"]: continue
            if f["type"] == "resolved" and f["card"] == e["card"]: return True
            if f["type"] == "zone_move" and f.get("from") == "Stack" and f.get("to") in ("Graveyard", "Exile") and f.get("card_id") == cid:
                return any(g2["type"] == "resolved" and g2["card"] == e["card"] for g2 in s.ev[max(i, j - 6):j + 1])
            if f["type"] == "cast" and f.get("card_id") == cid and j > i: return True
        return True
    def tutor_targets(s, i, cardname):
        """Library cards moved NON-positionally by the spell/ability cast at event i: [(card, to, cause)] and the discards it caused"""
        out = []; disc = []; e0 = s.ev[i]; dig = []; s._dig = dig
        for j in range(i + 1, min(len(s.ev), i + 60)):
            f = s.ev[j]
            if f["type"] == "cast" and f.get("kind") == "spell" and f.get("seat") == s.k and j > i + 1 and f["card"] != cardname: break
            if f["type"] == "turn_begin": break
            if f["type"] != "zone_move" or f.get("owner") != s.k: continue
            cause = f.get("cause") or ""
            if not cause.startswith(cardname) and cardname not in cause: continue
            if f.get("from") == "Library" and not f.get("draw") and f.get("action") not in ("mill", "exile_from_library") and "[Scry]" not in cause and "Rearrange" not in cause:
                if "Confounding Riddle" in cause: dig.append(rp_nm(f["card"]))
                else: out.append((rp_nm(f["card"]), f.get("to"), cause))
            elif f.get("action") == "discard": disc.append(rp_nm(f["card"]))
        return out, disc
    def own_actions(s, turn_idx_list, own):
        """forced action list for one global turn: lands, spells, abilities of K in event order"""
        acts = []; k = s.k
        for i in turn_idx_list:
            e = s.ev[i]; t = e["type"]
            if t == "land_played" and e.get("seat") == k:
                pay = False
                for j in range(i + 1, min(len(s.ev), i + 6)):
                    f = s.ev[j]
                    if f["type"] == "damage_player" and f.get("target_seat") == k and f.get("source") == e["card"] and f.get("amount") == 2: pay = True
                    # RR harness fix 2026-12-29d: Forge records the shock-land payment as a plain 'pay 2 life' LIFE event with NO damage event (games 413, 414 ...)
                    if f["type"] == "life" and f.get("seat") == k and f.get("turn") == e["turn"] and f.get("old") - f.get("new") == 2 and rp_nm(e["card"]) in RP_SHOCK_NAMES and not pay: pay = True
                    if f["type"] in ("cast", "land_played") and f.get("seat") == k: break
                for j in range(max(0, i - 4), i):                      # the payment is made BEFORE the land_played event (LIFE 32>30 at MAIN1, then LAND Steam Vents)
                    f = s.ev[j]
                    if f["type"] in ("cast", "land_played") and f.get("seat") == k: continue
                    if f["type"] == "life" and f.get("seat") == k and f.get("turn") == e["turn"] and f.get("old") - f.get("new") == 2 and rp_nm(e["card"]) in RP_SHOCK_NAMES and f.get("phase") == e.get("phase"): pay = True
                acts.append(dict(k="land", card=e["card"], sim=rp_nm(e["card"]), pay=pay, i=i, phase=e.get("phase")))
            elif t == "cast" and e.get("seat") == k:
                if e.get("kind") == "spell":
                    tg, disc = s.tutor_targets(i, e["card"])
                    free = "without paying its mana cost" in (e.get("desc") or "")
                    acts.append(dict(k="cast", card=e["card"], sim=rp_nm(e["card"]), cmc=e.get("cmc"), cmdr=bool(e.get("commander")), countered=not s.resolved_after(i), tutors=tg, discards=disc, dig=list(s._dig),
                                     free=free, i=i, phase=e.get("phase"), desc=(e.get("desc") or "")[:80]))
                elif e.get("kind") == "ability":
                    ret = None
                    for j in range(i + 1, min(len(s.ev), i + 12)):
                        f = s.ev[j]
                        if f["type"] == "zone_move" and f.get("owner") == k and f.get("from") == "Graveyard" and f.get("to") == "Hand" and e["card"] in (f.get("cause") or ""): ret = rp_nm(f["card"]); break
                    acts.append(dict(k="ability", card=e["card"], desc=(e.get("desc") or "")[:90], i=i, phase=e.get("phase"), gy_return=ret))
        return acts

# ---------------------------------------------------------------------------------------------- deterministic random / library view
class RPRandom(random.Random):
    """random.Random whose shuffles are no-ops (the Forge draw order must survive the sim's own 'then shuffle'), whose first draw-step call
    returns 0.0 on request (multiplayer: the first player draws too), whose randrange(4) (seat) can be pinned, and whose choice() can be forced."""
    def __init__(s, seed=0):
        super().__init__(seed); s.no_shuffle = True; s.first_draw = False; s.seat = None; s.q = []; s.game = None; s.skipped_first_draw_roll = 0
    def shuffle(s, x, *a):
        if not s.no_shuffle: return super().shuffle(x)
    def random(s):
        if s.first_draw and s.game is not None and s.game.turn == 1 and sys._getframe(1).f_code.co_name == "our_turn":
            s.first_draw = False; return 0.0
        return super().random()
    def randrange(s, *a, **k):
        if s.seat is not None and a == (4,): v = s.seat; s.seat = None; return v
        return super().randrange(*a, **k)
    def choice(s, seq):
        while s.q:
            c = s.q.pop(0)
            if c in seq: return c
        return super().choice(seq)

class RPLib(list):
    """library; `only` = a card name makes iteration / membership see only that card (forces the sim's tutor to take what Forge took)"""
    only = None
    def __contains__(s, x):
        if s.only is not None: return x == s.only and list.__contains__(s, x)
        return list.__contains__(s, x)
    def __iter__(s):
        if s.only is not None: return iter([s.only] if list.__contains__(s, s.only) else [])
        return list.__iter__(s)

# ---------------------------------------------------------------------------------------------- sim wrappers (logging; no effect when s._rp is None)
def rp_install(K, G):
    Game = K.Game
    if getattr(Game, "_rp_installed", False): return
    Game._rp_installed = True
    def L(s): return s.__dict__.get("_rp")
    o_cast = Game.cast
    def w_cast(s, name, sac_ok=False, x=0):
        st = L(s)
        if st is None: return o_cast(s, name, sac_ok, x)
        depth = len(st["stack"]); kyk = bool(s.kykar); st["stack"].append(name)
        try: ok = o_cast(s, name, sac_ok, x)
        finally: st["stack"].pop()
        if ok:
            st["casts"].append(dict(turn=s.turn, name=name, depth=depth, countered=bool(getattr(s, "countered", False)), kykar=kyk, typ=K.C[name][1] if name in K.C else "?"))
        return ok
    Game.cast = w_cast
    o_tok = Game.tokens
    def w_tok(s, n, power, fly):
        st = L(s)
        if st is None: return o_tok(s, n, power, fly)
        b = s.creatures() + sum(s.nsf[i] for i in (0, 2) if "nsf" in s.__dict__)
        o_tok(s, n, power, fly)
        a = s.creatures() + sum(s.nsf[i] for i in (0, 2) if "nsf" in s.__dict__)
        if a - b > 0: st["tokens"].append(dict(turn=s.turn, n=a - b, ctx=(st["stack"][-1] if st["stack"] else "-"), power=power, fly=bool(fly)))
        return None
    Game.tokens = w_tok
    o_hurt = Game.hurt
    def w_hurt(s, o, x, src):
        st = L(s)
        if st is None: return o_hurt(s, o, x, src)
        l0 = o.life if o.alive else 0
        o_hurt(s, o, x, src)
        d = l0 - (o.life if o.alive else min(0, o.life)) if x > 0 else 0
        if x > 0: st["dmg"].append(dict(turn=s.turn, x=float(x), src=src, comb=(src in ("combat", "hellrider")), ctx=(st["stack"][-1] if st["stack"] else "-")))
        return None
    Game.hurt = w_hurt
    o_draw = Game.draw
    def w_draw(s, n=1):
        st = L(s)
        if st is None: return o_draw(s, n)
        h0 = len(s.hand); r = o_draw(s, n)
        st["draws"].append(dict(turn=s.turn, n=len(s.hand) - h0, ctx=(st["stack"][-1] if st["stack"] else "-"), cards=list(s.hand[h0:])))
        return r
    Game.draw = w_draw
    o_res = Game.resolve
    TUT = {"Gamble", "Enlightened Tutor", "Idyllic Tutor", "Solve the Equation", "Mystical Tutor", "Merchant Scroll", "Replenish", "Improvisation Capstone"}
    def w_res(s, name, copy=False):
        st = L(s)
        if st is None or name not in TUT: return o_res(s, name, copy)
        lib0 = collections.Counter(s.lib); h0 = collections.Counter(s.hand)
        r = o_res(s, name, copy)
        lib1 = collections.Counter(s.lib); h1 = collections.Counter(s.hand)
        st["tutors"].append(dict(turn=s.turn, name=name, taken=sorted((lib0 - lib1).elements()), to_hand=sorted((h1 - h0).elements())))
        return r
    Game.resolve = w_res
    o_ep = Game.enter_permanent
    def w_ep(s, name):
        st = L(s)
        if st is None or name not in ("Spellseeker", "Snapcaster Mage"): return o_ep(s, name)
        lib0 = collections.Counter(s.lib); h0 = collections.Counter(s.hand)
        r = o_ep(s, name)
        st["tutors"].append(dict(turn=s.turn, name=name, taken=sorted((lib0 - collections.Counter(s.lib)).elements()), to_hand=sorted((collections.Counter(s.hand) - h0).elements())))
        return r
    Game.enter_permanent = w_ep
    o_wipe = Game.wipe
    def w_wipe(s):
        st = L(s)
        if st is None: return o_wipe(s)
        kyk = s.kykar; r = o_wipe(s)
        st["wipes"].append(dict(turn=s.turn, result=r, kykar=kyk, tokens=int(s.creatures()))); return r
    Game.wipe = w_wipe
    o_rem = Game.removal
    def w_rem(s):
        st = L(s)
        if st is None: return o_rem(s)
        kyk = s.kykar; r = o_rem(s)
        st["removals"].append(dict(turn=s.turn, kykar_hit=bool(kyk and not s.kykar))); return r
    Game.removal = w_rem

def rp_newlog():
    return dict(stack=[], casts=[], tokens=[], dmg=[], draws=[], tutors=[], wipes=[], removals=[], issues=[], snaps=[], in_step=False)

# ---------------------------------------------------------------------------------------------- building a rigged game
def rp_pod(rng, pool="TTS"):
    C = rp_init(); p, w8 = C.pools[pool]; names = list(p); w = [w8.get(x, 0) if w8 else 1 for x in names]
    pod = []
    while len(pod) < 3:
        c = rng.choices(names, w)[0]
        if c not in pod: pod.append(c)
    return pod

def rp_new_game(F, seed, pod=None, forced_seat=False):
    """a Game whose opening hand, draw order and deck are the recorded ones"""
    C = rp_init(); K = C.K
    rng = RPRandom(seed); rng.no_shuffle = False
    pod = pod or rp_pod(random.Random(seed))
    s = K.Game(pod, 1.0, False, rng, C.deck)             # __init__ draws 7 and may mulligan with the real RNG: discarded below
    rng.no_shuffle = True; rng.game = s
    deck = collections.Counter(C.deck)
    hand = list(F.open); q = list(F.queue)
    rest = deck - collections.Counter(hand) - collections.Counter(q)
    miss = (collections.Counter(hand) + collections.Counter(q)) - deck
    filler = sorted(rest.elements()); random.Random(seed ^ 0x5eed).shuffle(filler)
    lib = RPLib(filler + list(reversed(q)))
    s.hand = hand; s.lib = lib
    s.__dict__.pop("fg_lands", None)
    s._rp_missing = dict(miss)
    if forced_seat:
        pos = (F.k - F.first) % 4                          # opponent turns before Kykar's first turn
        rng.seat = (4 - pos) % 4
        rng.first_draw = True
    return s

# ---------------------------------------------------------------------------------------------- state comparison
def rp_nen(n): return rp_base(n)
def rp_sim_state(s):
    C = rp_init(); K = C.K; G = C.G
    nsf = s.__dict__.get("nsf", [0, 0.0, 0, 0.0])
    ntok = int(s.fly[0] + s.sfly[0] + s.gr[0] + s.sgr[0] + nsf[0] + nsf[2])
    anth = 0.0
    try: anth = G["nw_anth"](s)
    except Exception: anth = (1 if s.bf["Intangible Virtue"] else 0) + (1 if s.bf["Warleader's Call"] else 0) + s.bonus
    tp = s.fly[1] + s.sfly[1] + s.gr[1] + s.sgr[1] + nsf[1] + nsf[3] + ntok * anth
    cre, noncre = [], []
    for n in list(s.bf):
        c = s.bf[n]
        if not c or n not in K.C: continue
        typ = K.C[n][1]
        if typ == "creature": cre += [rp_nen(n)] * c
        elif typ in ("ench", "art", "rock", "pw"): noncre += [rp_nen(n)] * c
    if s.kykar: cre.append("Kykar"); tp += 3
    if "Purphoros" in cre: cre.remove("Purphoros"); noncre.append("Purphoros")          # a creature only with devotion >= 5 in Forge: compared as a noncreature permanent on both sides
    cre.sort(); noncre.sort()
    return dict(life=int(round(s.life)), lands=int(s.lands), hand=len(s.hand), hand_cards=sorted(rp_nen(c) for c in s.hand), lib=len(s.lib), gy=len(s.gy),
                tokens=ntok, tok_power=round(tp - (3 if s.kykar else 0), 1), creatures=sorted(cre), noncre=sorted(noncre), tax=int(s.tax), kykar=bool(s.kykar),
                unspent=int(s.pool + s.treas))
def rp_forge_state(F, turn):
    t = F.ts.get(turn)
    if not t: return None
    p = t["players"][F.k]
    toks = [c for c in p["creature_list"] if c["token"]]
    names = sorted(rp_nen(rp_nm(c["name"]) if c["name"] != "Kykar, Wind's Fury" else "Kykar") for c in p["creature_list"] if not c["token"])
    nc = sorted(rp_nen(rp_nm(x["name"])) for x in p["noncreature_permanents"] if not x["token"])
    if "Purphoros" in names: names.remove("Purphoros"); nc.append("Purphoros"); nc.sort()
    casts = (p["commanders"][0]["casts"] if p["commanders"] else 0)
    return dict(life=p["life"], lands=p["lands"], hand=p["hand_size"], hand_cards=sorted(rp_nen(rp_nm(c)) for c in p["hand"]), lib=p["library_size"], gy=p["graveyard_size"],
                tokens=p["creature_tokens"], tok_power=float(sum(c["p"] for c in toks)), creatures=names, noncre=nc, kykar_casts=casts,
                kykar=any(c["name"].startswith("Kykar") for c in p["creature_list"]),
                unspent=p["mana_sources_untapped"] + 0)

def rp_diffs(fs, ss, cum_inject):
    """list of (category, forge, sim) that differ"""
    d = []
    if ss["life"] != fs["life"]: d.append(("life", fs["life"], ss["life"]))
    if ss["lands"] != fs["lands"]: d.append(("lands", fs["lands"], ss["lands"]))
    if ss["hand"] != fs["hand"]: d.append(("hand_size", fs["hand"], ss["hand"]))
    if ss["lib"] != fs["lib"]: d.append(("library_size", fs["lib"], ss["lib"]))
    if ss["tokens"] != fs["tokens"]: d.append(("creature_tokens", fs["tokens"], ss["tokens"]))
    elif abs(ss["tok_power"] - fs["tok_power"]) > 0.6: d.append(("token_power", fs["tok_power"], ss["tok_power"]))
    if ss["creatures"] != fs["creatures"]:
        d.append(("creature_cards", fs["creatures"], ss["creatures"]))
    if ss["noncre"] != fs["noncre"]: d.append(("noncreature_permanents", fs["noncre"], ss["noncre"]))
    ex = fs["kykar_casts"] - (1 if ss["kykar"] else 0) if fs.get("kykar_casts") is not None else None
    if ex is not None and ex >= 0 and 2 * ex != ss["tax"]: d.append(("kykar_tax", 2 * ex, ss["tax"]))
    if sorted(fs["hand_cards"]) != sorted(ss["hand_cards"]): d.append(("hand_contents", sorted(set(fs["hand_cards"]) ^ set(ss["hand_cards"])) or "multiset", None))
    return d

# ---------------------------------------------------------------------------------------------- calibration from neighbours (the hold-out)
def rp_tune(N, cache):
    """calibration for test game N from games N-1 and N+1 ONLY.  The sim charges no life for damage that Kykar's own permanents deal to us (pain lands, Talismans);
    shock-land payments it does charge.  If either neighbour shows own-permanent damage (other than shock payments) the replay layer injects ALL such damage in
    game N as an 'unmodelled input'; if neither neighbour shows any, it injects none (and the divergence stays visible)."""
    src = collections.Counter(); used = []
    G_ = rp_init().G
    if "rr_on" in G_ and G_["rr_on"]("pain"):          # RR fix 'pain': the sim charges painland / Talisman damage itself, nothing is injected (and nothing is read from the neighbours)
        return dict(neighbours=[], inject_own_nonshock_damage=False, selfdmg_sources=[], counts={}, rr_pain_modelled=True)
    for m in (N - 1, N + 1):
        if m not in RP_GAMES: continue
        F = cache[m]; used.append(m)
        for e in F.ev:
            if e["type"] == "damage_player" and e.get("target_seat") == F.k and e.get("source_owner") == F.k and not e.get("combat"):
                if e["source"] in RP_SHOCK_SRC and e["amount"] == 2: continue
                src[e["source"]] += 1
    return dict(neighbours=used, inject_own_nonshock_damage=bool(src), selfdmg_sources=sorted(src), counts=dict(src))

# ---------------------------------------------------------------------------------------------- TEST A: forced replay
def rp_forced(F, cache, tuned, seed=7):
    C = rp_init(); K = C.K; G = C.G
    tune = rp_tune(F.n, cache) if tuned else dict(neighbours=[], inject_own_nonshock_damage=False, selfdmg_sources=[], counts={})
    s = rp_new_game(F, seed, pod=["Edgar Markov (vampires)"] * 3 if False else None, forced_seat=False)
    s.rng_game = True
    s.rr_mon_script = set(F.mon_turns)                     # RR 'monarch': the record says on which own turns Kykar held the monarch at its end step (ignored when RR_OFF has monarch)
    s.rr_will_mode = "ll" if F.will_ll else "fly"          # RR 'lifelink': the mode Akroma's Will resolved in
    st = s._rp = rp_newlog(); R = s.r
    k = F.k; rows = []; issues = st["issues"]
    cur = dict(turn=0, own=0)
    def issue(kind, card, detail): issues.append(dict(turn=cur["turn"], own=cur["own"], kind=kind, card=card, detail=detail))
    opps = s.opps
    seat_to_opp = {sd: opps[i] for i, sd in enumerate(F.opp_seats)}
    for o in opps: o.a = dict(K.ARCH["Krenko, Mob Boss"])
    inject = set(tune["selfdmg_sources"])
    cum_inj = [0]; draw_i = [0]
    # ---- forced methods (instance level: the layered class methods are untouched)
    state = dict(acts=[], lands=[], discards=[])
    def f_land():
        pend = [a for a in state["acts"] if a["k"] == "land" and not a.get("done")]
        if not pend: return
        a = pend[0]; a["done"] = True; nm = a["sim"]
        if nm not in s.hand:
            issue("land_not_in_sim_hand", a["card"], f"sim hand {sorted(s.hand)}");
            if nm in s.lib: s.lib.remove(nm)
            s.hand.append(nm)
        others = [c for c in s.hand if K.C[c][1] == "land" and c != nm]
        for c in others: s.hand.remove(c)
        old = G["fg_basic_type"]
        if nm == "Basic": G["fg_basic_type"] = lambda s_, missing, t={"Plains": "P", "Island": "I", "Mountain": "M"}.get(a["card"], "P"): t
        life0 = s.life; old_w = G["fg_want_now"]
        G["fg_want_now"] = lambda s_, v=a["pay"]: v           # forces the shock-land decision (pay 2 life = untapped) to Forge's
        try:
            K.Game.play_land(s)
        finally:
            G["fg_basic_type"] = old; G["fg_want_now"] = old_w; s.hand += others
        paid = life0 - s.life
        if a["pay"] and paid != 2: issue("shock_pay_mismatch", a["card"], f"Forge paid 2 life, sim paid {paid}")
        if not a["pay"] and paid: issue("shock_pay_mismatch", a["card"], f"Forge did not pay, sim paid {paid}")
        if len(s.__dict__.get("fg_lands", [])) and s.fg_lands[-1]["name"] != nm: issue("land_choice", a["card"], f"sim played {s.fg_lands[-1]['name']}")
    def cast_one(a):
        nm = a["sim"]
        if a["free"]: return
        if a["cmdr"] or nm == "Kykar":
            if s.kykar: issue("kykar_already_in_play_in_sim", nm, "Forge casts Kykar, sim thinks he is on the battlefield"); s.kykar = False
            need = s.cost("Kykar")
            ok_hand = True
        else:
            if nm not in K.C: issue("unknown_card", a["card"], "not in the sim card table"); return
            if nm not in s.hand:
                issue("card_not_in_sim_hand", a["card"], f"sim hand {sorted(rp_nen(c) for c in s.hand)}")
                if nm in s.lib: s.lib.remove(nm)
                s.hand.append(nm)
            need = s.cost(nm)
        cmc_sim = K.C[nm][0] if nm in K.C else None
        if a.get("cmc") is not None and cmc_sim is not None and nm != "Kykar" and a["cmc"] != cmc_sim and nm not in ("Wear // Tear", "Dollmaker's Shop // Porcelain Gallery", "Crackle with Power"):
            issue("mana_value_mismatch", a["card"], f"Forge cmc {a['cmc']} vs sim MV {cmc_sim}")
        # mana / colours
        freeflag = s.__dict__.get("fg_free")
        pol_off0 = G.get("POL_OFF"); G["POL_OFF"] = set(pol_off0 or ()) | {"spirit"}          # RR harness fix: the POL 'keep Spirits as blockers at low life' reserve is a pilot policy; a forced (recorded) cast must not be refused by it (402 T44 'cannot afford')
        have = s.avail(True)
        if need > have:
            issue("cannot_afford", a["card"], f"sim cost {need} > available {have} (pool {int(s.pool)}, lands {s.lands}, rocks {s.rock}, spirits {int(s.fly[0]+s.sfly[0])})")
            s.pool += need - have
        elif not s.colors_ok(nm, True):
            issue("colour_blocked", a["card"], f"colours: sim lands {[l['name'] for l in s.__dict__.get('fg_lands', [])]}")
            s.fg_free = True
        # tutor forcing
        want = None
        s.counter_check = lambda name_, v=a["countered"]: v
        R.q = list(a["discards"])
        tg = a["tutors"]
        tgt = [(rp_nm(c), to, cz) for c, to, cz in tg]
        if tgt: s.lib.only = tgt[0][0]
        h0 = collections.Counter(s.hand); l0 = collections.Counter(s.lib)
        if nm == "Akroma's Will": s.rr_will_mode = "ll" if F.will_ll else "fly"
        od = G["bx_dig4"]
        if a["dig"]:
            def fd(s_, c_, pick=a["dig"][0]):
                n_ = min(4, len(s_.lib)); top = [s_.lib.pop() for _ in range(n_)]
                if not top: return
                if pick not in top:
                    issue("dig_pick_not_in_sim_top4", a["card"], f"Forge took {pick}; sim top 4 {top}")
                    s_.lib.extend(reversed(top)); return od(s_, c_)
                top.remove(pick); s_.hand.append(pick)
                if c_ == "Confounding Riddle": s_.gy.extend(top)
                else: s_.lib[:0] = top
            G["bx_dig4"] = fd
        try:
            ok = s.cast(nm if nm != "Kykar" else "Kykar", sac_ok=True)
        except Exception as ex:
            ok = False; issue("sim_exception", a["card"], f"{type(ex).__name__}: {ex}")
        finally:
            G["bx_dig4"] = od; G["POL_OFF"] = pol_off0
            s.lib.only = None; s.fg_free = freeflag
            s.__dict__.pop("counter_check", None); R.q = []
        if not ok: issue("cast_refused", a["card"], "s.cast returned False"); return
        # did the sim take the same tutor target?
        for (c, to, cz) in tgt:
            took = (l0 - collections.Counter(s.lib))
            if to == "Library": done = bool(s.lib) and s.lib[-1] == c            # tutor-to-top (Enlightened Tutor): the card must be on top now
            else: done = c in took
            if not done:
                issue("tutor_target_not_taken", a["card"], f"Forge took {c} -> {to}; sim policy would not fetch it (forced by hand)")
                if c in s.lib:
                    s.lib.remove(c)
                    if to == "Hand": s.hand.append(c)
                    elif to == "Library": s.lib.append(c)
                    elif to == "Battlefield": pass
    def f_main():
        s.kykar_ready = s.kykar
        for a in [x for x in state["acts"] if x["k"] in ("cast", "ability")]:
            if a["k"] == "cast": cast_one(a)
            else:
                m = re.match(r"^\s*(?:Equip\s*)?((?:\{[^}]+\})+)", a["desc"])
                c = 0
                lv = re.search(r"Level (\d)", a["desc"])
                forced_tal = bool(a["card"] == "Stormchaser's Talent" and lv and "rr_on" in G and G["rr_on"]("tal"))
                if forced_tal:
                    # RR harness fix (item 7): force the level-up of Stormchaser's Talent (level 2 returns the recorded card, level 3 = an Otter per instant/sorcery)
                    s.tal = int(lv.group(1))
                    if s.tal == 2 and a.get("gy_return") and a["gy_return"] in s.gy: s.gy.remove(a["gy_return"]); s.hand.append(a["gy_return"])
                if m:
                    for t_ in re.findall(r"\{([^}]*)\}", m.group(1)):
                        c += int(t_) if t_.isdigit() else (1 if t_ in "WURGB" else 0)
                if c: s.pool = max(0, s.pool - c)
                if not forced_tal: issue("ability_not_forced", a["card"], f"{a['desc'][:60]} (mana {c} deducted by hand, effect not simulated)")
        state["acts"] = [x for x in state["acts"] if x["k"] == "land"]
    def f_combat():
        if state.get("attack"):
            old = s.goldfish; s.goldfish = True
            try: K.Game.combat(s)
            finally: s.goldfish = old
        ng = F.opp_gift_draws.get(cur["turn"], 0)                       # RR: draws caused by an opponent's permanent that we control for a turn (Humble Defector, Undercity): opponent input
        if ng and not s.result:
            got = []
            for _ in range(ng):
                if s.lib: got.append(s.lib.pop()); s.hand.append(got[-1])
            st["draws"].append(dict(turn=s.turn, n=len(got), ctx="opp gift", cards=got))        # logged like a draw so the per-turn draw sync sees it
    def f_end():
        for c in state["discards"]:
            if c in s.hand: s.hand.remove(c); s.to_gy(c)
            else: issue("discard_not_in_sim_hand", c, "Forge discarded at cleanup")
        K.Game.end_step(s)
    s.play_land = f_land; s.main_phase = f_main; s.combat = f_combat; s.end_step = f_end
    # ---- turn loop
    R.first_draw = True
    pain_cum = 0
    for t in F.turns:
        T_ = t["turn"]; cur["turn"] = T_; idxs = F.by_turn.get(T_, [])
        own = t["seat"] == k
        if own: cur["own"] = F.own_no[T_]
        if not own and hasattr(s, "rr_upkeep"): s.rr_upkeep()          # RR 'denial': Arcane Denial's draw at the beginning of the next turn's upkeep (our own turns do it inside our_turn)
        # opponents' recorded state at the START of this turn = previous turn_state
        prev = F.ts.get(T_ - 1)
        if prev:
            for sd, o in seat_to_opp.items():
                pl = prev["players"][sd]; o.life = pl["life"]; o.alive = not pl["lost"]; o.P = float(pl["total_power"])
        acts = F.own_actions(idxs, own)
        # inputs
        inp_log = []
        sim_new_draws = []
        in_events = [F.ev[i] for i in idxs]
        for e in in_events:
            ty = e["type"]
            if ty == "damage_player" and e.get("target_seat") == k:
                if e.get("source_owner") != k:
                    s.life -= e["amount"]; inp_log.append(("opp_damage", e["amount"], e["source"]))
                elif tune["inject_own_nonshock_damage"] and not e.get("combat") and not (e["source"] in RP_SHOCK_SRC and e["amount"] == 2):
                    s.life -= e["amount"]; cum_inj[0] += e["amount"]; inp_log.append(("selfdmg_injected", e["amount"], e["source"]))
            elif ty == "life" and e["seat"] == k and not own:
                i_ = F.by_turn[T_][in_events.index(e)] if False else None
        pend = 0
        for e in in_events:
            if e["type"] == "damage_player" and e.get("target_seat") == k: pend += e["amount"]
            elif e["type"] == "life" and e["seat"] == k:
                dl = e["new"] - e["old"]; resid = dl + pend; pend = 0
                if resid and not own:
                    s.life += resid; inp_log.append(("unexplained_life_change", resid, "opp turn"))
        # opponent effects on our permanents / hand / lands
        for e in in_events:
            if e["type"] != "zone_move": continue
            fr, to = e.get("from"), e.get("to"); cause = e.get("cause") or ""
            if e.get("owner") != k and e.get("controller") != k: continue
            nm = rp_nm(e["card"])
            if fr == "Battlefield" and to not in ("Battlefield", "Stack") and e.get("how") != "sacrificed":
                own_turn_sac = own and e.get("how") == "sacrificed"
                if e.get("token") or e["card"].endswith("Token"):
                    if e.get("controller") == k or e.get("owner") == k:
                        s.sac_tokens(1); inp_log.append(("token_died", e["card"], cause[:30]))
                elif nm == "Kykar":
                    if s.kykar: s.kykar = False; s.tax += 2
                    inp_log.append(("kykar_removed", cause[:40], to))
                    if to == "Graveyard" or to == "Exile": pass
                elif K.C.get(nm, (0, "?"))[1] == "land" or nm in RP_BASICS or e["card"] in RP_BASICS:
                    lands = s.__dict__.get("fg_lands", [])
                    idx = next((j for j, l in enumerate(lands) if l["name"] == nm or (nm == "Basic" and l["name"] == "Basic")), None)
                    if idx is not None: lands.pop(idx)
                    s.lands = max(0, s.lands - 1); s.pool = max(0, s.pool - 1); s.to_gy(nm) if to == "Graveyard" else None
                    inp_log.append(("land_lost", e["card"], cause[:30]))
                elif nm in K.C and s.bf[nm] > 0:
                    s.bf[nm] -= 1
                    if to == "Graveyard": s.to_gy(nm)
                    elif to == "Hand": s.hand.append(nm)
                    inp_log.append(("permanent_lost", e["card"], cause[:30]))
                else:
                    issue("input_permanent_not_in_sim", e["card"], f"Forge: {fr}->{to} cause {cause[:40]}; sim has no such permanent")
            elif fr == "Library" and to == "Battlefield" and K.C.get(nm, (0, "?"))[1] == "land":
                # basic land fetched by an opponent's effect (Field of Ruin etc.): enters tapped
                if nm in s.lib: s.lib.remove(nm)
                s.lands += 1
                untapped = "Field of Ruin" in cause           # RR harness fix: Field of Ruin puts the basic onto the battlefield UNTAPPED (Path to Exile's land is tapped); game 411 paid Path with it
                lands = s.__dict__.setdefault("fg_lands", []); lands.append({"name": nm, "cols": "W" if e["card"] == "Plains" else "U" if e["card"] == "Island" else "R", "rule": "u", "x": "", "types": {"Plains": "P", "Island": "I", "Mountain": "M"}.get(e["card"], ""), "tapped": not untapped, "turn": -1 if untapped else s.turn})
                if untapped: s.pool += 1
                inp_log.append(("land_fetched_by_opp", e["card"], cause[:30]))
            elif fr == "Hand" and to == "Graveyard" and e.get("action") == "discard" and not own:
                if nm in s.hand: s.hand.remove(nm); s.to_gy(nm); inp_log.append(("opp_discard", e["card"], cause[:30]))
                else: issue("input_discard_not_in_sim_hand", e["card"], "opponent-forced discard")
            elif fr == "Hand" and to == "Graveyard" and e.get("action") == "discard" and own and (e.get("phase") in ("CLEANUP", "END_OF_TURN")) and not (e.get("cause") or ""):
                state["discards"].append(nm)
        state["acts"] = acts
        state["attack"] = any(e["type"] == "attackers" and e.get("seat") == k and e.get("declared") for e in in_events)
        state["discards"] = state["discards"] if own else []
        # instant-speed casts on opponents' turns: run them now (our own actions on our turn are executed inside our_turn)
        if own:
            if s.result: issue("sim_ended_game", "-", f"{s.result} {s.cause}"); s.result = None
            d0 = len(s.hand); s.round += 1
            s.open_mana = 0
            try: s.our_turn()
            except Exception as ex:
                import traceback
                issue("sim_exception_turn", "-", f"{type(ex).__name__}: {ex} @ {traceback.format_exc().splitlines()[-3][:120]}")
            s.pending_x = 0; state["discards"] = []
            if s.result: issue("sim_ended_game", "-", f"{s.result} {s.cause}"); s.result = None
        else:
            for a in [x for x in acts if x["k"] in ("cast", "ability")]:
                if a["k"] == "cast": cast_one(a)
                else: issue("ability_not_forced", a["card"], a["desc"][:60])
        for o in opps:
            if o.life <= 0: o.alive = False
        fs = rp_forge_state(F, T_)
        ss = rp_sim_state(s)
        row = dict(turn=T_, seat=t["seat"], own=own, own_no=F.own_no.get(T_), sim=ss, forge=fs, inputs=inp_log, n_issues=len(issues))
        if fs is not None:
            row["diffs"] = rp_diffs(fs, ss, cum_inj[0])
        # ---- draw sync: Forge drew fn cards this global turn, the sim sn.  Strict compare above is already taken; now put the sim back in step so later turns test other things.
        fdr = F.draws_by_turn.get(T_, []); sdr = st["draws"][draw_i[0]:]
        fn = len(fdr); sn = sum(d["n"] for d in sdr)
        fcauses = collections.Counter((c or "draw step") for _, c, _ in fdr); scauses = collections.Counter((d["ctx"] if d["ctx"] != "-" else "draw step") for d in sdr for _ in range(d["n"]))
        if fn != sn or any(RP_OPP_DRAW & set(fcauses) for _ in [0]):
            if fn > sn:
                extra = fcauses - scauses
                opp_dep = sum(v for c_, v in extra.items() if any(c_.startswith(x) for x in RP_OPP_DRAW))
                if fn - sn - opp_dep > 0:
                    issue("draw_not_modelled", ",".join(f"{c_}x{v}" for c_, v in extra.items() if not any(c_.startswith(x) for x in RP_OPP_DRAW)), f"Forge drew {fn} this turn, sim {sn}")
                    if fs is not None: row["diffs"].append(("draw_count", dict(fcauses), dict(scauses)))
                for _ in range(fn - sn):
                    if s.lib: s.hand.append(s.lib.pop())
            elif sn > fn:
                issue("sim_extra_draw", ",".join(f"{c_}x{v}" for c_, v in (scauses - fcauses).items()), f"Forge drew {fn} this turn, sim {sn}")
                if fs is not None: row["diffs"].append(("draw_count", dict(fcauses), dict(scauses)))
                back = [c for d in sdr for c in d["cards"]][-(sn - fn):]
                for c in reversed(back):
                    if c in s.hand: s.hand.remove(c); s.lib.append(c)
        draw_i[0] = len(st["draws"])
        rows.append(row)
        if fs is None: break
    return dict(game=F.n, tuned=tuned, tune=tune, rows=rows, issues=issues, missing_cards=getattr(s, "_rp_missing", {}),
                log=dict(casts=st["casts"], tokens=st["tokens"], dmg=st["dmg"], draws=st["draws"], tutors=st["tutors"]))

def rp_first_div(res, own_only=True):
    """first state divergence (own-turn end) and first forced-action issue; returns dict"""
    first = None
    for r in res["rows"]:
        if own_only and not r["own"]: continue
        if r.get("diffs"):
            first = dict(turn=r["turn"], own_no=r["own_no"], diffs=r["diffs"]); break
    fi = next((i for i in res["issues"] if i["kind"] not in ("ability_not_forced",)), None)
    ok_turns = 0
    for r in res["rows"]:
        if not r["own"]: continue
        if r.get("diffs"): break
        ok_turns += 1
    return dict(first_state=first, first_issue=fi, clean_own_turns=ok_turns)

# ---------------------------------------------------------------------------------------------- Forge-side statistics
KEY_PIECES = {"Kykar", "Approach of the Second Sun", "Improvisation Capstone", "Impact Tremors", "Purphoros, God of the Forge", "Arcane Bombardment", "Cathars' Crusade", "Warleader's Call",
              "Anointed Procession", "Crackle with Power", "Burn Down the House", "Rhystic Study", "Third Path Iconoclast", "Karlach, Fury of Avernus"}
def rp_forge_stats(F):
    k = F.k; casts = collections.defaultdict(list); tut = []; toks = collections.Counter(); kyk_on = False; first_kyk = None
    nc_spells_kyk = 0; spirit_tokens = 0; countered_key = []; dmg_by_turn = collections.Counter(); wipes = []
    own_turns = {}
    for i, e in enumerate(F.ev):
        t = e["type"]
        if t == "cast" and e.get("seat") == k and e.get("kind") == "spell":
            on = F.own_no.get(e["turn"]) if F.turns[e["turn"] - 1]["seat"] == k else None
            nm = rp_nm(e["card"])
            casts[e["turn"]].append((nm, e.get("phase"), i))
            if nm == "Kykar" and first_kyk is None: first_kyk = F.own_no.get(e["turn"]) or max(0, sum(1 for x in F.turns if x["seat"] == k and x["turn"] <= e["turn"]))
            if not F.resolved_after(i) and nm in KEY_PIECES: countered_key.append((nm, e["turn"]))
        elif t == "token_created" and e.get("controller") == k:
            toks[(e["turn"], e["card"], (e.get("cause") or "")[:30])] += 1
        elif t == "damage_player" and e.get("source_owner") == k and e.get("target_seat") != k:
            dmg_by_turn[e["turn"]] += e["amount"]
        elif t == "zone_move" and e.get("owner") == k and e.get("from") == "Library" and not e.get("draw") and e.get("action") not in ("mill", "exile_from_library") and "[Scry]" not in (e.get("cause") or ""):
            tut.append((e["turn"], (e.get("cause") or "").split(" [")[0], rp_nm(e["card"]), e.get("to")))
    return dict(first_kykar_own=first_kyk, casts=casts, tutors=tut, tokens=toks, dmg=dmg_by_turn, countered_key=countered_key)

def rp_forge_loss(F):
    """why Kykar lost in this record (None when Kykar won)"""
    if F.won: return None
    k = F.k; why = []
    fk = None
    for e in F.ev:
        if e["type"] == "cast" and e.get("seat") == k and e.get("kind") == "spell" and e["card"].startswith("Kykar"): fk = F.own_no.get(e["turn"]); break
    own_ends = [t for t in F.g["turn_states"] if t["active"] == k]
    if fk is None or fk > 6: why.append("no Kykar by own turn 6" + ("" if fk is None else f" (first cast own turn {fk})"))
    st5 = next((t for t in own_ends if t["seat_turn"] == 5), None)
    if st5 and st5["players"][k]["lands"] <= 3: why.append(f"stuck on lands (own turn 5: {st5['players'][k]['lands']} lands)")
    ck = []
    for i, e in enumerate(F.ev):
        if e["type"] == "cast" and e.get("seat") == k and e.get("kind") == "spell" and not F.resolved_after(i) and rp_nm(e["card"]) in KEY_PIECES: ck.append(e["card"])
    if ck: why.append("key piece countered: " + ", ".join(ck))
    # wiped / removed
    kr = [e for e in F.ev if e["type"] == "zone_move" and e.get("owner") == k and e.get("from") == "Battlefield" and e["card"].startswith("Kykar") and e.get("how") != "sacrificed"]
    if kr: why.append("Kykar removed %d time(s): %s" % (len(kr), ", ".join(sorted(set((e.get("cause") or "?").split(" [")[0] for e in kr)))))
    per = collections.defaultdict(list)
    for e in F.ev:
        if e["type"] == "zone_move" and e.get("owner") == k and e.get("from") == "Battlefield" and e.get("how") in ("destroyed",) and (e.get("cause") or "").find("All") >= 0:
            per[(e["turn"], (e.get("cause") or "").split(" [")[0])].append(e["card"])
    for (tu, cz), l in per.items():
        if len(l) >= 1: why.append(f"wipe {cz} T{tu} killed {len(l)} of ours")
    # killed by
    el = [x for x in F.g["eliminated"] if x["seat"] == k]
    if el:
        T_ = el[0]["turn"]; lo = T_ - 8
        srcs = collections.Counter()
        for e in F.ev:
            if e["type"] == "damage_player" and e.get("target_seat") == k and lo <= e["turn"] <= T_ and e.get("source_owner") != k: srcs[(e["source"], e.get("source_owner"), "combat" if e["combat"] else "noncombat")] += e["amount"]
        why.append("killed by (last ~2 rounds, dmg): " + "; ".join(f"{a[0]}[S{a[1]},{a[2]}] {v}" for a, v in srcs.most_common(4)))
    else:
        why.append(f"Kykar alive at the end; game won by S{F.g['winner']['seat']} ({F.g['winner']['deck_id']}), final turn {F.g['final_turn']}")
    return why

# ---------------------------------------------------------------------------------------------- TEST B: free play
def rp_free(F, nsim, seed0):
    C = rp_init(); K = C.K
    out = dict(n=nsim, res=collections.Counter(), cause=collections.Counter(), kykar_turn=[], casts=collections.Counter(), pairs=collections.Counter(), tutors=collections.Counter(),
               spells_turn=collections.defaultdict(list), tokens_turn=collections.defaultdict(list), dmg_turn=collections.defaultdict(list), unspent_turn=collections.defaultdict(list),
               lands_turn=collections.defaultdict(list), tokens_per_nc=[], loss=collections.Counter(), losses=0, depth0=collections.Counter(), free_casts=collections.Counter(),
               turns_played=[], never_cast=collections.Counter(), hand_end=collections.defaultdict(list), life_turn=collections.defaultdict(list), wipes=0, countered_key=0,
               opening_cast=collections.Counter())
    for r in range(nsim):
        s = rp_new_game(F, seed0 + r, forced_seat=True)
        st = s._rp = rp_newlog()
        o_our = type(s).our_turn
        snaps = st["snaps"]
        def w_our(s_=s, st_=st, snaps_=snaps):
            r_ = o_our(s_)
            nsf = s_.__dict__.get("nsf", [0, 0.0, 0, 0.0])
            snaps_.append(dict(turn=s_.turn, life=s_.life, lands=s_.lands, tokens=int(s_.creatures() + nsf[0] + nsf[2]), hand=len(s_.hand), unspent=int(s_.pool + s_.treas), kykar=bool(s_.kykar)))
            return r_
        s.our_turn = w_our
        try: s.play()
        except Exception as ex:
            out["res"]["exception"] += 1; continue
        out["res"][s.result] += 1; out["cause"][(s.cause or "").split(":")[0] if s.cause else str(s.cause)] += 1
        kt = s.kykar_turn
        out["kykar_turn"].append(kt if kt else 99)
        by_turn = collections.defaultdict(list)
        for c in st["casts"]:
            if c["depth"] == 0 and c["typ"] != "land": by_turn[c["turn"]].append(c["name"])
            if c["name"] != "Kykar" or True: out["casts"][c["name"]] += 1
            if c["depth"] > 0: out["free_casts"][c["name"]] += 1
            else: out["depth0"][c["name"]] += 1
        for tn, names in by_turn.items():
            ns = sorted(set(names))
            for a in range(len(ns)):
                for b in range(a + 1, len(ns)): out["pairs"][(ns[a], ns[b])] += 1
        for sn in snaps:
            out["spells_turn"][sn["turn"]].append(len(by_turn.get(sn["turn"], [])))
            out["tokens_turn"][sn["turn"]].append(sn["tokens"]); out["unspent_turn"][sn["turn"]].append(sn["unspent"]); out["lands_turn"][sn["turn"]].append(sn["lands"])
            out["hand_end"][sn["turn"]].append(sn["hand"]); out["life_turn"][sn["turn"]].append(sn["life"])
        dm = collections.Counter()
        for d in st["dmg"]: dm[d["turn"]] += d["x"]
        for tn in range(1, 14): out["dmg_turn"][tn].append(dm.get(tn, 0.0))
        for t_ in st["tutors"]:
            for c in t_["to_hand"] if t_["name"] != "Enlightened Tutor" else t_["taken"]:
                out["tutors"][(t_["name"], c)] += 1
        nct = sum(1 for c in st["casts"] if c["kykar"] and c["depth"] == 0 and c["typ"] not in ("creature", "land", "?") and c["name"] != "Kykar")
        spk = sum(t_["n"] for t_ in st["tokens"] if t_["ctx"] != "-" and t_["fly"] and t_["power"] == 1)
        out["tokens_per_nc"].append((nct, spk))
        out["turns_played"].append(s.turn)
        out["wipes"] += len(st["wipes"])
        out["countered_key"] += sum(1 for c in st["casts"] if c["countered"] and c["name"] in KEY_PIECES)
        if s.result != "win":
            out["losses"] += 1
            if not kt or kt > 6: out["loss"]["no Kykar by own turn 6"] += 1
            sn5 = next((x for x in snaps if x["turn"] == 5), None)
            if sn5 and sn5["lands"] <= 3: out["loss"]["stuck on lands (own turn 5 <= 3)"] += 1
            if any(c["countered"] and c["name"] in KEY_PIECES for c in st["casts"]): out["loss"]["key piece countered"] += 1
            if st["wipes"] and any(w["result"] is None for w in st["wipes"]): out["loss"]["wiped (unanswered wipe)"] += 1
            if any(x["kykar_hit"] for x in st["removals"]): out["loss"]["Kykar spot-removed"] += 1
            out["loss"]["sim end: " + str(s.cause)] += 1
    return out

# ---------------------------------------------------------------------------------------------- static checks (rules the replay can verify without playing)
def rp_static(cache):
    C = rp_init(); K = C.K; out = {}
    # 1. first draw: does every seat draw on its first turn in the record?
    fd = []
    for n, F in cache.items():
        for t in F.turns:
            if t["seat_turn"] == 1:
                drew = any(e["type"] == "zone_move" and e.get("owner") == t["seat"] and e.get("draw") for e in F.ev if e["turn"] == t["turn"])
                fd.append((n, t["seat"], t["turn"], t["seat"] == F.first, drew))
    out["first_turn_draws"] = dict(total=len(fd), drew=sum(1 for x in fd if x[4]), first_player_total=sum(1 for x in fd if x[3]), first_player_drew=sum(1 for x in fd if x[3] and x[4]))
    # 2. mana values
    mv = collections.defaultdict(set)
    for n, F in cache.items():
        for e in F.ev:
            if e["type"] == "cast" and e.get("seat") == F.k and e.get("kind") == "spell": mv[rp_nm(e["card"])].add(e.get("cmc"))
    bad = {}
    for nm, v in mv.items():
        if nm in K.C and nm != "Kykar" and K.C[nm][0] not in v: bad[nm] = dict(forge=sorted(x for x in v if x is not None), sim=K.C[nm][0])
    out["mv_mismatch"] = bad
    out["unknown_cards"] = sorted(c for c in mv if c not in K.C)
    # 3. deck diff
    out["deck_missing_from_sim"] = {n: F._rp_missing for n, F in ()}
    return out

# ---------------------------------------------------------------------------------------------- CLI
def rp_cache(games=None):
    return {n: RPF(n) for n in (games or RP_GAMES)}

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "A"
    args = sys.argv[2:]
    cache = rp_cache()
    rp_init()
    if cmd == "A":
        games = [int(a) for a in args] or RP_GAMES
        out = {}
        for n in games:
            raw = rp_forced(cache[n], cache, False); tun = rp_forced(cache[n], cache, True)
            out[n] = dict(raw=raw, tuned=tun, first_raw=rp_first_div(raw), first_tuned=rp_first_div(tun))
            fr, ft = out[n]["first_raw"], out[n]["first_tuned"]
            print(n, "raw clean own turns", fr["clean_own_turns"], "first", (fr["first_state"] or {}).get("own_no"), [d[0] for d in (fr["first_state"] or {}).get("diffs", [])],
                  "| tuned clean", ft["clean_own_turns"], "first", (ft["first_state"] or {}).get("own_no"), [d[0] for d in (ft["first_state"] or {}).get("diffs", [])], "| issues", len(raw["issues"]), flush=True)
        json.dump(out, open(os.path.join(REPLAY, "rp_A.json" if len(games) == len(RP_GAMES) else f"rp_A_{games[0]}.json"), "w"), default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    elif cmd == "B":
        games = [int(a) for a in args[:-1]] if len(args) > 1 else RP_GAMES
        nsim = int(args[-1]) if args else 200
        out = {}
        for n in games:
            t0 = time.time(); out[n] = rp_free(cache[n], nsim, 1000 * n)
            print(n, "B done", round(time.time() - t0, 1), "s", dict(out[n]["res"]), flush=True)
        def conv(o):
            if isinstance(o, collections.Counter) or isinstance(o, collections.defaultdict) or isinstance(o, dict):
                return {("|".join(map(str, k)) if isinstance(k, tuple) else str(k)): conv(v) for k, v in o.items()}
            if isinstance(o, list): return [conv(x) for x in o]
            return o
        json.dump(conv(out), open(os.path.join(REPLAY, "rp_B.json" if len(args) <= 1 else f"rp_B_{games[0]}.json"), "w"))
    elif cmd == "static":
        json.dump(rp_static(cache), open(os.path.join(REPLAY, "rp_static.json"), "w"), indent=1)
        print(json.dumps(rp_static(cache), indent=1)[:3000])
    else:
        raise SystemExit("usage: kykar_replay.py A [games] | B [games] nsim | static | report")

if __name__ == "__main__":
    main()
