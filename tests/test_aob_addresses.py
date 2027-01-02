"""Deterministic UCP3 AOB address resolver and offline binary verification tests.

Verifies:
1. bridge/villagestudio/aob_addresses.lua and ai/eye/eye.lua contain ZERO hardcoded
   virtual memory addresses or silent fallbacks.
2. DRY parity between bridge/villagestudio/aob_addresses.lua (group "eye") and
   ai/eye/eye.lua's standalone mirrored signature table.
3. Lupa runtime resolution for abs_imm32 (with positive/negative addends),
   rel32_call (forward and backward jumps), fn_start, caching, and loud failure on
   0 matches, >1 ambiguous duplicate matches, or missing core.AOBScan.
4. End-to-end relocated-address execution of ai/eye/eye.lua (proving eye.lua uses
   only AOB-resolved addresses, never hardcoded 1.41 HD addresses).
5. Pure-stdlib tools/verify_aob_signatures.py achieving 100% exact unique match on
   Vanilla 1.41 HD (skipped cleanly if binary absent on CI) and reporting verified
   coverage on Gynt's OpenSHC.exe.
"""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

import game_memory
import pytest

from tools import verify_aob_signatures as verifier

REPO_ROOT = Path(__file__).resolve().parent.parent
AOB_LUA = REPO_ROOT / "bridge" / "villagestudio" / "aob_addresses.lua"
EYE_LUA = REPO_ROOT / "ai" / "eye" / "eye.lua"


def _strip_lua_comments(source: str) -> str:
    # Remove block comments --[[ ... ]]-- and line comments -- ...
    no_blocks = re.sub(r"--\[\[.*?\]\](?:--)?", "", source, flags=re.DOTALL)
    return "\n".join(line.split("--", 1)[0] for line in no_blocks.splitlines())


def _make_buf_core(lua, base_va: int, data: bytes, *, only_aobscan: bool = False):
    """Build a Lua core table backed by a single flat synthetic byte buffer."""
    buf = bytes(data)
    calls = {"scan": 0}

    def scan_for_aob(pattern, start=None, stop=None):
        calls["scan"] += 1
        pat = pattern.decode("ascii") if isinstance(pattern, bytes) else pattern
        parts = [
            b"." if tok in ("?", "??") else re.escape(bytes([int(tok, 16)])) for tok in pat.split()
        ]
        rx = re.compile(b"".join(parts), re.DOTALL)
        lo = base_va if start is None else max(base_va, int(start))
        hi = base_va + len(buf) if stop is None else min(base_va + len(buf), int(stop) + 1)
        if lo >= hi:
            return 0
        m = rx.search(buf, lo - base_va, hi - base_va)
        return (base_va + m.start()) if m is not None else 0

    def aob_scan(pattern, start=None, stop=None):
        addr = scan_for_aob(pattern, start, stop)
        if addr == 0:
            raise RuntimeError(f"AOB not found: {pattern}")
        return addr

    def read_int(va):
        off = (int(va) & 0xFFFFFFFF) - base_va
        if off < 0 or off + 4 > len(buf):
            return None
        return struct.unpack_from("<i", buf, off)[0]

    core = lua.eval("{}")
    core.readInteger = read_int
    core.AOBScan = aob_scan
    if not only_aobscan:
        core.scanForAOB = scan_for_aob
    return core, calls


def test_no_hardcoded_virtual_addresses_in_lua_resolvers():
    """Neither aob_addresses.lua nor eye.lua may embed hardcoded executable/data VAs."""
    va_re = re.compile(r"\b0[xX]([0-9a-fA-F]{6,8})\b")
    for path in (AOB_LUA, EYE_LUA):
        code = _strip_lua_comments(path.read_text(encoding="utf-8"))
        offending = []
        for m in va_re.finditer(code):
            val = int(m.group(1), 16)
            if 0x00400000 <= val <= 0x06000000:
                offending.append(m.group(0))
        assert offending == [], f"{path.name} still contains hardcoded VAs: {offending}"


def test_lua_signatures_parser_loads_complete_table():
    sigs = verifier.load_signatures_from_lua(AOB_LUA)
    assert set(sigs.keys()) == set(verifier.VANILLA_141_EXPECTED_VAS.keys())
    assert len(sigs) >= 150
    for spec in sigs.values():
        assert spec.kind in ("abs_imm32", "rel32_call", "fn_start")
        tokens = spec.pattern.split()
        fixed = sum(1 for t in tokens if t not in ("?", "??"))
        assert fixed >= 8, f"{spec.name} has too few fixed bytes ({fixed})"
        assert tokens[0] not in ("?", "??"), f"{spec.name} starts with wildcard"


def test_eye_mirror_signatures_match_single_source_of_truth():
    lupa = pytest.importorskip("lupa")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    aob_mod = lua.execute(AOB_LUA.read_text(encoding="utf-8"))

    # Load eye.lua with mock AOB core so we can inspect M.SIGNATURES directly
    lua.globals().core = game_memory.core(lua, {})
    eye_mod = lua.execute(EYE_LUA.read_text(encoding="utf-8"))

    eye_group = list(aob_mod.GROUPS.eye.values())
    eye_sigs = dict(eye_mod.SIGNATURES.items())
    assert set(eye_sigs.keys()) == set(eye_group)

    for sym in eye_group:
        canonical = aob_mod.SIGNATURES[sym]
        mirrored = eye_sigs[sym]
        assert mirrored.pattern == canonical.pattern, sym
        assert (mirrored.disp_offset or 0) == (canonical.disp_offset or 0), sym
        assert mirrored.kind == canonical.kind, sym
        assert (mirrored.addend or 0) == (canonical.addend or 0), sym


def test_aob_resolver_handles_all_three_kinds_and_caches():
    lupa = pytest.importorskip("lupa")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    aob = lua.execute(AOB_LUA.read_text(encoding="utf-8"))

    base = 0x00410000
    buf = bytearray()

    # 1. abs_imm32 with addend = 0 -> target 0x04123456
    buf.extend(b"\x8b\x0d" + struct.pack("<I", 0x04123456) + b"\x85\xc9\x74\x05\xcc\xcc")
    # 2. abs_imm32 with negative addend (-0x4D0) -> stored 0x0455C2C8 -> resolves to 0x0455BDF8
    buf.extend(
        b"\x03\xd8\x89\x14\x9d" + struct.pack("<I", 0x0455BDF8 + 0x4D0) + b"\x83\xc0\x01\xcc\xcc"
    )
    # 3. rel32_call forward (+0x1234) from call site
    fwd_off = len(buf)
    fwd_target = base + fwd_off + 1 + 5 + 0x1234
    buf.extend(b"\x50\xe8" + struct.pack("<i", 0x1234) + b"\x83\xc4\x04\xcc\xcc")
    # 4. rel32_call backward (-0x0500) from call site
    bwd_off = len(buf)
    bwd_target = base + bwd_off + 1 + 5 - 0x0500
    buf.extend(b"\x53\xe8" + struct.pack("<i", -0x0500) + b"\x5b\xc3\xcc\xcc")
    # 5. fn_start at exact buffer offset
    fn_off = len(buf)
    fn_target = base + fn_off
    buf.extend(b"\x55\x8b\xec\x83\xec\x1c\x56\x8b\xf1\xcc\xcc")

    core, calls = _make_buf_core(lua, base, buf)
    opts = lua.table_from({"core": core})

    assert (
        aob.resolve_spec(
            "SYM_ABS",
            lua.table_from(
                {"pattern": "8B 0D ? ? ? ? 85 C9 74 05", "disp_offset": 2, "kind": "abs_imm32"}
            ),
            opts,
        )
        == 0x04123456
    )
    assert (
        aob.resolve_spec(
            "SYM_ABS_ADDEND",
            lua.table_from(
                {
                    "pattern": "03 D8 89 14 9D ? ? ? ? 83 C0 01",
                    "disp_offset": 5,
                    "kind": "abs_imm32",
                    "addend": -0x4D0,
                }
            ),
            opts,
        )
        == 0x0455BDF8
    )
    assert (
        aob.resolve_spec(
            "SYM_REL_FWD",
            lua.table_from(
                {"pattern": "50 E8 ? ? ? ? 83 C4 04", "disp_offset": 2, "kind": "rel32_call"}
            ),
            opts,
        )
        == fwd_target
    )
    assert (
        aob.resolve_spec(
            "SYM_REL_BWD",
            lua.table_from(
                {"pattern": "53 E8 ? ? ? ? 5B C3", "disp_offset": 2, "kind": "rel32_call"}
            ),
            opts,
        )
        == bwd_target
    )
    assert (
        aob.resolve_spec(
            "SYM_FN",
            lua.table_from(
                {"pattern": "55 8B EC 83 EC 1C 56 8B F1", "disp_offset": 0, "kind": "fn_start"}
            ),
            opts,
        )
        == fn_target
    )

    # Verify caching: resolving same symbol repeatedly performs 0 extra scans
    scans_before = calls["scan"]
    assert (
        aob.resolve_spec(
            "SYM_FN",
            lua.table_from(
                {"pattern": "55 8B EC 83 EC 1C 56 8B F1", "disp_offset": 0, "kind": "fn_start"}
            ),
            opts,
        )
        == fn_target
    )
    assert calls["scan"] == scans_before


@pytest.mark.parametrize("only_aobscan", [False, True])
def test_aob_resolver_fails_loudly_on_zero_and_ambiguous_matches(only_aobscan):
    lupa = pytest.importorskip("lupa")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    aob = lua.execute(AOB_LUA.read_text(encoding="utf-8"))

    # Buffer with duplicate pattern at two distinct offsets
    dup = b"\x55\x8b\xec\x6a\x42\x58\xc9\xc3"
    buf = dup + (b"\x90" * 16) + dup
    core, _ = _make_buf_core(lua, 0x00410000, buf, only_aobscan=only_aobscan)
    opts = lua.table_from({"core": core})

    # 0 matches -> loud error naming the symbol
    with pytest.raises(lupa.LuaError) as exc_miss:
        aob.resolve_spec(
            "MISSING_WIDGET_PTR",
            lua.table_from(
                {"pattern": "DE AD BE EF 11 22 33 44", "disp_offset": 0, "kind": "fn_start"}
            ),
            opts,
        )
    assert "MISSING_WIDGET_PTR" in str(exc_miss.value)
    assert "0 sites" in str(exc_miss.value)

    # >1 matches -> loud ambiguity error naming the symbol and both match VAs
    with pytest.raises(lupa.LuaError) as exc_dup:
        aob.resolve_spec(
            "AMBIGUOUS_WIDGET_FN",
            lua.table_from(
                {"pattern": "55 8B EC 6A 42 58 C9 C3", "disp_offset": 0, "kind": "fn_start"}
            ),
            opts,
        )
    msg = str(exc_dup.value)
    assert "AMBIGUOUS_WIDGET_FN" in msg
    assert "ambiguous" in msg.lower()
    assert "0x00410000" in msg and "0x00410018" in msg


def test_aob_resolver_and_eye_refuse_missing_aob_api_with_no_fallback():
    lupa = pytest.importorskip("lupa")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    aob = lua.execute(AOB_LUA.read_text(encoding="utf-8"))

    bare_core = lua.eval("{}")
    bare_core.readInteger = lambda _a: 0
    lua.globals().core = bare_core

    with pytest.raises(lupa.LuaError) as exc_aob:
        aob.resolve("TICK")
    assert "AOBScan" in str(exc_aob.value)

    with pytest.raises(lupa.LuaError) as exc_eye:
        lua.execute(EYE_LUA.read_text(encoding="utf-8"))
    assert "AOBScan" in str(exc_eye.value)


def test_resolve_all_153_symbols_on_relocated_layout_and_eye_reads_relocated_memory(
    tmp_path, monkeypatch
):
    """Prove both aob_addresses.lua and eye.lua work on completely shifted addresses (like OpenSHC.exe)."""
    lupa = pytest.importorskip("lupa")
    sigs = verifier.load_signatures_from_lua(AOB_LUA)
    # Relocate every symbol far away from Vanilla 1.41 HD addresses
    relocated: dict[str, int] = {}
    for name, va in verifier.VANILLA_141_EXPECTED_VAS.items():
        if sigs[name].kind == "fn_start":
            relocated[name] = va + 0x00003000
        else:
            relocated[name] = va + 0x02000000
    # Preserve exact shared-pattern addend relationships
    relocated["ROWS_TABLE"] = relocated["ROWS"] - 8
    relocated["RNG_COUNTER2"] = relocated["RNG_STATE"] + 0x9C48
    relocated["RNG_COUNTER1"] = relocated["RNG_STATE"] + 0x9C4C
    relocated["FLAT_VIEW_MODE"] = relocated["TILE_MAP_ORIENTATION"] + 0x1C

    img = game_memory.SyntheticAOBImage(symbol_vas=relocated, signatures=sigs)

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    memory: dict[int, int] = {
        relocated["TICK"]: 777,
        relocated["VIEW"]: 14,
        relocated["SEED"]: 424242,
        relocated["WEEK"]: 2,
        relocated["MONTH"]: 5,
        relocated["YEAR"]: 1191,
    }
    lua.globals().core = game_memory.core(lua, memory, aob_image=img)

    # 1. Verify aob_addresses.lua resolves ALL 153 symbols to relocated VAs
    aob = lua.execute(AOB_LUA.read_text(encoding="utf-8"))
    resolved = dict(aob.resolve_all().items())
    assert len(resolved) == len(sigs)
    for name, expected in relocated.items():
        assert resolved[name] == expected, (
            f"{name}: got 0x{resolved[name]:08X}, want 0x{expected:08X}"
        )

    # 2. Verify eye.lua loads via external ucp/villagestudio/aob_addresses.lua AND reads RELOCATED addresses
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    (folder / "aob_addresses.lua").write_text(AOB_LUA.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    eye = lua.execute(EYE_LUA.read_text(encoding="utf-8"))
    assert eye.addresses.TICK == relocated["TICK"]
    assert eye.addresses.VIEW == relocated["VIEW"]
    assert eye.addresses.LOGIC == relocated["LOGIC"]
    eye.tick()
    view = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert (view["tick"], view["view"], view["seed"]) == (777, 14, 424242)
    assert (view["week"], view["month"], view["year"]) == (2, 5, 1191)


def test_eye_standalone_and_external_paths_fail_loudly_on_missing_signature(tmp_path, monkeypatch):
    lupa = pytest.importorskip("lupa")
    sigs = verifier.load_signatures_from_lua(AOB_LUA)
    partial_vas = {k: v for k, v in verifier.VANILLA_141_EXPECTED_VAS.items() if k != "SEED"}
    img = game_memory.SyntheticAOBImage(symbol_vas=partial_vas, signatures=sigs)

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().core = game_memory.core(lua, {}, aob_image=img)
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    # Standalone mirror path (no aob_addresses.lua beside eye.lua)
    with pytest.raises(lupa.LuaError) as exc_standalone:
        lua.execute(EYE_LUA.read_text(encoding="utf-8"))
    assert "SEED" in str(exc_standalone.value)

    # External aob_addresses.lua path (aob_addresses.lua installed beside eye.lua)
    (folder / "aob_addresses.lua").write_text(AOB_LUA.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(lupa.LuaError) as exc_external:
        lua.execute(EYE_LUA.read_text(encoding="utf-8"))
    assert "SEED" in str(exc_external.value)


def test_verify_aob_signatures_on_vanilla_141_hd():
    if not verifier.DEFAULT_VANILLA_EXE.is_file():
        pytest.skip(f"Vanilla 1.41 HD binary not present at {verifier.DEFAULT_VANILLA_EXE}")
    sigs = verifier.load_signatures_from_lua(AOB_LUA)
    report = verifier.verify_binary(
        verifier.DEFAULT_VANILLA_EXE,
        sigs,
        expected_vas=verifier.VANILLA_141_EXPECTED_VAS,
        label="Vanilla 1.41 HD",
    )
    assert report.unique_matches == report.total
    assert report.zero_matches == 0
    assert report.ambiguous_matches == 0
    assert report.exact_expected_matches == report.total
    assert report.iat_checks_passed == report.iat_checks_total
    assert report.invariant_checks_passed == report.invariant_checks_total


def test_verify_aob_signatures_on_openshc_binary(capsys):
    if not verifier.DEFAULT_OPENSHC_EXE.is_file():
        pytest.skip(f"OpenSHC.exe binary not present at {verifier.DEFAULT_OPENSHC_EXE}")
    sigs = verifier.load_signatures_from_lua(AOB_LUA)
    report = verifier.verify_binary(
        verifier.DEFAULT_OPENSHC_EXE,
        sigs,
        expected_vas=None,
        label="OpenSHC.exe (bigger maps)",
    )
    print(verifier.format_report(report))
    assert report.total == len(sigs)
    assert report.unique_matches == report.total
    assert report.zero_matches == 0
    assert report.ambiguous_matches == 0
    assert report.iat_checks_passed == report.iat_checks_total
    assert report.invariant_checks_passed == report.invariant_checks_total
