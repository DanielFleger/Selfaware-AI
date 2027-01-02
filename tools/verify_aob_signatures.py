"""Offline pure-stdlib PE binary verifier for bridge/villagestudio/aob_addresses.lua.

Parses PE32 sections (.text, .rdata, .data) and the Import Address Table (IAT)
using only the Python standard library, loads every declarative signature
directly from ``bridge/villagestudio/aob_addresses.lua``, and scans target
Stronghold Crusader binaries to verify deterministic uniqueness (count == 1)
and exact resolved virtual addresses.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LUA_PATH = REPO_ROOT / "bridge" / "villagestudio" / "aob_addresses.lua"
DEFAULT_VANILLA_EXE = Path(r"S:\Projects\UCP\LiveDemo-Vanilla\Stronghold Crusader.exe")
DEFAULT_OPENSHC_EXE = Path(
    r"C:\Users\Krarilotus\.t3\userdata\attachments"
    r"\b8f2f462-6224-432d-86d3-37462bffa07f-7a7af9db-393a-4910-a66a-3fc792176e97-exe.exe"
)

# Ground-truth Vanilla 1.41 HD (SHA-256 3bb0a8c1...) virtual addresses used ONLY
# for offline verification. The Lua runtime never embeds or falls back to these.
VANILLA_141_EXPECTED_VAS: dict[str, int] = {
    # Core Game State, Tick, Calendar, Teams & View
    "PLAYERS": 0x0115BDF8,
    "TICK": 0x0117CADC,
    "WEEK": 0x0117CAB0,
    "MONTH": 0x0117CAB4,
    "YEAR": 0x0117CAB8,
    "GAME_OVER_FLAG": 0x0117D500,
    "TEAMS": 0x0117D548,
    "GAME_CORE": 0x01FE7D10,
    "VIEW": 0x01FE7D1C,
    "GAME_CORE_MODE": 0x01FE7D78,
    "GAME_SPEED": 0x01FE7DD8,
    "CURRENT_TRAIL_TYPE": 0x01FE9CAC,
    "GAME_PAUSED": 0x01FEA054,
    # Units, Buildings, Entities, Tribes, Landscape, AIV & Pathfinding
    "UNITS_STATE": 0x01387F38,
    "UNITS": 0x0138854C,
    "BUILDINGS_STATE": 0x00F98520,
    "BUILDING_COUNT": 0x00F98528,
    "BUILDINGS": 0x00F98534,
    "ENTITY_STATE": 0x02350300,
    "ENTITY_COUNT": 0x02350304,
    "ENTITIES": 0x02350314,
    "TRIBES_STATE": 0x01667F78,
    "LANDSCAPE_STATE": 0x00F2CC38,
    "TREE_COUNT": 0x00F2CC48,
    "TREES": 0x00F2CC54,
    "ROCKS": 0x00F78F30,
    "AIV_MANAGER": 0x01866AB0,
    "PATHFINDING_STATE": 0x012BB8C8,
    "NO_CLIMBING": 0x012BB94C,
    # Synchrony, Lobby, Seats & RNG
    "SYNCHRONY_STATE": 0x0191D768,
    "GAME_MODE": 0x0191DD80,
    "IS_SKIRMISH_FLAG": 0x0191DE04,
    "FULL_ID": 0x0191DE10,
    "CURRENT_AI": 0x0191DE7C,
    "AI_VARIANT_ARRAY": 0x0191DEA0,
    "IS_MULTIPLAYER_FLAG": 0x0191DEF8,
    "MAP_NAME": 0x01A22F9C,
    "PLAYER_NAMES": 0x01A23384,
    "LOBBY_READY_ARRAY": 0x01A24518,
    "LOBBY_START_GOODS_MODE": 0x01A245A4,
    "LOBBY_GOLD_BALANCE": 0x01A24A4C,
    "LOBBY_TEAMS_ARRAY": 0x01A275B5,
    "LOBBY_START_POS_ARRAY": 0x01A275D0,
    "TRIGGER_PLAYER_SLOT": 0x01A275D8,
    "LOCAL_PLAYER_SLOT": 0x01A275DC,
    "RNG_STATE": 0x01A279C0,
    "RNG_VALUE2": 0x01A279C2,
    "SEED": 0x01A279C4,
    "RNG_COUNTER2": 0x01A31608,
    "RNG_COUNTER1": 0x01A3160C,
    # TileMap & Layers
    "ROWS_TABLE": 0x023372F8,
    "ROWS": 0x02337300,
    "TILE_MAP": 0x01A93208,
    "TILE_HEIGHT_Y_OFFSET": 0x01A96A48,
    "TILE_GFX": 0x01AE5688,
    "TILE_ALPHA_GFX": 0x01B0CAA8,
    "TILE_PILLAR_GFX": 0x01B5B2E8,
    "TILE_WALL_GFX": 0x01B82708,
    "TILE_RANDOM": 0x01BD0F48,
    "LOGIC": 0x01BF8368,
    "TILE_LOGIC2": 0x01C471E8,
    "TILE_ORGANISM": 0x01C6E798,
    "TILE_BUILDINGS": 0x01C95BB8,
    "HEIGHTS": 0x01D32C38,
    "TILE_BASE_HEIGHTS": 0x01D46648,
    "TILE_WALL_OWNER": 0x01D5A058,
    "TILE_SHOW_HI": 0x01D81478,
    "TILE_MISC_DISPLAY": 0x01D94E88,
    "TILE_DAMAGE": 0x01DBC2A8,
    "TILE_PATH_CONN": 0x01DF70D8,
    "LINKS": 0x01E1E4F8,
    "TILE_MAP_ORIENTATION": 0x01FE7AA4,
    "FLAT_VIEW_MODE": 0x01FE7AC0,
    "PLACE_RESULT_CODE": 0x01FE7B3C,
    "PLACE_RESULT_REASON": 0x01FE7B40,
    "RUBBLE_FLAG": 0x01FE7BAC,
    "PLACE_CHECK_FLAG": 0x01FE7BBC,
    # Static Defined Data, Rendering, Costs & Viewport
    "BUILDING_DEFINED_DATA": 0x005B7974,
    "BUILDING_TYPE_RUBBLE_TABLE": 0x005B9EA8,
    "START_GOLD_BASE": 0x00616680,
    "PLAYER_COLORS": 0x00AB7E30,
    "TREE_GROWTH_DATA": 0x00B47EB8,
    "UI_DRAG_DROP_DATA": 0x00B48EE4,
    "UNIT_PROPERTIES": 0x00B4DF4C,
    "GM_FIRST_PICTURE": 0x00D7CE90,
    "DIALOG_PURPOSE": 0x01126600,
    "WINDOW_DD": 0x00F98338,
    "WINDOW_DD_ZOOM_DIRTY": 0x00F983F8,
    "WINDOW_DD_MENU_DESC": 0x00F9843C,
    "WINDOW_DD_MAP_DESC": 0x00F984A8,
    "BUILDING_COSTS": 0x01124CF4,
    "VIEWPORT_STATE": 0x021AEBD8,
    "VIEWPORT_HUD_HIDDEN": 0x021AEC60,
    "VIEWPORT_ZOOMED_OUT": 0x021AEC68,
    # Win32 IAT Slots
    "IAT_EXITPROCESS": 0x0059E110,
    "IAT_SETWINDOWPOS": 0x0059E1F4,
    "IAT_GETFOREGROUNDWINDOW": 0x0059E208,
    # Engine Functions & Patch Sites
    "FN_DESTROY_BUILDING": 0x0041A7A0,
    "FN_MENU_MAIN_CLICK": 0x004251A0,
    "FN_RESET_AI_VAR": 0x00428050,
    "FN_PLACE_RANDOM_START": 0x00428480,
    "FN_LOBBY_SKIRMISH_TYPE_AND_BALANCE": 0x0042A840,
    "FN_LOBBY_MAP_SELECT_TABLE": 0x0042B470,
    "FN_LOBBY_MAP_SELECT_SCROLLBAR": 0x0042B7B0,
    "FN_SELECT_CRUSADE_MAIN": 0x0042BF00,
    "FN_SP_MAP_CHOICE_BUTTONS": 0x0042D640,
    "FN_NEW_MAP_TYPE_BUTTONS": 0x0042F2B0,
    "FN_NEW_MAP_SIZE_BUTTONS": 0x0042F940,
    "FN_EDITOR_LANDSCAPING_CAT": 0x00431460,
    "FN_EDITOR_LANDSCAPING_GEN": 0x004314E0,
    "FN_CUSTOM_SCENARIOS_MAIN": 0x00440770,
    "FN_LOBBY_MAP_SELECT_HEADER": 0x00440A50,
    "FN_LOBBY_PLAYER_LIST_BUTTONS": 0x00440E50,
    "FN_LAUNCH_SKIRMISH_GAME": 0x00441270,
    "FN_LOBBY_START_BUTTON_CLICK": 0x00442640,
    "FN_SP_MAP_CHOICE_TABLE": 0x00442C30,
    "FN_EDITOR_PROPERTIES_BUTTONS": 0x00443070,
    "FN_PROCESS_GAME_TICK": 0x0045CD10,
    "FN_INIT_RNG": 0x0046A760,
    "FN_CHANGE_MENU_VIEW": 0x0046B340,
    "FN_RENDER_BLT_AND_FLIP": 0x00470040,
    "FN_WINDOW_BLT": 0x00470610,
    "FN_TOGGLE_HUD_BAR": 0x00471AA0,
    "FN_TAKE_SCREENSHOT": 0x00479540,
    "FN_TRANSLATE_SENDER": 0x0047EAF0,
    "FN_SETUP_LOBBY": 0x00487650,
    "FN_QUEUE_COMMAND": 0x00489100,
    "PATCH_COMMAND_DISPATCH_CALL": 0x00489387,
    "FN_MENU_OPTIONS_CLICK": 0x00493BD0,
    "FN_MENU_SAVELOAD_CLICK": 0x004943B0,
    "FN_MENU_DIALOG_CLICK": 0x00494950,
    "FN_MENU_PAUSE_OPTIONS_CLICK": 0x00496B80,
    "FN_CAN_PLAYER_NAVIGATE": 0x004A5320,
    "FN_CAN_NAVIGATE_TILE": 0x004A6DF0,
    "FN_AI_LORD_SELECT_MAIN": 0x004AE7D0,
    "FN_ROUNDTABLE_MAIN": 0x004AEA50,
    "FN_EDIT_SCENARIO_BUTTONS": 0x004B8220,
    "FN_SETUP_SKIRMISH_MODE": 0x004C68D0,
    "FN_SCENARIO_DESCRIPTION_MAIN": 0x004D8570,
    "FN_SET_VIEWPORT_ZOOM": 0x004E7770,
    "FN_CENTER_VIEWPORT": 0x004E8CA0,
    "FN_APPLY_AIV": 0x004EF0D0,
    "FN_TRY_PLACE_AIV": 0x004F14F0,
    "FN_SET_FLAT_VIEW": 0x004F6FD0,
    "FN_SET_MAP_OVERLAY": 0x004F70B0,
    "FN_ROTATE_MAP": 0x004F70E0,
    "FN_CHECK_BUILDING_PLACEMENT": 0x005037B0,
    "FN_PLACE_BUILDING": 0x005162D0,
    "FN_GIVE_TRIBE_MOVE": 0x005263A0,
    "FN_DISBAND_PLAYER_UNITS": 0x0052EDC0,
    "FN_KILL_ALL_PLAYER_UNITS": 0x00530390,
    "FN_SET_DESTINATION_FOR_UNIT": 0x0053D3D0,
    "FN_SPAWN_UNIT": 0x0053E440,
}

EXPECTED_IAT_IMPORTS: dict[str, str] = {
    "IAT_EXITPROCESS": "KERNEL32.dll!ExitProcess",
    "IAT_SETWINDOWPOS": "USER32.dll!SetWindowPos",
    "IAT_GETFOREGROUNDWINDOW": "USER32.dll!GetForegroundWindow",
}

STRUCTURAL_INVARIANTS: list[tuple[str, str, int]] = [
    ("UNITS", "UNITS_STATE", 0x614),
    ("BUILDING_COUNT", "BUILDINGS_STATE", 0x08),
    ("BUILDINGS", "BUILDINGS_STATE", 0x14),
    ("ENTITY_COUNT", "ENTITY_STATE", 0x04),
    ("ENTITIES", "ENTITY_STATE", 0x14),
    ("TREE_COUNT", "LANDSCAPE_STATE", 0x10),
    ("TREES", "LANDSCAPE_STATE", 0x1C),
    ("NO_CLIMBING", "PATHFINDING_STATE", 0x84),
    ("MONTH", "WEEK", 0x04),
    ("YEAR", "MONTH", 0x04),
    ("TICK", "WEEK", 0x2C),
    ("VIEW", "GAME_CORE", 0x0C),
    ("GAME_SPEED", "GAME_CORE", 0xC8),
    ("GAME_PAUSED", "GAME_CORE", 0x2344),
    ("SEED", "RNG_STATE", 0x04),
    ("RNG_VALUE2", "RNG_STATE", 0x02),
    ("RNG_COUNTER2", "RNG_STATE", 0x9C48),
    ("RNG_COUNTER1", "RNG_STATE", 0x9C4C),
    ("ROWS", "ROWS_TABLE", 0x08),
    ("VIEWPORT_HUD_HIDDEN", "VIEWPORT_STATE", 0x88),
    ("VIEWPORT_ZOOMED_OUT", "VIEWPORT_STATE", 0x90),
    ("WINDOW_DD_ZOOM_DIRTY", "WINDOW_DD", 0xC0),
    ("WINDOW_DD_MENU_DESC", "WINDOW_DD", 0x104),
    ("WINDOW_DD_MAP_DESC", "WINDOW_DD", 0x170),
    ("CURRENT_AI", "FULL_ID", 0x6C),
    ("GAME_MODE", "SYNCHRONY_STATE", 0x618),
    ("FULL_ID", "SYNCHRONY_STATE", 0x6A8),
    ("LOCAL_PLAYER_SLOT", "TRIGGER_PLAYER_SLOT", 0x04),
    ("PLACE_RESULT_REASON", "PLACE_RESULT_CODE", 0x04),
    ("FLAT_VIEW_MODE", "TILE_MAP_ORIENTATION", 0x1C),
]


@dataclass(frozen=True)
class SignatureSpec:
    name: str
    pattern: str
    disp_offset: int
    kind: str
    addend: int = 0
    used_by: str = ""
    note: str = ""


@dataclass(frozen=True)
class PESection:
    name: str
    va: int
    virtual_size: int
    raw_offset: int
    raw_size: int
    data: bytes


@dataclass(frozen=True)
class ScanResult:
    name: str
    kind: str
    match_count: int
    match_vas: list[int]
    resolved_va: int | None
    expected_va: int | None
    exact_match: bool | None
    iat_import: str | None
    status: str


@dataclass(frozen=True)
class BinaryReport:
    label: str
    path: str
    sha256: str
    image_base: int
    sections: dict[str, tuple[int, int]]
    total: int
    unique_matches: int
    zero_matches: int
    ambiguous_matches: int
    exact_expected_matches: int | None
    iat_checks_passed: int
    iat_checks_total: int
    invariant_checks_passed: int
    invariant_checks_total: int
    results: list[ScanResult]


class PEImage:
    """Minimal pure-stdlib PE32 parser for .text, .rdata, .data and IAT."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.raw = self.path.read_bytes()
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        if len(self.raw) < 0x40 or self.raw[:2] != b"MZ":
            raise ValueError(f"Not a valid PE binary: {self.path}")
        pe_off = struct.unpack_from("<I", self.raw, 0x3C)[0]
        if self.raw[pe_off : pe_off + 4] != b"PE\x00\x00":
            raise ValueError(f"Missing PE header signature: {self.path}")
        num_sections = struct.unpack_from("<H", self.raw, pe_off + 6)[0]
        opt_size = struct.unpack_from("<H", self.raw, pe_off + 20)[0]
        opt_off = pe_off + 24
        magic = struct.unpack_from("<H", self.raw, opt_off)[0]
        if magic != 0x10B:
            raise ValueError(f"Expected PE32 (0x10B), got 0x{magic:X}: {self.path}")
        self.image_base = struct.unpack_from("<I", self.raw, opt_off + 28)[0]
        self.import_rva, self.import_size = struct.unpack_from("<II", self.raw, opt_off + 104)

        self.all_sections: list[PESection] = []
        self.scan_sections: list[PESection] = []
        sec_off = opt_off + opt_size
        for i in range(num_sections):
            name_raw, v_size, v_addr, raw_size, raw_ptr, *_ = struct.unpack_from(
                "<8sIIIIIIHHI", self.raw, sec_off + i * 40
            )
            name = name_raw.rstrip(b"\x00").decode("ascii", "replace")
            va = self.image_base + v_addr
            blob = self.raw[raw_ptr : raw_ptr + min(v_size, raw_size)]
            sec = PESection(
                name=name,
                va=va,
                virtual_size=v_size,
                raw_offset=raw_ptr,
                raw_size=raw_size,
                data=blob,
            )
            self.all_sections.append(sec)
            if name in (".text", ".rdata", ".data"):
                self.scan_sections.append(sec)
        self.iat = self._parse_iat()

    def _rva_to_offset(self, rva: int) -> int:
        for sec in self.all_sections:
            sec_rva = sec.va - self.image_base
            if sec_rva <= rva < sec_rva + max(sec.virtual_size, sec.raw_size):
                return sec.raw_offset + (rva - sec_rva)
        raise ValueError(f"RVA 0x{rva:X} outside sections in {self.path}")

    def _parse_iat(self) -> dict[int, str]:
        mapping: dict[int, str] = {}
        if not self.import_rva:
            return mapping
        off = self._rva_to_offset(self.import_rva)
        while off + 20 <= len(self.raw):
            orig_first, _ts, _fwd, name_rva, first_thunk = struct.unpack_from(
                "<IIIII", self.raw, off
            )
            if not name_rva and not first_thunk:
                break
            dll_off = self._rva_to_offset(name_rva)
            dll_end = self.raw.index(b"\x00", dll_off)
            dll = self.raw[dll_off:dll_end].decode("ascii", "replace")
            thunk_rva = orig_first or first_thunk
            idx = 0
            while True:
                t_off = self._rva_to_offset(thunk_rva + idx * 4)
                val = struct.unpack_from("<I", self.raw, t_off)[0]
                if val == 0:
                    break
                slot_va = self.image_base + first_thunk + idx * 4
                if val & 0x80000000:
                    mapping[slot_va] = f"{dll}!ord_{val & 0xFFFF}"
                else:
                    n_off = self._rva_to_offset(val) + 2
                    n_end = self.raw.index(b"\x00", n_off)
                    fname = self.raw[n_off:n_end].decode("ascii", "replace")
                    mapping[slot_va] = f"{dll}!{fname}"
                idx += 1
            off += 20
        return mapping

    def compile_pattern(self, pattern: str) -> re.Pattern[bytes]:
        tokens = pattern.split()
        if not tokens:
            raise ValueError("Empty AOB pattern")
        parts: list[bytes] = []
        for tok in tokens:
            if tok in ("?", "??"):
                parts.append(b".")
            else:
                parts.append(re.escape(bytes([int(tok, 16)])))
        return re.compile(b"".join(parts), re.DOTALL)

    def scan_all(self, pattern: str) -> list[int]:
        rx = self.compile_pattern(pattern)
        hits: list[int] = []
        for sec in self.scan_sections:
            pos = 0
            blob = sec.data
            while True:
                match = rx.search(blob, pos)
                if match is None:
                    break
                hits.append(sec.va + match.start())
                pos = match.start() + 1
        return hits

    def read_u32(self, va: int) -> int:
        for sec in self.scan_sections:
            if sec.va <= va and va + 4 <= sec.va + len(sec.data):
                return struct.unpack_from("<I", sec.data, va - sec.va)[0]
        raise ValueError(f"VA 0x{va:08X} outside readable PE sections")

    def read_s32(self, va: int) -> int:
        val = self.read_u32(va)
        return val - 0x100000000 if val >= 0x80000000 else val

    def section_for_va(self, va: int) -> str | None:
        for sec in self.scan_sections:
            if sec.va <= va < sec.va + sec.virtual_size:
                return sec.name
        return None


_SIG_LINE_RE = re.compile(r"^\s*([A-Z0-9_]+)\s*=\s*\{(?P<body>.+)\}\s*,?\s*$")
_FIELD_STR_RE = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
_FIELD_INT_RE = re.compile(r"(\w+)\s*=\s*(-?(?:0[xX][0-9a-fA-F]+|\d+))")


def load_signatures_from_lua(lua_path: Path | None = None) -> dict[str, SignatureSpec]:
    """Parse declarative SIGNATURES entries directly from bridge/villagestudio/aob_addresses.lua."""
    path = Path(lua_path) if lua_path is not None else DEFAULT_LUA_PATH
    text = path.read_text(encoding="utf-8")
    in_table = False
    sigs: dict[str, SignatureSpec] = {}
    for line in text.splitlines():
        if not in_table:
            if re.match(r"^\s*local\s+SIGNATURES\s*=\s*\{", line):
                in_table = True
            continue
        if re.match(r"^\s*\}\s*$", line):
            break
        m = _SIG_LINE_RE.match(line)
        if not m:
            continue
        name = m.group(1)
        body = m.group("body")
        str_fields = dict(_FIELD_STR_RE.findall(body))
        # Strip quoted strings before extracting integer fields so hex inside pattern isn't matched
        body_no_str = _FIELD_STR_RE.sub("", body)
        int_fields = {k: int(v, 0) for k, v in _FIELD_INT_RE.findall(body_no_str)}
        if "pattern" not in str_fields or "kind" not in str_fields:
            raise ValueError(f"Malformed signature entry for {name} in {path}")
        sigs[name] = SignatureSpec(
            name=name,
            pattern=str_fields["pattern"],
            disp_offset=int_fields.get("disp_offset", 0),
            kind=str_fields["kind"],
            addend=int_fields.get("addend", 0),
            used_by=str_fields.get("used_by", ""),
            note=str_fields.get("note", ""),
        )
    if not sigs:
        raise ValueError(f"No signatures parsed from {path}")
    return sigs


def scan_signature(pe: PEImage, spec: SignatureSpec, expected_va: int | None = None) -> ScanResult:
    matches = pe.scan_all(spec.pattern)
    count = len(matches)
    if count == 0:
        return ScanResult(
            name=spec.name,
            kind=spec.kind,
            match_count=0,
            match_vas=[],
            resolved_va=None,
            expected_va=expected_va,
            exact_match=False if expected_va is not None else None,
            iat_import=None,
            status="MISSING",
        )
    if count > 1:
        return ScanResult(
            name=spec.name,
            kind=spec.kind,
            match_count=count,
            match_vas=matches,
            resolved_va=None,
            expected_va=expected_va,
            exact_match=False if expected_va is not None else None,
            iat_import=None,
            status="AMBIGUOUS",
        )

    match_va = matches[0]
    if spec.kind == "fn_start":
        resolved = (match_va + spec.disp_offset + spec.addend) & 0xFFFFFFFF
    elif spec.kind == "abs_imm32":
        resolved = (pe.read_u32(match_va + spec.disp_offset) + spec.addend) & 0xFFFFFFFF
    elif spec.kind == "rel32_call":
        rel = pe.read_s32(match_va + spec.disp_offset)
        resolved = (match_va + spec.disp_offset + 4 + rel + spec.addend) & 0xFFFFFFFF
    else:
        raise ValueError(f"Unsupported kind {spec.kind!r} for {spec.name}")

    iat_import = pe.iat.get(resolved)
    exact: bool | None = None
    if expected_va is not None:
        exact = resolved == expected_va
        status = "OK" if exact else "MISMATCH"
    else:
        sec = pe.section_for_va(resolved)
        if spec.name in EXPECTED_IAT_IMPORTS:
            status = "OK" if iat_import == EXPECTED_IAT_IMPORTS[spec.name] else "IAT_MISMATCH"
        elif sec is not None:
            status = "OK"
        else:
            status = "OUT_OF_RANGE"

    return ScanResult(
        name=spec.name,
        kind=spec.kind,
        match_count=1,
        match_vas=matches,
        resolved_va=resolved,
        expected_va=expected_va,
        exact_match=exact,
        iat_import=iat_import,
        status=status,
    )


def verify_binary(
    pe_path: Path,
    signatures: dict[str, SignatureSpec],
    expected_vas: dict[str, int] | None = None,
    label: str = "",
) -> BinaryReport:
    pe = PEImage(pe_path)
    results: list[ScanResult] = []
    for name, spec in signatures.items():
        exp = expected_vas.get(name) if expected_vas is not None else None
        results.append(scan_signature(pe, spec, expected_va=exp))

    resolved_map = {r.name: r.resolved_va for r in results if r.resolved_va is not None}
    unique = sum(1 for r in results if r.match_count == 1)
    zeros = sum(1 for r in results if r.match_count == 0)
    ambig = sum(1 for r in results if r.match_count > 1)
    exact_matches = (
        sum(1 for r in results if r.exact_match is True) if expected_vas is not None else None
    )

    iat_ok = 0
    for sym, exp_imp in EXPECTED_IAT_IMPORTS.items():
        va = resolved_map.get(sym)
        if va is not None and pe.iat.get(va) == exp_imp:
            iat_ok += 1

    inv_ok = 0
    for sym_a, sym_b, exp_delta in STRUCTURAL_INVARIANTS:
        va_a = resolved_map.get(sym_a)
        va_b = resolved_map.get(sym_b)
        if va_a is not None and va_b is not None and (va_a - va_b) == exp_delta:
            inv_ok += 1

    return BinaryReport(
        label=label or pe_path.name,
        path=str(pe_path),
        sha256=pe.sha256,
        image_base=pe.image_base,
        sections={sec.name: (sec.va, sec.va + sec.virtual_size) for sec in pe.scan_sections},
        total=len(results),
        unique_matches=unique,
        zero_matches=zeros,
        ambiguous_matches=ambig,
        exact_expected_matches=exact_matches,
        iat_checks_passed=iat_ok,
        iat_checks_total=len(EXPECTED_IAT_IMPORTS),
        invariant_checks_passed=inv_ok,
        invariant_checks_total=len(STRUCTURAL_INVARIANTS),
        results=results,
    )


def format_report(report: BinaryReport, verbose: bool = False) -> str:
    lines = [
        f"=== {report.label} ===",
        f"  Binary   : {report.path}",
        f"  SHA-256  : {report.sha256[:16]}... (ImageBase 0x{report.image_base:08X})",
        "  Sections : "
        + ", ".join(f"{name}=0x{lo:08X}..0x{hi:08X}" for name, (lo, hi) in report.sections.items()),
        f"  Unique   : {report.unique_matches}/{report.total} "
        f"({100.0 * report.unique_matches / report.total:.1f}%) "
        f"[0-match={report.zero_matches}, ambiguous={report.ambiguous_matches}]",
    ]
    if report.exact_expected_matches is not None:
        lines.append(
            f"  Exact VA : {report.exact_expected_matches}/{report.total} "
            f"({100.0 * report.exact_expected_matches / report.total:.1f}%)"
        )
    lines.append(
        f"  Checks   : IAT {report.iat_checks_passed}/{report.iat_checks_total}, "
        f"Struct invariants {report.invariant_checks_passed}/{report.invariant_checks_total}"
    )

    problems = [r for r in report.results if r.status != "OK"]
    if problems:
        lines.append(f"  Issues ({len(problems)}):")
        for r in problems:
            got = f"0x{r.resolved_va:08X}" if r.resolved_va is not None else "NONE"
            exp = f" (expected 0x{r.expected_va:08X})" if r.expected_va is not None else ""
            lines.append(
                f"    [{r.status:10s}] {r.name:36s} count={r.match_count} resolved={got}{exp}"
            )

    if verbose:
        lines.append("  Resolved Symbols:")
        for r in report.results:
            got = f"0x{r.resolved_va:08X}" if r.resolved_va is not None else "NONE"
            imp = f" [{r.iat_import}]" if r.iat_import else ""
            lines.append(
                f"    [{r.status:4s}] {r.name:36s} cnt={r.match_count} {r.kind:10s} -> {got}{imp}"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify UCP3 AOB signatures against Stronghold Crusader PE binaries."
    )
    parser.add_argument(
        "--lua", type=Path, default=DEFAULT_LUA_PATH, help="Path to aob_addresses.lua"
    )
    parser.add_argument(
        "--vanilla",
        type=Path,
        default=DEFAULT_VANILLA_EXE,
        help="Path to Vanilla 1.41 HD Stronghold Crusader.exe",
    )
    parser.add_argument(
        "--openshc",
        type=Path,
        default=DEFAULT_OPENSHC_EXE,
        help="Path to Gynt's OpenSHC.exe build",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Print every resolved symbol")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    sigs = load_signatures_from_lua(args.lua)
    reports: list[BinaryReport] = []
    exit_code = 0

    if args.vanilla.is_file():
        rep = verify_binary(
            args.vanilla, sigs, expected_vas=VANILLA_141_EXPECTED_VAS, label="Vanilla 1.41 HD"
        )
        reports.append(rep)
        if rep.exact_expected_matches != rep.total or rep.unique_matches != rep.total:
            exit_code = 1
    else:
        print(f"SKIP: Vanilla 1.41 HD binary not found at {args.vanilla}", file=sys.stderr)

    if args.openshc.is_file():
        rep = verify_binary(
            args.openshc, sigs, expected_vas=None, label="OpenSHC.exe (bigger maps)"
        )
        reports.append(rep)
    else:
        print(f"SKIP: OpenSHC.exe binary not found at {args.openshc}", file=sys.stderr)

    if args.json:
        print(json.dumps([asdict(r) for r in reports], indent=2))
    else:
        for rep in reports:
            print(format_report(rep, verbose=args.verbose))
            print()

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
