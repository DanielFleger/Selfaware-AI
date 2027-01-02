"""A stand-in for the game's memory, read the ways the bridge's Lua reads it (ai/eye/eye.lua)."""

from __future__ import annotations

import functools
import re
import struct

from tools.verify_aob_signatures import (
    VANILLA_141_EXPECTED_VAS,
    SignatureSpec,
    load_signatures_from_lua,
)

UNITS, UNIT_SIZE, MOST_UNITS = (
    0x0138854C,
    0x490,
    2500,
)  # source: aob_addresses.lua UNITS; eye.lua UNIT_SIZE, snapshot
BUILDINGS, BUILDING_SIZE, MOST_BUILDINGS = (
    0x00F98534,
    0x32C,
    2000,
)  # source: aob_addresses.lua BUILDINGS; eye.lua BUILDING_SIZE, snapshot
PLAYERS, PLAYER_SIZE = 0x0115BDF8, 0x39F4  # source: aob_addresses.lua PLAYERS; eye.lua PLAYER_SIZE
UNIT_COUNT, BUILDING_COUNT = (
    0x01387F38,
    0x00F98528,
)  # source: aob_addresses.lua UNITS_STATE, BUILDING_COUNT
FULL_ID, CURRENT_AI, TEAMS = (
    0x0191DE10,
    0x0191DE7C,
    0x0117D548,
)  # source: aob_addresses.lua FULL_ID, CURRENT_AI, TEAMS
MAP_NAME, LETTERS = 0x01A22F9C, 64  # source: aob_addresses.lua MAP_NAME; eye.lua map_name
TEST_ADDRESSES = VANILLA_141_EXPECTED_VAS


class SyntheticAOBImage:
    """Compact synthetic x86 code segments encoding AOB stubs for offline Lupa tests."""

    def __init__(
        self,
        symbol_vas: dict[str, int] | None = None,
        signatures: dict[str, SignatureSpec] | None = None,
        stub_base: int = 0x00300000,
    ):
        self.signatures = signatures if signatures is not None else load_signatures_from_lua()
        self.symbol_vas = symbol_vas if symbol_vas is not None else VANILLA_141_EXPECTED_VAS
        self.segments: list[tuple[int, bytes]] = []
        self._compiled: dict[str, re.Pattern[bytes]] = {}
        self._build(stub_base)

    @staticmethod
    def _pattern_bytes(pattern: str) -> bytearray:
        return bytearray(0x00 if tok in ("?", "??") else int(tok, 16) for tok in pattern.split())

    def _build(self, stub_base: int) -> None:
        placed_patterns: dict[str, int] = {}
        fn_segments: list[tuple[int, bytes]] = []
        seq_buf = bytearray()

        for name, spec in self.signatures.items():
            if name not in self.symbol_vas:
                continue
            target = self.symbol_vas[name]
            if spec.pattern in placed_patterns:
                continue

            stub = self._pattern_bytes(spec.pattern)
            if spec.kind == "fn_start":
                va = (target - spec.disp_offset - spec.addend) & 0xFFFFFFFF
                fn_segments.append((va, bytes(stub)))
                placed_patterns[spec.pattern] = va
            elif spec.kind == "abs_imm32":
                va = stub_base + len(seq_buf)
                imm = (target - spec.addend) & 0xFFFFFFFF
                struct.pack_into("<I", stub, spec.disp_offset, imm)
                seq_buf.extend(stub)
                seq_buf.extend(b"\xcc" * 8)
                placed_patterns[spec.pattern] = va
            elif spec.kind == "rel32_call":
                va = stub_base + len(seq_buf)
                rel = (target - spec.addend) - (va + spec.disp_offset + 4)
                struct.pack_into("<i", stub, spec.disp_offset, rel)
                seq_buf.extend(stub)
                seq_buf.extend(b"\xcc" * 8)
                placed_patterns[spec.pattern] = va
            else:
                raise ValueError(f"Unsupported kind {spec.kind!r} for {name}")

        if seq_buf:
            self.segments.append((stub_base, bytes(seq_buf)))
        fn_segments.sort(key=lambda item: item[0])
        self.segments.extend(fn_segments)
        self.segments.sort(key=lambda item: item[0])

    def _regex(self, pattern: str) -> re.Pattern[bytes]:
        rx = self._compiled.get(pattern)
        if rx is None:
            parts = [
                b"." if tok in ("?", "??") else re.escape(bytes([int(tok, 16)]))
                for tok in pattern.split()
            ]
            rx = re.compile(b"".join(parts), re.DOTALL)
            self._compiled[pattern] = rx
        return rx

    def scan_for_aob(
        self, pattern: str | bytes, start: int | None = None, stop: int | None = None
    ) -> int:
        pat = pattern.decode("ascii") if isinstance(pattern, bytes) else pattern
        rx = self._regex(pat)
        lo = 0 if start is None else int(start)
        hi = 0xFFFFFFFF if stop is None else int(stop)
        for seg_va, blob in self.segments:
            seg_end = seg_va + len(blob)
            if seg_end <= lo or seg_va > hi:
                continue
            pos = max(0, lo - seg_va)
            m = rx.search(blob, pos)
            if m is not None:
                found = seg_va + m.start()
                if found <= hi:
                    return found
        return 0

    def aob_scan(
        self, pattern: str | bytes, start: int | None = None, stop: int | None = None
    ) -> int:
        found = self.scan_for_aob(pattern, start, stop)
        if found == 0:
            pat = pattern.decode("ascii") if isinstance(pattern, bytes) else pattern
            raise RuntimeError(f"AOB not found: {pat}")
        return found

    def read_integer(self, address: int) -> int | None:
        addr = int(address) & 0xFFFFFFFF
        for seg_va, blob in self.segments:
            if seg_va <= addr and addr + 4 <= seg_va + len(blob):
                return struct.unpack_from("<i", blob, addr - seg_va)[0]
        return None


@functools.lru_cache(maxsize=1)
def default_aob_image() -> SyntheticAOBImage:
    """Cached synthetic AOB image for the standard 1.41 HD test memory layout."""
    return SyntheticAOBImage()


def attach_aob(
    table,
    read_integer,
    image: SyntheticAOBImage | None = None,
    *,
    bytes_keys: bool = False,
):
    """Attach mock core.AOBScan, core.scanForAOB and stub-aware readInteger to a Lua core table."""
    img = image if image is not None else default_aob_image()

    def wrapped_read_integer(address):
        stub_val = img.read_integer(address)
        if stub_val is not None:
            return stub_val
        return read_integer(address)

    if bytes_keys:
        table[b"readInteger"] = wrapped_read_integer
        table[b"scanForAOB"] = img.scan_for_aob
        table[b"AOBScan"] = img.aob_scan
    else:
        table.readInteger = wrapped_read_integer
        table.scanForAOB = img.scan_for_aob
        table.AOBScan = img.aob_scan
    return table


def width(address):
    """How many bytes the number at this address has: a letter one, the eye's numbers of a unit or a building two, others four."""
    if 0 <= address - MAP_NAME < LETTERS:
        return 1
    of_a_unit = 0 <= address - UNITS < (MOST_UNITS + 1) * UNIT_SIZE
    of_a_building = 0 <= address - BUILDINGS < (MOST_BUILDINGS + 1) * BUILDING_SIZE
    return 2 if of_a_unit or of_a_building else 4


def core(lua, memory, write=None, aob_image: SyntheticAOBImage | None = None):
    """What UCP gives the bridge as `core`. `memory` holds a number at each address; where none stands, 0 is read."""

    def text(address, length):
        piece = bytearray(length)
        for place, number in memory.items():
            if address <= place < address + length:
                size = width(place)
                number %= 1 << 8 * size
                piece[place - address : place - address + size] = number.to_bytes(size, "little")
        return bytes(piece)

    table = lua.eval("{}")
    table.readString = text
    table.writeInteger = write or memory.__setitem__
    attach_aob(table, lambda address: memory.get(address, 0), image=aob_image)
    return table
