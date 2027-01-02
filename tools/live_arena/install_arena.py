"""One-command portable installer for the Head-to-Head Live Arena.

Installs our 5 Mind+Hand contender UCP3 plugins (`Sovereign`, `SiegeFortress`,
`EcoBoomer`, `Quartermaster`, `ShadowRaider`) plus `selfaware-engine` into any
Stronghold Crusader UCP 3.0.8 installation (Vanilla 1.41 or Ascension 1.2.0),
leaving your existing `SamurAI` (Abbot / AI ID 16) plugin untouched.

Each contender receives:
- a valid empty-castle `.aiv` mapped to `castle_1..castle_8` so it shows up in the Skirmish picker,
- crisp `portrait.png` and `portrait_small.png` in the root folder expected by `aiSwapper 1.5.0`,
- optional bridge updates (`logik.lua` with Spectator Switch support and floating-drawbridge guard,
  plus fast `eye.lua` with `eye_cadence.txt = 10` ticks), backing up any overwritten file as `.bak`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PORTRAITS_ROOT = Path(__file__).resolve().with_name("portraits")

CONTENDER_SPECS: tuple[dict[str, str], ...] = (
    {
        "plugin": "Selfaware-AI-Sovereign",
        "short": "Sovereign",
        "pack_id": "sovereign",
        "slot": "richard",
        "title": '"The Sovereign"',
        "desc": "Adaptive Mind+Hand all-rounder that shifts composition and economy by match pressure.",
    },
    {
        "plugin": "Selfaware-AI-SiegeFortress",
        "short": "SiegeFortress",
        "pack_id": "siege_fortress",
        "slot": "wolf",
        "title": '"The Iron Warden"',
        "desc": "Heavy castle defense, European infantry, and siege-engine pressure.",
    },
    {
        "plugin": "Selfaware-AI-EcoBoomer",
        "short": "EcoBoomer",
        "pack_id": "eco_boomer",
        "slot": "emir",
        "title": '"The Architect"',
        "desc": "Rapid workshop economy scaling into crossbowmen and heavy counter-pushes.",
    },
    {
        "plugin": "Selfaware-AI-Quartermaster",
        "short": "Quartermaster",
        "pack_id": "quartermaster",
        "slot": "saladin",
        "title": '"The Quartermaster"',
        "desc": "Granary logistics, steady production, and team-oriented 2v2 wingman.",
    },
    {
        "plugin": "Selfaware-AI-ShadowRaider",
        "short": "ShadowRaider",
        "pack_id": "assassin_raider",
        "slot": "caliph",
        "title": '"The Shadow"',
        "desc": "Mind+Hand assassin and fire-raider blitz built for direct comparison against SamurAI.",
    },
)


def _copy_if_exists(src: Path, dst: Path) -> None:
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _backup_and_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file():
        bak = dst.with_suffix(dst.suffix + ".bak")
        if not bak.exists():
            shutil.copy2(dst, bak)
    shutil.copy2(src, dst)


def install_arena(
    instance_dir: Path,
    *,
    update_bridge: bool = True,
    cadence_ticks: int = 10,
    dry_run: bool = False,
) -> list[str]:
    """Build and copy the 5 contender plugins + engine module into `instance_dir`."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from tools.ucp_series.build_series import build_series

    ucp_dir = instance_dir / "ucp"
    if not ucp_dir.is_dir():
        raise FileNotFoundError(f"Expected UCP3 directory at {ucp_dir}")

    actions: list[str] = []
    tmp_ctx = None if dry_run else tempfile.TemporaryDirectory(prefix="ucp-live-arena-")
    try:
        stage_dir = (
            REPO_ROOT / "dist" / "ucp-live-arena-stage" if tmp_ctx is None else Path(tmp_ctx.name)
        )
        if not dry_run:
            build_series(stage_dir, repo_root=REPO_ROOT)

        # 1. Install core module and base series plugins (except SamurAI so we leave upstream untouched)
        mod_src = stage_dir / "modules" / "selfaware-engine-1.0.0"
        mod_dst = ucp_dir / "modules" / "selfaware-engine-1.0.0"
        actions.append(f"Install module -> {mod_dst}")
        if not dry_run and mod_src.is_dir():
            if mod_dst.exists():
                shutil.rmtree(mod_dst)
            shutil.copytree(mod_src, mod_dst)

        for base_plug in (
            "Selfaware-AI-Core-1.0.0",
            "Selfaware-AI-Standard-1.0.0",
        ):
            p_src = stage_dir / "plugins" / base_plug
            p_dst = ucp_dir / "plugins" / base_plug
            actions.append(f"Install base plugin -> {p_dst}")
            if not dry_run and p_src.is_dir():
                if p_dst.exists():
                    shutil.rmtree(p_dst)
                shutil.copytree(p_src, p_dst)

        # 2. Install our 5 contenders with ShadowRaider on caliph (leaving abbot for SamurAI!)
        for spec in CONTENDER_SPECS:
            short = spec["short"]
            plug_name = spec["plugin"]
            dst = ucp_dir / "plugins" / f"{plug_name}-1.0.0"
            src_name = (
                "Selfaware-AI-SamurAI-1.0.0" if short == "ShadowRaider" else f"{plug_name}-1.0.0"
            )
            src = stage_dir / "plugins" / src_name
            actions.append(f"Install contender {short} ({spec['slot']}) -> {dst}")
            if dry_run:
                continue
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
            if short == "ShadowRaider":
                old_res = dst / "resources" / "ai" / "SamurAI"
                new_res = dst / "resources" / "ai" / "ShadowRaider"
                if old_res.is_dir():
                    old_res.rename(new_res)
                # Retarget plugin metadata and aiSwapper slot from abbot -> caliph
                def_yml = dst / "definition.yml"
                def_yml.write_text(
                    def_yml.read_text(encoding="utf-8")
                    .replace("name: Selfaware-AI-SamurAI", "name: Selfaware-AI-ShadowRaider")
                    .replace(
                        'display-name: "Selfaware AI: SamurAI"',
                        'display-name: "Selfaware AI: ShadowRaider"',
                    ),
                    encoding="utf-8",
                )
                cfg_yml = dst / "config.yml"
                cfg_yml.write_text(
                    cfg_yml.read_text(encoding="utf-8")
                    .replace("abbot:", "caliph:")
                    .replace("Selfaware-AI-SamurAI-1.0.0", "Selfaware-AI-ShadowRaider-1.0.0")
                    .replace("resources/ai/SamurAI/", "resources/ai/ShadowRaider/")
                    .replace("name: SamurAI", "name: ShadowRaider"),
                    encoding="utf-8",
                )
                lines_json = new_res / "lines.json"
                if lines_json.is_file():
                    ldata = json.loads(lines_json.read_text(encoding="utf-8"))
                    ldata["ai_name"] = "ShadowRaider"
                    ldata["unknown_1"] = "ShadowRaider"
                    ldata["title_1"] = spec["title"]
                    ldata["description"] = spec["desc"]
                    lines_json.write_text(
                        json.dumps(ldata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                    )
                meta_json = new_res / "meta.json"
                if meta_json.is_file():
                    mdata = json.loads(meta_json.read_text(encoding="utf-8"))
                    mdata["name"] = "ShadowRaider"
                    meta_json.write_text(
                        json.dumps(mdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                    )

            # Ensure aiSwapper 1.5.0 finds portrait.png & portrait_small.png directly in resources/ai/<Short>/
            ai_res = dst / "resources" / "ai" / short
            portrait_src_dir = PORTRAITS_ROOT / short
            for fn in ("portrait.png", "portrait_small.png"):
                _copy_if_exists(portrait_src_dir / fn, ai_res / fn)
                _copy_if_exists(portrait_src_dir / fn, ai_res / "portrait" / fn)

        # 3. Optional bridge updates (Spectator Switch support, drawbridge guard, fast eye cadence)
        if update_bridge:
            vs_dir = ucp_dir / "villagestudio"
            actions.append(
                f"Update bridge logik.lua + eye.lua + eye_cadence.txt={cadence_ticks} -> {vs_dir}"
            )
            if not dry_run:
                _backup_and_copy(
                    REPO_ROOT / "bridge" / "villagestudio" / "logik.lua", vs_dir / "logik.lua"
                )
                _backup_and_copy(REPO_ROOT / "ai" / "eye" / "eye.lua", vs_dir / "eye.lua")
                (vs_dir / "eye_cadence.txt").write_text(f"{int(cadence_ticks)}\n", encoding="utf-8")
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

    return actions


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Install the 5 Mind+Hand contenders into a Stronghold Crusader UCP3 folder."
    )
    parser.add_argument("--instance", required=True, help="Stronghold Crusader install folder")
    parser.add_argument(
        "--skip-bridge",
        action="store_true",
        help="Do not touch ucp/villagestudio/logik.lua or eye.lua",
    )
    parser.add_argument(
        "--cadence",
        type=int,
        default=10,
        help="Game-tick cadence written to eye_cadence.txt (default: 10)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Print planned actions without writing"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    actions = install_arena(
        Path(args.instance).expanduser().resolve(),
        update_bridge=not args.skip_bridge,
        cadence_ticks=args.cadence,
        dry_run=args.dry_run,
    )
    for line in actions:
        print(line)
    if not args.dry_run:
        print(
            "\nDone! Enable the 5 Selfaware-AI-* contender plugins in UCP3 (or ucp-config.yml), "
            "launch Stronghold Crusader, and run:\n"
            f'  uv run python tools/live_arena/arena_runner.py --instance "{args.instance}" '
            '--upstream-repo "<path-to-your-main-checkout>"'
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
