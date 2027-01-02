# Issue #439 — OpenSHC Headless Fast Simulator Architecture

> **Mandate:** Run complete Stronghold Crusader matches with **no graphics rendering, no audio, and no frame-rate / tick-rate cap**, multiple in parallel, on real engine physics at 10×–100×+ speed so every AI policy change can be measured quantitatively instead of 1× live UI playback.

## 1. Executive Summary & Honest Ground-Truth Status

A read-only source audit of `S:\Projects\UCP\OpenSHC`, its local `origin/main` history, the installed Windows C++ build toolchains, and UCP3's native acceleration extensions establishes a clear **two-phase path** with **zero hype**:

1. **What works TODAY (Phase 1 — Accelerated UCP3 + Optional `OpenSHC_Headless.dll`):**
   - `Stronghold Crusader.exe` + UCP3 `extension-timeprovider` (`limiterType: noLimiter`) + `ucp_graphicsApiReplacer` (`continueOutOfFocus: continue`, `vsync: false`, `800x600`) already runs real matches uncapped at **503–641 ticks/s** even during heavy late-game battles (measured in `performance-improvements/docs/live-performance.md`, ticks 221k–229k: 12.6×–16.0× vanilla 40 tps).
   - Adding a thin Phase-1b **`OpenSHC_Headless.dll`** UCP3 module (compiled with OpenSHC's bundled `MSVC1400-SP1`, linking `data.asm` to the live process's initialized `.data`/`.rdata` tables) eliminates `renderMap` rasterization, `renderBltAndFlip`, Miles/Bink audio, and the single-instance mutex (`CreateMutexA("Global\\FireflyStrongholdCrusader...")`) — unlocking **N parallel real-engine workers** at **~800–2,000 ticks/s late-game** and **~2,500–10,000 ticks/s early/mid-game per core**.
2. **What works & what remains for Standalone `OpenSHC-Headless.exe` (Phase 2 — Zero `Stronghold Crusader.exe` Process):**
   - **Local `S:\Projects\UCP\OpenSHC` `HEAD` (`9693bd15a`):** 96 commits behind `origin/main`; has **3,346 / 3,705 (90.31%)** declared functions implemented (359 missing, including `determineGameTicksToPerform`, `renderMap`, `renderBltAndFlip`, `LaunchSkirmishGame`, 57 `PathFindingState`, 38 `TribesState`, 52 `EntityState`).
   - **Upstream `origin/main` (`27f15887b`, already present in local `.git`):** has **3,140 / 3,185 (98.59%)** declared functions implemented — **100.0% of all game logic** (`AI` 229/229, `Game` 132/132, `Map` 1,292/1,292, `Synchrony` 192/192, `IO` 75/75, `Random` 4/4, `Rendering` 49/49, `UI` 921/921, `Audio` 92/92, `Text` 113/113, `Input` 17/17, `Util` 10/10; `status/addresses-SHC-3BB0A8C1.txt` tracks 3,639 non-Pending functions, 3,521 at 100%, 99.47% mean match).
   - **Honest remaining gaps before standalone `OpenSHC-Headless.exe` can run a full skirmish without `Stronghold Crusader.exe`:**
     1. **Static `.data`/`.rdata` defined-data hydration (largest gap):** All 830 globals in `src/OpenSHC/Globals/*.hpp` use `MACRO_STRUCT_INSTANCE(Address)` which emits **zero-initialized BSS** under `OPEN_SHC_EXE`. Static tables — critically `DAT_ProtocolDefinedData` (`0x00B38B7C`, the `commandFunctions[]` dispatch table), `DAT_UnitPropertiesDefinedData` (`0x00B4DF4C`), `DAT_MapDefinedData` (`0x00B601BC`), `DAT_RenderingDefinedData` (`0x005C2A6C`), and `DAT_SkirmishDefinedData` (`0x00B3EB34`) — are currently populated only in `OPEN_SHC_DLL` mode via `src/symbols/data.asm` aliasing the loaded PE image. Standalone EXE needs a small static data loader hydrating those structs from a user-owned `Stronghold Crusader.exe` (or extracted table pack) and wiring `commandFunctions[]` to the C++ resolvers.
     2. **45 CRT/OS resolvers:** 38 `OS.func.hpp` wrappers (`_memset`, `_malloc`, `_fopen`, `_memcpy`, `_exit`, …), 5 `Meta.func.hpp` atexit destructors, and 2 `Global/Init` CRT lock constructors — trivial ~60-line MSVCRT shim + `-DREIMPLEMENTED_CRT=1` (note: OpenSHC's `CMakeLists.txt` defines `REIMPLEMENTED_CRT=0` on `OpenSHC.dll` but omits `REIMPLEMENTED_CRT` on `OpenSHC.exe`).
     3. **`.gm1` header metadata:** Simulation code never touches DirectDraw pixel buffers (`surfacePointer_mapGame` / `surfacePointer_screenMenu`: **0 hits** across `AI/`, `Game/`, `Map/`, `Synchrony/`), **but 15 simulation sites** (`setEntityParameters`, `setProjectileEntityValues2`, `drawEntityEffect`, `createTree`, `VersionUpgradeFixTrees2`) read frame counts from `DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[]`. A headless `loadGmFiles` stub must read the ~20-byte `.gm1` headers (< 5 KB total) while skipping all pixel decoding and DirectDraw allocation.
     4. **`renderMap` cleanup invariant:** Skipping `renderMap` pixel rasterization MUST retain its 3-line epilogue (`renderMap.cpp:2840-2845`: `clearAllFloatingLayerElements()`, `DAT_TileMapState.field_0x5549b8 = 0`, `DAT_MouseState.field_0x1dc = -1`) so floating-layer slots queued by simulation helpers never leak.

---

## 2. Verified OpenSHC C++ Anchors (`file:line` & SHC 1.41 VAs)

All addresses are verified against `Stronghold Crusader.exe` 1.41 (`SHC_3BB0A8C1`).

| Subsystem / Purpose | Symbol | VA (`SHC_3BB0A8C1`) | Local `HEAD` (`9693bd15a`) | `origin/main` (`27f15887b`) | Headless Action |
| --- | --- | --- | --- | --- | --- |
| Main loop & mutex | `Global::WinMain` | `0x0057BE10` | `src/OpenSHC/Global/WinMain.cpp:104` | `src/OpenSHC/Global/WinMain.cpp:106` | Bypass `CreateMutexA` (`:123`/`:125`), DirectDraw/Miles init, render block, `WaitMessage()` (`:461`/`:462`); drive IPC tick loop |
| Tick-rate cap | `GameSynchronyState::determineGameTicksToPerform` | `0x00487A30` | `src/OpenSHC/Synchrony/GameSynchronyState.func.hpp:211` (decl) | `src/OpenSHC/Synchrony/GameSynchronyState/determineGameTicksToPerform.cpp:14` | Bypass `1000/gameSpeed` carry wait (`:62-77`) and `return 11` per-frame cap (`:92-96`) |
| Master tick | `GameStateStructures::processGameTick` | `0x0045CD10` | `src/OpenSHC/Game/GameStateStructures/processGameTick.cpp:44` | same | **KEEP CORE** — runs buildings, units, AI, entities, food, tribes, defeat checks |
| 200-tick balancer | `GameStateStructures::processSingleTimeTick` | `0x0045CA20` | `src/OpenSHC/Game/GameStateStructures/processSingleTimeTick.cpp:27` | same | **KEEP CORE** — calendar, weekly tax/ale/fear, popularity, peasant cycle |
| DirectDraw init | `WindowAndDirectDraw::initializeDirectDraw` | `0x0046FA70` | `src/OpenSHC/UI/Rendering/WindowAndDirectDraw/initializeDirectDraw.cpp:19` | `UI/Drawing/.../initializeDirectDraw.cpp` | **STUB NO-OP** — return `TRUE` without `DirectDrawCreate` or surfaces |
| Win32 window | `WindowAndDirectDraw::createCrusaderWindow` | `0x0046FF50` | `src/OpenSHC/UI/Rendering/WindowAndDirectDraw/createCrusaderWindow.cpp:8` | `UI/Drawing/.../createCrusaderWindow.cpp` | **STUB NO-OP** — zero HWND creation |
| DDraw reset | `WindowAndDirectDraw::prepareWindowAndDDraw_2Unk` | `0x004729B0` | `UI/Rendering/WindowAndDirectDraw.func.hpp:97` (decl) | `UI/Drawing/WindowAndDirectDraw/prepareWindowAndDDraw_2Unk.cpp:21` | **STUB NO-OP** — avoids `postWindowCloseMessage = 1` on missing display |
| Map renderer | `ViewportRenderState::renderMap` | `0x004E8CF0` | `Rendering/ViewportRenderState.func.hpp:141` (decl) | `Rendering/ViewportRenderState/renderMap.cpp:102` (2,849 LOC) | **STUB + KEEP EPILOGUE** (`:2840-2845`: `clearAllFloatingLayerElements()`, `field_0x5549b8 = 0`, `field_0x1dc = -1`) |
| 5 ms present gate | `WindowAndDirectDraw::renderBltAndFlip` | `0x00470040` | `UI/Rendering/WindowAndDirectDraw.func.hpp:73` (decl) | `UI/Drawing/WindowAndDirectDraw/renderBltAndFlip.cpp:16` | **STUB NO-OP** — removes 5 ms frame gate (`:50-58`) & DirectDraw Blt/Flip |
| HUD overlays | `DisplayElements::RenderDisplayElementsUnk` | `0x004AF700` | `src/OpenSHC/UI/DisplayElements/RenderDisplayElementsUnk.cpp:19` | same | **STUB NO-OP** |
| Sprite packs | `TextureRenderCore::loadGmFiles` | `0x00455C60` | `src/OpenSHC/UI/Rendering/TextureRenderCore/loadGmFiles.cpp:15` | `UI/Drawing/.../loadGmFiles.cpp` | **HEADERS-ONLY STUB** — populate `gmFileHeaderColorpaletteArray[].numberOfPicturesInFile` & `GMFirstPictureIndex[]` only |
| Audio engine | `SoundSystem::initMiles` | `0x0047C400` | `src/OpenSHC/Audio/mss/SoundSystem/initMiles.cpp:19` | same | **STUB NO-OP** — removes `Mss32.dll` + 50 ms `timeSetEvent` multimedia timer (`:81`) |
| SFX WAV loader | `SFXState::loadSFX` | `0x0044BCA0` | `src/OpenSHC/Audio/SFX/SFXState/loadSFX.cpp:11` | same | **STUB NO-OP** |
| Bink video | `BinkControlClass::processBinkFrames` | `0x00409200` | `src/OpenSHC/Rendering/Bink/BinkControlClass/processBinkFrames.cpp` | same | **STUB NO-OP** — removes `binkw32.dll` runtime dep |
| Command enqueue | `GameSynchronyState::queueCommand` | `0x00489100` | `src/OpenSHC/Synchrony/GameSynchronyState/queueCommand.cpp:18` | same | **KEEP CORE** — direct command injection entry point |
| Command execute | `GameSynchronyState::processWaitingCommands` | `0x004892F0` | `src/OpenSHC/Synchrony/GameSynchronyState/processWaitingCommands.cpp:15` | same | **KEEP CORE** — runs before `processGameTick()` each tick |
| Skirmish commit | `SkirmishLobbySetupStructure::commitSkirmishSettings` | `0x00486C40` | `src/OpenSHC/Game/Skirmish/SkirmishLobbySetupStructure/commitSkirmishSettings.cpp:12` | same | **KEEP CORE** — commits map/seats/teams/positions/balance/intensity |
| Lobby start btn | `LobbyMenu::MenuItemActionHandler_LobbyMenu_LobbyscreenStartButtonClick` | `0x00442640` | `src/OpenSHC/UI/MenuItems/LobbyMenu/MenuItemActionHandler_LobbyMenu_LobbyscreenStartButtonClick.cpp:38` | same | Reference sequence (`case 4`, `:129-174`): seed RNG, refresh lobby, call `LaunchSkirmishGame(0)` |
| Skirmish launch | `Actions::LaunchSkirmishGame` | `0x00441270` | `src/OpenSHC/UI/Actions.func.hpp:29` (decl) | `src/OpenSHC/UI/Actions/LaunchSkirmishGame.cpp:34` (592 LOC) | **KEEP CORE** — direct match init (`readMapOrSavFile`, team/AI setup, `mapTimeInTicks = 1`) without lobby UI clicks |
| Defeat check | `GameSynchronyState::checkSkirmishGameDefeat` | `0x00486600` | `src/OpenSHC/Synchrony/GameSynchronyState/checkSkirmishGameDefeat.cpp:24` | same | **KEEP CORE** — authoritative `mapAndTime.gameOver` & `playerIsAlive[]` trigger |

---

## 3. Host Build Toolchain Verification & Real Native Compile Benchmark

### Installed Windows Toolchain (Verified Live)
- **Bundled OpenSHC compiler (`MSVC1400-SP1`):** `S:\Projects\UCP\OpenSHC\MSVC1400-SP1\VC\bin\cl.exe` — **MSVC 14.00.50727.762 (x86)** (exact byte-matching compiler for SHC 1.41; requires `MSVC1400-SP1\Common7\IDE` on `PATH` for `mspdb80.dll`).
- **Visual Studio 2022 BuildTools (`17.14.37710.0`):** `cl.exe` **19.44.35229 (x86 & x64)**, `cmake` **3.31.6-msvc6**, `ninja` **1.12.1**, `MSBuild.exe`.
- **Rust:** `rustc` + `cargo` installed.
- **Python / QA:** `uv 0.12.9`, Python 3.11.16 (worktree `.venv`), `pytest 9.1.1`, `ruff 0.17.1`.

### Real Scratch Native Compilation & ABI Verification (Zero Upstream Edits)
Compiled **11 unmodified OpenSHC C++ simulation translation units** (`populateRNG1040`, `nextRandomNumber1`, `nextRandomNumber2`, `updateDateAndTime`, `updateTaxing`, `updateAleRate`, `updateFearFactorProductivity`, `updatePopularity`, `calculateTaxIncomeForPlayer`, `calculateTaxBribeExpenseForPlayer`, `computeAleCoverage`) with bundled `MSVC1400-SP1` (`cl.exe /O2 /MT /DOPEN_SHC_EXE /DREIMPLEMENTED_CRT=1 /DOPENSHC_HEADLESS=1`) using a 10-line lazy `MACRO_FUNCTION_RESOLVER_EXT` forced-include wrapper (`headless_pch.h`) — **zero `ddraw.lib`, zero `Mss32.lib`, zero `binkw32.lib`, zero `ucp3.lib`, zero `lua.lib`, zero modifications to `S:\Projects\UCP\OpenSHC`**:

- **Compile & Link:** `RC = 0` in **13 s** (`openshc_headless_bench.exe`, native Win32 x86).
- **ABI Verification against `ai/eye/eye.lua`:** `ABI_OK=1` — `sizeof(PlayerData) == 0x39F4` (14,836 B), `sizeof(Unit) == 0x490` (1,168 B), `sizeof(Building) == 0x32C` (812 B), and all 9 checked `PlayerData` byte offsets (`popularity=96`, `populationCap=116`, `currentResources=1232`, `pop_ale=8464`, `pop_fear=8472`, `fear_level=8500`, `population=8576`, `rations=8588`, `ai_type=8960`) match `ai/eye/eye.lua` bit-for-bit.
- **Economy/RNG/Calendar Kernel Microbenchmark (100,000 ticks, 2 active seats):** **1.419 ms** (**70.5M ticks/s**, ~14 ns/tick) — confirming the calendar/RNG/tax/ale/fear/popularity layer is negligible compared to unit pathing and combat search.

---

## 4. Clean Architecture Delivered in `tools/sim/`

```text
tools/sim/
├── __init__.py                 # Public exports
├── contract.py                 # Single-source-of-truth SimBackend ABC + exact eye.json & hands.py schemas + ParallelWorkerLayout
├── openshc_probe.py            # Read-only OpenSHC source/toolchain probe + non-invasive CMake overlay generator
├── openshc_headless_shim.cpp   # C++ -DOPENSHC_HEADLESS=1 shim (ABI checks, clearRenderSideEffects, stepTicks, eye.json export, stdio/pipe IPC)
└── fast_ucp_backend.py         # Phase 1 UCP3 accelerated backend config, ucp-config.yml synthesis, worker isolation & safe dry-run
```

### Contract Alignment with SamurAI
- **Observation (`ViewSnapshot`):** Matches `ai/eye/eye.lua` (`eye.json`) field-for-field, including `write == written` atomic marker, `view == 14` (`IN_MATCH_VIEW`), `players[0..7]` with 24-element `goods[]` (`currentResources[1..24]`), and `"owner:type"` maps for `units` and `buildings`.
- **Action (`submit_commands`):** Validates every command against `ai/hands/hands.py`'s exact 18 `COMMANDS` words (`poke`, `gebaeude`, `kosten`, `rohstoffkarte`, `platzsuche`, `baue`, `lagebild`, `werbe`, `aufloesen`, `spielbefehl`, `angriff`, `laufDirekt`, `halten`, `wegtest`, `peek`, `wegkarte`, `platzkarte`, `abreissen`) and returns bridge-formatted log lines consumable by `hands.py` parsers without modification.

---

## 5. Throughput Projections & Parallel Worker Isolation

### Realistic Ticks/sec Projection (Grounded in Measured Data)

| Mode | Engine / Stack | Late-Game Heavy Battle (ticks 221k–229k) | Typical Early/Mid Skirmish (0–15k ticks) | Speedup vs 40 tps (1×) | Basis |
| --- | --- | --- | --- | --- | --- |
| Live UI (1440p) | SHC 1.41 + UCP3 | **230.3 tps** (4.515 ms/tick) | ~400–800 tps | 5.8×–20× | **Measured** (`performance-improvements/docs/live-performance.md`) |
| Phase 1a (UCP3 `noLimiter` + `800x600`, `vsync=false`, `perf-improvements`) | SHC 1.41 + UCP3 | **640.8 tps** (1.615 ms/tick) | ~1,200–2,500 tps | 16×–62× | **Measured** (`live-performance.md`, +27.3% over 503.2 tps baseline) |
| Phase 1b (`OpenSHC_Headless.dll` skip render/present/audio) | SHC 1.41 + UCP3 + Headless DLL | **~800–2,000 tps / core** (0.5–1.2 ms/tick) | **~2,500–10,000 tps / core** (0.1–0.4 ms/tick) | **20×–250× / core** | **Projected** from >53% render share removed (1440p→800p delta + remaining 800p draw/upload) |
| Phase 2 (`OpenSHC-Headless.exe`, 4–8 parallel workers) | Standalone OpenSHC C++ | **~3,200–16,000 agg. tps** | **~10,000–80,000 agg. tps** | **80×–2,000× aggregate** | Linear per-process scaling (1 single-threaded x86 process per physical core) |

> A full 20,000-tick competitive skirmish (~8.3 minutes at vanilla speed 40) completes in **~4–12 seconds** on a single headless worker — or **~200–600 full matches/hour** on a 4–8 core machine.

### Parallel Worker Isolation (`plan_parallel_workers`)
Because Stronghold Crusader uses global state and single-file bridge I/O, parallel simulation **must** isolate five resources per worker `worker_00`..`worker_NN`:
1. **Single-instance mutex:** Bypass `CreateMutexA("Global\\FireflyStrongholdCrusader...")` (`WinMain.cpp:123/125`) via Phase-1b DLL hook or Phase-2 `-DOPENSHC_HEADLESS=1`.
2. **Per-worker directory:** Read-only symlinks/junctions to `gm/`, `maps/`, `aiv/`, `fx/` (no asset duplication), with private writable `ucp-config.yml`, `ucp3.log`, and `ucp/villagestudio/`.
3. **Disjoint bridge IPC:** Each worker owns its own `befehl.json`, `eye.json`, `seats.txt`, `abzug/`, `.letzte_id` (Phase 1) or unique Named Pipe `\\.\pipe\openshc_headless_wNN` (Phase 1b/2).
4. **Zero-focus-stall:** `graphicsApiReplacer.window.continueOutOfFocus = continue` (Phase 1a) or complete removal of `WinMain`'s `gameFocused` / `WaitMessage()` branch (`WinMain.cpp:250-251, 461-462`).
5. **Deterministic seeds:** Explicit `MatchRules.seed` injected into `SEC_RNG::instance.seed` + `populateRNG1040()` before tick 1 so A/B policy evaluations run on identical paired seeds.
