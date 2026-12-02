# Plan: Worker wiki with animations per state (SAI, #367)

Daniel 01.12.2026 19:57 (original): "Also meine frage ist wohl eher bilder und texte in einer Datenbank also wie eine art wiki. Oder getrennt
(verweise hätte beides). Alles in einem hätte halt den vorteil man hätte es sschon direkt richtig . und wir könnten es auch dann einfach
einklappen. Das tolle wäre halt wir könnten es direkt in die tabelle dann kann man nämlich pro state direkt die animationsframe/die animation
absielne und zeigen wo diese im spiel gespeichert ist. Das finde ich besser ja lass so machen. Das können wir danach eben auch für die gebäude
machen. Also erstmal wirtschaft. Dann hätte ich einheiten und Militärgebäude als über und über über nächstes gemacht"

Decision (Daniel): ONE page (wiki style): text + pictures together, per state row of each worker table a playable animation and where it is
stored in the game (gm1 file + frame numbers). Collapsible. Order of the work: 1. workers (this plan), 2. economy buildings, 3. units,
4. military buildings.

## State before this plan (01.12.2026 19:57)
- Knowledge page: docs/research/Worker_Knowledge.html, built by tools/research/worker_knowledge_sheet.py (sheet json -> `page`).
- Data: data/research/worker_states/ (worker_states_from_code.json, exe_data.json incl. graphics_by_worker + unit_values_by_worker,
  gm_files_by_sprite_id.txt, helper_1..5 reports, decompiled_*.c unstripped = gfxNumber lines!).
- gm1 file per worker: gm_files_by_sprite_id.txt (all 22 found in <Team-Liga game>/gm/).
- GM1 reader to reuse (no second way): AI-Toolkit/src/node/gm1.js (readGm1, tgxToRgba) + src/node/pixel-image.js (encodeRgbaPng);
  example caller: Selfaware-AI/src/selfaware/tools/analysis/einheit_bilder.js.
- On GitHub main 18546a38.

## Steps
1. Frame numbers per state: from the UNSTRIPPED decompile (decompiled_workers.c) read every `gfxNumber = ... + C + frame*8` per worker
   state (C = frame base offset inside the gm1, + facing 0..7, frame from the ANIM table of that state). Output
   data/research/worker_states/frames_by_state.json {worker: {state: {gm1, base, anim_table, frames, ticks_per_frame}}}. Animation tables
   (frame sequence) are in data_dump.txt (DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.fieldNNN).
2. Extract the needed gm1 frames to PNG with gm1.js (one facing, e.g. direction 0) -> docs/research/worker_frames/<worker>/<state>_<n>.png
   (or one sprite strip per state). Check one frame against the game (open the gm1 in Gm1Converter or a screenshot) - P2.4.
3. Page: per worker table row = state | what (text) | timers | animation (playable: CSS steps / small JS over the strip, ticks per frame
   from the data) | stored in (gm1 file, frames). Collapsible sections (<details>). English. Images as files next to the page (relative).
4. Attack rate: read the melee state 106 handler + shared melee code (how often / how fast a worker strikes), add to unit_values_by_worker.
5. Rebuild page, ruff, commit in the clean worktree, push main (fast-forward check), verify ls-remote.
Then: same for economy buildings (building animations: DAT_BuildingDefinedData tables + building gm1 files), units, military buildings.

## Risks
- gfxNumber base may be relative to a sprite sheet with several gm1 (DAT_GRAPHIC_SIZE / sprite id) - verify on one worker first.
- Picture size: 22 workers x ~10 states x up to ~40 frames -> use one facing and strips, keep the page small.

## Findings while starting (01.12.2026 20:0x)
- Two picture systems in the worker code (decompiled_workers.c, unstripped):
  1. work animations: `gfxNumber = <base> + facing + frame*8` directly into the worker's gm1 (woodcutter: idle 0x3D8, death end 0x3F0,
     fell 0x2F9 + frame*8, chop 0x359 + frame*8; the frame comes from the state's ANIM table, e.g. field213_0x3ff4).
  2. walking: `animationSheetFrameOffset` (1 = normal walk, 0x101 = carrying (log), 0x201 = carrying the load to the store, +0x80 = running)
     - the walk frame itself is computed in the shared movement code (to read).
- body_woodcutter.gm1 has 1032 pictures (gm1.js readGm1 count), so 0x3D8 = 984 and 0x3F0 = 1008 fit as direct picture numbers;
  body_farmer.gm1 1440, body_brewer.gm1 448. Whether gfxNumber is 0- or 1-based: check by rendering one known frame.
- CHECKED 01.12.2026 20:1x (tools/research/gm1_frames.js, docs/research/worker_frames/woodcutter_fell_check_761_step8.png): pictures
  761, 769, ... of body_woodcutter.gm1 = 0x2F9 + k*8: picture 761 is a log-carry picture, 769.. are the axe swings. So gfxNumber is a
  0-based picture index and the ANIM table values start at 1 -> picture = base + facing + frame*8 (facing 0 here). Next: frames_by_state.json
  for all workers, then strips per state and the page.

## Correction + woodcutter done (01.12.2026, later the same evening)
- CORRECTED: gfxNumber counts from 1, picture index = gfxNumber - 1. Proof: body_woodcutter.gm1 has 1032 pictures and the woodcutter's
  last death picture is gfxNumber 0x408 = 1032 (W:4540); walk offset 1 lands on index 0. Index 760-767 carry a log, 768.. swing the axe
  (fell frame 1). The earlier check above ("761 is a log-carry picture") showed facing 1 of the same frames - it did not decide 0/1-based.
  The first exported strips (facing 1) are archived in docs/research/worker_frames/_archiv_20261201_index_plus_1/.
- Walk pictures (M:692-697, M:613-617): gfxNumber = offset + facing + field234*8, field234 0..15 (+1 per move) - 16 pictures per direction.
- Palette: byte 15 of the picture header alternates 0/2 in body gm1 files, so the strips use one fixed palette (2, red trousers).
- Built: data/research/worker_states/frames_spec.json (formula per state with code lines) -> tools/research/worker_frames.py ->
  frames_by_state.json + docs/research/worker_frames/woodcutter/*.png (12 strips) -> worker_knowledge_sheet.py renders per state a
  <details> player (table order, animationSpeed+1 ticks per step) and "stored in" (gm1, picture indices, gfx formula, table values).
- Open for the woodcutter: which death state reaches the second death set (checkIfCitizenUnitIsAliveBasedOnState body not dumped); how
  often he strikes and the damage (shared attack code not read); the hut's saw animation (part 2, buildings).

## Checker (pruefer) 01.12.2026 20:27 - findings re-read and fixed the same round
- State 108 is not walking (decompiled_workers.c:4438-4441 sets field_0x30 0 and speed 0) -> own entry "no walk animation".
- State 7 makes no move -> one still picture of the carry-wood set, not a 16-step loop (page now plays [[0]]).
- +0x80 is the steep-uphill picture set (movementRunUpTime only set at height difference 8-16, spiel_029.txt:358-370), not "running" -
  my guess from the field name. Both uphill sets are now exported and shown (carry_log_uphill, carry_wood_uphill).
- Walk ticks: full formula calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 (decompiled_move.c:591-595) on the page;
  worker_model.rs reference M:512-526 corrected to decompiled_move.c:591-595.
- Line references now name the file (decompiled_workers.c:N) - W:/M: meant different files in the helper reports.
- Added: fell end picture 0x359+facing, chop end 0x3b1+facing, FX_CHOP at chop frame 7, gfxNumber vs index label on end pictures,
  free-time note (state 0 between variants).
- Still open: which death state reaches death_2; whether the worker is hidden in states 5/6 (Daniel: the sawing is the hut's animation);
  Liga runtime changes to animation tables (not checked); attack rate/damage (shared attack code not read).
