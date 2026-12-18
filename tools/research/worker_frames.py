"""Pictures per worker state for the worker wiki (Daniel 01.12.2026 19:57: "pro state direkt die animationsframe/die animation absielne
und zeigen wo diese im spiel gespeichert ist").

Reads data/research/worker_states/frames_spec.json (which picture formula each state uses, with code lines) and data_dump.txt (the
animation tables), exports one PNG strip per animation with tools/research/gm1_frames.js (AI-Toolkit GM1 reader) and writes
frames_by_state.json: per worker and animation the .gm1 file, the picture indices, the play order and the ticks per step.

Call: python tools/research/worker_frames.py <game dir with gm/> <AI-Toolkit dir> <strip dir> [Worker,Worker]
"""

import io
import json
import os
import re
import subprocess
import sys

ORT = os.path.join("data", "research", "worker_states")
MOVE_DELAY = (
    "moveDelay 0 while the unit is alone on its tile - only when units share a tile does setMoveDelayForUnitsOnSameTiles give "
    "all but the first fastest one a delay that each move lowers by 2 (decompiled_screen.c:535-700)"
)
HERE = os.path.dirname(os.path.abspath(__file__))
WALK_PICTURES = 16  # source: M:613-617 field234 wraps after 15 -> 16 walk pictures per direction
FACINGS = 8  # source: W:4134 / M:692-697 picture = base + facing + frame * 8


def anim_tables(dump_path):
    """name -> list of values from data_dump.txt (all int fields of DAT_UnitPropertiesDefinedData and the ANIM struct)."""
    out = {}
    for line in io.open(dump_path, encoding="utf-8"):
        m = re.match(
            r"DAT_(?:UnitPropertiesDefinedData|BuildingDefinedData)\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$",
            line.strip(),
        )
        if m and re.fullmatch(r"[-\d ]+", m.group(2)):  # skip non-number dumps (ALLZERO, structs)
            out[m.group(1)] = [int(v) for v in m.group(2).split()]
    return out


def run_of(values, stop=None):
    """An ANIM table ends at its first value < 1 (helper_1 line 141, W:4087 / 4451); a few building tables end at their own
    stop value instead (frames_spec "stop_value", e.g. the dairy's field143 ends at 0x18, decompiled_town.c:933-934)."""
    seq = []
    for v in values:
        if v < 1 or (stop is not None and v == stop):
            break
        seq.append(v)
    return seq


def strip(toolkit, gm1, out_png, facing_rows, palette, top_gm1=None, top_rows=None, more=None):
    cmd = [
        "node",
        os.path.join(HERE, "gm1_frames.js"),
        toolkit,
        gm1,
        out_png,
        "/".join(",".join(map(str, r)) for r in facing_rows),
        str(palette),
    ]
    if top_gm1:
        # a second layer drawn over each cell (the knight's rider, stage H 06.12.2026)
        cmd += [top_gm1, "/".join(",".join(map(str, r)) for r in top_rows)]
    for g_, rows_ in more or []:
        # further layers in drawing order (the siege engines' crew layers, batch 4)
        cmd += [g_, "/".join(",".join(map(str, r)) for r in rows_)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit("gm1_frames.js failed for %s: %s" % (out_png, res.stderr.strip()))
    return json.loads(res.stdout.strip().splitlines()[-1])


def layer_pictures(L, n, tables):
    """0-based picture numbers of one layer for n steps, row 0 (siege engines, batch 4, 06.12.2026). L: kind still (base), table
    (base + value * 8, base as the code writes it, e.g. -7), walk (base + counter * 8)."""
    b = int(L["base"], 16) - 1
    if L["kind"] == "still":
        return [b] * n
    if L["kind"] == "table":
        vals = run_of(tables[L["table"]])
        return [b + vals[min(i, len(vals) - 1)] * 8 for i in range(n)]
    if L["kind"] == "table_chain":
        # several tables played one after the other (the horse archer's shot in three parts, HorseArcher_DoShooting @ 00575820)
        vals = [v for t in L["tables"] for v in run_of(tables[t])]
        return [b + vals[min(i, len(vals) - 1)] * 8 for i in range(n)]
    if L["kind"] == "walk_timed":
        # a walk under a table animation: one walk picture per move (move_ticks), the cells step every cell_ticks
        c = L["counter"]
        return [b + c[(i * L["cell_ticks"] // L["move_ticks"]) % len(c)] * 8 for i in range(n)]
    return [b + c * 8 for c in L["counter"][:n]]


def layer_steps(lays, tables):
    """The animation runs as long as its first table (the value the code checks for < 1), else its walk counter, else 1 step."""
    for L in lays:
        if L["kind"] == "table_chain":
            return sum(len(run_of(tables[t])) for t in L["tables"])
        if L["kind"] == "table":
            return len(run_of(tables[L["table"]]))
    for L in lays:
        if L["kind"] == "walk":
            return len(L["counter"])
    return 1


def build(worker, w, tables, speeds, game, toolkit, strip_dir):
    rows = []
    for a in w["anims"]:
        row = {k: a[k] for k in ("key", "states", "what", "kind", "source")}
        for k in ("title", "head"):
            if a.get(k):
                row[k] = a[k]
        row["gm1"] = a.get("gm1", w["gm1"])
        gm1 = os.path.join(game, *row["gm1"].split("/"))
        if a["kind"] == "none":
            rows.append(row)
            continue
        if a["kind"] == "layers":
            # siege engines (batch 4, 06.12.2026): up to three layers from the unit's own file (setUnitValues @ 0053b8e0 lines
            # 18-20: gmIDUnk = DAT_SPRITE_ID), drawn over each other (renderUnits @ 004e7810 lines 212-253); each layer turns with
            # the facing or with the opposite one, (facing + 4) mod 8
            lays = a["layers"]
            for L in lays:
                if L["kind"] == "walk_timed":
                    # a move every calculatedMovementSpeed + stateBasedSpeed + 1 ticks (updateUnits @ 00579300 lines 551-555)
                    L["move_ticks"] = speeds[w["unit_type"]] + L.get("state_speed", 0) + 1
                    L["cell_ticks"] = a["anim_speed"] + 1
            n = layer_steps(lays, tables)
            per = [layer_pictures(L, n, tables) for L in lays]
            by_layer = []
            for L, pics in zip(lays, per):
                if L.get("facing", True):
                    by_layer.append([[p + ((f + 4) % FACINGS if L.get("opposite") else f) for p in pics] for f in range(FACINGS)])
                else:
                    by_layer.append([list(pics) for _ in range(FACINGS)])
            nf = FACINGS if any(L.get("facing", True) for L in lays) else 1
            if a.get("walk"):
                ss = a.get("state_speed", 0)
                tps = speeds[w["unit_type"]] + ss + 1
                note = ("one picture per move; a move every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks (updateUnits "
                        "@ 00579300 lines 551-555) = %d on plain ground with DAT_UNIT_MOVEMENT_SPEED_ARRAY[%d] = %d and stateBasedSpeed "
                        "%d%s; " % (tps, w["unit_type"], speeds[w["unit_type"]], ss,
                                    " (%s)" % a["state_speed_source"] if a.get("state_speed_source") else "") + MOVE_DELAY)
            elif n > 1:
                tps = a["anim_speed"] + 1
                note = "one table step every animationSpeed + 1 = %d ticks (animationSpeed %d)" % (tps, a["anim_speed"])
            else:
                tps, note = None, "one still picture per direction"
            row.update(pictures=per[0], sequences=[list(range(n))], ticks_per_step=tps, ticks_note=note,
                       formula="; ".join(L["formula"] for L in lays), facings=nf, facing_rows=by_layer[0][:nf],
                       layers=[{"role": L["role"], "formula": L["formula"], "pictures": p} for L, p in zip(lays, per)])
            png = os.path.join(strip_dir, re.sub(r"[^a-z0-9]+", "_", worker.lower()), "%s.png" % a["key"])
            # a layer may come from another file (the horse archer's rider: frames_spec layer "gm1")
            meta = strip(toolkit, gm1, png, by_layer[0][:nf], w["palette"],
                         more=[(os.path.join(game, *L["gm1"].split("/")) if L.get("gm1") else gm1, r[:nf])
                               for L, r in zip(lays[1:], by_layer[1:])])
            row.update(strip=os.path.relpath(png, os.path.join("docs", "research")).replace("\\", "/"), cell_w=meta["cell_w"],
                       cell_h=meta["cell_h"], pictures_in_file=meta["count_in_file"])
            rows.append(row)
            continue
        if a["kind"] == "set":
            # several still pictures shown side by side (no animation)
            row.update(
                pictures=a["pictures"], sequences=[[0]], ticks_per_step=None, formula=a["formula"]
            )
        elif a["kind"] == "static":
            pics = [int(a["gfx"], 16) - 1]
            row.update(
                pictures=pics,
                sequences=[[0]],
                ticks_per_step=None,
                formula="gfxNumber %s" % a["gfx"],
            )
        elif a["kind"] == "walk":
            off = int(a["offset"], 16)
            # frames_spec "walk_counter": the counter values of another walk mode (field_0x30_animRelated 8: field231 0,2..14;
            # 0xe: field233 0,2..12 - decompiled_move.c:617-627, 653-686); default mode 0x10: field234 0..15
            counter = a.get("walk_counter", list(range(WALK_PICTURES)))
            pics = [off - 1 + k * FACINGS for k in counter]
            speed = speeds[w["unit_type"]]
            formula = "gfxNumber = %s + facing + step * 8, step %s" % (
                a["offset"],
                "0..15" if "walk_counter" not in a else ", ".join(map(str, counter)),
            )
            if a.get("still"):
                # no move in this state: the walk counter stays, one picture stands (frames_spec "still")
                row.update(
                    pictures=pics,
                    sequences=[[0]],
                    ticks_per_step=None,
                    ticks_note="no move in this state - the picture of the last walk step stays",
                    formula=formula + " (step frozen)",
                )
            elif "move_speed" in a:
                # the state itself sets movementSpeed and stateBasedSpeed (frames_spec "move_speed", "state_speed"), e.g. the
                # hunting dog; on plain ground calculatedMovementSpeed = movementSpeed (decompiled_helpers.c:4470-4472)
                ms, ss = a["move_speed"], a.get("state_speed", 0)
                row.update(
                    pictures=pics,
                    sequences=[list(range(len(counter)))],
                    ticks_per_step=ms + ss + 1,
                    ticks_note=(
                        "one picture per move; a move every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks "
                        "(decompiled_move.c:591-595) = %d on plain ground: this state sets movementSpeed %d and stateBasedSpeed %d "
                        "(%s); " % (ms + ss + 1, ms, ss, a["speed_source"])
                    )
                    + MOVE_DELAY,
                    formula=formula,
                )
            else:
                add = a.get("speed_add")
                # frames_spec "state_speed": the stateBasedSpeed this walk sets (running 1 or 2, the horse archer's ride 2) - a move
                # every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks (updateUnits @ 00579300 lines 551-555)
                ss = a.get("state_speed", 0)
                row.update(
                    pictures=pics,
                    sequences=[list(range(len(counter)))],
                    ticks_per_step=None if add else speed + ss + 1,
                    ticks_note=(
                        "one picture per move; a move every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks "
                        "(decompiled_move.c:591-595); on steep ground calculatedMovementSpeed = movementSpeed (%d) + %s; the page plays it with + 4"
                        % (speed, add)
                    )
                    if add
                    else (
                        "one picture per move; a move every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks "
                        "(decompiled_move.c:591-595) = %d on plain ground with DAT_UNIT_MOVEMENT_SPEED_ARRAY[%d] = %d and "
                        "stateBasedSpeed, " % (speed + 1, w["unit_type"], speed)
                        if not ss else
                        "one picture per move; a move every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks "
                        "(updateUnits @ 00579300 lines 551-555) = %d on plain ground with DAT_UNIT_MOVEMENT_SPEED_ARRAY[%d] = %d and "
                        "stateBasedSpeed %d (%s), " % (speed + ss + 1, w["unit_type"], speed, ss, a.get("state_speed_source", "?"))
                    )
                    + MOVE_DELAY
                    # running: stateBasedSpeed + 1 micro steps per move, 8 micro steps per tile (processUnitMove @ 00578c40
                    # lines 56-59; checker 06.12.2026: "8 moves per tile" stood under running too)
                    + ("; 8 moves per tile" if not ss else "; %s moves per tile (stateBasedSpeed + 1 = %d micro steps per move, 8 per tile, processUnitMove @ 00578c40 lines 56-59)" % (("%.2f" % (8 / (ss + 1))).rstrip("0").rstrip("."), ss + 1)),
                    formula=formula,
                )
                if add:
                    # the page needs a playback rate: plain-ground speed + the smaller uphill add (4) as the example
                    row["ticks_per_step"] = speed + int(add.split()[0]) + 1
            if a.get("top"):
                # a second layer from another file with the same picture number + add (the knight's rider while walking or
                # running, updateUnits @ 00579300 lines 663-681, stage H 06.12.2026)
                tp = a["top"]
                tadd = int(tp["add"], 16)
                row["top"] = {"gm1": tp["gm1"], "source": tp["source"], "pictures": [p + tadd for p in pics], "facing": True,
                              "add": tp["add"]}
                row["formula"] += "; rider: the same number%s from %s" % ((" + %s" % tp["add"]) if tadd else "", tp["gm1"])
        else:  # table
            names = a.get("tables") or [a["table"]]
            seqs_raw = [run_of(tables[n], int(a["stop_value"], 16) if "stop_value" in a else None) for n in names]
            if "play_steps" in a:
                # frames_spec "play_steps": the code stops reading this table earlier, at the end of another one (e.g. the dairy's
                # field144 runs only as long as field145, decompiled_town.c:864-865)
                seqs_raw = [s[: a["play_steps"]] for s in seqs_raw]
            frames = sorted({v for s in seqs_raw for v in s})
            step = a.get("step", FACINGS)
            base = int(a["gfx_base"], 16) - 1
            pics = [base + f * step for f in frames]
            row.update(
                pictures=pics,
                frames=frames,
                tables=names,
                sequences=[[frames.index(v) for v in s] for s in seqs_raw],
                table_values=seqs_raw,
                ticks_per_step=a["building_steps"]
                if "building_steps" in a
                else (a["anim_speed"] + 1 if a.get("anim_speed") is not None else None),
                ticks_note=(
                    "building animation: one table step every %d building updates (%s); one building update per game tick (processGameTick -> "
                    "updateBuildings, decompiled_tick.c:2-195, 325)"
                    % (
                        a["building_steps"],
                        # frames_spec "steps_source": where the step count comes from when it is not animAdvanceThrottles
                        a.get("steps_source", "animAdvanceThrottles, exe_data.json building_animation_frames"),
                    )
                )
                if "building_steps" in a
                else ("one table step every animationSpeed + 1 = %d ticks (animationSpeed %d)" % (a["anim_speed"] + 1, a["anim_speed"])
                      if a.get("anim_speed") is not None else
                      "this state sets no animationSpeed - the value of the previous state stays (all 375 writes of animationSpeed are in the units' own update functions, one of them in HorseArcher_DoShooting, which the horse archer's calls; counted 18.12.2026); speed not shown"),
                formula="gfxNumber = %s%s + frame%s, frame from %s"
                % (
                    a["gfx_base"],
                    (" + facing / 2" if a.get("facings") == 4 else " + facing") if a.get("facing", True) else "",
                    " * %d" % step if step > 1 else "",
                    " / ".join(names),
                ),
            )
            if "ticks" in a:
                # frames_spec "ticks": the code steps this table by its own counter, not by animationSpeed (e.g. climbing a ladder,
                # unitClimbing @ 0054c1c0 lines 130-145)
                row["ticks_per_step"] = a["ticks"]
                row["ticks_note"] = a["ticks_note"]
            for k in ("sound", "end_gfx"):
                if k in a:
                    row[k] = a[k]
            if a.get("top"):
                # body and top layer per animation step (no picture shared): the step k shows body table value k and top table
                # value k; the run ends where either table ends
                tp = a["top"]
                vb = seqs_raw[0]
                vt = run_of(tables[tp["table"]])
                n = min(len(vb), len(vt))
                tstep = tp.get("step", FACINGS)
                # frames_spec "body_still": the body shows one still picture (base + facing) under the moving top layer (the horse
                # archer's horse while the rider shoots, HorseArcher_DoShooting @ 00575820 lines 81-85)
                still = a.get("body_still", False)
                if still:
                    row["formula"] = "gfxNumber = %s%s (one still picture), steps from %s" % (
                        a["gfx_base"], " + facing" if a.get("facing", True) else "", " / ".join(names))
                row.update(pictures=[base + (0 if still else vb[i] * step) for i in range(n)], frames=list(range(n)),
                           sequences=[list(range(n))],
                           table_values=[vb[:n]], top={"gm1": tp["gm1"], "table": tp["table"], "source": tp["source"],
                                                       "pictures": [int(tp["gfx_base"], 16) - 1 + vt[i] * tstep for i in range(n)],
                                                       "facing": tp.get("facing", True), "table_values": vt[:n]})
                row["formula"] += "; rider: %s%s + frame * %d from %s (%s)" % (
                    tp["gfx_base"], " + facing" if tp.get("facing", True) else "", tstep, tp["table"], tp["gm1"])
        # one sheet row per facing (0..7) where the code adds the facing, else one row (W:4134 / 3928 / 4458)
        turns = a["kind"] == "walk" or (a["kind"] == "table" and a.get("facing", True))
        if a["kind"] == "set":
            turns = False
        # 4 rows where the code adds facing / 2 (frames_spec "facings": 4), else 8
        row["facings"] = a.get("facings", FACINGS) if turns else 1
        # frames_spec "facing_shift": the code takes the picture of another direction, e.g. (facing + 4) mod 8 for the opposite
        # one (DEATH_02 of archer, spearman, maceman) - row d of the strip shows what a unit facing d shows
        shift = a.get("facing_shift", 0) if turns else 0
        row["facing_rows"] = [[n + (f + shift) % row["facings"] for n in row["pictures"]] for f in range(row["facings"])]
        if shift:
            row["facing_shift"] = shift
            row["formula"] = row["formula"].replace(" + facing", " + (facing + %d) mod 8" % shift, 1)
        # folder without spaces: "chopping block/x.png" broke the CSS url() and the player stayed empty (Daniel 03.12.2026 17:49)
        png = os.path.join(strip_dir, re.sub(r"[^a-z0-9]+", "_", worker.lower()), "%s.png" % a["key"])
        top_rows = None
        if row.get("top"):
            tpics = row["top"]["pictures"]
            top_rows = [[n + (f if row["top"]["facing"] else 0) for n in tpics] for f in range(row["facings"])]
        meta = strip(toolkit, gm1, png, row["facing_rows"], w["palette"],
                     os.path.join(game, *row["top"]["gm1"].split("/")) if row.get("top") else None, top_rows)
        row.update(
            strip=os.path.relpath(png, os.path.join("docs", "research")).replace("\\", "/"),
            cell_w=meta["cell_w"],
            cell_h=meta["cell_h"],
            pictures_in_file=meta["count_in_file"],
        )
        rows.append(row)
    return rows


def main(game, toolkit, strip_dir, only="", spec_file="frames_spec.json", out_file="frames_by_state.json"):
    # spec_file / out_file: the fighting units have their own spec (unit_frames_spec.json, stage H 06.12.2026) and output
    spec = json.load(io.open(os.path.join(ORT, spec_file), encoding="utf-8"))
    tables = anim_tables(os.path.join(ORT, "data_dump.txt"))
    speeds = tables["DAT_UNIT_MOVEMENT_SPEED_ARRAY"]
    want = {x for x in only.split(",") if x}
    out_path = os.path.join(ORT, out_file)
    result = json.load(io.open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}
    result["_rules"] = spec["_rules"]
    for worker, w in spec["workers"].items():
        if want and worker not in want:
            continue
        result[worker] = build(worker, w, tables, speeds, game, toolkit, strip_dir)
        print(
            worker,
            ", ".join("%s:%d" % (r["key"], len(r.get("pictures", []))) for r in result[worker]),
        )
    io.open(out_path, "w", encoding="utf-8").write(json.dumps(result, ensure_ascii=False, indent=1))
    print(out_path)


if __name__ == "__main__":
    main(*sys.argv[1:])
