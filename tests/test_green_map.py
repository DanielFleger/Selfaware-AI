# -*- coding: utf-8 -*-
"""Green map (#367, Daniel 29.11.2026 18:59 "du machst einfach eine karte die nur grünes land hat"): row ranges and the
grass value come from the original; these tests hold them."""

from selfaware.tools.experiments import green_map as G


def test_valid_ranges_diamond():
    # measured 29.11.2026 on a new 400x400 editor map: row 0 starts at x 199 with tile 0, row 1 at x 198 with tile 2, ...
    first = [(199, 0), (198, 2), (197, 6), (198, 12), (199, 16)]
    r = G.valid_ranges(first)
    assert list(r[0]) == [199, 200]
    assert list(r[1]) == [198, 199, 200, 201]
    assert len(r[2]) == 6
    assert list(r[4]) == [199, 200]          # last row: same length as row 0


def test_grass_command_matches_editor_button():
    # editor grass button M_MAPPER_GRASS: GCT_SET_TERRAIN (Nr 21) with Logic1 0, Logic2 0x10 (handler 0x00443A30)
    assert G.SET_TERRAIN == 21
    assert G.GRASS == 0x10
    assert G.BRUSH_BIG == 7 and G.STEP == 8   # brush 7 = 145 tiles (BrushSizeArray read in the game); a diamond of radius 8
                                              # covers the 8x8 square around its centre (|dx|, |dy| <= 4)
