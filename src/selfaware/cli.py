from __future__ import annotations

import argparse
import json
import runpy
import sys
from pathlib import Path

from selfaware import __version__
from selfaware.config import load_live_paths
from selfaware.diagnostics import report
from selfaware.domain import Session
from selfaware.game.replay import ReplayPort, read_legacy_trace
from selfaware.module_registry import MODULES
from selfaware.runtime import BotRuntime


def _handle_author(args: argparse.Namespace) -> int:
    """Execute `selfaware author {new,validate,preview,package}` offline creator commands."""
    from ai.mind.author import (
        AUTHOR_SCHEMA_VERSION,
        compile_author_spec,
        default_axes_for_template,
    )
    from ai.mind.profile import check_pack_fairness_conflicts, validate_pack

    action = args.author_action
    if action == "new":
        if args.output.exists() and not getattr(args, "force", False):
            raise ValueError(
                f"Output file already exists: {args.output} (pass --force to overwrite)"
            )
        axes = default_axes_for_template(args.template)
        spec: dict[str, object] = {
            "schema": AUTHOR_SCHEMA_VERSION,
            "template": args.template,
            "name": args.name,
            "axes": axes,
            "fallback": args.fallback,
        }
        if args.pack_id:
            spec["id"] = args.pack_id
        compiled = compile_author_spec(spec)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {
                    "action": "new",
                    "output": str(args.output),
                    "id": compiled.pack_v2.id,
                    "lobby_slot": compiled.pack_v2.lobby_slot,
                    "pack_fingerprint": compiled.pack_fingerprint,
                },
                indent=2,
            )
        )
        return 0

    raw = json.loads(args.spec.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Spec file {args.spec} must contain a JSON object")

    if action == "validate":
        if raw.get("schema") == AUTHOR_SCHEMA_VERSION:
            compiled = compile_author_spec(raw)
            pack = compiled.pack_v2
            fingerprint = compiled.pack_fingerprint
            schema_used = AUTHOR_SCHEMA_VERSION
        else:
            pack = validate_pack(raw)
            fingerprint = None
            schema_used = pack.schema_version
        conflicts = check_pack_fairness_conflicts(pack)
        if conflicts:
            raise ValueError("Fairness conflicts: " + "; ".join(conflicts))
        print(
            json.dumps(
                {
                    "action": "validate",
                    "ok": True,
                    "schema": schema_used,
                    "id": pack.id,
                    "name": pack.name,
                    "lobby_slot": pack.lobby_slot,
                    "fairness_profile": pack.fairness_profile,
                    "primary_strategy": pack.portfolio.primary_strategy,
                    "pack_fingerprint": fingerprint,
                },
                indent=2,
            )
        )
        return 0

    if action == "preview":
        if raw.get("schema") != AUTHOR_SCHEMA_VERSION:
            raise ValueError(
                f"preview requires a {AUTHOR_SCHEMA_VERSION!r} spec (got {raw.get('schema')!r})"
            )
        compiled = compile_author_spec(raw)
        print(
            json.dumps(
                {
                    "action": "preview",
                    "id": compiled.pack_v2.id,
                    "name": compiled.pack_v2.name,
                    "pack_fingerprint": compiled.pack_fingerprint,
                    "policy_fingerprint": compiled.policy_fingerprint,
                    "scenarios": [
                        {
                            "scenario_id": tr.scenario_id,
                            "title": tr.title,
                            "summary": tr.summary,
                            "decisions": dict(tr.decisions),
                        }
                        for tr in compiled.scenario_traces
                    ],
                },
                indent=2,
            )
        )
        return 0

    if action == "package":
        from tools.ucp_series.build_series import build_custom_personality_plugin

        plug_dir, pack = build_custom_personality_plugin(
            args.out,
            args.spec,
            plugin_name=args.plugin_name,
            lobby_slot=args.slot,
            author=args.author,
            competitive_equal_troops=bool(args.competitive),
        )
        print(
            json.dumps(
                {
                    "action": "package",
                    "ok": True,
                    "plugin_dir": str(plug_dir),
                    "id": pack.id,
                    "name": pack.name,
                    "lobby_slot": pack.lobby_slot,
                    "competitive_equal_troops": bool(args.competitive),
                },
                indent=2,
            )
        )
        return 0

    raise ValueError(f"Unknown author action: {action!r}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Selfaware-AI offline framework and setup diagnostics"
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="report dependencies without starting a game")
    doctor.add_argument("--config", type=Path)
    doctor.add_argument("--offline", action="store_true", help="check only the installed framework")
    replay = commands.add_parser(
        "replay", help="inspect legacy observations; never send game commands"
    )
    replay.add_argument("trace", type=Path)
    replay.add_argument("--instance", type=int, default=1)
    replay.add_argument(
        "--player", type=int, default=1, help="player whose st fields the trace records"
    )
    replay.add_argument("--epoch", default="offline-replay")
    replay.add_argument("--limit", type=int, default=0, help="0 reads the complete trace")
    commands.add_parser(
        "modules", help="list the relocated current-bot modules without importing them"
    )
    run = commands.add_parser(
        "run", help="execute an existing bot/tool module with its original arguments"
    )
    run.add_argument("name", choices=sorted(MODULES))
    run.add_argument("arguments", nargs=argparse.REMAINDER)

    author = commands.add_parser(
        "author",
        help="human AI creator toolkit: scaffold, validate, preview, and package declarative AI packs",
    )
    author_sub = author.add_subparsers(dest="author_action", required=True)
    author_new = author_sub.add_parser("new", help="scaffold a new strategy-author.v1 JSON file")
    author_new.add_argument("output", type=Path)
    author_new.add_argument(
        "--template",
        default="eco_boomer",
        help="Shipped base template (assassin_raider, eco_boomer, siege_fortress, sovereign, quartermaster)",
    )
    author_new.add_argument("--name", default="Custom Strategist")
    author_new.add_argument("--id", dest="pack_id", default=None)
    author_new.add_argument(
        "--fallback",
        default="stabilize_economy",
        help="Fallback directive (deny_replacements, stabilize_economy, fortify_keep, counter_raid, support_ally)",
    )
    author_new.add_argument("--force", action="store_true", help="Overwrite existing output file")

    author_val = author_sub.add_parser(
        "validate", help="compile and validate a strategy-author.v1 or ai-pack.v2 JSON file"
    )
    author_val.add_argument("spec", type=Path)

    author_prev = author_sub.add_parser(
        "preview", help="run deterministic L0 scenario traces for a strategy spec"
    )
    author_prev.add_argument("spec", type=Path)

    author_pkg = author_sub.add_parser(
        "package", help="package a strategy spec into a UCP 3.0.8 aiSwapper 1.5.0 plugin"
    )
    author_pkg.add_argument("spec", type=Path)
    author_pkg.add_argument("--out", type=Path, required=True, help="Target plugins/ directory")
    author_pkg.add_argument("--slot", default=None, help="Optional aiSwapper lobby slot override")
    author_pkg.add_argument("--plugin-name", default=None, help="Optional UCP3 plugin folder name")
    author_pkg.add_argument(
        "--author", default="Community", help="Creator credit in plugin metadata"
    )
    author_pkg.add_argument(
        "--competitive",
        action="store_true",
        help="Use identical competitive league startTroops",
    )

    args = parser.parse_args(argv)
    try:
        if args.command == "author":
            return _handle_author(args)
        if args.command == "modules":
            print(json.dumps(MODULES, indent=2))
            return 0
        if args.command == "run":
            previous = sys.argv
            sys.argv = [MODULES[args.name], *args.arguments]
            try:
                runpy.run_module(MODULES[args.name], run_name="__main__", alter_sys=True)
            finally:
                sys.argv = previous
            return 0
        if args.command == "doctor":
            result = report(load_live_paths(args.config), offline=args.offline)
            print(json.dumps(result, indent=2))
            return 0 if args.offline else 2
        if args.limit < 0:
            raise ValueError("--limit cannot be negative")
        session = Session(args.instance, args.player, args.epoch)
        count, first, last, units, buildings, missing_uids = 0, None, None, 0, 0, 0
        port = ReplayPort(read_legacy_trace(args.trace, session))
        with BotRuntime(session, port) as runtime:
            while not args.limit or count < args.limit:
                try:
                    cycle = runtime.step()
                except StopIteration:
                    break
                snapshot = cycle.snapshot
                count += 1
                first = snapshot.tick if first is None else first
                last = snapshot.tick
                units = sum(e.ref.kind == "unit" for e in snapshot.entities)
                buildings = len(snapshot.entities) - units
                missing_uids = sum(e.ref.uid is None for e in snapshot.entities)
        if count == 0:
            raise ValueError("trace contains no observations")
        print(
            json.dumps(
                {
                    "mode": "observation_replay",
                    "frames": count,
                    "first_tick": first,
                    "last_tick": last,
                    "last_units": units,
                    "last_buildings": buildings,
                    "last_entities_without_uid": missing_uids,
                    "submitted_actions": len(port.submitted),
                    "game_effects_simulated": False,
                },
                indent=2,
            )
        )
        return 0
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 2
