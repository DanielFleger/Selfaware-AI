# Head-to-Head Live Arena (Your `main` SamurAI vs Our 5 Contenders)

This folder lets you run **your own unmodified SamurAI checkout** (including any local commits you have not pushed yet) directly against our **5 Mind+Hand contender packs** inside the same Stronghold Crusader match — on any map, in any colors, and under either **Vanilla 1.41** or **Ascension 1.2.0**.

## Who plays whom?

| Skirmish slot | In-game name | What code runs |
|---|---|---|
| Abbot (AI ID 16) | **SamurAI** | **Your 100% unmodified checkout** (`--upstream-repo`, or `origin/main` by default), in its own separate Python process with its own quick hand (`hands.Press`) |
| Richard (AI ID 8) | **Sovereign** | Mind+Hand adaptive all-rounder |
| Wolf (AI ID 4) | **SiegeFortress** | Mind+Hand heavy castle, European infantry, and siege |
| Emir (AI ID 12) | **EcoBoomer** | Mind+Hand workshop economy and crossbows |
| Saladin (AI ID 5) | **Quartermaster** | Mind+Hand granary logistics and 2v2 wingman |
| Caliph (AI ID 6) | **ShadowRaider** | Mind+Hand assassin and fire-raider blitz (for direct comparison against SamurAI) |

The other 10 vanilla Crusader lords stay untouched.

> **Honest note on Elo / league count:** These are 5 hand-crafted Mind+Hand archetypes, not 15 hillclimbed league winners yet — zero live Stronghold Crusader Elo league matches have been run so far. This arena is the exact harness for testing them live and starting real Elo runs.

## Why both sides stay 100% fair

- **Zero changes to your AI:** `upstream_worker.py` runs your checkout untouched in a separate Python process.
- **Backward-compatible table adapter:** Our newer `logik.lua` adds `munition` and `uid` columns to `abzug/lagebild.txt`. Without filtering, `main`'s `ai/record/tables.py` raises a `ValueError` on unknown column names and stops before combat/recruitment runs. `upstream_worker.py` strips unknown trailing columns before handing the table to your checkout so your AI runs at full strength.
- **Single command lock:** Both processes send orders through one synchronized `wire.Line` lock on `befehl.json` / `ucp3.log` so commands never collide.
- **Spectator Switch compatible:** Our `logik.lua` patches `translateMultiplayerIDsIntoPlayerIDs` (`0x0047EAF0`) for stamped AI commands so Monsterfish's `Spectator Switch` module works without dropping AI orders.

## Quick start (2 commands)

### 1. Install the 5 contender plugins into your Stronghold Crusader UCP3 folder

```powershell
uv run python tools/live_arena/install_arena.py --instance "C:\Path\To\Stronghold Crusader"
```

This copies `selfaware-engine` and the 5 contender plugins (with valid empty-castle `.aiv` files and `aiSwapper`-compatible portraits) without touching your existing `SamurAI` plugin, and backs up `logik.lua` / `eye.lua` as `.bak` before upgrading them.

Enable the 5 plugins (`Selfaware-AI-Sovereign`, `Selfaware-AI-SiegeFortress`, `Selfaware-AI-EcoBoomer`, `Selfaware-AI-Quartermaster`, `Selfaware-AI-ShadowRaider`) plus `selfaware-engine` in UCP3.

### 2. Launch Stronghold Crusader and start the dual-engine runner

Point `--upstream-repo` at **your own local `Selfaware-AI` checkout** (or omit it to test `origin/main`):

```powershell
uv run python tools/live_arena/arena_runner.py `
  --instance "C:\Path\To\Stronghold Crusader" `
  --upstream-repo "C:\Path\To\Your\Selfaware-AI-main"
```

Pick **SamurAI** and any combination of the 5 contenders in Skirmish (optionally toggle Monsterfish's Spectator Switch eye button / `S` key) and start the match!

## Also included in this PR (found during live testing)

1. **Spectator Mode command fix (`bridge/villagestudio/logik.lua`):** Hooks `translateMultiplayerIDsIntoPlayerIDs` (`0x0047EAF0`) for stamped AI commands so orders still execute when the local player is spectating (`currentPlayerSlotID == 0`), plus compatibility with UCP3 `protocol`.
2. **No floating drawbridges (`ai/brain/mason.py` & `bridge/villagestudio/logik.lua`):** Waits until the gatehouse is actually standing before ordering its drawbridge, and refuses `Mapper 105` in the bridge if no owned gatehouse stands adjacent.
3. **Smooth game frame pacing (`ai/eye/eye.lua` & `ai/hands/hands.py`):** Fixes `read_map_json()` cache invalidation, skips redundant `os.remove(.prev)` syscalls, slab-reads units in `sidestep()`, supports optional tick cadence via `eye_cadence.txt` (default remains `1` tick), and throttles quick-hand `Press.due` retries so held units cannot starve castle turns.
