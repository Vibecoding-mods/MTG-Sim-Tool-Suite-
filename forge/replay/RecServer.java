package forge.harness.host;

import com.google.common.collect.Multimap;
import com.google.common.eventbus.Subscribe;
import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import forge.game.Game;
import forge.game.GameEntityView;
import forge.game.GameLogEntry;
import forge.game.GameStage;
import forge.game.card.Card;
import forge.game.card.CardView;
import forge.game.event.*;
import forge.game.phase.PhaseType;
import forge.game.player.Player;
import forge.game.player.PlayerView;
import forge.game.spellability.SpellAbility;
import forge.game.zone.CostPaymentStack;
import forge.game.zone.MagicStack;
import forge.game.zone.ZoneType;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Recorder server: same stdin/stdout protocol as HeadlessGameServer (start/snapshot/over/error/quit) plus
 * "recdump <path>", which writes everything the live GameEvent bus saw to <path> as JSON.
 * A watcher thread subscribes to the game's event bus as soon as the session exists (before the game thread
 * gets far); the opening hands are read from the zones at the first TurnBegan, so they do not depend on winning that race.
 */
public final class RecServer {
    private RecServer() {}

    static final Gson GSON = new Gson();
    static volatile Recorder rec;
    static final AtomicBoolean attached = new AtomicBoolean(false);

    static Game gameOf(final ManaBrewEngineAdapter adapter) throws Exception {
        final java.lang.reflect.Field f = ManaBrewEngineAdapter.class.getDeclaredField("sessions");
        f.setAccessible(true);
        @SuppressWarnings("unchecked")
        final Map<String, ManaBrewInteractiveSession> m = (Map<String, ManaBrewInteractiveSession>) f.get(adapter);
        for (final ManaBrewInteractiveSession s : m.values()) {
            return s.getGame();
        }
        return null;
    }

    static void attach(final Game g) {
        if (g != null && attached.compareAndSet(false, true)) {
            rec = new Recorder(g);
            g.subscribeToEvents(rec);
        }
    }

    public static void main(final String[] args) throws Exception {
        final PrintStream out = new PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, StandardCharsets.UTF_8);
        System.setOut(new PrintStream(System.err, true, StandardCharsets.UTF_8));
        final ManaBrewEngineAdapter adapter = new ManaBrewEngineAdapter();
        adapter.initialize(args.length > 0 ? args[0] : "forge/forge-gui/");
        final BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String session = null;
        out.println(reply("ready", ""));
        String line;
        while ((line = in.readLine()) != null) {
            final int space = line.indexOf(' ');
            final String cmd = space < 0 ? line : line.substring(0, space);
            final String rest = space < 0 ? "" : line.substring(space + 1);
            try {
                switch (cmd) {
                    case "start": {
                        final Thread watcher = new Thread(() -> {
                            final long end = System.currentTimeMillis() + 120000;
                            while (!attached.get() && System.currentTimeMillis() < end) {
                                try {
                                    final Game g = gameOf(adapter);
                                    if (g != null) { attach(g); break; }
                                } catch (final Throwable ignored) { }
                                Thread.onSpinWait();
                            }
                        }, "rec-watcher");
                        watcher.setDaemon(true);
                        watcher.start();
                        final JsonObject handle = JsonParser.parseString(adapter.startGameJson(rest)).getAsJsonObject();
                        session = handle.get("sessionId").getAsString();
                        attach(gameOf(adapter)); // no-op if the watcher already did it
                        out.println(reply("ok", handle.toString()));
                        break;
                    }
                    case "prompt": out.println(reply("ok", adapter.getPrompt(session, 0))); break;
                    case "snapshot": out.println(reply("ok", adapter.getSnapshot(session, Integer.parseInt(rest.trim())))); break;
                    case "submit": out.println(reply("ok", adapter.submitAction(session, rest))); break;
                    case "over": out.println(reply("ok", adapter.getGameOver(session))); break;
                    case "revision": out.println(reply("ok", adapter.getStateRevision(session))); break;
                    case "error": out.println(reply("ok", adapter.getEngineError(session))); break;
                    case "recdump": {
                        final Recorder r = rec;
                        if (r == null) { out.println(reply("error", "no recorder")); break; }
                        Files.writeString(Paths.get(rest.trim()), GSON.toJson(r.result()), StandardCharsets.UTF_8);
                        out.println(reply("ok", "written " + r.events.size() + " events"));
                        break;
                    }
                    case "end":
                        if (session != null) adapter.endGame(session);
                        session = null;
                        out.println(reply("ok", ""));
                        break;
                    case "quit": out.println(reply("ok", "")); System.exit(0); break;
                    default: out.println(reply("error", "unknown command " + cmd));
                }
            } catch (final Throwable error) {
                final java.io.StringWriter trace = new java.io.StringWriter();
                error.printStackTrace(new java.io.PrintWriter(trace));
                out.println(reply("error", trace.toString()));
                if (error instanceof VirtualMachineError) { out.flush(); System.exit(3); }
            }
        }
        System.exit(0);
    }

    static String reply(final String status, final String value) {
        final JsonObject r = new JsonObject();
        r.addProperty("status", status);
        r.addProperty("value", value == null ? "" : value);
        return r.toString();
    }

    // ---------------------------------------------------------------------------------------------------------

    public static final class Recorder {
        final Game game;
        final List<JsonObject> events = new ArrayList<>();
        final List<JsonObject> turnStates = new ArrayList<>();
        final List<String> errors = new ArrayList<>();
        final JsonObject opening = new JsonObject();
        final int[] seatTurns = new int[4];
        final Set<Integer> sacrificed = new HashSet<>();
        final List<Object[]> maybeDrawn = new ArrayList<>(); // {JsonObject event, Integer cardId}
        final List<Object[]> maybeMilled = new ArrayList<>();
        int curTurn = 0, curActive = -1;
        boolean openingDone = false;
        String winner = null; int lastTurn = -1; List<String> outcome = null;
        int mulligans[] = new int[4];
        int eventsSeenBeforeTurn1 = 0;

        Recorder(final Game g) { this.game = g; }

        static int seatName(final String n) {
            if (n == null) return -1;
            if (n.length() == 2 && n.charAt(0) == 'S' && Character.isDigit(n.charAt(1))) return n.charAt(1) - '0';
            return -1;
        }
        static int seat(final Player p) { return p == null ? -1 : seatName(p.getName()); }
        static int seat(final PlayerView p) { return p == null ? -1 : seatName(p.getName()); }

        Card card(final CardView v) { return v == null ? null : game.findById(v.getId()); }
        String cname(final CardView v) {
            final Card c = card(v);
            if (c != null) return c.getName();
            return v == null ? null : v.getName();
        }

        JsonObject base(final String type) {
            final JsonObject o = new JsonObject();
            o.addProperty("i", events.size());
            o.addProperty("type", type);
            o.addProperty("turn", curTurn);
            o.addProperty("active", curActive);
            o.addProperty("seat_turn", curActive >= 0 ? seatTurns[curActive] : 0);
            try { final PhaseType ph = game.getPhaseHandler().getPhase(); o.addProperty("phase", ph == null ? null : ph.name()); } catch (final Throwable t) { }
            return o;
        }
        JsonObject add(final JsonObject o) {
            // engine-card-<n> id as used by the stock snapshot/event log, so records can be cross-checked against it
            events.add(o); return o;
        }

        // engine-card-<n> ids are only assigned when the stock snapshot is first built, so they are filled in at dump time (after the final snapshot)
        void fillEngineIds() {
            for (final JsonObject o : events) {
                for (final String k : new String[] { "card_id", "source_id", "target_id" }) {
                    if (o.has(k)) {
                        try { final Integer pid = forge.harness.common.ParityCardMap.knownParityId(o.get(k).getAsInt()); if (pid != null) o.addProperty(k.replace("_id", "_engine_id"), "engine-card-" + pid); } catch (final Throwable t) { }
                    }
                }
            }
        }

        void settle() {
            for (final Object[] d : maybeDrawn) {
                final Card c = game.findById((Integer) d[1]);
                ((JsonObject) d[0]).addProperty("draw", c != null && c.getDrawnThisTurn());
            }
            maybeDrawn.clear();
            for (final Object[] d : maybeMilled) {
                final Card c = game.findById((Integer) d[1]);
                if (c != null && c.wasMilled()) ((JsonObject) d[0]).addProperty("how", "mill");
            }
            maybeMilled.clear();
        }

        String causeOf() {
            try {
                if (game.getReplacementHandler().isReplacing()) return "replacement";
                final CostPaymentStack.Entry paying = game.costPaymentStack.peek();
                if (paying != null) {
                    final SpellAbility a = paying.payment().getAbility();
                    return "cost of " + (a.getHostCard() == null ? "?" : a.getHostCard().getName()) + " (" + paying.cost().getClass().getSimpleName().replaceFirst("^Cost", "") + ")";
                }
                final MagicStack st = game.getStack();
                if (st.isResolving() && st.peek() != null) {
                    final SpellAbility a = st.peekAbility();
                    return (a.getHostCard() == null ? "?" : a.getHostCard().getName()) + " [" + (a.getApi() == null ? "?" : a.getApi().name()) + "]";
                }
            } catch (final Throwable t) { }
            return null;
        }

        JsonObject stateOf(final Player p) {
            final JsonObject s = new JsonObject();
            s.addProperty("seat", seat(p));
            s.addProperty("life", p.getLife());
            s.addProperty("lost", p.hasLost());
            final List<Card> hand = new ArrayList<>(p.getCardsIn(ZoneType.Hand));
            s.addProperty("hand_size", hand.size());
            final JsonArray hn = new JsonArray(); for (final Card c : hand) hn.add(c.getName()); s.add("hand", hn);
            s.addProperty("graveyard_size", p.getCardsIn(ZoneType.Graveyard).size());
            s.addProperty("library_size", p.getCardsIn(ZoneType.Library).size());
            s.addProperty("exile_size", p.getCardsIn(ZoneType.Exile).size());
            int lands = 0, landsTapped = 0, srcUntapped = 0, creatures = 0, creatureTokens = 0, power = 0, otherTokens = 0;
            final JsonArray nonc = new JsonArray(), crs = new JsonArray();
            for (final Card c : p.getCardsIn(ZoneType.Battlefield)) {
                if (c.isLand()) { lands++; if (c.isTapped()) landsTapped++; }
                if (!c.isTapped() && !c.getManaAbilities().isEmpty() && !(c.isCreature() && c.isSick())) srcUntapped++;
                if (c.isCreature()) {
                    creatures++; if (c.isToken()) creatureTokens++;
                    power += Math.max(0, c.getNetPower());
                    final JsonObject co = new JsonObject();
                    co.addProperty("name", c.getName()); co.addProperty("p", c.getNetPower()); co.addProperty("t", c.getNetToughness());
                    co.addProperty("token", c.isToken()); co.addProperty("tapped", c.isTapped());
                    crs.add(co);
                } else if (!c.isLand()) {
                    final JsonObject no = new JsonObject();
                    no.addProperty("name", c.getName()); no.addProperty("token", c.isToken());
                    if (c.isToken()) otherTokens++;
                    nonc.add(no);
                }
            }
            s.addProperty("lands", lands); s.addProperty("lands_tapped", landsTapped); s.addProperty("lands_untapped", lands - landsTapped);
            s.addProperty("mana_sources_untapped", srcUntapped);
            s.addProperty("creatures", creatures); s.addProperty("creature_tokens", creatureTokens); s.addProperty("total_power", power);
            s.add("creature_list", crs); s.add("noncreature_permanents", nonc);
            final JsonArray cmd = new JsonArray();
            try {
                for (final Card c : p.getCommanders()) {
                    final JsonObject co = new JsonObject();
                    co.addProperty("name", c.getName());
                    co.addProperty("zone", c.getZone() == null ? null : c.getZone().getZoneType().name());
                    co.addProperty("casts", p.getCommanderCast(c));
                    cmd.add(co);
                }
            } catch (final Throwable t) { }
            s.add("commanders", cmd);
            return s;
        }

        JsonArray allStates() {
            final JsonArray a = new JsonArray();
            final List<Player> ps = new ArrayList<>(game.getRegisteredPlayers());
            ps.sort(Comparator.comparingInt(Recorder::seat));
            for (final Player p : ps) a.add(stateOf(p));
            return a;
        }

        @Subscribe
        public void on(final GameEvent e) {
            try { handle(e); } catch (final Throwable t) {
                if (errors.size() < 50) errors.add(e.getClass().getSimpleName() + ": " + t);
            }
        }

        void handle(final GameEvent e) {
            settle();
            if (e instanceof GameEventTurnBegan tb) {
                curTurn = tb.turnNumber();
                curActive = seat(tb.turnOwner());
                if (curActive >= 0) seatTurns[curActive]++;
                if (!openingDone) {
                    openingDone = true;
                    final JsonArray st = allStates();
                    for (final var el : st) {
                        final JsonObject so = el.getAsJsonObject();
                        final JsonObject h = new JsonObject();
                        h.add("hand", so.get("hand")); h.addProperty("hand_size", so.get("hand_size").getAsInt());
                        h.addProperty("library_size", so.get("library_size").getAsInt());
                        opening.add(String.valueOf(so.get("seat").getAsInt()), h);
                    }
                }
                final JsonObject o = base("turn_begin"); o.addProperty("player", curActive); add(o);
                return;
            }
            if (e instanceof GameEventTurnEnded) {
                final JsonObject s = new JsonObject();
                s.addProperty("turn", curTurn); s.addProperty("active", curActive); s.addProperty("seat_turn", curActive >= 0 ? seatTurns[curActive] : 0);
                s.add("players", allStates());
                turnStates.add(s);
                return;
            }
            if (game.getAge() != GameStage.Play && !(e instanceof GameEventMulligan) && !(e instanceof GameEventGameOutcome)) {
                if (!(e instanceof GameEventCardChangeZone) && !(e instanceof GameEventPlayerLivesChanged)) eventsSeenBeforeTurn1++;
                return;
            }
            if (e instanceof GameEventMulligan m) {
                final JsonObject o = base("mulligan"); o.addProperty("seat", seat(m.player())); add(o);
                final int sx = seat(m.player()); if (sx >= 0) mulligans[sx]++;
            } else if (e instanceof GameEventLandPlayed lp) {
                final JsonObject o = base("land_played"); o.addProperty("seat", seat(lp.player())); o.addProperty("card", cname(lp.land())); o.addProperty("card_id", lp.land().getId()); add(o);
            } else if (e instanceof GameEventCardSacrificed sc) {
                // GameEventCardSacrificed carries no card; EngineEventLog reads gone.card() - mirror that
                try { sacrificed.add(((GameEventCardSacrificed) e).card().getId()); } catch (final Throwable t) { }
            } else if (e instanceof GameEventCardChangeZone cz) {
                zone(cz);
            } else if (e instanceof GameEventSpellAbilityCast sc) {
                final JsonObject o = base("cast");
                final String kind = sc.sa().isSpell() ? "spell" : (sc.si().isTrigger() ? "trigger" : "ability");
                o.addProperty("kind", kind);
                o.addProperty("seat", seat(sc.si().getActivatingPlayer()));
                final CardView host = sc.sa().getHostCard();
                o.addProperty("card", cname(host));
                o.addProperty("card_id", host == null ? 0 : host.getId());
                final Card hc = card(host);
                if (hc != null) { o.addProperty("cmc", hc.getCMC()); o.addProperty("commander", hc.isCommander()); }
                o.addProperty("desc", trunc(sc.sa().getDescription(), 240));
                o.addProperty("stack_index", sc.stackIndex());
                if (sc.targetDescription() != null) o.addProperty("targets_desc", trunc(sc.targetDescription(), 240));
                final JsonArray tc = new JsonArray();
                try { for (final CardView t : sc.si().getTargetCards()) tc.add(cname(t) + "#" + t.getId()); } catch (final Throwable t) { }
                final JsonArray tp = new JsonArray();
                try { for (final PlayerView t : sc.si().getTargetPlayers()) tp.add(seat(t)); } catch (final Throwable t) { }
                o.add("target_cards", tc); o.add("target_players", tp);
                add(o);
            } else if (e instanceof GameEventSpellResolved sr) {
                final JsonObject o = base("resolved"); o.addProperty("card", cname(sr.spell().getHostCard())); o.addProperty("fizzled", sr.hasFizzled());
                o.addProperty("desc", trunc(sr.stackDescription(), 160)); add(o);
            } else if (e instanceof GameEventAttackersDeclared ad) {
                final JsonObject o = base("attackers"); o.addProperty("seat", seat(ad.player()));
                final JsonArray arr = new JsonArray();
                for (final Map.Entry<GameEntityView, Collection<CardView>> en : ad.attackersMap().asMap().entrySet()) {
                    final JsonObject d = new JsonObject();
                    if (en.getKey() instanceof PlayerView pv) { d.addProperty("defender_seat", seat(pv)); }
                    else if (en.getKey() instanceof CardView cv) { d.addProperty("defender_card", cname(cv)); d.addProperty("defender_card_id", cv.getId()); }
                    final JsonArray at = new JsonArray();
                    for (final CardView a : en.getValue()) {
                        final Card c = card(a);
                        final JsonObject ao = new JsonObject(); ao.addProperty("card", cname(a)); ao.addProperty("card_id", a.getId());
                        ao.addProperty("power", c == null ? -1 : c.getNetPower()); ao.addProperty("token", c != null && c.isToken());
                        at.add(ao);
                    }
                    d.add("attackers", at); arr.add(d);
                }
                o.add("declared", arr); add(o);
            } else if (e instanceof GameEventBlockersDeclared bd) {
                final JsonObject o = base("blockers"); o.addProperty("defender_seat", seat(bd.defendingPlayer()));
                final JsonArray arr = new JsonArray();
                for (final Map.Entry<GameEntityView, Multimap<CardView, CardView>> en : bd.blockers().entrySet()) {
                    for (final Map.Entry<CardView, CardView> pr : en.getValue().entries()) {
                        final JsonObject b = new JsonObject();
                        b.addProperty("attacker", cname(pr.getKey())); b.addProperty("blocker", cname(pr.getValue()));
                        arr.add(b);
                    }
                }
                o.add("blocks", arr); add(o);
            } else if (e instanceof GameEventPlayerDamaged pd) {
                final JsonObject o = base("damage_player");
                o.addProperty("target_seat", seat(pd.target())); o.addProperty("amount", pd.amount()); o.addProperty("combat", pd.combat());
                o.addProperty("infect", pd.infect());
                if (pd.source() != null) { o.addProperty("source", cname(pd.source())); o.addProperty("source_id", pd.source().getId()); o.addProperty("source_owner", seat(pd.source().getOwner())); o.addProperty("source_token", card(pd.source()) != null && card(pd.source()).isToken()); }
                add(o);
            } else if (e instanceof GameEventCardDamaged cd) {
                final JsonObject o = base("damage_card");
                o.addProperty("target", cname(cd.card())); o.addProperty("target_id", cd.card().getId()); o.addProperty("target_owner", seat(cd.card().getOwner()));
                o.addProperty("amount", cd.amount()); o.addProperty("dtype", cd.type().name());
                if (cd.source() != null) { o.addProperty("source", cname(cd.source())); o.addProperty("source_owner", seat(cd.source().getOwner())); }
                add(o);
            } else if (e instanceof GameEventPlayerLivesChanged lc) {
                final JsonObject o = base("life"); o.addProperty("seat", seat(lc.player())); o.addProperty("old", lc.oldLives()); o.addProperty("new", lc.newLives()); add(o);
            } else if (e instanceof GameEventCardCounters cc) {
                final JsonObject o = base("counters"); o.addProperty("card", cname(cc.card())); o.addProperty("card_id", cc.card().getId());
                o.addProperty("controller", seat(cc.card().getController())); o.addProperty("ctype", String.valueOf(cc.type())); o.addProperty("old", cc.oldValue()); o.addProperty("new", cc.newValue());
                final String cs = causeOf(); if (cs != null) o.addProperty("cause", cs); add(o);
            } else if (e instanceof GameEventPlayerCounters pc) {
                final JsonObject o = base("player_counters"); o.addProperty("seat", seat(pc.receiver())); o.addProperty("ctype", String.valueOf(pc.type())); o.addProperty("old", pc.oldValue()); o.addProperty("amount", pc.amount()); add(o);
            } else if (e instanceof GameEventCardAttachment at) {
                final JsonObject o = base("attach"); o.addProperty("card", cname(at.equipment()));
                o.addProperty("new_target", at.newTarget() == null ? null : at.newTarget().toString()); add(o);
            } else if (e instanceof GameEventScry sy) {
                final JsonObject o = base("scry"); o.addProperty("seat", seat(sy.player())); o.addProperty("to_top", sy.toTop()); o.addProperty("to_bottom", sy.toBottom()); add(o);
            } else if (e instanceof GameEventShuffle sh) {
                final JsonObject o = base("shuffle"); final String cs = causeOf(); if (cs != null) o.addProperty("cause", cs); add(o);
            } else if (e instanceof GameEventGameOutcome go) {
                winner = go.winningPlayerName(); lastTurn = go.lastTurnNumber(); outcome = go.outcomeStrings();
            }
        }

        static String trunc(final String s, final int n) { return s == null ? null : (s.length() > n ? s.substring(0, n) : s); }

        void zone(final GameEventCardChangeZone cz) {
            if (cz.to() == null) return;
            final ZoneType from = cz.from() == null ? null : cz.from().zoneType();
            final ZoneType to = cz.to().zoneType();
            if (to == ZoneType.Stack) return; // the cast event covers Hand/Graveyard/etc -> Stack
            final CardView cv = cz.card();
            final Card c = card(cv);
            settle();
            final JsonObject o = base(from == null && to == ZoneType.Battlefield && c != null && c.isToken() ? "token_created" : "zone_move");
            o.addProperty("card", cname(cv)); o.addProperty("card_id", cv.getId());
            o.addProperty("from", from == null ? null : from.name()); o.addProperty("to", to.name());
            o.addProperty("owner", seat(cv.getOwner()));
            if (c != null) {
                o.addProperty("controller", seat(c.getController()));
                o.addProperty("token", c.isToken());
                if (to == ZoneType.Battlefield && c.isCreature()) { o.addProperty("power", c.getNetPower()); o.addProperty("toughness", c.getNetToughness()); }
            }
            if (from == ZoneType.Battlefield) {
                if (sacrificed.remove(cv.getId())) o.addProperty("how", "sacrificed");
                else if (cv.wasDestroyed()) o.addProperty("how", "destroyed");
            }
            if (from == ZoneType.Hand && to == ZoneType.Graveyard) o.addProperty("how", "discard");
            if (from == ZoneType.Library && to == ZoneType.Hand) maybeDrawn.add(new Object[] { o, cv.getId() });
            if (from == ZoneType.Library && to == ZoneType.Graveyard) maybeMilled.add(new Object[] { o, cv.getId() });
            final String cs = causeOf(); if (cs != null) o.addProperty("cause", cs);
            add(o);
        }

        JsonObject result() {
            settle();
            fillEngineIds();
            final JsonObject r = new JsonObject();
            r.add("opening", opening);
            r.add("events", GSON.toJsonTree(events));
            r.add("turn_states", GSON.toJsonTree(turnStates));
            r.addProperty("winner_name", winner); r.addProperty("last_turn", lastTurn);
            r.add("outcome", GSON.toJsonTree(outcome));
            r.add("mulligan_events", GSON.toJsonTree(mulligans));
            r.addProperty("non_play_events_before_turn1", eventsSeenBeforeTurn1);
            r.add("errors", GSON.toJsonTree(errors));
            final JsonArray log = new JsonArray();
            try { for (final GameLogEntry le : game.getGameLog().getLogEntries(null)) log.add(le.type() + "|" + le.message()); } catch (final Throwable t) { log.add("LOG ERROR " + t); }
            r.add("forge_log", log);
            return r;
        }
    }
}
