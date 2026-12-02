# Re-run of setTileSystemMemoryLookupArrays (decompiled_screen.c:34-318), first block (orientation 0), lines 92-126 of the export.
# stack grid: index = y*400 + x holds 1 for a map tile (marker only); screen table index = row*401 + col.
GRID = 400  # source: _stack[160001] and the +400 row steps in the function
ROW = 0x191  # source: piVar1 = piVar1 + 0x191
pos = {}  # grid (x, y) -> (screen x in half cells, screen y in half rows)
R = 0
cnt199, base = 0, 0x136F0  # source: _countdownBy1_199 = 0, _79600 = 0x136f0 (lines 93-94)
for R in range(200):  # source: _200 = 200 counts down to 0
    i4, i8 = cnt199, base
    for k in range(200):  # first half row: 200 entries
        g = i8 + i4
        pos[(g % GRID, g // GRID)] = (2 * k + 1, 2 * R)  # centred in cell k
        i4 += 1
        i8 -= GRID
    base += GRID
    i4, i8 = cnt199, base
    for j in range(201):  # second half row: 201 entries, offset by half a cell
        g = i8 + i4
        pos[(g % GRID, g // GRID)] = (2 * j, 2 * R + 1)
        i4 += 1
        i8 -= GRID
    cnt199 += 1
x, y = 150, 150
p = pos[(x, y)]
for name, q in (("x+1", (x + 1, y)), ("y+1", (x, y + 1)), ("x-1", (x - 1, y)), ("y-1", (x, y - 1))):
    d = (pos[q][0] - p[0], pos[q][1] - p[1])
    print(name, "screen step (right +, down +):", d)
