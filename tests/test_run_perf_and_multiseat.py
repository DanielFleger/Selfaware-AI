"""Performance, live-game freeze fixes, multi-seat MatchCache (Marjapussi Table pattern),
cache safety, and Win32/lifecycle tests for ai/run.py."""

import os
import sys

import pytest
import test_run as stand_in

run = stand_in.run
hands = stand_in.hands
W = run.works
HOME = stand_in.HOME
OTHER = stand_in.OTHER
TABLE = stand_in.TABLE
SEED = stand_in.SEED
OTHER_SEED = stand_in.OTHER_SEED
GONE = stand_in.GONE
HERS = stand_in.HERS
HUMANS = stand_in.HUMANS
KNOWN = stand_in.KNOWN
TREES = stand_in.TREES
STORE = stand_in.STORE
STONE_AT = stand_in.STONE_AT
ORE_AT = stand_in.ORE_AT
MONTH = run.economy.MONTH_TICKS
WEEK = run.economy.WEEK_TICKS


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


FOUR_SEAT_KEEPS = {
    1: (60, 200),
    2: (130, 260),
    3: (270, 140),
    4: (320, 200),
    5: (200, 100),
}


def multiseat_view(
    tick,
    samurai_slots=(2, 3, 4, 5),
    entries=None,
    screen=14,
    seed=SEED,
    map_name="Green Haven",
    kept=0,
    wood=50,
    units=None,
    buildings=None,
):
    """View with 1 human on slot 1 and SamurAI on `samurai_slots`."""
    entries = entries or {s: 1 for s in samurai_slots}
    players = [
        {
            "slot": 1,
            "ai_type": 0,
            "current_ai": 0,
            "human_entry": 1,
            "team": 1,
            "goods": [0, wood] + [0] * 22,
            "population": 4,
            "housing": 10,
            "tax_level": 3,
            "rations": 2,
            "popularity": 6000,
            **dict.fromkeys(run.situation.PARTS + ("pop_tax",), 0),
        }
    ]
    for idx, slot in enumerate(samurai_slots):
        entry = entries.get(slot, 1)
        players.append(
            {
                "slot": slot,
                "ai_type": 0 if entry == 1 else HERS[0],
                "current_ai": HERS[1],
                "human_entry": entry,
                "team": 1 if idx % 2 == 0 else 2,
                "goods": [0, wood] + [0] * 22,
                "population": 4,
                "housing": 10,
                "tax_level": 3,
                "rations": 2,
                "popularity": 6000,
                **dict.fromkeys(run.situation.PARTS + ("pop_tax",), 0),
            }
        )
    all_slots = (1,) + tuple(samurai_slots)
    unit_counts = {"%d:1" % s: 4 for s in all_slots}
    unit_counts.update(units or {})
    built_counts = {"%d:41" % s: 1 for s in all_slots}
    built_counts.update(buildings or {})
    return {
        "tick": tick,
        "view": screen,
        "map": map_name,
        "seed": seed,
        "seats_kept": kept,
        "players": players,
        "units": unit_counts,
        "buildings": built_counts,
    }


class CountingBridge(stand_in.Bridge):
    """Bridge that also counts send() round-trips and individual commands by keyword."""

    def __init__(self, **more):
        super().__init__(**more)
        self.batches = []

    def __call__(self, commands):
        self.batches.append(list(commands))
        return super().__call__(commands)

    def count_word(self, word):
        return sum(1 for c in self.sent if word in c)

    def count_batches_with(self, word):
        return sum(1 for batch in self.batches if any(word in c for c in batch))


def flat_ways_map(x0, y0, x1, y1, walls=(), blocked=()):
    """Build a real Ways instance covering [x0..x1] x [y0..y1] (flat open ground, optional walls/blocked)."""
    walls, blocked = set(walls), set(blocked)
    rows = []
    for y in range(y0, y1 + 1):
        cells = []
        for x in range(x0, x1 + 1):
            if (x, y) in walls:
                cells.append("0:0:0:100:8:0")
            elif (x, y) in blocked:
                cells.append("0:0:0:400:8:0")
            else:
                cells.append("ff:0:1:0:8:0")
        rows.append(" ".join(cells))
    text = "\n".join(["tick 10 x0=%d y0=%d x1=%d y1=%d" % (x0, y0, x1, y1)] + rows) + "\n"
    m = run.roads.ways.Ways()
    m.read(text)
    return m


# ---------------------------------------------------------------------------
# 1. Freeze Bug #1: Transient view != MATCH_VIEW (Esc/menu pause)
# ---------------------------------------------------------------------------


def test_transient_menu_pause_does_not_reinit_or_refetch_static_state():
    bridge = CountingBridge()
    world = stand_in.with_deposits(stand_in.World())
    said, notes = [], stand_in.Notes()
    p = run.Player(bridge, TABLE, world, said.append, journal=notes, known=KNOWN)
    p.step(stand_in.view(1, entry=GONE, wood=0))
    p.step(stand_in.view(2, wood=0))
    p.step(stand_in.view(3, wood=0))  # completes supplied()
    assert (
        p.home == HOME and p.price and p.prices and p.buying and p.deposits and p.trees is not None
    )

    before_gebaeude = bridge.count_word("gebaeude")
    before_kosten = bridge.count_word("kosten")
    before_peek = bridge.count_word("peek")
    before_rohstoff = bridge.count_word("rohstoffkarte")
    before_enters = sum(1 for line in said if line.startswith("Gefecht auf der Karte"))
    assert before_enters == 1

    # Human opens Esc/pause menu 10 times briefly without loading or changing match
    for pause_tick in (3, 10, 20, 50, 100):
        p.step(stand_in.view(pause_tick, wood=0, screen=41))
        p.step(stand_in.view(pause_tick, wood=0, screen=14))
        p.step(stand_in.view(pause_tick + 1, wood=0, screen=14))

    assert sum(1 for line in said if line.startswith("Gefecht auf der Karte")) == 1
    assert p.home == HOME and p.sat is True
    assert bridge.count_word("gebaeude") == before_gebaeude
    assert bridge.count_word("kosten") == before_kosten
    assert bridge.count_word("peek") == before_peek
    assert bridge.count_word("rohstoffkarte") == before_rohstoff


@pytest.mark.parametrize(
    "change",
    [
        {"seed": OTHER_SEED},
        {"map_name": "B"},
        {"tick": 2},  # tick went backwards (loaded earlier save)
        {"kept": 1},  # eye restored seat on load
        {"entry": GONE},  # seat dropped on load
    ],
)
def test_returning_after_menu_to_new_match_or_load_still_reinits(change):
    bridge = CountingBridge()
    p, said = stand_in.taken_over(bridge)
    p.step(stand_in.view(10, wood=0))
    assert p.prices is not None
    p.step(stand_in.view(10, wood=0, screen=41))
    args = {"tick": 12, "wood": 0, **change}
    tick = args.pop("tick")
    p.step(stand_in.view(tick, **args))
    assert sum(1 for line in said if line.startswith("Gefecht auf der Karte")) == 2
    assert p.prices is None


# ---------------------------------------------------------------------------
# 2. Freeze Bug #2: fortify() deferred ring_waits skips wegkarte + roads reuse
# ---------------------------------------------------------------------------


def test_fortify_skips_wegkarte_when_remaining_open_sides_deferred_in_ring_waits():
    p, said, notes, bridge, world, castle = stand_in.walled()
    p.order_ticks = 10
    bridge.drags_fail = 1
    # Side 0 fails and gets deferred to month 0; sides 1, 2, 3 succeed
    for tick in (3, 4, 20, 40, 60, 80):
        p.step(stand_in.scene(tick, world, stand_in.KEEPERS, **castle))
    assert len(p.ring_waits) == 1 and p.ring_asked is None and not p.ring_done

    wegkarte_before = sum(1 for c in bridge.sent if "wegkarte" in c)
    # 25 more views in the SAME month: MUST NOT fire wegkarte!
    for tick in range(100, 350, 10):
        p.step(stand_in.scene(tick, world, stand_in.KEEPERS, **castle))
    wegkarte_after = sum(1 for c in bridge.sent if "wegkarte" in c)
    assert wegkarte_after == wegkarte_before
    # Stone for the remaining 1 open side is still reserved
    assert p.keep[W.STONE] == run.castle.stone(TABLE["BT_GRANARY"]["b"])

    # Next game month: retries side 0 and queries wegkarte again
    p.step(stand_in.scene(MONTH + 1, world, stand_in.KEEPERS, **castle))
    assert sum(1 for c in bridge.sent if "wegkarte" in c) == wegkarte_before + 1


def test_fortify_reuses_loaded_roads_map_before_first_drag():
    p, said, notes, bridge, world, castle = stand_in.walled()
    x, y = STORE
    p.roads.map = flat_ways_map(x - 5, y - 5, x + 10, y + 10)
    p.roads.tick = 3
    p.roads.laid = 3
    p.roads.read_at[None] = 3
    p.roads.table = {"columns": ["number", "owner", "type", "x", "y"], "rows": []}

    wegkarte_before = sum(1 for c in bridge.sent if "wegkarte" in c)
    p.step(stand_in.scene(3, world, stand_in.KEEPERS, **castle))
    # First drag sent using walls read from roads.map -> ZERO wegkarte queries!
    assert sum(1 for c in bridge.sent if "wegkarte" in c) == wegkarte_before
    assert len(stand_in.drags(bridge)) == 1


# ---------------------------------------------------------------------------
# 3. Freeze Bug #3: Covered deposits filtered & DEPOSIT_REACH cap
# ---------------------------------------------------------------------------


def test_covered_deposits_filtered_from_open_deposits_and_has_site():
    best = {**KNOWN, W.STONE: 90.0, W.IRON: 80.0}
    p, said, notes, bridge, world, locked = stand_in.seated(
        world=stand_in.with_deposits(stand_in.World()), known=best
    )
    quarry_type = TABLE["BT_QUARRY"]["laufzeit"]
    mine_type = TABLE["BT_IRONMINE"]["laufzeit"]
    # Cover ALL 4 stone tiles (STONE_AT..+3) with a 6x6 quarry and ALL 4 iron tiles with a 4x4 mine
    world.buildings = [
        (50, 2, quarry_type, STONE_AT[0], STONE_AT[1], 0, 0),
        (51, 2, mine_type, ORE_AT[0], ORE_AT[1], 0, 0),
    ]
    stands = dict(stand_in.MARKET, **{"2:3": 1, "2:19": 1, "2:20": 1, "2:5": 1})
    p.step(
        stand_in.scene(
            3,
            world,
            stand_in.monks(1),
            buildings=stands,
            workers={"2:3": 1, "2:7": 3, "2:31": 1},
            wood=50,
            peasants=1,
            food=50,
            **stand_in.LATER,
        )
    )
    assert p.open_deposits("stone") == []
    assert p.open_deposits("iron") == []
    assert p.has_site("BT_QUARRY") is False
    assert p.has_site("BT_IRONMINE") is False
    # Raw p.deposits is preserved so destroying the quarry re-exposes the deposit!
    assert len(p.deposits["stone"]) == 4 and len(p.deposits["iron"]) == 4
    world.buildings = []
    p.step(
        stand_in.scene(
            4,
            world,
            stand_in.monks(1),
            buildings=dict(stand_in.MARKET, **{"2:3": 1, "2:19": 1}),
            workers={"2:3": 1},
            wood=50,
            peasants=1,
            food=50,
            **stand_in.LATER,
        )
    )
    assert len(p.open_deposits("stone")) == 4 and p.has_site("BT_QUARRY") is True


def test_quarry_and_iron_mine_platzsuche_reach_capped_at_deposit_reach():
    best = {**KNOWN, W.STONE: 90.0, W.IRON: 80.0}
    p, said, notes, bridge, world, locked = stand_in.seated(
        world=stand_in.with_deposits(stand_in.World()), known=best
    )
    p.reach = 100
    stands = dict(stand_in.MARKET, **{"2:3": 1, "2:19": 1})
    p.step(
        stand_in.scene(
            3,
            world,
            stand_in.monks(1),
            buildings=stands,
            workers={"2:3": 1},
            wood=50,
            peasants=1,
            food=50,
            **stand_in.LATER,
        )
    )
    quarry_searches = [s for s in bridge.searches() if s["mapper"] == TABLE["BT_QUARRY"]["mapper"]]
    assert quarry_searches and all(s["r"] == run.DEPOSIT_REACH for s in quarry_searches)


# ---------------------------------------------------------------------------
# 4. Freeze Bug #4: lay_out() pure-Python BFS, known_places reuse, narrow-first
# ---------------------------------------------------------------------------


def test_lay_out_uses_roads_bfs_instead_of_wegkarte_when_roads_loaded():
    bridge = CountingBridge()
    world = stand_in.with_deposits(stand_in.World())
    p, said, notes, bridge, world, locked = stand_in.seated(bridge=bridge, world=world)
    pile = (HOME[0] + 10, HOME[1])
    p.piles = [pile, (pile[0] + 3, pile[1]), (pile[0], pile[1] + 3), (pile[0] + 3, pile[1] + 3)]
    p.wood_at = [(pile[0], pile[1] + 2)]
    p.corners = {}
    p.opening = False

    # Load a real Ways map covering the stockpile area
    reach = run.shops.FAR + run.shops.BLOCK + run.ground.STOCKPILE_SIDE
    p.roads.map = flat_ways_map(
        pile[0] - reach - 10,
        pile[1] - reach - 10,
        pile[0] + reach + 15,
        pile[1] + reach + 15,
    )
    p.roads.tick = 100
    p.roads.laid = 100
    p.roads.table = {"columns": ["number", "owner", "type", "x", "y"], "rows": []}

    # Make Bridge answer platzkarte with open ground '+'
    def reply_with_platzkarte(c):
        if "platzkarte" in c:
            sq = c["platzkarte"]
            w = sq["x1"] - sq["x0"] + 1
            h = sq["y1"] - sq["y0"] + 1
            world._platzkarte = (
                "x0=%d y0=%d x1=%d y1=%d\n" % (sq["x0"], sq["y0"], sq["x1"], sq["y1"])
                + ("+" * w + "\n") * h
            )
            return ["[villagestudio]: PLATZKARTE ok"]
        return stand_in.Bridge.reply(bridge, c)

    orig_read = p.read_file
    p.read_file = lambda name: world._platzkarte if name == "platzkarte.txt" else orig_read(name)
    bridge.reply = reply_with_platzkarte

    wegkarte_before = bridge.count_word("wegkarte")
    picture = {
        "buildings": {run.economy.MARKET_TYPE: 1, run.economy.POST_TYPE: 1},
        "goods": {},
    }
    p.lay_out({"tick": 100}, picture)
    assert p.shop_plan is not None and p.shop_plan.places
    # ZERO wegkarte calls because _local_areas_from_roads computed reachability via pure-Python BFS!
    assert bridge.count_word("wegkarte") == wegkarte_before


def test_known_places_reused_in_block_place_and_across_stock_up_to_build():
    p, said, notes, bridge, world, locked = stand_in.seated()
    stand_in.laid_out(p)
    searches_before = len(bridge.searches())
    first = p.block_place(3, "BT_FLETCHER", {"have": {}}, ("BT_FLETCHER", W.BOWS, "worth"))
    second = p.block_place(3, "BT_FLETCHER", {"have": {}}, ("BT_FLETCHER", W.BOWS, "worth"))
    assert first is not None and first == second
    assert len(bridge.searches()) == searches_before + 1  # second call reused known_places!

    # Stock-up -> next-view build with unchanged buildings preserves known_places
    p2, said2, notes2, bridge2, world2, locked2 = stand_in.seated()
    stands = dict(stand_in.MARKET, **{"2:3": 1, "2:19": 1})
    idle = {
        "peasants": 1,
        "food": 50,
        "workers": {"2:3": 1},
        "buildings": stands,
        **stand_in.LATER,
    }
    spare = run.army.GOLD_RESERVE + 60
    guard = stand_in.archers(stand_in.ARCHERS_HOME)
    p2.step(stand_in.scene(3, world2, guard, wood=2, gold=spare, **idle))
    assert bridge2.buys() == [W.WOOD] and p2._keep_known is True
    searches_after_stock_up = len(bridge2.searches())
    # Next view: wood arrived, world2.buildings unchanged -> reuses known_places, ZERO new platzsuche!
    p2.step(stand_in.scene(4, world2, guard, wood=7, gold=spare - 20, **idle))
    assert stand_in.kinds_built(bridge2) == ["BT_APPLEFARM"]
    assert len(bridge2.searches()) == searches_after_stock_up


def test_place_for_tries_reach_zero_first_for_divide_validated_tiles():
    p, said, notes, bridge, world, locked = stand_in.seated()
    target_granary = (HOME[0] + 15, HOME[1] + 5)
    target_field = (HOME[0] + 20, HOME[1] + 5)
    target_depot = (HOME[0] + 12, HOME[1] - 4)

    # Custom bridge that accepts r=0 exact tile
    def exact_reply(c):
        if "platzsuche" in c:
            s = c["platzsuche"]
            return [
                "[villagestudio]: PLATZSUCHE Mapper %d Groesse %d um (%d,%d): 1 frei von 1 geprueft: (%d,%d)"
                % (s["mapper"], s["groesse"], s["x"], s["y"], s["x"], s["y"])
            ]
        return stand_in.Bridge.reply(bridge, c)

    bridge.reply = exact_reply
    p.fields = [target_field]
    p.granary_at = target_granary
    p.depot_at = target_depot
    p.piles = []

    res_g = p.place_for(10, "BT_GRANARY", {"have": {}}, None)
    assert res_g[0] == target_granary
    assert bridge.searches()[-1]["r"] == 0

    res_f = p.place_for(10, "BT_APPLEFARM", {"have": {}}, None)
    assert res_f[0] == target_field
    assert bridge.searches()[-1]["r"] == 0

    res_p = p.place_for(10, run.STOCKPILE, {"have": {}}, None)
    assert res_p[0] == target_depot
    assert bridge.searches()[-1]["r"] == 0


# ---------------------------------------------------------------------------
# 5. Multi-Seat MatchCache (Marjapussi Table pattern + Fairness)
# ---------------------------------------------------------------------------


def test_multiseat_shares_static_invariants_and_reduces_ipc_dramatically():
    slots = (2, 3, 4, 5)
    world = stand_in.World()
    # Place stone near seat 2 (130, 260) and iron near seat 3 (270, 140)
    # Full map deposits text covering both locations
    stone_near_2 = (140, 260)
    iron_near_3 = (275, 140)
    w_span = iron_near_3[0] - stone_near_2[0] + 1
    h_span = stone_near_2[1] - iron_near_3[1] + 1
    grid = [["."] * w_span for _ in range(h_span)]
    grid[stone_near_2[1] - iron_near_3[1]][stone_near_2[0] - stone_near_2[0]] = "b"
    grid[0][iron_near_3[0] - stone_near_2[0]] = "i"
    world.resources = (
        "x0=%d y0=%d x1=%d y1=%d\n"
        % (stone_near_2[0], iron_near_3[1], iron_near_3[0], stone_near_2[1])
        + "\n".join("".join(row) for row in grid)
        + "\n"
    )

    bridge = CountingBridge(keeps=FOUR_SEAT_KEEPS)
    said, notes = [], {}

    def make(place, how, speak):
        notes[place] = stand_in.Notes()
        return run.Player(
            bridge, TABLE, world, speak, slot=place, how=how, journal=notes[place], known=KNOWN
        )

    table = run.Seats(make, said.append)
    # Tick 1: locate + take over; Tick 2: confirmed; Tick 3: supplied() + opening build
    table.step(multiseat_view(1, slots, entries={s: GONE for s in slots}, wood=0))
    table.step(multiseat_view(2, slots, entries={s: 1 for s in slots}, wood=0))
    table.step(multiseat_view(3, slots, entries={s: 1 for s in slots}, wood=0))

    # Static match invariants queried ONCE across all 4 seats (instead of 4x / 8x / 12x!):
    assert bridge.count_word("gebaeude") == 1  # was 8 (2N)
    assert bridge.count_batches_with("kosten") == 1  # was 4 (N)
    assert bridge.count_batches_with("peek") == 1  # batched sale+buy! was 8 (2N)
    assert bridge.count_word("rohstoffkarte") == 1  # was 12 (3N)!

    # Every seat got its OWN home, reach, prices, costs, trees, and reach-filtered deposits!
    for s in slots:
        pl = table.players[s]
        assert pl.home == FOUR_SEAT_KEEPS[s]
        assert pl.prices[W.IRON] == 23.0 and pl.buying[W.WOOD] == 4.0
        assert pl.cost["BT_GRANARY"] == 5
        assert len(pl.trees) == 2
    assert stone_near_2 in table.players[2].deposits["stone"]
    assert iron_near_3 not in table.players[2].deposits["iron"]
    assert iron_near_3 in table.players[3].deposits["iron"]
    assert stone_near_2 not in table.players[3].deposits["stone"]


def test_multiseat_shares_same_tick_lagebild_without_leaking_private_info():
    slots = (2, 3, 4)
    world = stand_in.World()
    bridge = CountingBridge(keeps=FOUR_SEAT_KEEPS)
    said, notes = [], {}

    def make(place, how, speak):
        notes[place] = stand_in.Notes()
        return run.Player(
            bridge,
            TABLE,
            world,
            speak,
            slot=place,
            how=how,
            journal=notes[place],
            snapshot_ticks=1,
            known=KNOWN,
        )

    table = run.Seats(make, said.append)  # fresh=None -> all seats share the exact same tick
    table.step(multiseat_view(1, slots, entries={s: GONE for s in slots}, wood=0))
    table.step(multiseat_view(2, slots, entries={s: 1 for s in slots}, wood=0))

    # Give each seat a monk + peasant with distinct walk destinations and states
    world.tick = 10
    world.units = [
        (101, 2, stand_in.MONK, 132, 260, 1, 132, 260),
        (102, 2, 1, 131, 261, stand_in.AT_THE_FIRE, 131, 261),
        (201, 3, stand_in.MONK, 272, 140, 1, 272, 140),
        (202, 3, 1, 271, 141, stand_in.AT_THE_FIRE, 271, 141),
        (301, 4, stand_in.MONK, 322, 200, 1, 322, 200),
    ]
    unit_counts = {"2:37": 1, "3:37": 1, "4:37": 1}

    lagebild_before = bridge.count_word("lagebild")
    table.step(multiseat_view(10, slots, entries={s: 1 for s in slots}, wood=0, units=unit_counts))

    # Only ONE lagebild command fired across all 3 seats!
    assert bridge.count_word("lagebild") - lagebild_before == 1
    # Each seat records its own snapshot independently (Opus P0 #3: secondary seats never drop snapshots!)
    for s in slots:
        assert len(notes[s].of("snapshot")) == 1
    # Observer-dependent `reachable` column is neutralized (-1) when a secondary seat reuses cached lagebild (Astra P1 #2)
    b_cols = table.cache.lists_cache[1]["buildings"]["columns"]
    if "reachable" in b_cols:
        r_idx = b_cols.index("reachable")
        sec_snaps = notes[3].of("snapshot")
        assert all(row[r_idx] == -1 for row in sec_snaps[0]["buildings"]["rows"])

    # Strict fairness check: each seat's picture contains ONLY its own unit internals
    p2_pic = table.players[2].pictured
    p3_pic = table.players[3].pictured
    p4_pic = table.players[4].pictured
    assert 101 in p2_pic["positions"] and 201 not in p2_pic["positions"]
    assert 201 in p3_pic["positions"] and 101 not in p3_pic["positions"]
    assert 301 in p4_pic["positions"] and 101 not in p4_pic["positions"]
    # Verify raw units_seen filtering never exposes seat 3's private walk target/health to seat 2
    seen_for_2 = run.situation.units_seen(table.cache.lists_cache[1]["units"], 2)
    u201_as_seen_by_2 = [u for u in seen_for_2 if u["nr"] == 201][0]
    assert "health" not in u201_as_seen_by_2 and "goes" not in u201_as_seen_by_2


def test_multiseat_orchards_reuses_same_week_and_cache_resets_on_new_match_or_load():
    slots = (2, 3)
    world = stand_in.World()
    world.trees = (
        "nr art zustand x y stufe rest voll groesse\n"
        "1 15 2 140 260 1 0 0 0\n"
        "2 15 2 280 140 1 0 0 0\n"
    )
    bridge = CountingBridge(keeps=FOUR_SEAT_KEEPS)
    table = run.Seats(
        lambda place, how, speak: run.Player(
            bridge, TABLE, world, speak, slot=place, how=how, known=KNOWN
        ),
        lambda _s: None,
    )
    table.step(multiseat_view(1, slots, entries={2: GONE, 3: GONE}, wood=0))
    table.step(multiseat_view(2, slots, entries={2: 1, 3: 1}, wood=0))
    table.step(multiseat_view(3, slots, entries={2: 1, 3: 1}, wood=0))

    # Both seats already have a farm and check orchard() during the SAME game week (week 1)
    p2, p3 = table.players[2], table.players[3]
    p2.farms, p3.farms = [(138, 258)], [(278, 138)]
    p2.season = ((0, 1), False, False, False)
    p3.season = ((0, 1), False, False, False)
    before = bridge.count_word("rohstoffkarte")
    p2.orchard(WEEK + 5)
    p3.orchard(WEEK + 9)  # same week, farm count unchanged -> reuses p2's baeume.txt!
    assert bridge.count_word("rohstoffkarte") == before + 1

    # Cache, board, fronts, roads reset cleanly when seed/map/tick/seats_kept changes
    table.board[2] = {99: 0.5}
    table.fronts[2] = "front"
    table.roads.tick = 100
    epoch_before = table.cache.load_epoch
    table.step(multiseat_view(4, slots, entries={2: 1, 3: 1}, seed=OTHER_SEED, wood=0))
    assert table.cache.load_epoch == epoch_before + 1
    assert table.board == {} and table.fronts == {} and table.roads.tick is None


# ---------------------------------------------------------------------------
# 6. Cache-Safety, Rollback, Cross-Agent Contracts & Win32/Lifecycle Fixes
# ---------------------------------------------------------------------------


def test_grove_seen_invalidates_when_depot_moves():
    p, said, notes, bridge, world, locked = stand_in.seated()
    tree_a = (HOME[0] + 5, HOME[1])
    tree_b = (HOME[0] + 45, HOME[1])
    p.trees = [tree_a, tree_b]
    p.stores, p.huts, p.orders, p.hut_tree, p.full_trees = [], [], [], {}, set()
    p.grove_seen = None

    p.depot_at = (HOME[0] + 4, HOME[1])
    assert p.tree_with_room() == tree_a

    # Move depot near tree_b without changing trees/huts/stores/full_trees!
    p.depot_at = (HOME[0] + 44, HOME[1])
    assert p.tree_with_room() == tree_b


def test_player_initializes_blocks_farms_stone_piles_tethers_before_work():
    p = run.Player(stand_in.Bridge(), TABLE, lambda _n: TREES, lambda _s: None)
    assert p.blocks == []
    assert p.farms == []
    assert p.stone_piles == []
    assert p.tethers == []


def test_build_with_rolls_back_all_side_effects_on_no_answer():
    p, said, notes, bridge, world, locked = stand_in.seated()
    p.orders = []
    p.wood_built = 0
    p.trial_month = None
    p.group_first = None
    p.hut_tree = {}
    p.fed = set()
    p.piled = {W.FLOUR}

    # Build 2 buildings in one go: 1st succeeds in placed() (mutates hut_tree, trial_month, fed, piled, group_first),
    # 2nd raises hands.NoAnswer!
    calls = {"n": 0}
    orig_placed = p.placed

    def fake_next_wish(picture, s, tick):
        calls["n"] += 1
        if calls["n"] == 1:
            return ("BT_BAKERY", ("BT_BAKERY", W.BREAD, "trial"), True)
        return ("BT_WOODCUTTERSHUT", None, False)

    def fake_place_for(tick, code, s, chosen):
        if code == "BT_BAKERY":
            return (110, 110), (110, 110), True
        raise hands.NoAnswer("PLATZSUCHE")

    p.next_wish = fake_next_wish
    p.place_for = fake_place_for
    p.placed = orig_placed
    p.held_up = lambda *a: None
    pic = {
        "tick": 100,
        "blind": True,
        "wood": 50,
        "stone": 0,
        "gold": 0,
        "goods": {},
        "buildings": {},
    }
    s = {
        "wood": 50,
        "peasants": 5,
        "open_jobs": 0,
        "population": 10,
        "housing": 20,
        "have": dict.fromkeys(TABLE, 0),
    }
    with pytest.raises(hands.NoAnswer):
        p.build_with({"tick": 100}, pic, s)

    assert p.orders == []
    assert p.wood_built == 0
    assert p.trial_month is None
    assert p.group_first is None
    assert p.hut_tree == {}
    assert p.fed == set()
    assert p.piled == {W.FLOUR}


def test_drop_seat_writes_before_ftruncate_never_leaves_file_empty(tmp_path, monkeypatch):
    path = tmp_path / run.SEATS
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0))
    try:
        os.write(fd, b"*:16 1:* 4:*")
        seen_before_truncate = []
        real_ftruncate = os.ftruncate

        def spy_ftruncate(num, length):
            # Inspect file on disk right before truncation runs: MUST already hold the new bytes!
            seen_before_truncate.append((path.read_bytes(), length))
            return real_ftruncate(num, length)

        monkeypatch.setattr(run.os, "ftruncate", spy_ftruncate)
        run.drop_seat([fd], str(tmp_path), [3, 1])
        assert seen_before_truncate and seen_before_truncate[0][0].startswith(b"1:* 3:*")
        assert len(seen_before_truncate[0][0]) > 0
        assert seen_before_truncate[0][1] == len(b"1:* 3:*")
        assert path.read_bytes() == b"1:* 3:*"
    finally:
        os.close(fd)


@pytest.mark.parametrize("payload", ["null", "[]", "123", '"hello"', "true"])
def test_read_eye_returns_none_on_valid_non_dict_json(tmp_path, payload):
    path = tmp_path / "eye.json"
    path.write_text(payload, encoding="utf-8")
    assert run.read_eye(str(path)) == (None, None)


def test_watch_eye_stops_on_wait_failed_or_find_next_failure():
    stopped = []
    looked = []

    class K32WaitFail:
        @staticmethod
        def WaitForSingleObject(h, ms):
            return run.WAIT_FAILED

        @staticmethod
        def FindNextChangeNotification(h):
            return True

    shown = run.watch_eye(
        K32WaitFail, 123, lambda: (looked.append(1) or {}, 1), lambda: stopped.append(1)
    )
    assert shown() is None and len(stopped) == 1 and looked == []

    class K32NextFail:
        @staticmethod
        def WaitForSingleObject(h, ms):
            return run.WAIT_OBJECT_0

        @staticmethod
        def FindNextChangeNotification(h):
            return False

    stopped.clear()
    shown2 = run.watch_eye(
        K32NextFail, 123, lambda: (looked.append(1) or {}, 1), lambda: stopped.append(1)
    )
    assert shown2() is None and len(stopped) == 1 and looked == []


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 CreateMutexW API")
def test_only_one_closes_handle_on_already_exists_and_returns_none_on_null(monkeypatch):
    closed = []

    class FakeK32:
        class _Fn:
            def __init__(self, fn):
                self._fn = fn

            def __call__(self, *a):
                return self._fn(*a)

        def __init__(self, handle):
            self.CreateMutexW = self._Fn(lambda *a: handle)
            self.CloseHandle = self._Fn(lambda h: closed.append(h) or 1)

    # Case 1: ALREADY_EXISTS -> closes handle and returns None
    monkeypatch.setattr(run.ctypes, "WinDLL", lambda *a, **kw: FakeK32(999))
    monkeypatch.setattr(run.ctypes, "get_last_error", lambda: run.ALREADY_EXISTS)
    assert run.only_one("SamurAI-test-dup") is None
    assert closed == [999]

    # Case 2: NULL handle -> returns None without calling CloseHandle
    closed.clear()
    monkeypatch.setattr(run.ctypes, "WinDLL", lambda *a, **kw: FakeK32(0))
    monkeypatch.setattr(run.ctypes, "get_last_error", lambda: 5)
    assert run.only_one("SamurAI-test-null") is None
    assert closed == []


def test_main_watches_bridge_non_recursive_closes_handles_and_logs_traceback(monkeypatch, tmp_path):
    from selfaware.game.ucp import shc

    watched_args = []
    closed_change = []
    closed_handles = []
    log_path = tmp_path / "test_lauf.txt"
    views = [(stand_in.view(1, screen=41), 1), (stand_in.view(5), 2)]
    reads = iter(views)
    bridge_dir = tmp_path / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    (bridge_dir / "logik.lua").write_text(stand_in.BRIDGE, encoding="utf-8")
    woken = []

    class Kernel:
        @staticmethod
        def FindFirstChangeNotificationW(folder, subtree, what):
            watched_args.append((folder, subtree))
            return "change-%d" % len(watched_args)

        @staticmethod
        def FindNextChangeNotification(handle):
            return True

        @staticmethod
        def FindCloseChangeNotification(handle):
            closed_change.append(handle)
            return True

        @staticmethod
        def CloseHandle(handle):
            closed_handles.append(handle)
            return True

        @staticmethod
        def WaitForSingleObject(handle, how_long):
            return 258

    class User:
        @staticmethod
        def MsgWaitForMultipleObjects(count, handles, wait_all, how_long, wake_mask):
            woken.append(count)
            return 0 if len(woken) < len(views) else 1

    class Handles(list):
        def __mul__(self, count):
            return lambda *h: list(h)

    class Check:
        k32, u32, H = Kernel, User, Handles()
        FILE_NOTIFY = INFINITE = None
        BAD_HANDLE = object()

        @staticmethod
        def folder():
            return str(tmp_path)

        @staticmethod
        def game_process(base):
            return (4711, "proc-handle")

    class Channel:
        OUT = None

        @staticmethod
        def freigeben():
            pass

    class FailingPlayer:
        def __init__(self, *args, **more):
            self.stopped = False

        def step(self, view):
            if view["tick"] == 5:
                raise RuntimeError("boom-traceback-test")

        def closing(self):
            pass

        def leave(self):
            pass

    said = []
    monkeypatch.setattr(run, "LOG", str(log_path))
    monkeypatch.setattr(run, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(
        run,
        "load",
        lambda name, *p: Check if name == "start_check" else (_ for _ in ()).throw(OSError()),
    )
    monkeypatch.setattr(run, "say", said.append)
    monkeypatch.setattr(run, "only_one", lambda name: "lock-handle")
    monkeypatch.setattr(run, "building_table", lambda: TABLE)
    monkeypatch.setattr(run.Eye, "look", lambda self: next(reads) or (None, None))
    monkeypatch.setattr(run, "Player", FailingPlayer)
    monkeypatch.setattr(run, "MATCHES", str(tmp_path / "matches"))
    monkeypatch.setattr(run, "game_description", lambda base: dict(stand_in.GAME, folder=base))
    monkeypatch.setattr(run, "commit", lambda: "abc1234")
    monkeypatch.setattr(run, "hold_seats", lambda *a: ["held-fd"])
    monkeypatch.setattr(run, "release_seats", lambda held, b: held.clear())
    monkeypatch.setattr(run.atexit, "register", lambda *a: None)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-test")
    monkeypatch.setattr(shc, "share_channel", lambda: Channel)
    monkeypatch.setattr(shc, "empty_command_file", lambda: None)

    code = run.main([])
    assert code == 0
    # Watched bridge folder non-recursively (NOT base recursively!)
    assert watched_args == [(str(bridge_dir), False), (str(bridge_dir), False)]
    # All Win32 handles closed in finally!
    assert set(closed_change) == {"change-1", "change-2"}
    assert set(closed_handles) == {"proc-handle", "lock-handle"}
    # Channel command log closed and cleared!
    assert Channel.OUT is None
    # Traceback written to LOG while concise German line went to say()
    assert any("boom-traceback-test" in line for line in said)
    assert not any("Traceback" in line for line in said)
    assert "Traceback" in log_path.read_text(encoding="utf-8")


def test_load_caches_in_sys_modules_and_cleans_up_on_error(tmp_path, monkeypatch):
    mod_ok = tmp_path / "ok_mod.py"
    mod_ok.write_text("VALUE = 42\n", encoding="utf-8")
    mod_bad = tmp_path / "bad_mod.py"
    mod_bad.write_text("raise RuntimeError('fail')\n", encoding="utf-8")

    monkeypatch.setattr(run, "REPO", str(tmp_path))
    name_ok = "_neon_test_ok_mod"
    name_bad = "_neon_test_bad_mod"
    sys.modules.pop(name_ok, None)
    sys.modules.pop(name_bad, None)
    try:
        m1 = run.load(name_ok, "ok_mod.py")
        m2 = run.load(name_ok, "ok_mod.py")
        assert m1 is m2 and sys.modules[name_ok] is m1 and m1.VALUE == 42

        with pytest.raises(RuntimeError, match="fail"):
            run.load(name_bad, "bad_mod.py")
        assert name_bad not in sys.modules
    finally:
        sys.modules.pop(name_ok, None)
        sys.modules.pop(name_bad, None)


def test_survey_forwards_optional_roads_kwargs_and_uses_ways_reachable():
    p, said, notes, bridge, world, locked = stand_in.seated()
    look_calls = []
    again_calls = []
    reachable_calls = []

    class FutureWays:
        def footing(self, t, home, kind):
            return t

        def reachable(self, start, goals, team=None):
            reachable_calls.append((start, set(goals), team))
            return {g for g in goals if g[0] % 2 == 0}

        def ways(self, *a, **kw):
            raise AssertionError("should have used reachable() instead of ways()!")

    class FutureRoads:
        def __init__(self):
            self.map = FutureWays()

        def look(
            self,
            tick,
            buildings,
            keeps,
            ask,
            flames=None,
            gone=(),
            seed=None,
            map_name=None,
            load_epoch=None,
        ):
            look_calls.append((tick, seed, map_name, load_epoch))

        def again(self, sides, ask, tick=None):
            again_calls.append((sides, tick))

        def scene(self, *a, **kw):
            return None

    p.roads = FutureRoads()
    p.council.strikes = type("FakeStrikes", (), {"ground": [((10, 10), (20, 20))], "squads": []})()
    view = stand_in.view(55, seed=SEED, map_name="Green Haven")
    picture = {
        "enemies": [1],
        "allies": [],
        "keeps": {1: OTHER, 2: HOME},
        "houses": {1: object()},
        "kinds": {1: run.army.SLAVE},
        "lord_tiles": {},
        "hostile": {},
        "hostile_kinds": {},
        "positions": {},
    }
    seen = {"buildings": {"columns": [], "rows": []}, "flames": ""}
    p.survey(view, picture, seen)
    assert look_calls == [(55, SEED, "Green Haven", 0)]
    assert again_calls == [(((10, 10), (20, 20)), 55)]

    out = picture["ground"]([(100, 100), (101, 100)])
    assert out == [(100, 100), None]
    assert len(reachable_calls) == 1


def test_press_on_handles_both_4_tuple_and_5_tuple_own_lord_goals():
    p, said, notes, bridge, world, locked = stand_in.seated()
    sent_goals = {}

    class FakePress:
        def send_out(self, slot, goals):
            sent_goals[slot] = goals

        def stay(self, slot, tiles):
            pass

        def weave(self, slot, turns):
            pass

        def told(self, slot):
            return {}

    p.press = FakePress()
    p.council.goals = lambda: {
        10: ("attack", 500, True, None),
        11: ("attack", 999, False, None, True),
    }
    p.council.stays = lambda: {}
    p.council.weaves = lambda: {}
    p.press_on(100)
    assert sent_goals[p.slot][10] == hands.Goal("unit", 500, True, None)
    assert sent_goals[p.slot][11] == hands.Goal("unit", 999, False, None, True)


def test_main_exits_cleanly_on_wait_failed_and_closes_handles(monkeypatch, tmp_path):
    from selfaware.game.ucp import shc

    closed_change = []
    closed_handles = []
    released = []
    bridge_dir = tmp_path / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    (bridge_dir / "logik.lua").write_text(stand_in.BRIDGE, encoding="utf-8")

    class Kernel:
        @staticmethod
        def FindFirstChangeNotificationW(folder, subtree, what):
            return "change-handle"

        @staticmethod
        def FindNextChangeNotification(handle):
            return True

        @staticmethod
        def FindCloseChangeNotification(handle):
            closed_change.append(handle)
            return True

        @staticmethod
        def CloseHandle(handle):
            closed_handles.append(handle)
            return True

        @staticmethod
        def WaitForSingleObject(handle, how_long):
            return run.WAIT_FAILED

    class User:
        @staticmethod
        def MsgWaitForMultipleObjects(count, handles, wait_all, how_long, wake_mask):
            return run.WAIT_FAILED

    class Handles(list):
        def __mul__(self, count):
            return lambda *h: list(h)

    class Check:
        k32, u32, H = Kernel, User, Handles()
        FILE_NOTIFY = INFINITE = None
        BAD_HANDLE = object()

        @staticmethod
        def folder():
            return str(tmp_path)

        @staticmethod
        def game_process(base):
            return (4711, "proc-handle")

    class Channel:
        OUT = None

        @staticmethod
        def freigeben():
            pass

    class DummyPlayer:
        def __init__(self, *a, **kw):
            self.stopped = False
            self.closed_reasons = []

        def closing(self, reason="game_closed"):
            self.closed_reasons.append(reason)

        def leave(self):
            pass

    said = []
    monkeypatch.setattr(run, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(
        run,
        "load",
        lambda name, *p: Check if name == "start_check" else (_ for _ in ()).throw(OSError()),
    )
    monkeypatch.setattr(run, "say", said.append)
    monkeypatch.setattr(run, "only_one", lambda name: "lock-handle")
    monkeypatch.setattr(run, "building_table", lambda: TABLE)
    monkeypatch.setattr(run.Eye, "look", lambda self: (None, None))
    monkeypatch.setattr(run, "Player", DummyPlayer)
    monkeypatch.setattr(run, "MATCHES", str(tmp_path / "matches"))
    monkeypatch.setattr(run, "game_description", lambda base: dict(stand_in.GAME, folder=base))
    monkeypatch.setattr(run, "commit", lambda: "abc1234")
    monkeypatch.setattr(run, "hold_seats", lambda *a: ["held-fd"])
    monkeypatch.setattr(
        run, "release_seats", lambda held, b: released.append(list(held)) or held.clear()
    )
    monkeypatch.setattr(run.atexit, "register", lambda *a: None)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-test")
    monkeypatch.setattr(shc, "share_channel", lambda: Channel)
    monkeypatch.setattr(shc, "empty_command_file", lambda: None)

    assert run.main([]) == 1
    assert any("fehlgeschlagen" in line for line in said)
    assert released == [["held-fd"]]
    assert set(closed_handles) == {"proc-handle", "lock-handle"}
    assert len(closed_change) == 2
    assert Channel.OUT is None


def test_opus_review_regressions_deposit_cluster_snapshots_human_load_and_volley(monkeypatch):
    """Regression suite for Opus P0/P1 findings on neon-perf-audit-unify."""
    # 1. P0 #2: Quarry deposit cluster fallback finds valid deposit 52 tiles away when nearest tile is scrap
    scrap, good = (HOME[0] + 6, HOME[1]), (HOME[0] + 58, HOME[1])
    world = stand_in.World()
    bridge = CountingBridge()
    p = run.Player(bridge, TABLE, world, lambda _msg: None, slot=2, known=KNOWN)
    p.hands = hands.Hands(bridge, 2)
    p.home = HOME
    p.reach = 80
    p.deposits = {"stone": [scrap, good], "iron": []}
    p.known_places = {}

    def fake_place(entry, around, bad, reach, fits=None, known=None):
        if abs(around[0] - good[0]) <= reach and abs(around[1] - good[1]) <= reach:
            return good
        return None

    monkeypatch.setattr(p.hands, "place", fake_place)
    found = p.place_for(100, run.works.QUARRY, {"have": {}}, None)
    assert found is not None and found[0] == good

    # 2. P0 #3: Multi-seat snapshots are recorded independently per seat (never dropped for secondary seats)
    cache = run.MatchCache()
    notes3, notes4 = [], []
    p3 = run.Player(bridge, TABLE, world, lambda _msg: None, slot=3, known=KNOWN)
    p4 = run.Player(bridge, TABLE, world, lambda _msg: None, slot=4, known=KNOWN)
    p3.slot, p4.slot = 3, 4
    p3.match_cache = p4.match_cache = cache
    p3.note = lambda kind, tick, **kw: notes3.append((kind, tick))
    p4.note = lambda kind, tick, **kw: notes4.append((kind, tick))
    for t in (10, 20, 30):
        seen = {"due": True, "tick": t, "view_tick": t, "units": {}, "buildings": {}}
        p3.snapshot(seen)
        p4.snapshot(seen)
    assert notes3 == [("snapshot", 10), ("snapshot", 20), ("snapshot", 30)]
    assert notes4 == [("snapshot", 10), ("snapshot", 20), ("snapshot", 30)]

    # 3. P1 #2: Human seat (sat=False) returning from menu at a later tick triggers came_in()
    ph = run.Player(bridge, TABLE, world, lambda _msg: None, slot=1, known=KNOWN)
    ph.sat = False
    ph.last = stand_in.view(50, seed=SEED, map_name="Green Haven")
    ph.outside = True
    ph.outside_tick = 50
    later_save = stand_in.view(120, seed=SEED, map_name="Green Haven")
    assert ph.came_in(later_save) is True

    # 4. P1 #5: Mutating volley.RATES / volley.HARDER immediately takes effect in volley.rate()
    volley = run.load("samurai_volley", "ai", "brain", "volley.py")
    orig_harder = volley.HARDER[70]
    try:
        volley.HARDER[70] = 2.0
        assert abs(volley.rate(70, 8) - 2.0 * volley.RATES[volley.ARCHER][0][1]) < 1e-9
    finally:
        volley.HARDER[70] = orig_harder


def test_astra_fairness_hidden_assassin_history_traps_and_epoch_safe_press():
    """Regression suite for Astra P0 #2 (L0 fairness) and P0 #3 (epoch-safe quick hand)."""
    # 1. Hidden assassin history: varying hidden position before first visibility yields identical Watch & situation
    base_view = multiseat_view(100, samurai_slots=(2, 3))
    own_soldier = {"nr": 10, "owner": 2, "type": 70, "x": 133, "y": 268}
    hidden_a = {
        "nr": 99,
        "owner": 3,
        "type": run.situation.ASSASSIN,
        "x": 154,
        "y": 268,
    }  # dist 21 (hidden)
    hidden_b = {
        "nr": 99,
        "owner": 3,
        "type": run.situation.ASSASSIN,
        "x": 158,
        "y": 268,
    }  # dist 25 (hidden)
    shown_now = {
        "nr": 99,
        "owner": 3,
        "type": run.situation.ASSASSIN,
        "x": 153,
        "y": 268,
    }  # dist 20 (visible)
    w_a, w_b = run.watch.Watch(), run.watch.Watch()
    vis_a1 = run.situation.visible_units(base_view, [own_soldier, hidden_a], 2)
    vis_b1 = run.situation.visible_units(base_view, [own_soldier, hidden_b], 2)
    assert [u["nr"] for u in vis_a1] == [10] and [u["nr"] for u in vis_b1] == [10]
    w_a.look(100, vis_a1)
    w_b.look(100, vis_b1)
    vis_a2 = run.situation.visible_units(base_view, [own_soldier, shown_now], 2)
    vis_b2 = run.situation.visible_units(base_view, [own_soldier, shown_now], 2)
    moves_a = w_a.look(120, vis_a2)
    moves_b = w_b.look(120, vis_b2)
    assert moves_a == moves_b and 99 not in moves_a

    # 2. Death inference: hidden surviving assassin vs dead assassin yields identical see_fall()
    bridge = CountingBridge()
    world = stand_in.World()
    p_alive = run.Player(bridge, TABLE, world, lambda _m: None, slot=2, known=KNOWN)
    p_dead = run.Player(bridge, TABLE, world, lambda _m: None, slot=2, known=KNOWN)
    p_alive.his_shown = {99: 3}
    p_dead.his_shown = {99: 3}
    empty_pic = {"hostile": {}}
    p_alive.see_fall(empty_pic, run.situation.visible_units(base_view, [own_soldier, hidden_a], 2))
    p_dead.see_fall(empty_pic, run.situation.visible_units(base_view, [own_soldier], 2))
    assert p_alive.his_fell == p_dead.his_fell

    # 3. Hidden enemy type-67 killing pit excluded from layout.footprints() & door_is_free()
    b_table = {
        "columns": ["owner", "type", "x", "y"],
        "rows": [
            [3, 67, 202, 204],  # enemy hidden killing pit
            [2, 67, 190, 190],  # own killing pit (visible to owner)
        ],
    }
    built = run.layout.footprints(b_table, {67: 1}, me=2, allies=())
    assert (202, 204, 1) not in built and (190, 190, 1) in built
    assert run.layout.door_is_free((200, 200), 4, built) is True

    # 4. Opposing seat storm does NOT change another team's Seats.next_glance cadence (and round timing preserves castle share!)
    times = iter([10.0, 12.0])

    def mk(place, how, speak):
        pl = run.Player(bridge, TABLE, world, speak, slot=place, how=how, known=KNOWN)
        pl.glance = lambda _v: None
        return pl

    seats = run.Seats(
        mk,
        lambda _m: None,
        fresh=lambda: multiseat_view(100, samurai_slots=(2, 3)),
        clock=lambda: next(times),
    )
    seats.players = {2: mk(2, "shown", lambda _m: None), 3: mk(3, "shown", lambda _m: None)}
    seats._team_of = {2: 1, 3: 2}
    seats.fronts = {3: type("F", (), {"storms": True})()}
    seats.glance()
    # Whole round took 2.0s (10.0 -> 12.0): Seat 2 (team 1, no storm) waits full 2.0s (14.0),
    # while Seat 3 (team 2, storm) waits 0.25 * 2.0s = 0.5s (12.5)!
    assert abs(seats.next_glance[2] - 14.0) < 1e-9
    assert abs(seats.next_glance[3] - 12.5) < 1e-9

    # 5. Astra P0 #3: Press NEVER emits stale tick-500 attack (incl. OWN_LORD=True) on tick rewind to tick 5!
    sent = []
    hand = hands.Press(lambda cmds: (sent.extend(cmds), [])[1])
    goal = hands.Goal("unit", 55, True, own_lord=True)
    hand.send_out(2, {10: goal})
    hand.held = {10: (2, goal)}
    hand.looked = 500
    hand._again(5)
    assert not any("angriff" in cmd for cmd in sent), f"stale attack leaked across rewind: {sent}"
    assert hand.held == {}
    # And in Press.work(), tick rewind / match change atomically clears ALL pending orders (0 commands, 0 peeks!)
    sent.clear()
    hand2 = hands.Press(lambda cmds: (sent.extend(cmds), [])[1])
    hand2.send_out(2, {10: goal})
    hand2.held = {10: (2, goal)}
    hand2._view_sig = (SEED, "Green Haven")
    hand2._view_tick = 500
    assert hand2._sync_view(stand_in.view(5, seed=SEED, map_name="Green Haven")) is False
    assert hand2.out == {} and hand2.held == {} and sent == []

    # 6. Astra Re-Review P0 #2: cumulative seats_kept==1 resets ONCE on 0->1, NOT on every subsequent view!
    hand3 = hands.Press(lambda cmds: [])
    assert hand3._sync_view(stand_in.view(10, seed=SEED, map_name="Green Haven", kept=0)) is True
    assert hand3._sync_view(stand_in.view(20, seed=SEED, map_name="Green Haven", kept=1)) is False
    hand3.send_out(2, {10: goal})
    assert hand3._sync_view(stand_in.view(30, seed=SEED, map_name="Green Haven", kept=1)) is True
    assert 10 in hand3.out[2], "cumulative seats_kept==1 must not reset newly submitted goals"

    # 7. Astra Re-Review P0 #3: late brain publication from tick 500 rejected after rewind to tick 5!
    hand4 = hands.Press(lambda cmds: [])
    hand4._sync_view(stand_in.view(500, seed=SEED, map_name="Green Haven"))
    stale_epoch = hand4.epoch
    assert hand4._sync_view(stand_in.view(5, seed=SEED, map_name="Green Haven")) is False
    assert hand4.send_out(2, {10: goal}, epoch=stale_epoch, tick=500) is False
    assert hand4.stay(2, {10: (200, 200)}, epoch=stale_epoch, tick=500) is False
    assert hand4.weave(2, {10: [(200, 200)]}, epoch=stale_epoch, tick=500) is False
    assert (
        hand4.enlist(2, hands.Levy(70, 5, 50, 0, 0, 0, (1, "test")), epoch=stale_epoch, tick=500)
        is False
    )
    assert hand4.out == {} and hand4.stays == {} and hand4.weaves == {} and hand4.levies == {}

    # 8. Astra Re-Review P1 #2: synthetic nonzero enemy-pit entrance excluded from other_doors/far_doors
    pit_table = {
        "columns": ["number", "owner", "type", "x", "y", "entry_x", "entry_y", "fire"],
        "rows": [
            [1, 3, 67, 202, 204, 202, 205, 0],
            [2, 2, 67, 190, 190, 190, 191, 0],
        ],
    }
    p_doors = run.Player(bridge, TABLE, world, lambda _m: None, slot=2, known=KNOWN)
    p_doors.slot = 2
    p_doors._allies = ()
    p_doors.castle_seen(pit_table)
    assert (202, 205) not in (p_doors.other_doors or set())
    assert (202, 205) not in p_doors.far_doors
    assert (190, 191) in (p_doors.other_doors or set())
