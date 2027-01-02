"""Read-only capability probe & non-invasive headless build blueprint for OpenSHC (#439).

Inspects a local ``OpenSHC`` checkout (strictly read-only — never writes into it) to report:
1. Repository layout, git revision, and exact C++ function coverage by subsystem
   (working tree and, if present, ``origin/main`` via read-only ``git`` commands).
2. Exact ``file:line`` coordinates and SHC 1.41 virtual addresses for every headless
   bypass/hook point:
   - Single-instance mutex, DirectDraw, Miles audio, Bink video, GM1/SFX loading
   - Wall-clock / tick-rate limiter (``determineGameTicksToPerform``, ``renderBltAndFlip``)
   - Simulation tick loop (``processGameTick``, ``processSingleTimeTick``)
   - Render skip + mandatory floating-layer cleanup (``renderMap``, ``RenderDisplayElementsUnk``)
   - Skirmish setup & command queue dispatch (``commitSkirmishSettings``, ``LaunchSkirmishGame``,
     ``queueCommand``, ``processWaitingCommands``, ``checkSkirmishGameDefeat``)
3. Static global initialization readiness (``MACRO_STRUCT_INSTANCE`` vs ``data.asm``).
4. Installed local Windows build toolchains (bundled ``MSVC1400-SP1``, VS2022 BuildTools,
   ``cmake``, ``ninja``, ``clang``, ``gcc``, ``rustc``).
5. Non-invasive out-of-tree CMake headless overlay blueprint compiling with
   ``-DOPENSHC_HEADLESS=1``.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DEFAULT_OPENSHC_DIR = Path(r"S:\Projects\UCP\OpenSHC")

_FN_COMMENT_RE = re.compile(r"//\s*FUNCTION:\s*STRONGHOLDCRUSADER\s+(0x[0-9A-Fa-f]+)")
_RESOLVER_RE = re.compile(
    r"MACRO_FUNCTION_RESOLVER(?:_EXT)?\s*\((.*?)\)\s*([A-Za-z0-9_~]+)\s*;",
    re.DOTALL,
)
_ADDR_RE = re.compile(r"Address::SHC_3BB0A8C1_(0x[0-9A-Fa-f]+)")


@dataclass(frozen=True)
class HookSpec:
    """Specification of a known OpenSHC C++ hook / bypass point."""

    name: str
    category: str
    va_hex: str
    role: str
    required_for_headless: str


# Canonical hook & bypass catalog verified directly against OpenSHC (SHC 1.41 SHA 3BB0A8C1).
HEADLESS_HOOK_SPECS: tuple[HookSpec, ...] = (
    HookSpec(
        name="WinMain",
        category="loop",
        va_hex="0x0057BE10",
        role="Single-instance mutex, DirectDraw/Miles init, main loop, WaitMessage() stall",
        required_for_headless="replace_or_hook",
    ),
    HookSpec(
        name="determineGameTicksToPerform",
        category="timing",
        va_hex="0x00487A30",
        role="Wall-clock tick rate limiter (1000/gameSpeed, 11-tick per-frame cap)",
        required_for_headless="bypass_uncapped",
    ),
    HookSpec(
        name="processGameTick",
        category="simulation",
        va_hex="0x0045CD10",
        role="Master per-tick simulation entry (buildings, units, AI, entities, economy)",
        required_for_headless="keep_core",
    ),
    HookSpec(
        name="processSingleTimeTick",
        category="simulation",
        va_hex="0x0045CA20",
        role="200-tick load balancer, calendar, weekly tax/ale/fear, popularity, peasant cycle",
        required_for_headless="keep_core",
    ),
    HookSpec(
        name="initializeDirectDraw",
        category="graphics",
        va_hex="0x0046FA70",
        role="DirectDrawCreate, display modes, primary/backbuffer/map offscreen surfaces",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="createCrusaderWindow",
        category="graphics",
        va_hex="0x0046FF50",
        role="Win32 HWND creation and window positioning",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="prepareWindowAndDDraw_2Unk",
        category="graphics",
        va_hex="0x004729B0",
        role="Fullscreen/windowed DirectDraw reset and 800x600 fallback loop",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="renderMap",
        category="graphics",
        va_hex="0x004E8CF0",
        role="2,849-line CPU isometric map/unit renderer + clearAllFloatingLayerElements epilogue",
        required_for_headless="stub_keep_cleanup",
    ),
    HookSpec(
        name="renderBltAndFlip",
        category="graphics",
        va_hex="0x00470040",
        role="5 ms presentation gate + DirectDraw Blt/Flip to screen",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="RenderDisplayElementsUnk",
        category="graphics",
        va_hex="0x004AF700",
        role="HUD/popup text overlay rendering",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="loadGmFiles",
        category="assets",
        va_hex="0x00455C60",
        role="Loads .gm1 sprite packs; simulation reads frame counts from headers",
        required_for_headless="headers_only_stub",
    ),
    HookSpec(
        name="initMiles",
        category="audio",
        va_hex="0x0047C400",
        role="Miles Sound System (Mss32.dll) waveOut + 50 ms multimedia timer callback",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="loadSFX",
        category="audio",
        va_hex="0x0044BCA0",
        role="Loads WAV sound banks and volume tables",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="processBinkFrames",
        category="video",
        va_hex="0x00409200",
        role="Bink (binkw32.dll) advisor/video frame decoding",
        required_for_headless="stub_noop",
    ),
    HookSpec(
        name="queueCommand",
        category="commands",
        va_hex="0x00489100",
        role="Enqueues GameCommand into GameSynchronyState command ring buffer",
        required_for_headless="keep_core",
    ),
    HookSpec(
        name="processWaitingCommands",
        category="commands",
        va_hex="0x004892F0",
        role="Dispatches queued GameCommands through DAT_ProtocolDefinedData.commandFunctions",
        required_for_headless="keep_core",
    ),
    HookSpec(
        name="commitSkirmishSettings",
        category="skirmish",
        va_hex="0x00486C40",
        role="Commits lobby seats, teams, positions, balance, intensity, and map name",
        required_for_headless="keep_core",
    ),
    HookSpec(
        name="MenuItemActionHandler_LobbyMenu_LobbyscreenStartButtonClick",
        category="skirmish",
        va_hex="0x00442640",
        role="Lobby Start button (case 4): seeds RNG and calls LaunchSkirmishGame(0)",
        required_for_headless="reference_init",
    ),
    HookSpec(
        name="LaunchSkirmishGame",
        category="skirmish",
        va_hex="0x00441270",
        role="Direct skirmish match loader (teams, readMapOrSavFile, AI/AIV reset, tick=1)",
        required_for_headless="keep_core",
    ),
    HookSpec(
        name="checkSkirmishGameDefeat",
        category="skirmish",
        va_hex="0x00486600",
        role="Per-tick team victory/defeat evaluation setting mapAndTime.gameOver",
        required_for_headless="keep_core",
    ),
)


@dataclass(frozen=True)
class AnchorMatch:
    """Verified source location for one OpenSHC hook point."""

    name: str
    category: str
    expected_va: str
    role: str
    required_for_headless: str
    resolver_location: str | None
    cpp_location: str | None
    implemented_in_worktree: bool


@dataclass(frozen=True)
class ToolchainStatus:
    """Detected native C++/build toolchain availability on the host machine."""

    bundled_msvc1400_cl: str | None
    vs2022_install_path: str | None
    vs2022_cl_x86: str | None
    vs2022_ninja: str | None
    cmake: str | None
    clang: str | None
    gcc: str | None
    rustc: str | None

    @property
    def can_compile_openshc_native(self) -> bool:
        return self.bundled_msvc1400_cl is not None or self.vs2022_cl_x86 is not None


@dataclass(frozen=True)
class OpenShcProbeReport:
    """Full structured capability report produced by ``probe_openshc``."""

    openshc_dir: str
    git_head: str | None
    git_origin_main: str | None
    total_resolvers: int
    implemented_in_worktree: int
    missing_in_worktree: int
    coverage_pct_worktree: float
    origin_main_resolvers: int | None
    origin_main_implemented: int | None
    origin_main_coverage_pct: float | None
    globals_total: int
    globals_with_instance_macro: int
    data_asm_present: bool
    subsystem_coverage: dict[str, dict[str, int]]
    anchors: tuple[AnchorMatch, ...]
    winmain_markers: dict[str, int]
    toolchain: ToolchainStatus
    blockers_for_standalone_exe: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["toolchain"]["can_compile_openshc_native"] = (
            self.toolchain.can_compile_openshc_native
        )
        return payload


def _run_git_readonly(repo: Path, args: Sequence[str]) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def probe_toolchain(openshc_dir: Path | None = None) -> ToolchainStatus:
    """Detect bundled MSVC1400-SP1 and host compilers without mutating environment."""
    bundled_cl: str | None = None
    if openshc_dir is not None:
        candidate = openshc_dir / "MSVC1400-SP1" / "VC" / "bin" / "cl.exe"
        if candidate.is_file():
            bundled_cl = str(candidate)

    vs2022_path: str | None = None
    vs2022_cl_x86: str | None = None
    vs2022_ninja: str | None = None
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / (
        r"Microsoft Visual Studio\Installer\vswhere.exe"
    )
    if vswhere.is_file():
        try:
            proc = subprocess.run(
                [str(vswhere), "-latest", "-products", "*", "-property", "installationPath"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                vs2022_path = proc.stdout.strip().splitlines()[0]
                vs_root = Path(vs2022_path)
                cl_hits = sorted(vs_root.glob(r"VC\Tools\MSVC\*\bin\Hostx64\x86\cl.exe"))
                if cl_hits:
                    vs2022_cl_x86 = str(cl_hits[-1])
                ninja_cand = vs_root / (
                    r"Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe"
                )
                if ninja_cand.is_file():
                    vs2022_ninja = str(ninja_cand)
        except (OSError, subprocess.SubprocessError):
            pass

    cmake = shutil.which("cmake")
    if cmake is None and vs2022_path is not None:
        vs_cmake = Path(vs2022_path) / (
            r"Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
        )
        if vs_cmake.is_file():
            cmake = str(vs_cmake)

    return ToolchainStatus(
        bundled_msvc1400_cl=bundled_cl,
        vs2022_install_path=vs2022_path,
        vs2022_cl_x86=vs2022_cl_x86,
        vs2022_ninja=vs2022_ninja or shutil.which("ninja"),
        cmake=cmake,
        clang=shutil.which("clang") or shutil.which("clang-cl"),
        gcc=shutil.which("gcc"),
        rustc=shutil.which("rustc"),
    )


def _scan_winmain_markers(winmain_cpp: Path) -> dict[str, int]:
    """Return exact 1-based line numbers of key bypass points inside ``WinMain.cpp``."""
    if not winmain_cpp.is_file():
        return {}
    patterns = {
        "single_instance_mutex": "CreateMutexA(",
        "detect_ddraw": "DetectDXVersionByLoadingDDRAW",
        "create_window": "createCrusaderWindow",
        "prepare_ddraw": "prepareWindowAndDDraw_2Unk",
        "init_miles": "initMiles",
        "load_gm_files": "loadGmFiles",
        "load_sfx": "loadSFX",
        "peek_message": "PeekMessageA(",
        "determine_ticks": "determineGameTicksToPerform",
        "process_commands": "processWaitingCommands",
        "process_game_tick": "processGameTick",
        "render_map": "ViewportRenderState_Func::renderMap",
        "render_display_elements": "RenderDisplayElementsUnk",
        "render_menu_view": "RenderCurrentMenuView",
        "render_blt_and_flip": "WindowAndDirectDraw_Func::renderBltAndFlip",
        "wait_message_stall": "WaitMessage()",
    }
    found: dict[str, int] = {}
    lines = winmain_cpp.read_text(encoding="utf-8", errors="replace").splitlines()
    for line_no, text in enumerate(lines, start=1):
        for key, needle in patterns.items():
            if key not in found and needle in text:
                found[key] = line_no
    return found


def _probe_origin_main_counts(openshc_dir: Path) -> tuple[int | None, int | None, float | None]:
    """Read-only git inspection of ``origin/main`` function coverage when present."""
    fn_out = _run_git_readonly(
        openshc_dir,
        ["grep", "-h", "-E", "// FUNCTION:", "origin/main", "--", "src/OpenSHC/*.cpp"],
    )
    res_out = _run_git_readonly(
        openshc_dir,
        [
            "grep",
            "-h",
            "-E",
            "Address::SHC_3BB0A8C1_0x",
            "origin/main",
            "--",
            "src/OpenSHC/*.func.hpp",
        ],
    )
    if not fn_out or not res_out:
        return None, None, None
    impl_addrs = {a.upper() for a in re.findall(r"0x([0-9A-Fa-f]{8})", fn_out)}
    res_addrs = {
        a.upper() for a in re.findall(r"Address::SHC_3BB0A8C1_0x([0-9A-Fa-f]{8})", res_out)
    }
    if not res_addrs:
        return None, None, None
    covered = len(impl_addrs & res_addrs)
    total = len(res_addrs)
    return total, covered, round(covered * 100.0 / total, 2)


def probe_openshc(openshc_dir: Path = DEFAULT_OPENSHC_DIR) -> OpenShcProbeReport:
    """Inspect ``openshc_dir`` (strictly read-only) and return an ``OpenShcProbeReport``."""
    src_root = openshc_dir / "src" / "OpenSHC"
    if not src_root.is_dir():
        raise FileNotFoundError(f"OpenSHC source directory not found: {src_root}")

    # 1. Index every // FUNCTION: STRONGHOLDCRUSADER 0x... implementation in working tree.
    impl_by_addr: dict[int, str] = {}
    for cpp in src_root.rglob("*.cpp"):
        text = cpp.read_text(encoding="utf-8", errors="replace")
        for match in _FN_COMMENT_RE.finditer(text):
            addr = int(match.group(1), 16)
            line_no = text[: match.start()].count("\n") + 1
            rel = cpp.relative_to(openshc_dir).as_posix()
            impl_by_addr[addr] = f"{rel}:{line_no}"

    # 2. Scan every MACRO_FUNCTION_RESOLVER in src/OpenSHC/**/*.func.hpp.
    resolver_by_name: dict[str, tuple[int, str]] = {}
    total_resolvers = 0
    implemented = 0
    sub_total: collections.Counter[str] = collections.Counter()
    sub_impl: collections.Counter[str] = collections.Counter()

    for hpp in sorted(src_root.rglob("*.func.hpp")):
        rel_from_src = hpp.relative_to(src_root).as_posix()
        rel_from_repo = hpp.relative_to(openshc_dir).as_posix()
        subsystem = rel_from_src.split("/")[0].replace(".func.hpp", "")
        text = hpp.read_text(encoding="utf-8", errors="replace")
        for match in _RESOLVER_RE.finditer(text):
            body, fn_name = match.group(1), match.group(2)
            addr_match = _ADDR_RE.search(body)
            if not addr_match:
                continue
            addr = int(addr_match.group(1), 16)
            line_no = text[: match.start()].count("\n") + 1
            total_resolvers += 1
            sub_total[subsystem] += 1
            if addr in impl_by_addr:
                implemented += 1
                sub_impl[subsystem] += 1
            resolver_by_name.setdefault(fn_name, (addr, f"{rel_from_repo}:{line_no}"))

    # 3. Resolve all canonical headless hook anchors.
    anchors: list[AnchorMatch] = []
    for spec in HEADLESS_HOOK_SPECS:
        expected_addr = int(spec.va_hex, 16)
        res_entry = resolver_by_name.get(spec.name)
        res_loc = res_entry[1] if res_entry is not None else None
        cpp_loc = impl_by_addr.get(expected_addr)
        anchors.append(
            AnchorMatch(
                name=spec.name,
                category=spec.category,
                expected_va=spec.va_hex,
                role=spec.role,
                required_for_headless=spec.required_for_headless,
                resolver_location=res_loc,
                cpp_location=cpp_loc,
                implemented_in_worktree=cpp_loc is not None,
            )
        )

    # 4. Inspect Globals/*.hpp and data.asm.
    globals_dir = src_root / "Globals"
    globals_total = 0
    globals_inst = 0
    if globals_dir.is_dir():
        for hpp in globals_dir.glob("*.hpp"):
            globals_total += 1
            if "MACRO_STRUCT_INSTANCE" in hpp.read_text(encoding="utf-8", errors="replace"):
                globals_inst += 1

    git_head = _run_git_readonly(openshc_dir, ["rev-parse", "--short=9", "HEAD"])
    git_origin_main = _run_git_readonly(openshc_dir, ["rev-parse", "--short=9", "origin/main"])
    om_total, om_impl, om_pct = _probe_origin_main_counts(openshc_dir)

    subsystem_coverage = {
        sub: {
            "implemented": sub_impl[sub],
            "total": tot,
            "missing": tot - sub_impl[sub],
        }
        for sub, tot in sorted(sub_total.items(), key=lambda kv: (-kv[1], kv[0]))
    }

    blockers = (
        "Static defined-data tables (DAT_ProtocolDefinedData @ 0x00B38B7C, "
        "DAT_UnitPropertiesDefinedData @ 0x00B4DF4C, DAT_MapDefinedData @ 0x00B601BC, "
        "DAT_RenderingDefinedData @ 0x005C2A6C) are zero-initialized BSS under "
        "MACRO_STRUCT_INSTANCE in OPEN_SHC_EXE mode; standalone EXE requires a static data "
        "hydration loader or Phase 1 OPEN_SHC_DLL execution inside Stronghold Crusader.exe.",
        "45 CRT/OS resolvers (38 OS.func.hpp wrappers + 5 Meta atexit destructors + 2 Global/Init "
        "CRT lock constructors) require a ~60-line MSVCRT bridge plus -DREIMPLEMENTED_CRT=1.",
        "Simulation calls read .gm1 frame counts from gmFileHeaderColorpaletteArray "
        "(setEntityParameters, setProjectileEntityValues2, createTree); headless asset loader "
        "must parse ~5 KB of GM1 headers without decoding pixels or creating DirectDraw surfaces.",
        "Skipping renderMap (0x004E8CF0) must preserve its 3-line cleanup epilogue "
        "(clearAllFloatingLayerElements, field_0x5549b8 = 0, field_0x1dc = -1).",
    )

    coverage_pct = round(implemented * 100.0 / total_resolvers, 2) if total_resolvers else 0.0
    return OpenShcProbeReport(
        openshc_dir=str(openshc_dir),
        git_head=git_head,
        git_origin_main=git_origin_main,
        total_resolvers=total_resolvers,
        implemented_in_worktree=implemented,
        missing_in_worktree=total_resolvers - implemented,
        coverage_pct_worktree=coverage_pct,
        origin_main_resolvers=om_total,
        origin_main_implemented=om_impl,
        origin_main_coverage_pct=om_pct,
        globals_total=globals_total,
        globals_with_instance_macro=globals_inst,
        data_asm_present=(openshc_dir / "src" / "symbols" / "data.asm").is_file(),
        subsystem_coverage=subsystem_coverage,
        anchors=tuple(anchors),
        winmain_markers=_scan_winmain_markers(src_root / "Global" / "WinMain.cpp"),
        toolchain=probe_toolchain(openshc_dir),
        blockers_for_standalone_exe=blockers,
    )


def generate_headless_cmake_overlay(openshc_dir: Path, shim_cpp: Path) -> str:
    """Generate a non-invasive out-of-tree CMake overlay compiling OpenSHC with -DOPENSHC_HEADLESS=1.

    Never edits ``openshc_dir/CMakeLists.txt``; lives in a separate build directory and references
    ``openshc_dir`` strictly read-only.
    """
    src_posix = openshc_dir.as_posix()
    shim_posix = shim_cpp.as_posix()
    return f"""# Auto-generated non-invasive OpenSHC Headless CMake overlay (Issue #439)
# References OpenSHC strictly read-only: {src_posix}
cmake_minimum_required(VERSION 3.21)
project(OpenSHC_Headless LANGUAGES C CXX)

set(OPENSHC_ROOT "{src_posix}" CACHE PATH "Read-only OpenSHC checkout")
set(OPENSHC_HEADLESS_SHIM "{shim_posix}" CACHE FILEPATH "Headless shim source")

# Lazy resolver forced-include header prevents linking uncalled UI/DirectDraw/Miles TUs
file(WRITE "${{CMAKE_CURRENT_BINARY_DIR}}/headless_pch.h"
    "#pragma once\\n"
    "#include \\"pch.h\\"\\n"
    "#ifdef OPENSHC_HEADLESS\\n"
    "#undef MACRO_FUNCTION_RESOLVER_EXT\\n"
    "#define MACRO_FUNCTION_RESOLVER_EXT(FT, IMPL, GA, FA, OPT) \\\\\\n"
    "    typedef FunctionResolver::Resolver<FT, IMPL, GA, FA, OPT>::Function\\n"
    "#endif\\n"
)

set(OPENSHC_COMMON_INCLUDES
    "${{OPENSHC_ROOT}}/src"
    "${{OPENSHC_ROOT}}/src/precomp"
    "${{OPENSHC_ROOT}}/dependencies/recreated/include"
    "${{OPENSHC_ROOT}}/dependencies/DXSDK_Aug2007/include"
    "${{OPENSHC_ROOT}}/dependencies/ucp3/include"
    "${{OPENSHC_ROOT}}/dependencies/lua/include"
    "${{OPENSHC_ROOT}}/dependencies/pklib"
)

# Phase 1: Headless UCP3 DLL overlay (runs inside Stronghold Crusader.exe with live .data tables)
add_library(OpenSHC_Headless_DLL SHARED
    "${{OPENSHC_HEADLESS_SHIM}}"
    "${{OPENSHC_ROOT}}/src/core/Resolver.cpp"
)
target_include_directories(OpenSHC_Headless_DLL PRIVATE ${{OPENSHC_COMMON_INCLUDES}})
target_compile_definitions(OpenSHC_Headless_DLL PRIVATE
    WIN32 _WINDOWS NDEBUG OPEN_SHC_DLL REIMPLEMENTED_CRT=0 OPENSHC_HEADLESS=1
)
target_compile_options(OpenSHC_Headless_DLL PRIVATE
    /O2 /EHsc /MT "/FI${{CMAKE_CURRENT_BINARY_DIR}}/headless_pch.h"
)
target_link_options(OpenSHC_Headless_DLL PRIVATE /MACHINE:X86)
target_link_libraries(OpenSHC_Headless_DLL PRIVATE
    "${{OPENSHC_ROOT}}/dependencies/ucp3/lib/ucp3.lib"
    "${{OPENSHC_ROOT}}/dependencies/lua/lib/lua.lib"
    winmm
)

# Phase 2: Standalone headless kernel target (ZERO DirectDraw, ZERO Miles, ZERO Bink, ZERO UCP3)
add_library(OpenSHC_Headless_Kernel STATIC
    "${{OPENSHC_HEADLESS_SHIM}}"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Random/RNG/populateRNG1040.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Random/RNG/nextRandomNumber1.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Random/RNG/nextRandomNumber2.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/updateDateAndTime.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/updateTaxing.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/updateAleRate.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/updateFearFactorProductivity.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/updatePopularity.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/calculateTaxIncomeForPlayer.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/calculateTaxBribeExpenseForPlayer.cpp"
    "${{OPENSHC_ROOT}}/src/OpenSHC/Game/GameStateStructures/computeAleCoverage.cpp"
)
target_include_directories(OpenSHC_Headless_Kernel PRIVATE ${{OPENSHC_COMMON_INCLUDES}})
target_compile_definitions(OpenSHC_Headless_Kernel PRIVATE
    WIN32 _WINDOWS NDEBUG OPEN_SHC_EXE REIMPLEMENTED_CRT=1 OPENSHC_HEADLESS=1
)
target_compile_options(OpenSHC_Headless_Kernel PRIVATE
    /O2 /EHsc /MT "/FI${{CMAKE_CURRENT_BINARY_DIR}}/headless_pch.h"
)
"""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only OpenSHC headless simulation capability probe (Issue #439)."
    )
    parser.add_argument("--openshc", type=Path, default=DEFAULT_OPENSHC_DIR)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--emit-cmake", type=Path, default=None)
    args = parser.parse_args(argv)

    report = probe_openshc(args.openshc)
    if args.emit_cmake is not None:
        shim = Path(__file__).resolve().with_name("openshc_headless_shim.cpp")
        args.emit_cmake.parent.mkdir(parents=True, exist_ok=True)
        args.emit_cmake.write_text(
            generate_headless_cmake_overlay(args.openshc, shim), encoding="utf-8"
        )
    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(
            f"OpenSHC @ {report.openshc_dir} (HEAD={report.git_head}, "
            f"origin/main={report.git_origin_main})"
        )
        print(
            f"  Worktree coverage : {report.implemented_in_worktree}/{report.total_resolvers} "
            f"({report.coverage_pct_worktree:.2f}%)"
        )
        if report.origin_main_resolvers is not None:
            print(
                f"  origin/main       : {report.origin_main_implemented}/"
                f"{report.origin_main_resolvers} ({report.origin_main_coverage_pct:.2f}%)"
            )
        print(
            f"  Native compiler   : MSVC1400-SP1={report.toolchain.bundled_msvc1400_cl} | "
            f"VS2022-x86={report.toolchain.vs2022_cl_x86}"
        )
        for anchor in report.anchors:
            status = "CPP" if anchor.implemented_in_worktree else "DECL-ONLY"
            loc = anchor.cpp_location or anchor.resolver_location or "MISSING"
            print(f"  [{status:9s}] {anchor.expected_va} {anchor.name} -> {loc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
