# 05 — Modern UCP3 Calendar Modules Reference

Indexed directly from `S:\Projects\UCP\Calendar\ucp\modules\` (**62 unique latest modules**). These modules define the modern **UCP3** gameplay, AI, pathing, siege, and balance environment used across Calendar, Ascension, and Selfaware-AI testbeds.

**Critical Rule for AI Agents:** Always check the active `ucp-config.yml` and live RAM probe before assuming vanilla 1.41 behavior when UCP3 modules are enabled — several modules directly fix or alter vanilla engine bugs!

## 1. High-Impact Gameplay, Castle & Siege Behavior Modules

| Module | Version | Authors | Behavioral Impact on SHC 1.41 Engine |
|---|---:|---|---|
| **`rebalancer`** | 1.1.9 | CIO | Applies JSON balance overlays (e.g., `ascension_ai.json`, `calendar.json`): building/unit costs, HP, arrow/bolt/melee tables, ranges, tax neutral/rates, fear factor tables, beer/religion discrete scaling, half siege ammo (`10` init / `+10` refill). *Note: `reduce_height_advantage` and `beer.flagon_cap` only activate in SHC Extreme!* |
| **`smarter-walls`** | 1.0.28 | Monsterfish & Krarilotus | Makes wall drawing easier; fixes how damaged **stairs and crenellations** are repaired; fixes how **ladders reach walls** and how troops mount and traverse battlements. |
| **`smarter-gatehouses`** | 1.0.12 | Monsterfish & Krarilotus | Makes gatehouses close based on enemy distance from their **center** (fixes asymmetric vanilla corner closing); helps troops plan around enemy gates; optional controls for gatehouse roof access. |
| **`gatehouse-capture-fix`** | 1.0.0 | UCP contributors | Only **living** troops capture/defend gatehouses (fixes vanilla bug where dying/corpse units held gates); ensures a Lord captures/holds his own gatehouse properly. |
| **`smarter-buildings`** | 1.0.15 | Monsterfish & Krarilotus | Gives blocked workers an alternate door to try; adds repair controls for more buildings; settings for fire brigades, farms, hunting, and AI building repairs. |
| **`smarter-pathing`** | 1.0.8 | Monsterfish & Krarilotus | Helps workers recover from blocked routes; lets **Assassins resume their orders after a fight**; caps costly pathfinding rebuilds. |
| **`smarter-recruits`** | 1.0.15 | Monsterfish & Krarilotus | Keeps rally orders responsive while recruits walk to posts; per-unit rally icons & stance controls on recruitment buildings. |
| **`improved-siegeengines`** | 1.0.46 | Monsterfish & Krarilotus | Overhauls AI Catapult, Trebuchet, Siege Tower, and Portable Shield behavior; lets Siege Towers dock at more wall faces and carry troops directly. |
| **`fixed-engineers`** | 1.0.1 | UCP contributors | Fixes siege crew cleanup, protects engineers dismounting siege engines, and stops moving Catapults/Trebuchets from drifting when targeting a unit. |
| **`improved-tunnelers`** | 1.7.17 | Monsterfish & Krarilotus | Overhauls how Tunnelers dig, pick wall/tower targets, and follow up on breaches; configurable collapse damage and rebuild cooldowns. |
| **`attack-move`** | 1.0.6 | Monsterfish & Krarilotus | Adds Shift-click waypoint queueing & Alt-click attack-move while preserving combat stances. |
| **`running-units`** | 1.0.4 | gynt & Krarilotus | Enables running toggle for Macemen, Spearmen, Slingers, and Slaves (both human and configurable AI usage). |
| **`custom-projectiles`** | 1.8.26 | Krarilotus | YAML-configurable projectile overrides: what units fire, RoF, range, and target prioritization. |
| **`build-over-workers`** | 1.1.1 | Monsterfish | Allows placing buildings/walls over friendly workers (who step aside to a free tile), eliminating vanilla worker-blocking frustration. |
| **`worker-delivery-fix`** | 1.0.0 | UCP contributors | Lets workers deliver to reachable Granaries/Armories even when the Keep route is blocked, preventing AI storage demolition bugs. |
| **`map-layer-fixes`** | 1.0.0 | Krarilotus | Fixes two vanilla 1.41 engine bugs: unnecessary pathfinding region splits on connected terrain and out-of-bounds moat selection writes. |
| **`hunter-targeting-fix`** | 1.0.0 | UCP contributors | Fixes Hunters failing to target nearby deer or failing to approach when line of sight is blocked. |
| **`scenario-settings-fix`** | 1.0.1 | UCP contributors | Keeps forbidden troops/weapons/goods from scenario settings enforced in skirmish & multiplayer; fixes new Fletcher/Poleturner initial modes. |

## 2. AI Lord & Skirmish Control Modules

| Module | Version | Authors | Purpose |
|---|---:|---|---|
| **`aicloader`** | 1.1.11 | gynt, TheRedDaemon & Krarilotus | Loads custom AI personalities (`character.json` / `.aic`). |
| **`aivloader`** | 1.1.1 | gynt, TheRedDaemon & Krarilotus | Loads custom AI castle layouts (`.aiv`) with terrain-fit random selection. |
| **`aiSwapper`** | 1.5.0 | TheRedDaemon, gynt & Krarilotus | Mix & assign AI personalities, castles, voices, and custom packs per skirmish slot. |
| **`aic-tactics`** | 1.0.3 | Krarilotus, Monsterfish | Adds modular tactical behaviors on top of AI personalities (opt-in per pack/preset). |
| **`aiv-troops-behaviour`** | 1.0.1 | Krarilotus, Daniel Fleger (Samurai) | Restores missing AIV defender positions; configures AI initial defense, moat-digging, and hold-vs-patrol defender behavior. |
| **`ai-ox-tethers`** | 1.0.5 | gynt & Krarilotus | Controls AI Ox Tether cap (default 3/quarry) and automatic tether placement on quarry build/rebuild. |
| **`hopfarm-limit-fix`** | 1.0.0 | Daniel Fleger (Samurai) | Makes Hop Farms count properly toward the AI's `FarmsBuilt` limit alongside Wheat, Apple, and Dairy farms. |
| **`outpost-control`** | 1.0.23 | Monsterfish & Krarilotus | Configures European & Arabian outpost defenders, wave sizes, growth, and timers. |
| **`startResources`** | 1.0.3 | gynt & Krarilotus | Sets starting gold, goods, and troops for Normal, Crusader, and Deathmatch presets (e.g., `0k/2k/3k/10k` equal-start Hillclimb configs). |
| **`scenario-events`** | 1.0.1 | Krarilotus | Custom skirmish/scenario win/loss trigger rules (goods, population, etc.). |
| **`custom-skirmish-trails`** | 1.6.7 | gynt, Monsterfish, Heroesflorian, Krarilotus | Loads custom skirmish trails (e.g., Christmas Calendar Hard Trail). |

## 3. Economy QoL, Multiplayer & Core Engine Infrastructure Modules

| Category | Modules |
|---|---|
| **Economy & QoL** | `automarket` (1.1.1 — auto buy/sell thresholds), `ally-deliveries` (1.0.4 — recurring ally tributes), `autoclicker` (1.0.3), `autosave` (1.0.4), `custom-hotkeys` (1.0.0 — Grid/Modern RTS), `citizens` (1.0.3 — toggle ambient citizens), `workers` (0.0.3 — optional 2 workers for churches/cathedrals), `ucp2-legacy` (2.15.5 — UCP2 feature port). |
| **Visuals & Map Tools** | `full-minimap` (1.1.0), `true-minimap-colours` (1.1.0), `smooth-zoom` (1.0.11), `themed-buildings` (1.0.6 — European churches vs. Arabian mosques), `interface-visual-fixes` (1.0.2), `map-editor-improvements` (1.0.112), `map-png` (1.0.0), `map-render` (1.0.1), `map-weather` (1.0.4), `maploader` (1.1.0). |
| **Multiplayer & Core Framework** | `protocol` (1.1.10 — MP command sync), `steam-multiplayer` (1.2.3 — RedirectPlay), `chat` (1.0.1), `route-search` (1.0.3 — composable pathfinding hooks), `map-extensions` (1.2.3 — extended `.map`/`.sav`), `cffi` (1.0.1), `luajit` (1.0.0), `files` (1.5.1), `gmResourceModifier` (0.3.2), `textResourceModifier` (0.3.2), `graphicsApiReplacer` (1.3.1), `audio-fixes` (1.0.2), `ui` (1.0.1), `timeprovider` (0.1.0), `winProcHandler` (1.0.0). |

Use `uv run python tools/shc_kb.py search <module_name>` to inspect the full description and archive path of any module!
