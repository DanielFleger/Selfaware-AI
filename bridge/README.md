# UCP integration boundary

## VillageStudio bridge files

- [`bridge/villagestudio/logik.lua`](villagestudio/logik.lua) is the runnable
  VillageStudio Lua bridge baseline extracted from the installed UCP3 module so
  bridge safety fixes can be reviewed, diffed, and tested offline under Lupa.
  The full UCP3 module installation still lives outside this repository
  (`init.lua`, module metadata, building catalogue, and instance helper remain
  external).
- `bridge/snapshots/` holds earlier dated research copies of `logik.lua` kept
  for historical comparison and must not be mistaken for the active runnable
  bridge or an installable module.

## Bridge, eye, and kernel technical invariants

The live bridge (`bridge/villagestudio/logik.lua`), Python command helper
(`ai/hands/hands.py`), game eye (`ai/eye/eye.lua`, `ai/eye/eye_page.py`), and
native Rust kernel (`crates/samurai-kern/src/welt.rs`) enforce the following
low-level invariants verified against OpenSHC:

- **Wall targeting (`UIT_ATTACK_WALL = 23`):**
  - Requires real wall tiles (`LogicLayer & 0x100`, `L_WALL_OR_GATEHOUSE`) and
    rejects crenellation-only (`0x200`) or decor-only masks.
  - Masks damaged wall ownership with `WallOwnerLayer & 7` so damaged enemy
    walls (which carry `0x08` bitflags) retain their true owner slot.
  - Preserves 32-bit terrain tile indices above `65,535` (up to `80,400`) end
    to end without 16-bit truncation.
  - Keeps wall targeting exact by default (`exact = true`, `radius = 0`) so a
    missing or wrong-owner wall tile is rejected instead of silently redirecting
    to another tile; opt-in search reports `adjusted=true` and the resolved
    tile.
  - Allows ranged siege artillery (Catapult `39`, Trebuchet `40`, Ballista
    `41`) to target isolated wall tiles while keeping walkable adjacent-area
    reachability checks for Battering Rams (`59`) and melee units.
- **Dispatch-time target UID/kind verification and `DISPATCH_RESULT`
  correlation:**
  - Building attack (`art = 9`, `gebaeude`), siege tent construction
    (`art = 15`, `zelt`), engine manning (`art = 16`, `besetzen`/`bemannen`),
    and leaving (`art = 17`, `verlassen`) verify live target slot bounds,
    alive/non-demolished state, ownership, entity UID (`ziel_uid` /
    `ziel_kennung` / `kennung`), and unit/building kind (`ziel_art`), with
    enqueue-time snapshot fallback when a caller omits explicit identity fields.
  - Attacks on units (`art = 4`, `ziel`) and every repetition by her quick hand
    (`hands.Press`) name their goal by UID and kind as well. Both come from the
    list she decided from: `lagebild.txt` holds the `uid` of every unit, as the
    Rust kernel's copy of that table does. A slot that was reused between her
    look and the order is refused. At her next look `Player.know` takes the goal
    away from everybody who was sent at such a slot.
  - Orders at several buildings are all queued before the first result is
    awaited, so that the men set off together.
  - Every correlated `angriff` command carries a unique `ref`, records
    per-seat dispatch state (`queued`, `dispatched`, `rejected`, `superseded`),
    and emits structured `DISPATCH_RESULT` lines queryable via
    `cmd.dispatchStatus`. Python (`Hands.await_dispatch`) marks an outcome `ok`
    only when `status=dispatched` and `commands > 0` (zero engine commands
    emitted on any mismatch or vanished slot).
- **Game eye snapshot safety (`ai/eye/eye.lua`, `ai/eye/eye_page.py`):**
  - Keeps fast single-handle updates and `write`/`written` bookends while
    validating writes and performing atomic `.tmp`/`.prev` rollback on
    corruption or partial writes.
  - Gives every write attempt a number of its own, also one that fails:
    `eye.all` goes out before `eye.json` with the same number, and the viewer
    would leave out a second view of a number it has read.
  - Makes no scene, no picture and no fixed page out of half an `eye.all`,
    `eye.land`, `eye.pics` or `eye.json`.
  - Handles restricted environments where `os.rename = nil` by tracking dirty
    write state (`outDirty`) and in-memory `lastGoodBytes` rollback recovery
    until a clean write succeeds.
  - Reads player starting corners (`0x01A275D0`, `startliste` and 1-based
    `spawn_corners`), enforces exclusive OpenSHC slot bounds (`< 2500` units,
    `< 2000` buildings), flushes immediately on same-tick `game_over` or `seed`
    changes, and reads `eye.json` through lock-free shared handles in
    `ai/eye/eye_page.py`.
- **Native Rust kernel slot bounds (`crates/samurai-kern/src/welt.rs`):**
  - Enforces exclusive OpenSHC unit (`< 2500`) and building (`< 2000`) upper
    bounds and resets UID-scoped unit-state history on match epoch changes and
    slot reuse.

## Integration checklist and legacy sender boundary

The new package defines `selfaware.game.ports.GamePort` and an offline replay
adapter. A live implementation still needs to be extracted and tested against
the actual installed module. Start with the [connector backlog](../docs/BACKLOG.md).

Before live work, capture the module revision/hash, catalogue revision/hash,
UCP version, game executable hash, map/config and selected instance/player.
Use the doctor to inventory files; it does not validate native addresses or
declare the game safe to control. Preserve the raw command channel until the
full request/result contract is understood. There must be one channel owner per
game instance across all player contexts.

The current Python sender and native helpers are in `src/selfaware/game/ucp/`.
They retain the audited behavior; relocating them does not resolve the open
connector findings.
