"""2v2 Team Coordination & 4-Corner FFA Strategic Brain.

Strictly respects `docs/FAIRNESS.md`:
- F3 (`GCT_SEND_PLAYER_TO_PLAYER_REQUEST = 113`, `Param0 = 2`): resource/gold transfers
  are strictly permitted ONLY to verified teammates (`my_team > 0` and `target_team == my_team`);
  non-allies, enemies, self, and solo/FFA slots (`team == 0`) are unconditionally refused.
- R3 / F4 / F7 / F12: all 2v2 and 4-corner FFA decisions rely exclusively on publicly visible
  map information (unit positions/types, visible buildings/fortifications, visible combat
  activity, public troop losses, and visible Lord HP). Zero reads of enemy gold/stockpiles!
"""

from __future__ import annotations

import dataclasses
import importlib.util
import math
import os
import sys


def _load_loader():
    mod = sys.modules.get("samurai__loader") or sys.modules.get("ai._loader")
    if mod is not None:
        sys.modules.setdefault("samurai__loader", mod)
        return mod
    path = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_loader.py")
    )
    spec = importlib.util.spec_from_file_location("samurai__loader", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["samurai__loader"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        if sys.modules.get("samurai__loader") is mod:
            del sys.modules["samurai__loader"]
        raise
    return mod


_LOADER = _load_loader()
facts = _LOADER.load_facts()
fortress = _LOADER.beside(__file__, "fortress")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CAVALRY_UNITS = frozenset({facts.KNIGHT, facts.HORSE_ARCHER})
FAST_INTERCEPT_UNITS = frozenset({facts.KNIGHT, facts.HORSE_ARCHER, facts.ASSASSIN})
DEFAULT_UNIT_PACE = 16.0  # ticks per tile fallback (infantry)


def _dist(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _pace_of(unit_type: int) -> float:
    return float(facts.PACE.get(unit_type, DEFAULT_UNIT_PACE))


def _unit_power(unit_type: int) -> float:
    """Rough combat strength index derived from OpenSHC HP & melee/ranged catalog."""
    hp = float(facts.HEALTH.get(unit_type, 10000))
    melee_row = facts.MELEE.get(unit_type, {})
    dps = float(max(melee_row.values(), default=20)) if melee_row else 20.0
    ranged_bonus = 1.4 if unit_type in facts.RANGE else 1.0
    if unit_type == facts.SLAVE:
        return 0.25
    return max(0.3, math.sqrt((hp / 10000.0) * (dps / 40.0)) * ranged_bonus)


def is_verified_ally(
    sender_slot: int,
    target_slot: int,
    teams: dict[int, int] | None = None,
    my_team: int | None = None,
    allies: set[int] | list[int] | tuple[int, ...] | None = None,
) -> bool:
    """Return True iff `sender_slot` and `target_slot` are distinct verified teammates (`team > 0`).

    Handles both full team dicts (containing `sender_slot`) AND `situation.py:399`'s `teams` dict
    where the acting seat is omitted (via explicit `my_team` or `allies` list). Team 0 (solo/FFA)
    is ALWAYS rejected even if listed in `allies`.
    """
    if sender_slot == target_slot or sender_slot < 1 or target_slot < 1:
        return False
    team_map = teams or {}
    if target_slot in team_map and int(team_map[target_slot]) <= 0:
        return False
    sender_team: int | None
    if my_team is not None:
        sender_team = int(my_team)
    elif sender_slot in team_map:
        sender_team = int(team_map[sender_slot])
    else:
        sender_team = None

    if sender_team is not None:
        if sender_team <= 0:
            return False
        if target_slot in team_map:
            return int(team_map[target_slot]) == sender_team
        return allies is not None and target_slot in allies

    if allies is not None and target_slot in allies:
        if target_slot in team_map:
            return int(team_map[target_slot]) > 0
        return True
    return False


# ---------------------------------------------------------------------------
# 1. 2v2 Proactive ETA-Based Ally Relief (Including Ranged & Cavalry Intercept)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class AllyReliefPlan:
    """Proactive 2v2 relief dispatch to intercept threats against an ally's keep/lord."""

    ally_slot: int
    urgent: bool
    enemy_eta: float
    our_eta: float
    full_force_eta: float
    intercept_tile: tuple[int, int]
    unit_ids: tuple[int, ...]
    includes_ranged: bool
    includes_cavalry: bool
    power_deficit: float
    reason: str


def plan_ally_relief(
    me: int,
    my_keep: tuple[int, int],
    teams: dict[int, int],
    keeps: dict[int, tuple[int, int]],
    my_units: list[dict],
    enemy_bands: list[dict],
    ally_defense_power: dict[int, float],
    ally_lord_hp_ratio: dict[int, float] | None = None,
    own_lord_in_danger: bool = False,
    threat_radius: float = float(facts.THREAT_RADIUS),
    my_team: int | None = None,
    allies: set[int] | list[int] | tuple[int, ...] | None = None,
) -> list[AllyReliefPlan]:
    """Dispatch proactive ETA-based relief (including ranged & cavalry intercept) to threatened allies.

    - Never abandons own keep if `own_lord_in_danger` is True.
    - Works with both full `teams` maps and `situation.py:399` `teams` dicts omitting `me`
      (via `my_team` or `allies`).
    - Uses observed `band["ticks"]` when provided by `situation.py`/`watch.py`.
    - Computes friendly interceptor ETA strictly to the **selected intercept point**.
    """
    if own_lord_in_danger or not my_units or not enemy_bands:
        return []

    ally_slots = [
        slot
        for slot in sorted(keeps)
        if is_verified_ally(me, slot, teams, my_team=my_team, allies=allies)
    ]
    if not ally_slots:
        return []

    lord_hp = ally_lord_hp_ratio or {}
    # Pool of mobile defenders not locked at our keep (keep 25% reserve at home)
    pool = sorted(
        my_units,
        key=lambda u: (
            0 if int(u["type"]) in CAVALRY_UNITS else (1 if int(u["type"]) in facts.RANGE else 2),
            _pace_of(int(u["type"])),
            int(u["nr"]),
        ),
    )
    max_sendable = max(1, int(math.ceil(len(pool) * 0.75))) if len(pool) >= 2 else len(pool)
    available = list(pool[:max_sendable])
    plans: list[AllyReliefPlan] = []

    for ally in ally_slots:
        if not available:
            break
        ally_keep = tuple(keeps[ally])
        threatening = []
        for band in enemy_bands:
            bpos = tuple(band["centre"])
            d_ally = _dist(bpos, ally_keep)
            heads = band.get("heads_for")
            if heads == ally or d_ally <= threat_radius * 1.5:
                band_power = float(
                    band.get(
                        "power",
                        sum(
                            count * _unit_power(int(k))
                            for k, count in (band.get("kinds") or {}).items()
                        ),
                    )
                )
                if band_power <= 0.0:
                    band_power = float(len(band.get("units", ())))
                observed_ticks = band.get("ticks")
                if observed_ticks is not None and (heads is None or heads == ally):
                    eta = max(0.0, float(observed_ticks))
                else:
                    pace = float(band.get("pace", DEFAULT_UNIT_PACE))
                    eta = (
                        max(0.0, d_ally - threat_radius * 0.25) * pace
                        if d_ally > threat_radius * 0.25
                        else 0.0
                    )
                threatening.append((eta, band_power, bpos))

        if not threatening:
            continue

        total_enemy_power = sum(p for _, p, _ in threatening)
        ally_power = float(ally_defense_power.get(ally, 0.0))
        ally_wounded = float(lord_hp.get(ally, 1.0)) < 0.70
        # Need extra safety margin (1.25x enemy power, 1.5x if ally lord is already wounded)
        required_power = total_enemy_power * (1.50 if ally_wounded else 1.25)
        deficit = required_power - ally_power
        if deficit <= 0.0 and not ally_wounded:
            continue
        if deficit <= 0.0 and ally_wounded:
            deficit = total_enemy_power * 0.5

        earliest_eta, _, lead_enemy_pos = min(threatening, key=lambda item: item[0])

        # Compute intercept tile FIRST so friendly ETA measures true travel to the intercept point!
        if _dist(lead_enemy_pos, ally_keep) > 8.0:
            ix = round(ally_keep[0] * 0.65 + lead_enemy_pos[0] * 0.35)
            iy = round(ally_keep[1] * 0.65 + lead_enemy_pos[1] * 0.35)
            intercept = (ix, iy) if fortress.on_map((ix, iy)) else ally_keep
        else:
            intercept = ally_keep

        # Select fastest interceptors to the selected intercept point (cavalry + ranged + melee)
        def _unit_eta(u: dict, target_tile: tuple[int, int] = intercept) -> float:
            utype = int(u["type"])
            upos = (int(u["x"]), int(u["y"]))
            reach = float(facts.RANGE.get(utype, 0))
            eff_dist = max(0.0, _dist(upos, target_tile) - reach * 0.75)
            return eff_dist * _pace_of(utype)

        available.sort(key=lambda u: (_unit_eta(u), int(u["nr"])))
        chosen: list[dict] = []
        sent_power = 0.0
        for u in available:
            chosen.append(u)
            sent_power += _unit_power(int(u["type"]))
            if sent_power >= deficit:
                break

        if not chosen:
            continue

        # Remove dispatched units from shared pool
        chosen_ids = {int(u["nr"]) for u in chosen}
        available = [u for u in available if int(u["nr"]) not in chosen_ids]

        unit_etas = [_unit_eta(u) for u in chosen]
        vanguard_eta = min(unit_etas)
        full_eta = max(unit_etas)
        has_ranged = any(int(u["type"]) in facts.RANGE for u in chosen)
        has_cavalry = any(int(u["type"]) in CAVALRY_UNITS for u in chosen)
        urgent = earliest_eta <= 400.0 or ally_wounded
        reason = (
            "ally_lord_wounded_emergency"
            if ally_wounded
            else ("proactive_eta_intercept" if earliest_eta > 0 else "ally_keep_under_siege")
        )
        plans.append(
            AllyReliefPlan(
                ally_slot=ally,
                urgent=urgent,
                enemy_eta=earliest_eta,
                our_eta=vanguard_eta,
                full_force_eta=full_eta,
                intercept_tile=intercept,
                unit_ids=tuple(sorted(chosen_ids)),
                includes_ranged=has_ranged,
                includes_cavalry=has_cavalry,
                power_deficit=deficit,
                reason=reason,
            )
        )

    plans.sort(key=lambda p: (not p.urgent, p.enemy_eta, p.ally_slot))
    return plans


# ---------------------------------------------------------------------------
# 2. 2v2 Hammer & Anvil Pinning Synchronization
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class HammerAnvilPlan:
    """Synchronized flanking strike timing while an ally pins enemy defenders."""

    target_enemy: int
    ally_slot: int
    anvil_angle_deg: float
    hammer_angle_deg: float
    flank_entry_tile: tuple[int, int]
    ally_eta: float
    our_eta: float
    launch_now: bool
    wait_ticks: int
    reason: str


def plan_hammer_and_anvil(
    our_force_pos: tuple[int, int],
    target_enemy: int,
    enemy_keep: tuple[int, int],
    ally_slot: int,
    ally_force_pos: tuple[int, int],
    ally_engaged: bool = False,
    our_pace: float = 12.0,
    ally_pace: float = 16.0,
    sync_window_ticks: float = 150.0,
    flank_radius: int = 22,
) -> HammerAnvilPlan:
    """Coordinate a Hammer & Anvil flank synchronized with an ally pinning enemy defenders.

    - Computes the anvil approach angle (`ally_force_pos -> enemy_keep`).
    - Picks a flanking hammer entry tile on the exposed rear/side (`>= 90°` off the anvil axis)
      closest to `our_force_pos`.
    - Synchronizes timing: launches immediately if ally is already engaged (`ally_engaged=True`)
      or our ETA matches/exceeds the ally's ETA within `sync_window_ticks`; otherwise returns
      exact `wait_ticks` so our fast hammer hits right as the ally pins the enemy front line!
    """
    anvil_dx = ally_force_pos[0] - enemy_keep[0]
    anvil_dy = ally_force_pos[1] - enemy_keep[1]
    anvil_rad = math.atan2(anvil_dy, anvil_dx) if (anvil_dx or anvil_dy) else 0.0
    anvil_deg = math.degrees(anvil_rad) % 360.0

    # Evaluate flanking candidate angles (+120°, -120°, +180° opposite the anvil!)
    best_flank = enemy_keep
    best_deg = (anvil_deg + 180.0) % 360.0
    best_dist = math.inf
    for offset_deg in (180.0, 120.0, -120.0, 95.0, -95.0):
        cand_rad = anvil_rad + math.radians(offset_deg)
        fx = round(enemy_keep[0] + math.cos(cand_rad) * flank_radius)
        fy = round(enemy_keep[1] + math.sin(cand_rad) * flank_radius)
        if not fortress.on_map((fx, fy)):
            continue
        d = _dist(our_force_pos, (fx, fy))
        if d < best_dist:
            best_dist = d
            best_flank = (fx, fy)
            best_deg = math.degrees(cand_rad) % 360.0

    ally_eta = 0.0 if ally_engaged else _dist(ally_force_pos, enemy_keep) * ally_pace
    our_eta = _dist(our_force_pos, best_flank) * our_pace

    if ally_engaged:
        return HammerAnvilPlan(
            target_enemy=target_enemy,
            ally_slot=ally_slot,
            anvil_angle_deg=anvil_deg,
            hammer_angle_deg=best_deg,
            flank_entry_tile=best_flank,
            ally_eta=0.0,
            our_eta=our_eta,
            launch_now=True,
            wait_ticks=0,
            reason="ally_pinning_defenders_strike_flank",
        )

    lead_gap = ally_eta - our_eta
    if lead_gap <= sync_window_ticks:
        return HammerAnvilPlan(
            target_enemy=target_enemy,
            ally_slot=ally_slot,
            anvil_angle_deg=anvil_deg,
            hammer_angle_deg=best_deg,
            flank_entry_tile=best_flank,
            ally_eta=ally_eta,
            our_eta=our_eta,
            launch_now=True,
            wait_ticks=0,
            reason="synchronized_hammer_launch",
        )

    return HammerAnvilPlan(
        target_enemy=target_enemy,
        ally_slot=ally_slot,
        anvil_angle_deg=anvil_deg,
        hammer_angle_deg=best_deg,
        flank_entry_tile=best_flank,
        ally_eta=ally_eta,
        our_eta=our_eta,
        launch_now=False,
        wait_ticks=int(round(lead_gap - sync_window_ticks)),
        reason="hold_hammer_for_anvil_sync",
    )


# ---------------------------------------------------------------------------
# 2b. Active-Ally Weighting in 2v2 (Opus Wave 14 #5)
# ---------------------------------------------------------------------------


def compute_active_ally_weight(
    ally_units: list[dict],
    ally_keeps: dict[int, tuple[int, int]],
    enemy_keeps: dict[int, tuple[int, int]],
    *,
    prev_positions: dict[int, tuple[int, int]] | None = None,
    home_radius: float = float(facts.THREAT_RADIUS),
) -> dict[str, float]:
    """Weight allied combat units by whether they are actively advancing/engaging near the front.

    Never blindly credits 50% of an ally army sitting idle inside its own keep!
    Returns `{"effective_power", "active_units", "idle_units", "effective_ratio"}`.
    """
    if not ally_units:
        return {
            "effective_power": 0.0,
            "active_units": 0.0,
            "idle_units": 0.0,
            "effective_ratio": 0.0,
        }
    prev = prev_positions or {}
    e_pts = [tuple(pt) for pt in enemy_keeps.values()]
    total_power = 0.0
    weighted_power = 0.0
    active_cnt = 0
    idle_cnt = 0

    for u in ally_units:
        ut = int(u.get("type", 0))
        if ut == facts.LORD:
            continue
        pos = (int(u["x"]), int(u["y"]))
        owner = int(u.get("owner", 0))
        a_keep = ally_keeps.get(owner)
        p_u = _unit_power(ut)
        total_power += p_u

        is_fighting = bool(u.get("is_fighting") or u.get("fights") is not None)
        d_enemy = min((_dist(pos, ep) for ep in e_pts), default=1e9)
        d_own = _dist(pos, a_keep) if a_keep is not None else 1e9
        keep_to_enemy = (
            min((_dist(a_keep, ep) for ep in e_pts), default=1e9) if a_keep is not None else 1e9
        )

        moving_toward_front = False
        nr = u.get("nr")
        if nr is not None and int(nr) in prev and e_pts:
            prev_pos = prev[int(nr)]
            prev_d_enemy = min(_dist(prev_pos, ep) for ep in e_pts)
            if prev_d_enemy - d_enemy >= 2.0:
                moving_toward_front = True

        if is_fighting:
            w = 0.70
        elif d_enemy <= home_radius * 2.0:
            w = 0.65
        elif d_own > home_radius and (moving_toward_front or d_enemy < keep_to_enemy - 10.0):
            w = 0.50
        elif moving_toward_front:
            w = 0.40
        else:
            w = 0.0

        if w > 0.0:
            active_cnt += 1
            weighted_power += p_u * w
        else:
            idle_cnt += 1

    ratio = weighted_power / max(1e-6, total_power) if total_power > 0.0 else 0.0
    return {
        "effective_power": round(weighted_power, 4),
        "active_units": float(active_cnt),
        "idle_units": float(idle_cnt),
        "effective_ratio": round(ratio, 4),
    }


# ---------------------------------------------------------------------------
# 3. `FAIRNESS.md` F3 Allied-Only Resource Transfer (`GCT = 113`)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class TributeDecision:
    """Validated F3 allied resource transfer decision (`GCT_SEND_GOODS = 113`, `Param0 = 2`)."""

    allowed: bool
    sender_slot: int
    receiver_slot: int
    ware: int
    amount: int
    command_code: int = facts.GCT_SEND_GOODS
    p2p_kind: int = facts.P2P_SEND_GOODS
    reason: str = ""


def validate_f3_allied_transfer(
    sender_slot: int,
    receiver_slot: int,
    teams: dict[int, int],
    ware: int,
    amount: int,
    sender_stock: int,
    my_team: int | None = None,
    allies: set[int] | list[int] | tuple[int, ...] | None = None,
) -> TributeDecision:
    """Strictly enforce `docs/FAIRNESS.md` F3: `GCT = 113` ONLY to verified teammates!"""
    if sender_slot == receiver_slot:
        return TributeDecision(
            False, sender_slot, receiver_slot, ware, 0, reason="self_transfer_refused"
        )
    if not is_verified_ally(sender_slot, receiver_slot, teams, my_team=my_team, allies=allies):
        return TributeDecision(
            False, sender_slot, receiver_slot, ware, 0, reason="fairness_f3_non_ally_refused"
        )
    if ware < 2 or ware > 24 or ware in (5, 8):
        return TributeDecision(False, sender_slot, receiver_slot, ware, 0, reason="invalid_ware")
    qty = int(amount)
    if qty <= 0:
        return TributeDecision(
            False, sender_slot, receiver_slot, ware, 0, reason="non_positive_amount"
        )
    if int(sender_stock) < qty:
        return TributeDecision(
            False, sender_slot, receiver_slot, ware, 0, reason="insufficient_stock"
        )
    return TributeDecision(
        True, sender_slot, receiver_slot, ware, qty, reason="verified_ally_f3_ok"
    )


def plan_allied_tribute(
    sender_slot: int,
    teams: dict[int, int],
    sender_goods: dict[int, int],
    requests: list[dict],
    reserves: dict[int, int] | None = None,
    my_team: int | None = None,
    allies: set[int] | list[int] | tuple[int, ...] | None = None,
) -> list[TributeDecision]:
    """Evaluate resource transfer requests, keeping safety reserves and strictly refusing non-allies."""
    keep = dict(reserves or {})
    pool = {int(k): int(v) for k, v in sender_goods.items()}
    decisions: list[TributeDecision] = []

    ordered = sorted(requests, key=lambda r: (-float(r.get("urgency", 1.0)), int(r["to"])))
    for req in ordered:
        receiver = int(req["to"])
        ware = int(req["ware"])
        wanted = int(req["amount"])
        if not is_verified_ally(sender_slot, receiver, teams, my_team=my_team, allies=allies):
            decisions.append(
                validate_f3_allied_transfer(
                    sender_slot,
                    receiver,
                    teams,
                    ware,
                    wanted,
                    pool.get(ware, 0),
                    my_team=my_team,
                    allies=allies,
                )
            )
            continue
        spare = max(0, pool.get(ware, 0) - int(keep.get(ware, 0)))
        send_qty = min(wanted, spare)
        if send_qty <= 0:
            decisions.append(
                TributeDecision(
                    False, sender_slot, receiver, ware, 0, reason="no_surplus_above_reserve"
                )
            )
            continue
        dec = validate_f3_allied_transfer(
            sender_slot,
            receiver,
            teams,
            ware,
            send_qty,
            pool.get(ware, 0),
            my_team=my_team,
            allies=allies,
        )
        if dec.allowed:
            pool[ware] = pool.get(ware, 0) - dec.amount
        decisions.append(dec)
    return decisions


# ---------------------------------------------------------------------------
# 4. 4-Corner FFA Strategy: Threat/Inactivity, Sandwich Lock & Wounded-Lord Snipe
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class FfaOpponentState:
    """Strictly visible/fair public snapshot of one FFA rival (`FAIRNESS.md` R3/F7/F12)."""

    slot: int
    keep: tuple[int, int]
    visible_army: float
    fortification_score: float  # visible towers/walls/ballistas/moat
    visible_economy: float  # visible workplaces/farms/quarries/mills
    lord_hp: int
    lord_max_hp: int
    ticks_since_combat: int = 0
    approaching_us: bool = False
    alive: bool = True
    field_threat: float = 0.0  # visible field fighters genuinely pressuring our territory
    pressure_dist: float | None = None  # nearest enemy field force distance to our keep
    has_spatial_telemetry: bool = False  # True when caller populated field_threat/pressure_dist


@dataclasses.dataclass(frozen=True)
class FfaTargetScore:
    """Target priority in a 4-corner FFA match."""

    slot: int
    priority: float
    boomer_urgency: float
    bunker_penalty: float
    snipe_bonus: float
    reason: str


def score_ffa_targets(
    my_keep: tuple[int, int],
    opponents: list[FfaOpponentState],
    our_army_power: float,
    *,
    current_target: int | None = None,
    switch_hysteresis: float = 0.15,
) -> list[FfaTargetScore]:
    """Rank FFA opponents using distance decay, army/bunker cost, boomer urgency, wounded-lord
    snipe bonus, and optional switching hysteresis (`current_target`, `switch_hysteresis`).

    In 4-corner FFA:
    - Punishes unchecked passive boomers while avoiding costly bunker attrition.
    - Applies smooth distance decay so a reachable 6-archer neighbor at 60 tiles beats a
      5-archer opponent 300 tiles across the map, while still prioritizing a soft passive boomer
      over an impenetrable bunker.
    - Adds strong `snipe_bonus` when a rival's lord is visibly wounded (`FAIRNESS.md` F12).
    - When `current_target` is alive, grants a hysteresis retention bonus so 1-unit noise never
      flips targets back and forth.
    """
    living = [opp for opp in opponents if opp.alive]
    if not living:
        return []

    avg_eco = sum(o.visible_economy for o in living) / len(living)
    raw_entries: list[tuple[FfaOpponentState, float, float, float, float, str]] = []

    for opp in living:
        dist = max(20.0, _dist(my_keep, opp.keep))
        hp_ratio = min(1.0, max(0.0, opp.lord_hp / max(1, opp.lord_max_hp)))

        # Passive boomer score: above-average visible economy + long inactivity + low fortress
        inactivity_factor = min(2.5, opp.ticks_since_combat / 1600.0)
        eco_ratio = opp.visible_economy / max(1.0, avg_eco)
        softness = 1.0 / (1.0 + opp.fortification_score / 25.0)
        boomer_urgency = eco_ratio * (0.4 + inactivity_factor) * (0.6 + softness) * 35.0

        # Bunker & defender bulk penalty relative to our army power
        defense_bulk = opp.fortification_score + opp.visible_army * 1.4
        overcommit_ratio = defense_bulk / max(1.0, our_army_power)
        bunker_penalty = (
            max(0.0, overcommit_ratio - 0.8) * 32.0
            + opp.fortification_score * 0.45
            + opp.visible_army * 0.35
        )

        # Wounded lord opportunism bonus (strongly rewards finishing crippled lords!)
        snipe_bonus = (1.0 - hp_ratio) * 65.0 if hp_ratio < 0.75 else 0.0

        # Smooth distance decay: 60 tiles -> +27.3, 150 tiles -> +14.8, 300 tiles -> +8.1
        distance_term = 38.0 / (1.0 + max(0.0, dist - 40.0) / 80.0)

        priority = boomer_urgency + snipe_bonus + distance_term - bunker_penalty
        if snipe_bonus >= 25.0:
            reason = "wounded_lord_opportunity"
        elif boomer_urgency > bunker_penalty + 15.0:
            reason = "disrupt_passive_boomer"
        elif bunker_penalty > boomer_urgency:
            reason = "avoid_fortress_attrition"
        else:
            reason = "balanced_ffa_target"

        raw_entries.append((opp, priority, boomer_urgency, bunker_penalty, snipe_bonus, reason))

    # Apply target-switching hysteresis to `current_target` when alive so 1-unit fluctuations
    # never ping-pong targets across consecutive ticks.
    hyst = max(0.0, float(switch_hysteresis))
    results: list[FfaTargetScore] = []
    for opp, priority, boomer_urgency, bunker_penalty, snipe_bonus, reason in raw_entries:
        eff_priority = priority
        if current_target is not None and opp.slot == int(current_target) and hyst > 0.0:
            eff_priority = priority + max(4.0, abs(priority) * hyst)
        results.append(
            FfaTargetScore(
                slot=opp.slot,
                priority=eff_priority,
                boomer_urgency=boomer_urgency,
                bunker_penalty=bunker_penalty,
                snipe_bonus=snipe_bonus,
                reason=reason,
            )
        )

    results.sort(key=lambda r: (-r.priority, r.slot))
    return results


@dataclasses.dataclass(frozen=True)
class SandwichAssessment:
    """4-corner FFA sandwich detection: castle-first defensive lock when pinched by >= 2 neighbors."""

    sandwiched: bool
    castle_first_lock: bool
    suppress_offense: bool
    active_neighbors: tuple[int, ...]
    defense_budget_ratio: float
    reason: str


def evaluate_ffa_sandwich(
    my_keep: tuple[int, int],
    opponents: list[FfaOpponentState],
    active_combat_window: int = 1600,
    neighbor_radius: float = 220.0,
    min_field_pressure: float = 5.0,
    pressure_radius: float = 110.0,
) -> SandwichAssessment:
    """Activate castle-first defensive lock when pinched by two or more active neighbors.

    Requires genuine approaching/hostile threats moving toward our keep or real multi-front
    field pressure near our castle/territory — never triggers merely because two neighbors
    each have 1-2 idle units standing in the field or garrisoned at their own keeps.
    """
    pressuring: list[FfaOpponentState] = []
    for opp in opponents:
        if not opp.alive:
            continue
        d = _dist(my_keep, opp.keep)
        if opp.approaching_us:
            # Ignore a lone stray approaching raider (< 3 units) unless backed by real force
            is_active = opp.visible_army >= 3.0 or opp.field_threat >= 3.0
        elif opp.has_spatial_telemetry or opp.pressure_dist is not None or opp.field_threat > 0.0:
            # Spatial field telemetry present: require genuine pressuring field army near our side!
            near_us = opp.pressure_dist is not None and opp.pressure_dist <= pressure_radius
            is_active = (
                opp.field_threat >= min_field_pressure
                and near_us
                and opp.ticks_since_combat <= active_combat_window
            )
        else:
            is_active = (
                d <= neighbor_radius
                and opp.visible_army >= 8.0
                and opp.ticks_since_combat <= active_combat_window
            )
        if is_active:
            pressuring.append(opp)

    if len(pressuring) < 2:
        return SandwichAssessment(
            sandwiched=False,
            castle_first_lock=False,
            suppress_offense=False,
            active_neighbors=tuple(sorted(o.slot for o in pressuring)),
            defense_budget_ratio=0.35,
            reason="single_or_no_active_front",
        )

    # Check angular spread across active neighbors (pinched from distinct axes or multiple attackers)
    angles = [math.atan2(o.keep[1] - my_keep[1], o.keep[0] - my_keep[0]) for o in pressuring]
    max_angle_sep = 0.0
    for i in range(len(angles)):
        for j in range(i + 1, len(angles)):
            diff = abs(angles[i] - angles[j]) % (2.0 * math.pi)
            sep = math.degrees(min(diff, 2.0 * math.pi - diff))
            max_angle_sep = max(max_angle_sep, sep)

    approaching_count = sum(1 for o in pressuring if o.approaching_us)
    if approaching_count >= 2 or max_angle_sep >= 45.0:
        return SandwichAssessment(
            sandwiched=True,
            castle_first_lock=True,
            suppress_offense=True,
            active_neighbors=tuple(sorted(o.slot for o in pressuring)),
            defense_budget_ratio=0.75,
            reason=f"sandwiched_by_{len(pressuring)}_neighbors_lock_castle_first",
        )

    return SandwichAssessment(
        sandwiched=False,
        castle_first_lock=False,
        suppress_offense=False,
        active_neighbors=tuple(sorted(o.slot for o in pressuring)),
        defense_budget_ratio=0.45,
        reason="collinear_pressure_manageable",
    )


@dataclasses.dataclass(frozen=True)
class SnipeOpportunity:
    """Opportunistic wounded-lord kill detector in 4-corner FFA (`FAIRNESS.md` F12)."""

    target_slot: int
    lord_hp_ratio: float
    required_strike_power: float
    available_strike_power: float
    eta_ticks: float
    score: float
    execute: bool
    reason: str


def detect_wounded_lord_snipe(
    strike_origin: tuple[int, int],
    available_strike_power: float,
    opponents: list[FfaOpponentState],
    strike_pace: float = 12.0,
    max_lord_hp_ratio: float = 0.65,
    max_eta_ticks: float = 2800.0,
) -> SnipeOpportunity | None:
    """Detect an opportunistic wounded-lord finish using visible Lord HP (`FAIRNESS.md` F12)."""
    candidates: list[SnipeOpportunity] = []
    for opp in opponents:
        if not opp.alive or opp.lord_max_hp <= 0 or opp.lord_hp <= 0:
            continue
        hp_ratio = opp.lord_hp / opp.lord_max_hp
        if hp_ratio > max_lord_hp_ratio:
            continue
        eta = _dist(strike_origin, opp.keep) * strike_pace
        if eta > max_eta_ticks:
            continue
        # Required strike power scales with remaining lord HP + local visible defenders + fortress
        required = 6.0 * hp_ratio + opp.visible_army * 0.75 + opp.fortification_score * 0.20
        can_finish = available_strike_power >= required * 1.15
        score = (
            ((1.0 - hp_ratio) * 100.0)
            * (available_strike_power / max(1.0, required))
            / max(1.0, eta / 400.0)
        )
        candidates.append(
            SnipeOpportunity(
                target_slot=opp.slot,
                lord_hp_ratio=hp_ratio,
                required_strike_power=required,
                available_strike_power=available_strike_power,
                eta_ticks=eta,
                score=score,
                execute=can_finish,
                reason="snipe_wounded_lord" if can_finish else "insufficient_strike_power",
            )
        )

    if not candidates:
        return None
    candidates.sort(key=lambda c: (not c.execute, -c.score, c.eta_ticks, c.target_slot))
    return candidates[0]


if __name__ in sys.modules:
    sys.modules.setdefault("samurai_diplomacy", sys.modules[__name__])
