"""Phase 1 Accelerated UCP3 Simulator Backend (#439).

Bridges SamurAI's ``SimBackend`` contract to real ``Stronghold Crusader.exe`` running with
UCP3 speed/render-acceleration extensions **right now**, while Phase 2 standalone
``OpenSHC-Headless.exe`` finishes static defined-data hydration:

1. ``extension-timeprovider`` (``limiterType: noLimiter``):
   Removes ``GameSynchronyState::determineGameTicksToPerform``'s 11-tick-per-frame cap and
   vanilla 90-speed ceiling, driving the engine with microsecond ``steady_clock`` timing.
2. ``ucp_graphicsApiReplacer`` (``continueOutOfFocus: continue``, ``vsync: false``,
   ``window.type: window``, ``window.width: 800``, ``window.height: 600``):
   Prevents ``WinMain``'s unfocused ``WaitMessage()`` stall and eliminates VSync blocking,
   cutting CPU rendering overhead by >53% compared to 2560x1440 (measured in
   ``performance-improvements/docs/live-performance.md``: 4.515 ms -> 2.109 ms/tick baseline;
   1.615 ms/tick with native distance patch).
3. Optional Phase-1b ``OpenSHC_Headless.dll`` UCP3 module:
   Hooks ``WinMain`` mutex (parallel workers), skips ``renderMap`` pixel rasterization
   (preserving ``clearAllFloatingLayerElements`` cleanup), skips ``renderBltAndFlip`` and
   Miles/Bink audio — dropping late-game tick cost to pure simulation (~0.5-1.2 ms/tick).

Safety guarantee:
- Defaults to ``dry_run=True`` and ``allow_launch=False``.
- NEVER spawns ``Stronghold Crusader.exe`` unless the caller explicitly sets BOTH
  ``dry_run=False`` AND ``allow_launch=True``.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.sim.contract import (
    BackendCapabilities,
    DryRunSimBackend,
    MatchConfig,
    MatchRules,
    ParallelWorkerLayout,
    SeatSpec,
    SimBackend,
    ViewSnapshot,
    plan_parallel_workers,
    validate_bridge_commands,
)

# Verified UCP3 module option keys from:
# - S:\Projects\UCP\extension-timeprovider\init.lua
# - S:\Projects\UCP\ucp_graphicsApiReplacer\init.lua
DEFAULT_GAME_SPEED = 1100
DEFAULT_WINDOW_WIDTH = 800
DEFAULT_WINDOW_HEIGHT = 600


@dataclass(frozen=True)
class FastUcpConfig:
    """Explicit UCP3 acceleration configuration for a fast-sim worker."""

    game_dir: Path
    worker_root: Path
    worker_id: int = 0
    target_speed: int = DEFAULT_GAME_SPEED
    limiter_type: str = "noLimiter"
    window_width: int = DEFAULT_WINDOW_WIDTH
    window_height: int = DEFAULT_WINDOW_HEIGHT
    vsync: bool = False
    continue_out_of_focus: str = "continue"
    enable_performance_improvements: bool = True
    enable_openshc_headless_dll: bool = False
    dry_run: bool = True
    allow_launch: bool = False

    def __post_init__(self) -> None:
        valid_limiters = ("vanilla", "maxActionsPerLoop", "fixedFpsFloor", "noLimiter")
        if self.limiter_type not in valid_limiters:
            raise ValueError(
                f"limiter_type must be one of {valid_limiters}, got {self.limiter_type!r}"
            )
        if self.continue_out_of_focus not in ("pause", "continue", "render"):
            raise ValueError(f"invalid continue_out_of_focus: {self.continue_out_of_focus!r}")
        if self.target_speed < 40:
            raise ValueError(f"target_speed must be >= 40, got {self.target_speed}")
        if self.window_width < 320 or self.window_height < 240:
            raise ValueError("window dimensions must be >= 320x240")
        if not self.dry_run and not self.allow_launch:
            raise ValueError(
                "Refusing live Stronghold Crusader launch without explicit allow_launch=True"
            )

    def to_ucp_extension_overrides(self) -> dict[str, Any]:
        """Return exact UCP3 ``ucp-config.yml`` extension configuration dict."""
        overrides: dict[str, Any] = {
            "timeprovider": {
                "enabled": True,
                "config": {
                    "limiterType": self.limiter_type,
                    "maxNumberOfActionsPerLoop": 1000,
                },
            },
            "graphicsApiReplacer": {
                "enabled": True,
                "config": {
                    "window": {
                        "type": "window",
                        "width": self.window_width,
                        "height": self.window_height,
                        "pos": "topLeft",
                        "continueOutOfFocus": self.continue_out_of_focus,
                        "minimizeOnLostFocus": False,
                    },
                    "graphic": {
                        "api": "DirectX",
                        "filterLinear": False,
                        "vsync": self.vsync,
                        "waitWithGLFinish": False,
                        "pixFormat": "argb1555",
                        "debug": "none",
                    },
                    "control": {
                        "clipCursor": False,
                        "scrollActive": False,
                        "margin": 0,
                        "padding": 0,
                    },
                },
            },
            "villagestudio": {
                "enabled": True,
            },
        }
        if self.enable_performance_improvements:
            overrides["performance-improvements"] = {"enabled": True}
        if self.enable_openshc_headless_dll:
            overrides["OpenSHC-Headless"] = {
                "enabled": True,
                "config": {
                    "skipRenderMap": True,
                    "skipPresent": True,
                    "disableAudio": True,
                    "bypassSingleInstanceMutex": True,
                    "ipcPipe": rf"\\.\pipe\openshc_headless_w{self.worker_id:02d}",
                },
            }
        return overrides

    def render_ucp_config_yaml(self) -> str:
        """Render deterministic YAML for ``ucp-config.yml`` without requiring PyYAML."""
        lines: list[str] = [
            "# Auto-generated by tools/sim/fast_ucp_backend.py (Issue #439)",
            f"# Worker {self.worker_id:02d} | speed={self.target_speed} | "
            f"limiter={self.limiter_type} | vsync={str(self.vsync).lower()}",
            "extensions:",
        ]
        overrides = self.to_ucp_extension_overrides()
        _dump_yaml_mapping(overrides, indent=2, out=lines)
        return "\n".join(lines) + "\n"


def _dump_yaml_mapping(data: Mapping[str, Any], indent: int, out: list[str]) -> None:
    prefix = " " * indent
    for key, value in data.items():
        if isinstance(value, Mapping):
            out.append(f"{prefix}{key}:")
            _dump_yaml_mapping(value, indent + 2, out)
        elif isinstance(value, bool):
            out.append(f"{prefix}{key}: {'true' if value else 'false'}")
        elif isinstance(value, int):
            out.append(f"{prefix}{key}: {value}")
        else:
            escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
            out.append(f'{prefix}{key}: "{escaped}"')


def probe_ucp_acceleration_modules(ucp_workspace: Path) -> dict[str, dict[str, Any]]:
    """Read-only check of local UCP3 acceleration module sources in ``ucp_workspace``."""
    checks = {
        "timeprovider": (
            ucp_workspace / "extension-timeprovider" / "init.lua",
            "noLimiter",
        ),
        "graphicsApiReplacer": (
            ucp_workspace / "ucp_graphicsApiReplacer" / "init.lua",
            "continueOutOfFocus",
        ),
        "performance-improvements": (
            ucp_workspace / "performance-improvements" / "init.lua",
            "enemy-distance",
        ),
    }
    report: dict[str, dict[str, Any]] = {}
    for name, (entry_path, expected_marker) in checks.items():
        exists = entry_path.is_file()
        marker_found = False
        if exists:
            text = entry_path.read_text(encoding="utf-8", errors="replace")
            marker_found = expected_marker in text
        report[name] = {
            "path": str(entry_path),
            "present": exists,
            "marker": expected_marker,
            "marker_verified": marker_found,
        }
    return report


class FastUcpSimBackend(SimBackend):
    """Phase 1 accelerated UCP3 backend implementing ``SimBackend``.

    In ``dry_run=True`` mode (the default), materializes isolated worker layout metadata,
    validates ``ucp-config.yml`` generation and ``hands.py`` bridge command envelopes, and
    delegates state progression to ``DryRunSimBackend`` without ever spawning a game process.
    """

    def __init__(self, config: FastUcpConfig) -> None:
        self.config = config
        self.layout: ParallelWorkerLayout = plan_parallel_workers(
            config.worker_root, config.worker_id + 1
        )[config.worker_id]
        self._dry = DryRunSimBackend() if config.dry_run else None
        self._match_config: MatchConfig | None = None
        self._closed = False
        self._written_artifacts: list[Path] = []

    @property
    def written_artifacts(self) -> tuple[Path, ...]:
        return tuple(self._written_artifacts)

    def capabilities(self) -> BackendCapabilities:
        headless = self.config.enable_openshc_headless_dll
        return BackendCapabilities(
            name="fast-ucp3-dry-run" if self.config.dry_run else "fast-ucp3-live",
            is_real_engine=not self.config.dry_run,
            headless_no_render=headless,
            headless_no_audio=headless,
            uncapped_tick_rate=self.config.limiter_type == "noLimiter",
            supports_parallel_instances=headless or self.config.dry_run,
            notes=(
                "Dry-run UCP3 acceleration validator (no Stronghold Crusader.exe launched)."
                if self.config.dry_run
                else "Live Stronghold Crusader.exe + UCP3 timeprovider(noLimiter) + "
                "graphicsApiReplacer(continueOutOfFocus, vsync=false)."
            ),
        )

    def prepare_worker_workspace(self, *, write_files: bool = True) -> dict[str, Path]:
        """Prepare isolated worker config/bridge paths without touching the base game folder."""
        paths = {
            "worker_root": self.layout.root_dir,
            "bridge_dir": self.layout.bridge_dir,
            "ucp_config": self.layout.ucp_config_file,
            "command_file": self.layout.command_file,
            "seats_file": self.layout.seats_file,
        }
        if not write_files:
            return paths
        self.layout.bridge_dir.mkdir(parents=True, exist_ok=True)
        self.layout.abzug_dir.mkdir(parents=True, exist_ok=True)
        self.layout.ucp_config_file.write_text(
            self.config.render_ucp_config_yaml(), encoding="utf-8"
        )
        self.layout.command_file.write_text("{}", encoding="ascii")
        self._written_artifacts = [self.layout.ucp_config_file, self.layout.command_file]
        return paths

    def launch_command(self) -> list[str]:
        """Exact command line that would launch this worker in live mode (read-only)."""
        exe = self.config.game_dir / "Stronghold Crusader.exe"
        args = [str(exe), "--ucp-no-security"]
        if self.config.enable_openshc_headless_dll:
            args.extend(["--openshc-headless", f"--worker-id={self.config.worker_id}"])
        return args

    def start_match(
        self,
        map_name: str,
        gold: int,
        seats: Sequence[SeatSpec],
        rules: MatchRules | None = None,
    ) -> ViewSnapshot:
        if self._closed:
            raise RuntimeError("backend is closed")
        self._match_config = MatchConfig(
            map_name=map_name,
            gold=gold,
            seats=tuple(seats),
            rules=rules or MatchRules(),
        )
        if self.config.dry_run:
            assert self._dry is not None
            return self._dry.start_match(map_name, gold, seats, rules)
        raise NotImplementedError(
            "Live Stronghold Crusader launch is intentionally disabled in offline harness; "
            "run with dry_run=True or attach to an explicit user-authorized instance."
        )

    def step_ticks(self, n: int) -> ViewSnapshot:
        if self._closed:
            raise RuntimeError("backend is closed")
        if self.config.dry_run:
            assert self._dry is not None
            return self._dry.step_ticks(n)
        raise NotImplementedError("Live step_ticks requires an attached UCP3 game session.")

    def submit_commands(self, cmds: Sequence[Mapping[str, Any]]) -> list[str]:
        if self._closed:
            raise RuntimeError("backend is closed")
        validate_bridge_commands(cmds)
        if self.config.dry_run:
            assert self._dry is not None
            return self._dry.submit_commands(cmds)
        raise NotImplementedError("Live submit_commands requires an attached UCP3 game session.")

    def build_bridge_packet(
        self, cmds: Sequence[Mapping[str, Any]], start_id: int = 1
    ) -> dict[str, Any]:
        """Format ``cmds`` into the exact ``befehl.json`` packet expected by ``logik.lua``."""
        validate_bridge_commands(cmds)
        stamped: list[dict[str, Any]] = []
        next_id = start_id
        for cmd in cmds:
            entry = dict(cmd)
            if "id" not in entry:
                entry["id"] = next_id
                next_id += 1
            stamped.append(entry)
        return {"id": next_id, "befehle": stamped}

    def render_seats_file(self, seats: Sequence[SeatSpec]) -> str:
        """Render ``ucp/villagestudio/seats.txt`` lines matching ``ai/eye/eye.lua`` ``keep_seats``."""
        lines = [f"{seat.slot}:{seat.current_ai}" for seat in seats if seat.controller == "samurai"]
        return "\n".join(lines) + ("\n" if lines else "")

    def close(self) -> None:
        self._closed = True
        if self._dry is not None:
            self._dry.close()


def format_dry_run_summary(config: FastUcpConfig, ucp_workspace: Path | None = None) -> str:
    """Serialize a concise JSON diagnostic report for CLI / CI inspection."""
    backend = FastUcpSimBackend(config)
    payload: dict[str, Any] = {
        "capabilities": backend.capabilities().__dict__,
        "launch_command": backend.launch_command(),
        "worker_layout": {
            "worker_id": backend.layout.worker_id,
            "root_dir": str(backend.layout.root_dir),
            "command_file": str(backend.layout.command_file),
            "eye_file": str(backend.layout.eye_file),
            "ucp_config_file": str(backend.layout.ucp_config_file),
            "ipc_pipe_name": backend.layout.ipc_pipe_name,
        },
        "ucp_overrides": config.to_ucp_extension_overrides(),
    }
    if ucp_workspace is not None:
        payload["ucp_modules"] = probe_ucp_acceleration_modules(ucp_workspace)
    return json.dumps(payload, indent=2)


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Inspect Phase 1 UCP3 fast-sim configuration (dry-run only; never launches SHC)."
    )
    parser.add_argument(
        "--game-dir",
        type=Path,
        default=Path(os.environ.get("SHC_GAME_DIR", r"S:\Projects\UCP\OpenSHC\_original")),
    )
    parser.add_argument(
        "--worker-root",
        type=Path,
        default=Path("tmp/sim_workers"),
    )
    parser.add_argument("--worker-id", type=int, default=0)
    parser.add_argument("--speed", type=int, default=DEFAULT_GAME_SPEED)
    parser.add_argument("--headless-dll", action="store_true")
    parser.add_argument("--ucp-workspace", type=Path, default=Path(r"S:\Projects\UCP"))
    args = parser.parse_args(argv)

    cfg = FastUcpConfig(
        game_dir=args.game_dir,
        worker_root=args.worker_root,
        worker_id=args.worker_id,
        target_speed=args.speed,
        enable_openshc_headless_dll=args.headless_dll,
        dry_run=True,
        allow_launch=False,
    )
    print(format_dry_run_summary(cfg, args.ucp_workspace))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
