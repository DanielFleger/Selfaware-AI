"""A wave of her assassins, played forward before anybody goes in: what falls, and what it costs all of them together.

What Daniel said on 26.12.2026 of the strikes of the night: they trickle in one by one, and that is why they fall. Measured in
the replay of all 73 strikes (belege/2026-12-26_raubzug, nachspiel_verlauf.py): when the first houses were down, one to four men
at a time went for the next ones, and all of his 20 to 30 shooters shot at them - eight died for the last three houses.

One rule of the game makes the difference: a shooter shoots at one man at a time. So a troop loses in a tick what those
shooters take who see any of its men, whether two or twenty of them are there. Whoever is at work while the others are costs
next to nothing more; whoever is there alone costs as much as all of them.

Fire    step by step the shooters who have somebody in their line, and what one man more would add to that
plan()  which houses a wave goes at and with how many men, all of them arriving at the same time; nothing when it costs more
        than it brings. Of all waves the one that brings most for the time it takes

Why the time counts. In probe 16 (26.12.2026) the first waves went at the houses behind the castle, which cost least: the first
blow fell 2,100 ticks after they had gathered before it. No house had fallen at tick 5,000, in the matches before 8 to 18, and
the Snakes had 84 soldiers at tick 20,000 instead of 8 to 48 (belege/2026-12-26_raubzug/was_wirkt.txt).

Nothing here talks to the game and nothing here knows the map: strike.py brings the ways and says who goes."""

import importlib.util
import math
import os
import sys
from array import array


def _load_native():
    mod = sys.modules.get("samurai__native") or sys.modules.get("ai._native")
    if mod is not None:
        return mod
    loader = sys.modules.get("samurai__loader") or sys.modules.get("ai._loader")
    if loader is None:
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_loader.py"
        )
        if not os.path.isfile(path):
            return None
        spec = importlib.util.spec_from_file_location("samurai__loader", path)
        if spec is None or spec.loader is None:
            return None
        loader = importlib.util.module_from_spec(spec)
        sys.modules["samurai__loader"] = loader
        try:
            spec.loader.exec_module(loader)
        except BaseException:
            sys.modules.pop("samurai__loader", None)
            return None
    return loader.load_native()


_native = _load_native()

STEP = 64  # source: own choice SAI 26.12.2026 - ticks of one step played forward: four tiles on the march
# Ticks from the last house of a wave until they think of the next one: out of sight, and together again. source: own choice SAI
# 26.12.2026 - with 800 the same file has nothing else to tell
AFTER = 300
# She compares a wave at what lies so many ticks' march from them, one at what lies within twice that, and so on. source: own choice
# SAI 26.12.2026 - twenty tiles
STRETCH = 320


def _rle_nonzero(line):
    """Run-length encode non-zero segments of `line` as `[(start, end, val), ...]`."""
    runs = []
    n = len(line)
    i = 0
    while i < n:
        v = line[i]
        if v:
            j = i + 1
            while j < n and line[j] == v:
                j += 1
            runs.append((i, j, v))
            i = j
        else:
            i += 1
    return runs


class Fire:
    """The shooters who have somebody in their line, as cover.Scene.marks tells of them, for each step from now on, and how many
    men they see then."""

    def __init__(self, hits, lines=()):
        self.hits = (
            hits  # (marks, men) -> the health so many men lose to them in a tick (cover.Scene.fire)
        )
        self.marks, self.men = [], []
        self._base = None
        self._runs = None
        self._run_bases = None
        owner = getattr(hits, "__self__", None)
        if owner is not None and getattr(hits, "__name__", None) == "fire":
            self._base_fn = getattr(owner, "_fire_base", None)
            self._eval_fn = getattr(owner, "_fire_with_base", None)
        else:
            self._base_fn = None
            self._eval_fn = None
        for line in lines:
            self.add(line)

    def add(self, line):
        """One man more: `line` has the shooters who see him at each step."""
        marks, men = self.marks, self.men
        diff = len(line) - len(marks)
        if diff > 0:
            zeros = [0] * diff
            marks.extend(zeros)
            men.extend(zeros)
        for at, who in enumerate(line):
            if who:
                marks[at] |= who
                men[at] += 1
        self._base = None
        self._runs = None
        self._run_bases = None

    def _clone_with_line(self, line):
        """Fast copy of this Fire with one additional `line` added."""
        out = Fire.__new__(Fire)
        out.hits = self.hits
        out._base_fn = self._base_fn
        out._eval_fn = self._eval_fn
        marks = self.marks[:]
        men = self.men[:]
        diff = len(line) - len(marks)
        if diff > 0:
            zeros = [0] * diff
            marks.extend(zeros)
            men.extend(zeros)
        for at, who in enumerate(line):
            if who:
                marks[at] |= who
                men[at] += 1
        out.marks = marks
        out.men = men
        out._base = None
        out._runs = None
        out._run_bases = None
        return out

    def _add_aggregated(self, h_marks, h_men):
        """Merge pre-aggregated `(marks, men)` lists of one house into this Fire."""
        marks, men = self.marks, self.men
        diff = len(h_marks) - len(marks)
        if diff > 0:
            zeros = [0] * diff
            marks.extend(zeros)
            men.extend(zeros)
        for at, (w, m) in enumerate(zip(h_marks, h_men, strict=True)):
            if w:
                marks[at] |= w
                men[at] += m
        self._base = None
        self._runs = None
        self._run_bases = None

    def _fire_runs(self):
        runs = self._runs
        if runs is None:
            marks, men, hits = self.marks, self.men, self.hits
            n = len(marks)
            runs = []
            i = 0
            while i < n:
                w = marks[i]
                m = men[i]
                j = i + 1
                while j < n and marks[j] == w and men[j] == m:
                    j += 1
                runs.append((i, j, w, m, hits(w, m) if w else 0.0))
                i = j
            self._runs = runs
            self._run_bases = None
        return runs

    def more_runs(self, line_runs, *, one_hit=None):
        """Fast exact equivalent of `more(line)` using pre-encoded non-zero runs of `line`."""
        hits = self.hits
        n_marks = len(self.marks)
        if not n_marks:
            if one_hit is not None and len(line_runs) == 1:
                s, e, _who = line_runs[0]
                return (e - s) * one_hit * STEP
            return sum((e - s) * hits(who, 1) for s, e, who in line_runs) * STEP
        fruns = self._fire_runs()
        nf = len(fruns)
        base_fn = self._base_fn
        eval_fn = self._eval_fn
        run_bases = None
        if base_fn is not None and eval_fn is not None:
            run_bases = self._run_bases
            if run_bases is None:
                run_bases = [base_fn(w) if w else None for _, _, w, _, _ in fruns]
                self._run_bases = run_bases
        fi = 0
        more = 0.0
        single_run = len(line_runs) == 1
        for s, e, who in line_runs:
            pos = s
            while pos < e and pos < n_marks:
                while fi < nf and fruns[fi][1] <= pos:
                    fi += 1
                if fi >= nf:
                    break
                _fs, fe, was, others, base_val = fruns[fi]
                end = fe if fe < e else e
                if was:
                    if run_bases is not None:
                        more += (end - pos) * (eval_fn(run_bases[fi], who, others + 1) - base_val)
                    else:
                        more += (end - pos) * (hits(was | who, others + 1) - base_val)
                else:
                    h1 = one_hit if (single_run and one_hit is not None) else hits(who, 1)
                    more += (end - pos) * h1
                pos = end
            if pos < e:
                h1 = one_hit if (single_run and one_hit is not None) else hits(who, 1)
                more += (e - pos) * h1
        return more * STEP

    def more(self, line):
        """The health all of them lose more with this man among them."""
        return self.more_runs(_rle_nonzero(line))

    def steps(self):
        """The health all of them lose in each step."""
        base = self._base
        if base is None:
            base = []
            for fs, fe, _w, _m, bval in self._fire_runs():
                base.extend([bval] * (fe - fs))
            self._base = base
        return [val * STEP for val in base]


class Offer:
    """A house a wave can go at. `sides`: [(the shooters in whose line he is on the last tiles of the way in, step by step;
    the shooters who see him at work)] for one man each, the best side first. `far`: for each of these sides the ticks it takes
    them to the last tile out of sight on the way there. `same`: so much of its worth is what others that have such a part
    bring, too: of all that fall only the most of it counts."""

    def __init__(
        self, worth, blows, sides, far=None, same=0, *, _band_ctx=None, _side_tile_idxs=None
    ):
        self.worth, self.blows, self.sides, self.same = worth, blows, sides, same
        self.far = far or [0] * len(sides)
        self._band_ctx = _band_ctx
        self._side_tile_idxs = _side_tile_idxs

    def after(self, gone):
        """The same house when so much of what it has in common with others is gone already."""
        less = min(self.same, gone)
        return Offer(
            self.worth - less,
            self.blows,
            self.sides,
            self.far,
            self.same - less,
            _band_ctx=self._band_ctx,
            _side_tile_idxs=self._side_tile_idxs,
        )

    def rounds(self, men):
        """How many blows the busiest of so many men strikes."""
        return math.ceil(self.blows / men)

    def lines(self, men, lead, steps):
        """What `men` of them have before them: in, at work for `steps(rounds)` steps, and out the way they came. All of them
        arrive at step `lead`."""
        work = steps(self.rounds(men))
        return [
            [0] * (lead - len(way)) + way + [at] * work + way[::-1] for way, at in self.sides[:men]
        ]


def played(offers, count, lead, steps, hits, health, gold, fire=None):
    """(what a wave brings, in gold; the health it costs): the houses that fall - each as surely as its men are still alive
    then - less what that health is worth. `count`: {house: men at it}; `gold`: what a unit of health is worth."""
    if health <= 0 or not count:
        return 0.0, 0.0
    # One volley for the whole wave. Estimate each house's share by the fire
    # its attackers would draw alone at that step. Covered men draw none.
    built_fire = fire is None
    if built_fire:
        fire = Fire(hits)
    local = {}
    for nr, men in count.items():
        lines = offers[nr].lines(men, lead, steps)
        local[nr] = Fire(hits, lines).steps()
        if built_fire:
            for line in lines:
                fire.add(line)
    weights = [0.0] * len(fire.marks)
    for harm in local.values():
        for i, takes in enumerate(harm):
            weights[i] += takes
    shares = [hit / w if w else 0.0 for hit, w in zip(fire.steps(), weights, strict=True)]
    brought = same = lost = 0.0
    per_man = health / sum(count.values())
    for nr, men in count.items():
        life = per_man * men
        down = lead + steps(offers[nr].rounds(men))
        harm = [hit * shares[i] for i, hit in enumerate(local[nr])]
        alive = max(0.0, 1 - sum(harm[:down]) / life)
        lost += min(life, sum(harm))
        brought += (offers[nr].worth - offers[nr].same) * alive
        same = max(same, offers[nr].same * alive)
    return brought + same - gold * lost, lost


def lasts(offers, count, steps):
    """The ticks a wave takes all of them: until the last one stands at his last tile out of sight, on the way in, at work, and
    out again."""
    sides = [(nr, at) for nr, men in count.items() for at in range(men)]
    far = max(offers[nr].far[at] for nr, at in sides)
    way = max(len(offers[nr].sides[at][0]) for nr, at in sides)
    work = max(steps(offers[nr].rounds(men)) for nr, men in count.items())
    return far + (way + work) * STEP + AFTER


def _played_single_fast(offer, steps, life, gold):
    """Bit-exact `played(offers, {nr: 1}, lead, steps, hits, life, gold)` for `_band_ctx` offers."""
    if life <= 0:
        return 0.0, 0.0
    t_idx = offer._side_tile_idxs[0]
    if not offer._band_ctx[6][t_idx]:
        return float(offer.worth), 0.0
    fire1 = offer._band_ctx[7][t_idx]
    if fire1 == 0.0:
        return float(offer.worth), 0.0
    lead = len(offer.sides[0][0])
    work = steps(offer.rounds(1))
    down = lead + work
    step_v = fire1 * STEP
    sum_down = 0.0
    for _ in range(down):
        sum_down += step_v
    sum_all = sum_down
    for _ in range(lead):
        sum_all += step_v
    alive = max(0.0, 1.0 - sum_down / life)
    lost = life if life < sum_all else sum_all
    return offer.worth * alive - gold * lost, lost


def _run_native_waves_raw(offers, men, health, hits, steps, gold, least, *, per_man=None):
    """Run native `wave_run_const_sides` returning `(offer_items, max_sides, work_steps, chosen, brings, lost)` or None."""
    owner = getattr(hits, "__self__", None)
    if not (
        _native is not None
        and _native.enabled()
        and men > 0
        and offers
        and owner is not None
        and getattr(hits, "__name__", None) == "fire"
        and hasattr(owner, "_pack_const_wave_inputs")
    ):
        return None
    offer_items = list(offers.items())
    if not all(isinstance(nr, int) and -(2**62) < nr < 2**62 for nr, _ in offer_items):
        return None
    first_ctx = offer_items[0][1]._band_ctx
    if first_ctx is not None and all(
        o._band_ctx is first_ctx and o._side_tile_idxs is not None for _, o in offer_items
    ):
        k_active, w, flat_rates, fewer, _t2i, tile_bands, tile_has_fire, _tf1 = first_ctx
        n_offers = len(offer_items)
        max_sides = max(len(o.sides) for _, o in offer_items)
        nm = n_offers * max_sides
        way_lens = array("i", bytes(4 * nm))
        side_has_fire = bytearray(nm)
        side_bands = bytearray([w] * (nm * k_active)) if k_active > 0 else bytearray()
        for i, (_, o) in enumerate(offer_items):
            base_s = i * max_sides
            t_idxs = o._side_tile_idxs
            for s_idx, (way, _at_m) in enumerate(o.sides):
                slot = base_s + s_idx
                way_lens[slot] = len(way)
                t_idx = t_idxs[s_idx]
                if tile_has_fire[t_idx]:
                    side_has_fire[slot] = 1
                    if k_active > 0:
                        src_off = t_idx * k_active
                        dst_off = slot * k_active
                        side_bands[dst_off : dst_off + k_active] = tile_bands[
                            src_off : src_off + k_active
                        ]
        packed = (
            k_active,
            w,
            flat_rates,
            fewer,
            max_sides,
            way_lens,
            side_bands,
            side_has_fire,
        )
    else:
        packed = owner._pack_const_wave_inputs(offer_items)
    if packed is None:
        return None
    (
        k_active,
        w,
        flat_rates,
        fewer,
        max_sides,
        way_lens,
        side_bands,
        side_has_fire,
    ) = packed
    n_offers = len(offer_items)
    nrs = array("q", (nr for nr, _ in offer_items))
    worth = array("d", (float(o.worth) for _, o in offer_items))
    same = array("d", (float(o.same) for _, o in offer_items))
    blows = array("i", (int(o.blows) for _, o in offer_items))
    n_sides = array("i", (len(o.sides) for _, o in offer_items))
    work_steps = array("i", bytes(4 * n_offers * max_sides))
    for i, (_, o) in enumerate(offer_items):
        base_s = i * max_sides
        for k in range(1, len(o.sides) + 1):
            work_steps[base_s + k - 1] = int(steps(o.rounds(k)))
    res = _native.wave_run_const_sides(
        k_active,
        w,
        flat_rates,
        fewer,
        float(STEP),
        float(gold),
        int(least),
        n_offers,
        max_sides,
        nrs,
        worth,
        same,
        blows,
        n_sides,
        work_steps,
        way_lens,
        side_bands,
        side_has_fire,
        int(men),
        float(health),
        per_man,
    )
    if res is None:
        return None
    return offer_items, max_sides, work_steps, res[0], res[1], res[2]


def plan(offers, men, health, hits, steps, gold, least=2):
    """({house: how many men go at it}, what the wave brings, the health it costs, the ticks it takes) - ({}, 0, 0, 0) when none is
    worth it. `men`: how many there are, `health`: what they have together; `steps(blows)`: how many steps so many blows take.

    Of all waves the one that brings most for its time (lasts): the men are there for the next one, too, and a house that falls
    early is missed longest."""
    offers = {nr: offer for nr, offer in offers.items() if offer.sides}
    best, most = ({}, 0.0, 0.0, 0.0), 0.0
    # A costly first target can pay with help. Keep alternatives where one
    # man succeeds on his own even if the group starts elsewhere.
    if men and len(offers) > 1:
        pm = health / men
        for nr, offer in offers.items():
            count = {nr: 1}
            if offer._band_ctx is not None and offer._side_tile_idxs is not None:
                brings, lost = _played_single_fast(offer, steps, pm, gold)
            else:
                lead = len(offer.sides[0][0])
                brings, lost = played(offers, count, lead, steps, hits, pm, gold)
            ticks = lasts(offers, count, steps)
            if brings / ticks > most:
                best, most = (count, brings, lost, ticks), brings / ticks
    for far in sorted({math.ceil(offer.far[0] / STRETCH) for offer in offers.values()}):
        near = {nr: offer for nr, offer in offers.items() if offer.far[0] <= far * STRETCH}
        raw = _run_native_waves_raw(near, men, health, hits, steps, gold, least)
        if raw is not None:
            offer_items, max_sides, work_steps, chosen, brings_l, lost_l = raw
            n_off = len(offer_items)
            counts_arr = [0] * n_off
            house_work = [0] * n_off
            cur_far = 0
            cur_way = 0
            cur_work = 0
            active = []
            for idx, br, lo in zip(chosen, brings_l, lost_l, strict=True):
                old_m = counts_arr[idx]
                new_m = old_m + 1
                counts_arr[idx] = new_m
                o = offer_items[idx][1]
                f_val = o.far[old_m]
                if f_val > cur_far:
                    cur_far = f_val
                w_len = len(o.sides[old_m][0])
                if w_len > cur_way:
                    cur_way = w_len
                new_hw = work_steps[idx * max_sides + old_m]
                if old_m == 0:
                    active.append(idx)
                    house_work[idx] = new_hw
                    if new_hw > cur_work:
                        cur_work = new_hw
                else:
                    old_hw = house_work[idx]
                    house_work[idx] = new_hw
                    if old_hw == cur_work and new_hw < old_hw:
                        cur_work = max(house_work[j] for j in active)
                if br > 0.0:
                    ticks = cur_far + (cur_way + cur_work) * STEP + AFTER
                    rate = br / ticks
                    if rate > most:
                        most = rate
                        best = (
                            {offer_items[j][0]: counts_arr[j] for j in active},
                            br,
                            lo,
                            ticks,
                        )
            continue
        for count, (brings, lost) in _waves(near, men, health, hits, steps, gold, least):
            if brings > 0:
                ticks = lasts(near, count, steps)
                rate = brings / ticks
                if rate > most:
                    best, most = (count, brings, lost, ticks), rate
    return best


def plan_prefix(offers, max_men, per_man, hits, steps, gold, least=2):
    """Precompute exact `plan(offers, m, m * per_man, hits, steps, gold, least)` results for every
    integer `1 <= m <= max_men` in one pass per distance bucket (preserving exact tie ordering)."""
    offers = {nr: offer for nr, offer in offers.items() if offer.sides}
    empty = ({}, 0.0, 0.0, 0.0)
    if max_men <= 0 or not offers:
        return lambda _m: empty
    single_best, single_most = empty, 0.0
    if len(offers) > 1:
        for nr, offer in offers.items():
            count = {nr: 1}
            if offer._band_ctx is not None and offer._side_tile_idxs is not None:
                brings, lost = _played_single_fast(offer, steps, per_man, gold)
            else:
                lead = len(offer.sides[0][0])
                brings, lost = played(offers, count, lead, steps, hits, per_man, gold)
            ticks = lasts(offers, count, steps)
            rate = brings / ticks
            if rate > single_most:
                single_best, single_most = (count, brings, lost, ticks), rate
    buckets = []
    for far in sorted({math.ceil(offer.far[0] / STRETCH) for offer in offers.values()}):
        near = {nr: offer for nr, offer in offers.items() if offer.far[0] <= far * STRETCH}
        prefix_best = [None]
        b_rate, b_best = 0.0, None
        raw = _run_native_waves_raw(
            near, max_men, max_men * per_man, hits, steps, gold, least, per_man=per_man
        )
        if raw is not None:
            offer_items, max_sides, work_steps, chosen, brings_l, lost_l = raw
            n_off = len(offer_items)
            counts_arr = [0] * n_off
            house_work = [0] * n_off
            cur_far = 0
            cur_way = 0
            cur_work = 0
            active = []
            for idx, br, lo in zip(chosen, brings_l, lost_l, strict=True):
                old_m = counts_arr[idx]
                new_m = old_m + 1
                counts_arr[idx] = new_m
                o = offer_items[idx][1]
                f_val = o.far[old_m]
                if f_val > cur_far:
                    cur_far = f_val
                w_len = len(o.sides[old_m][0])
                if w_len > cur_way:
                    cur_way = w_len
                new_hw = work_steps[idx * max_sides + old_m]
                if old_m == 0:
                    active.append(idx)
                    house_work[idx] = new_hw
                    if new_hw > cur_work:
                        cur_work = new_hw
                else:
                    old_hw = house_work[idx]
                    house_work[idx] = new_hw
                    if old_hw == cur_work and new_hw < old_hw:
                        cur_work = max(house_work[j] for j in active)
                if br > 0.0:
                    ticks = cur_far + (cur_way + cur_work) * STEP + AFTER
                    rate = br / ticks
                    if rate > b_rate:
                        b_rate = rate
                        b_best = (
                            {offer_items[j][0]: counts_arr[j] for j in active},
                            br,
                            lo,
                            ticks,
                        )
                prefix_best.append((b_rate, b_best))
            buckets.append(prefix_best)
            continue
        for count, (brings, lost) in _waves(
            near, max_men, max_men * per_man, hits, steps, gold, least, per_man=per_man
        ):
            if brings > 0:
                ticks = lasts(near, count, steps)
                rate = brings / ticks
                if rate > b_rate:
                    b_rate = rate
                    b_best = (count, brings, lost, ticks)
            prefix_best.append((b_rate, b_best))
        buckets.append(prefix_best)

    def lookup(m):
        if m <= 0:
            return empty
        best, most = single_best, single_most
        for prefix_best in buckets:
            idx = m if m < len(prefix_best) else len(prefix_best) - 1
            entry = prefix_best[idx]
            if entry is not None and entry[1] is not None and entry[0] > most:
                most, best = entry[0], entry[1]
        return (dict(best[0]), best[1], best[2], best[3])

    return lookup


def _local_meta(local_steps, down):
    """Compact descriptor `(local_steps, down, is_zero, const_run)` for fast exact wave scoring."""
    n = len(local_steps)
    s = 0
    while s < n and not local_steps[s]:
        s += 1
    if s == n:
        return local_steps, down, True, None
    val = local_steps[s]
    e = s + 1
    while e < n and local_steps[e] == val:
        e += 1
    i = e
    while i < n and not local_steps[i]:
        i += 1
    if i == n:
        return local_steps, down, False, (s, e, val)
    return local_steps, down, False, None


def _waves(offers, men, health, hits, steps, gold, least, *, per_man=None):
    """[(a wave, played())], each with a man more than the one before. House after house is added, each time the one that
    brings most more, or a man more at the house that stands longest. The first ones may cost more than they bring: with every
    man more the same fire is shared by more."""
    raw = _run_native_waves_raw(offers, men, health, hits, steps, gold, least, per_man=per_man)
    if raw is not None:
        offer_items, _max_sides, _work_steps, chosen_list, brings_list, lost_list = raw
        count = {}
        nr_list = [nr for nr, _ in offer_items]
        for idx, br, lo in zip(chosen_list, brings_list, lost_list, strict=True):
            nr = nr_list[idx]
            count[nr] = count.get(nr, 0) + 1
            yield dict(count), (br, lo)
        return

    lead = max(len(way) for offer in offers.values() for way, _ in offer.sides)
    count, fire = {}, Fire(hits)
    alone = {nr: offer.lines(1, lead, steps)[0] for nr, offer in offers.items()}
    alone_runs = {nr: _rle_nonzero(line) for nr, line in alone.items()}
    alone_has_fire = {nr: bool(runs) for nr, runs in alone_runs.items()}
    alone_one_hit = {
        nr: (hits(runs[0][2], 1) if len(runs) == 1 else None) for nr, runs in alone_runs.items()
    }
    house_cache = {}  # (nr, n) -> (local_steps, down, is_zero, const_run, h_marks, h_men)
    const_sides = {
        nr: all(len(way) == lead and all(wm == at for wm in way) for way, at in offer.sides)
        for nr, offer in offers.items()
    }

    def get_house(nr, n):
        entry = house_cache.get((nr, n))
        if entry is None:
            offer = offers[nr]
            down = lead + steps(offer.rounds(n))
            if const_sides[nr]:
                total_len = down + lead
                comb = 0
                nz = 0
                for _, at_m in offer.sides[:n]:
                    if at_m:
                        comb |= at_m
                        nz += 1
                if not comb:
                    ls = [0.0] * total_len
                    entry = (ls, down, True, None, [0] * total_len, [0] * total_len)
                else:
                    h_val = eval_hits(comb, nz) * STEP
                    ls = [h_val] * total_len
                    entry = (
                        ls,
                        down,
                        False,
                        (0, total_len, h_val),
                        [comb] * total_len,
                        [nz] * total_len,
                    )
            else:
                lines = [alone[nr]] if n == 1 else offer.lines(n, lead, steps)
                hf = Fire(eval_hits, lines)
                local_steps = hf.steps()
                ls, dn, is_z, crun = _local_meta(local_steps, down)
                entry = (ls, dn, is_z, crun, hf.marks, hf.men)
            house_cache[nr, n] = entry
        return entry

    gains = {}

    def help_gain(nr, n):
        # Shortlist reinforcements by the change at their own house. Its
        # lines stay the same as other buildings join the wave. Recheck
        # the best with the actual shared fire below.
        if (nr, n) not in gains:

            def value(k):
                life = (per_man * k) if per_man is not None else (health * k / men)
                if life <= 0:
                    return 0.0
                local_steps, down, is_z, crun, _hm, _hmen = get_house(nr, k)
                offer = offers[nr]
                if is_z:
                    return float(offer.worth)
                if crun is not None:
                    cs, ce, cv = crun
                    d_end = down if down < ce else ce
                    sum_down = cv * (d_end - cs) if d_end > cs else 0.0
                    sum_all = cv * (ce - cs)
                else:
                    sum_down = sum(local_steps[:down])
                    sum_all = sum(local_steps)
                alive = max(0.0, 1 - sum_down / life)
                lost = min(life, sum_all)
                return offer.worth * alive - gold * lost

            gains[nr, n] = value(n + 1) - value(n)
        return gains[nr, n]

    cur_sum = 0
    cur_gone = 0
    cur_weights = []
    cur_entries = {}  # nr -> house_cache[(nr, n)]
    # Pre-cache static worth - same and same per offer for hot scoring loop
    offer_worth = {nr: offer.worth for nr, offer in offers.items()}
    offer_same = {nr: offer.same for nr, offer in offers.items()}
    offer_net = {nr: offer.worth - offer.same for nr, offer in offers.items()}

    # Optional incremental shooter-band tracker when `hits` is `cover.Scene.fire`:
    # compacts to active shooters of `offers`, replaces O(K * N_shooters) big-int loops
    # with O(1) array lookups per house/run, and accelerates `eval_candidate` `hits()` too.
    tracker = None
    alone_u_runs = None
    alone_single_u = None
    eval_hits = hits
    owner = getattr(hits, "__self__", None)
    if (
        owner is not None
        and getattr(hits, "__name__", None) == "fire"
        and len(alone_runs) >= 4
        and hasattr(owner, "_make_more_tracker")
    ):
        who_to_u = {}
        unique_whos = []
        all_union = 0
        for offer in offers.values():
            for way, at in offer.sides:
                all_union |= at
                for w_m in way:
                    all_union |= w_m
        for runs in alone_runs.values():
            for _s, _e, who in runs:
                if who not in who_to_u:
                    who_to_u[who] = len(unique_whos)
                    unique_whos.append(who)
        if unique_whos:
            tracker = owner._make_more_tracker(unique_whos, all_union=all_union)
            if tracker is not None:
                eval_hits = tracker.fire_fast
                fire.hits = eval_hits
                alone_u_runs = {
                    nr: [(s, e, who_to_u[who]) for s, e, who in runs]
                    for nr, runs in alone_runs.items()
                }
                alone_single_u = {
                    nr: (ur[0][0], ur[0][1], ur[0][2]) if len(ur) == 1 else None
                    for nr, ur in alone_u_runs.items()
                }

    def eval_candidate(cand_nr, step_run_info=None):
        old_n = count.get(cand_nr, 0)
        new_n = old_n + 1
        after = {**count, cand_nr: new_n}
        new_entry = get_house(cand_nr, new_n)
        if old_n == 0:
            cand_fire = fire._clone_with_line(alone[cand_nr])
            # Pre-populate `owner.taken[was | who]` from `step_run_info` so `cand_fire.steps()`
            # hits O(1) cache with zero bit-scanning!
            if step_run_info is not None and owner is not None:
                taken = owner.taken
                inv_scale = tracker.inv_scale
                for cs, ce, u_idx in alone_u_runs[cand_nr]:
                    for (
                        fs,
                        fe,
                        has_w,
                        _oth1,
                        _bval,
                        bt_i,
                        bn,
                        dt_arr,
                        dn_arr,
                        _ptbl,
                    ) in step_run_info:
                        if has_w and fs < ce and fe > cs:
                            w_comb = cand_fire.marks[fs if fs >= cs else cs]
                            if w_comb not in taken:
                                taken[w_comb] = (
                                    (bt_i + dt_arr[u_idx]) * inv_scale,
                                    bn + dn_arr[u_idx],
                                )
            ls = new_entry[0]
            cand_weights = cur_weights[:]
            if len(ls) > len(cand_weights):
                cand_weights.extend([0.0] * (len(ls) - len(cand_weights)))
            for i, takes in enumerate(ls):
                cand_weights[i] += takes
        else:
            old_entry = cur_entries[cand_nr]
            old_hm, old_hmen = old_entry[4], old_entry[5]
            new_hm, new_hmen = new_entry[4], new_entry[5]
            old_len = len(old_hm)
            new_len = len(new_hm)
            cur_len = len(fire.marks)
            out_len = cur_len if cur_len >= new_len else new_len
            cand_marks = fire.marks[:]
            cand_men = fire.men[:]
            if out_len > cur_len:
                zeros = [0] * (out_len - cur_len)
                cand_marks.extend(zeros)
                cand_men.extend(zeros)
            # Update `men` in O(max(old_len, new_len)) exact integer arithmetic
            for t in range(old_len):
                if old_hm[t]:
                    cand_men[t] -= old_hmen[t]
            for t in range(new_len):
                if new_hm[t]:
                    cand_men[t] += new_hmen[t]
            # Update `marks`: O(1) wherever `new_hm[t]` is a superset of `old_hm[t]`,
            # only recomputing the few tail steps where `old_hm[t]` dropped a bit.
            recompute_t = []
            max_chk = old_len if old_len >= new_len else new_len
            for t in range(max_chk):
                om = old_hm[t] if t < old_len else 0
                nm = new_hm[t] if t < new_len else 0
                if om == nm:
                    continue
                if (om | nm) == nm:
                    cand_marks[t] |= nm
                else:
                    recompute_t.append(t)
            if recompute_t:
                for t in recompute_t:
                    cand_marks[t] = new_hm[t] if t < new_len else 0
                min_rt = recompute_t[0]
                for h, ent in cur_entries.items():
                    if h == cand_nr:
                        continue
                    hm = ent[4]
                    hml = len(hm)
                    if hml <= min_rt:
                        continue
                    for t in recompute_t:
                        if t < hml:
                            w_t = hm[t]
                            if w_t:
                                cand_marks[t] |= w_t
            # Shrink `cand_marks`/`cand_men` to exact max line length across `after` if longest house shortened
            if old_len == cur_len and new_len < cur_len:
                target_len = new_len
                for h, ent in cur_entries.items():
                    if h != cand_nr:
                        hl = len(ent[4])
                        if hl > target_len:
                            target_len = hl
                if target_len < len(cand_marks):
                    del cand_marks[target_len:]
                    del cand_men[target_len:]
            cand_fire = Fire.__new__(Fire)
            cand_fire.hits = eval_hits
            cand_fire._base_fn = fire._base_fn
            cand_fire._eval_fn = fire._eval_fn
            cand_fire.marks = cand_marks
            cand_fire.men = cand_men
            cand_fire._base = None
            cand_fire._runs = None
            cand_fire._run_bases = None

            cand_weights = cur_weights[: len(cand_marks)]
            if len(cand_weights) < len(cand_marks):
                cand_weights.extend([0.0] * (len(cand_marks) - len(cand_weights)))
            old_ls = old_entry[0]
            new_ls = new_entry[0]
            lim_old = len(old_ls) if len(old_ls) <= len(cand_weights) else len(cand_weights)
            for i in range(lim_old):
                cand_weights[i] -= old_ls[i]
            for i, takes in enumerate(new_ls):
                cand_weights[i] += takes
            for i in range(len(cand_weights)):
                if not cand_men[i] or cand_weights[i] < 0.0:
                    cand_weights[i] = 0.0

        active = (
            (per_man * (cur_sum + 1)) if per_man is not None else (health * (cur_sum + 1) / men)
        )
        if active <= 0:
            return (0.0, 0.0), after, cand_fire, cand_weights, new_entry
        f_steps = cand_fire.steps()
        if len(cand_weights) < len(f_steps):
            cand_weights.extend([0.0] * (len(f_steps) - len(cand_weights)))
        shares = [hit / w if w else 0.0 for hit, w in zip(f_steps, cand_weights, strict=True)]
        pref = [0.0] * (len(shares) + 1)
        acc = 0.0
        for i, sh in enumerate(shares):
            acc += sh
            pref[i + 1] = acc
        brought = same = lost = 0.0
        pm = active / (cur_sum + 1)
        for h, m in after.items():
            ent = new_entry if h == cand_nr else cur_entries[h]
            local_steps, down, is_z, crun, _hm, _hmen = ent
            if is_z:
                brought += offer_net[h]
                s_val = offer_same[h]
                if s_val > same:
                    same = s_val
                continue
            life = pm * m
            if crun is not None:
                cs, ce, cv = crun
                d_end = down if down < ce else ce
                sum_down = cv * (pref[d_end] - pref[cs]) if d_end > cs else 0.0
                sum_all = cv * (pref[ce] - pref[cs])
            else:
                sum_down = 0.0
                sum_all = 0.0
                for i, hit in enumerate(local_steps):
                    v = hit * shares[i]
                    sum_all += v
                    if i < down:
                        sum_down += v
            alive = 1.0 - sum_down / life
            if alive < 0.0:
                alive = 0.0
            lost += life if life < sum_all else sum_all
            brought += offer_net[h] * alive
            s_val = offer_same[h] * alive
            if s_val > same:
                same = s_val
        return (brought + same - gold * lost, lost), after, cand_fire, cand_weights, new_entry

    remaining = set(alone_runs.keys())
    prev_run_states = []
    # Reference counts for unique `who` indices `u` still present in `remaining`
    active_u_counts = None
    active_us = None
    if tracker is not None:
        active_u_counts = {}
        for ur in alone_u_runs.values():
            for _s, _e, u_idx in ur:
                active_u_counts[u_idx] = active_u_counts.get(u_idx, 0) + 1
        active_us = sorted(active_u_counts)
    while cur_sum < men:
        new = None
        step_run_info = None
        if remaining:
            best_new_score = -math.inf
            best_new_nr = None
            n_marks = len(fire.marks)
            if tracker is not None and n_marks:
                fruns = fire._fire_runs()
                nf = len(fruns)
                run_info = [None] * nf
                next_run_states = [None] * nf
                # Process runs from tail -> head so subset runs (e.g. Run 1 <= Run 0)
                # serve as tight incremental parents for longer superset runs!
                parent_pool = [st for st in prev_run_states if st is not None]
                for fi_idx in range(nf - 1, -1, -1):
                    fs, fe, was, others, base_val = fruns[fi_idx]
                    if was:
                        st = tracker.get_state(was, parents=parent_pool, active_us=active_us)
                        next_run_states[fi_idx] = st
                        parent_pool.append(st)
                        run_info[fi_idx] = (
                            fs,
                            fe,
                            True,
                            others + 1,
                            base_val,
                            st[3],
                            st[4],
                            st[5],
                            st[6],
                            tracker.pow_table(others + 1),
                        )
                    else:
                        run_info[fi_idx] = (
                            fs,
                            fe,
                            False,
                            1,
                            0.0,
                            0,
                            0,
                            None,
                            None,
                            None,
                        )
                prev_run_states = next_run_states
                step_run_info = run_info
                inv_scale = tracker.inv_scale
                base_u_h1 = tracker.base_u_h1
                for nr in remaining:
                    s_val = offer_same[nr]
                    less = s_val if s_val < cur_gone else cur_gone
                    su = alone_single_u[nr]
                    if su is not None:
                        s, e, u_idx = su
                        pos = s
                        fi = 0
                        more_val = 0.0
                        while pos < e and pos < n_marks:
                            while fi < nf and run_info[fi][1] <= pos:
                                fi += 1
                            if fi >= nf:
                                break
                            _fs, fe, has_w, oth1, bval, bt_i, bn, dt_arr, dn_arr, ptbl = run_info[
                                fi
                            ]
                            end = fe if fe < e else e
                            if has_w:
                                t_u = (bt_i + dt_arr[u_idx]) * inv_scale
                                num_u = bn + dn_arr[u_idx]
                                val = t_u if num_u <= oth1 else t_u * ptbl[num_u]
                                more_val += (end - pos) * (val - bval)
                            else:
                                more_val += (end - pos) * alone_one_hit[nr]
                            pos = end
                        if pos < e:
                            more_val += (e - pos) * alone_one_hit[nr]
                        score = offer_worth[nr] - less - gold * (more_val * STEP)
                    else:
                        ur = alone_u_runs[nr]
                        fi = 0
                        more_val = 0.0
                        for s, e, u_idx in ur:
                            pos = s
                            while pos < e and pos < n_marks:
                                while fi < nf and run_info[fi][1] <= pos:
                                    fi += 1
                                if fi >= nf:
                                    break
                                _fs, fe, has_w, oth1, bval, bt_i, bn, dt_arr, dn_arr, ptbl = (
                                    run_info[fi]
                                )
                                end = fe if fe < e else e
                                if has_w:
                                    t_u = (bt_i + dt_arr[u_idx]) * inv_scale
                                    num_u = bn + dn_arr[u_idx]
                                    val = t_u if num_u <= oth1 else t_u * ptbl[num_u]
                                    more_val += (end - pos) * (val - bval)
                                else:
                                    more_val += (end - pos) * base_u_h1[u_idx]
                                pos = end
                            if pos < e:
                                more_val += (e - pos) * base_u_h1[u_idx]
                        score = offer_worth[nr] - less - gold * (more_val * STEP)
                    if score > best_new_score or (
                        score == best_new_score and (best_new_nr is None or nr > best_new_nr)
                    ):
                        best_new_score = score
                        best_new_nr = nr
            else:
                more_runs_fn = fire.more_runs
                for nr in remaining:
                    s_val = offer_same[nr]
                    less = s_val if s_val < cur_gone else cur_gone
                    score = (
                        offer_worth[nr]
                        - less
                        - gold * more_runs_fn(alone_runs[nr], one_hit=alone_one_hit[nr])
                    )
                    if score > best_new_score or (
                        score == best_new_score and (best_new_nr is None or nr > best_new_nr)
                    ):
                        best_new_score = score
                        best_new_nr = nr
            if best_new_nr is not None:
                new = best_new_nr
        candidates = [new] if new is not None else []
        longest = _longest(offers, count, least)
        if longest is not None:
            candidates.append(longest)
        helper = max(
            (
                (help_gain(nr, n), nr)
                for nr, n in count.items()
                if n < len(offers[nr].sides)
                and offers[nr].blows >= least * (n + 1)
                and alone_has_fire[nr]
            ),
            default=None,
        )
        if helper and helper[1] != longest:
            candidates.append(helper[1])
        if not candidates:
            break
        # Compare actual expected gains, including the chance of finishing.
        # Until dispatch we know only the mean health of one available man.
        best = None
        chosen = None
        chosen_fire = None
        chosen_weights = None
        chosen_nr = None
        chosen_entry = None
        for nr in candidates:
            result, after, cand_fire, cand_weights, new_entry = eval_candidate(
                nr, step_run_info=step_run_info
            )
            if best is None or result[0] > best[0]:
                best = result
                chosen = after
                chosen_fire = cand_fire
                chosen_weights = cand_weights
                chosen_nr = nr
                chosen_entry = new_entry
        if chosen_nr not in count:
            remaining.discard(chosen_nr)
            if active_u_counts is not None:
                u_changed = False
                for _s, _e, u_idx in alone_u_runs[chosen_nr]:
                    rem_c = active_u_counts.get(u_idx, 0) - 1
                    if rem_c <= 0:
                        active_u_counts.pop(u_idx, None)
                        u_changed = True
                    else:
                        active_u_counts[u_idx] = rem_c
                if u_changed:
                    active_us = sorted(active_u_counts)
                    if len(active_u_counts) * 2 <= tracker.live_u_cap and len(active_u_counts) >= 1:
                        tracker.compact_active(active_u_counts)
            s_val = offer_same[chosen_nr]
            if s_val > cur_gone:
                cur_gone = s_val
        count = chosen
        fire = chosen_fire
        cur_weights = chosen_weights
        cur_entries[chosen_nr] = chosen_entry
        cur_sum += 1
        yield dict(count), best


def _longest(offers, count, least):
    """The house of a wave that stands longest, if one man more makes it fall sooner; else None."""
    if not count:
        return None
    nr = max(count, key=lambda nr: (offers[nr].rounds(count[nr]), nr))
    offer, men = offers[nr], count[nr] + 1
    sooner = offer.rounds(men) < offer.rounds(men - 1)
    return nr if sooner and offer.blows >= least * men and men <= len(offer.sides) else None
