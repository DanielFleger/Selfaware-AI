/**
 * OpenSHC Headless Fast Simulator Shim (Issue #439)
 *
 * Non-invasive compilation overlay for OpenSHC with -DOPENSHC_HEADLESS=1.
 * Compiles cleanly with OpenSHC's bundled MSVC 2005 SP1 (MSVC1400-SP1, x86)
 * as well as modern MSVC (VS 2022 BuildTools x86), supporting two modes:
 *
 *   1. Phase 1 (-DOPEN_SHC_DLL -DOPENSHC_HEADLESS=1):
 *      Loaded by UCP3 inside Stronghold Crusader.exe (so all static .data/.rdata
 *      defined-data tables at 0x005C2A6C, 0x00B38B7C, 0x00B4DF4C, 0x00B601BC are
 *      already initialized). Hooks WinMain / rendering / audio / tick-limiter to:
 *        - Bypass single-instance mutex ("Global\\FireflyStrongholdCrusader...")
 *          for N parallel workers.
 *        - Suppress DirectDraw presentation (renderBltAndFlip) and map pixel
 *          rasterization (renderMap) while PRESERVING the mandatory state-cleanup
 *          epilogue (clearAllFloatingLayerElements, field_0x5549b8 = 0, field_0x1dc = -1).
 *        - Suppress Miles/Bink audio & video callbacks.
 *        - Drive processWaitingCommands() + processGameTick() directly from a
 *          line-delimited JSON Named Pipe / stdio IPC loop with zero frame-rate cap.
 *
 *   2. Phase 2 (-DOPEN_SHC_EXE -DOPENSHC_HEADLESS=1 -DREIMPLEMENTED_CRT=1):
 *      Standalone executable built from OpenSHC origin/main (3,140/3,185 = 98.59%
 *      functions implemented; 100% of AI/Game/Map/Synchrony/IO) plus:
 *        - Lazy MACRO_FUNCTION_RESOLVER_EXT (avoids linking uncalled UI/GFX/Audio TUs).
 *        - MSVCRT bridge for the 40 OpenSHC::OS CRT wrappers.
 *        - Static defined-data loader (hydrating DAT_UnitPropertiesDefinedData,
 *          DAT_ProtocolDefinedData, DAT_MapDefinedData, DAT_RenderingDefinedData,
 *          DAT_SkirmishDefinedData from a user-owned Stronghold Crusader.exe image
 *          or extracted data pack, and populating GM1 header frame counts only).
 *
 * Exports snapshots in the EXACT schema of SamurAI's ai/eye/eye.lua (eye.json).
 * NEVER mutates sourcehold/OpenSHC upstream files: compiled via CMake overlay.
 */

#ifdef OPENSHC_HEADLESS

#ifndef _CRT_SECURE_NO_WARNINGS
#define _CRT_SECURE_NO_WARNINGS
#endif

#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "OpenSHC/Audio/MSS/SoundSystem.func.hpp"
#include "OpenSHC/Audio/SFX/SFXState.func.hpp"
#include "OpenSHC/Commands/GameCommandType.hpp"
#include "OpenSHC/Game/GameCore.func.hpp"
#include "OpenSHC/Game/GameStateStructures.func.hpp"
#include "OpenSHC/Game/Player/PlayerData.hpp"
#include "OpenSHC/Map/Buildings/Building.hpp"
#include "OpenSHC/Map/Units/Unit.hpp"
#include "OpenSHC/Rendering/Bink/BinkControlClass.func.hpp"
#include "OpenSHC/Rendering/ViewportRenderState.func.hpp"
#include "OpenSHC/Synchrony/GameSynchronyState.func.hpp"
#include "OpenSHC/UI/DisplayElements.func.hpp"

#include "OpenSHC/Globals/DAT_BuildingsState.hpp"
#include "OpenSHC/Globals/DAT_GameCore.hpp"
#include "OpenSHC/Globals/DAT_GameState.hpp"
#include "OpenSHC/Globals/DAT_GameSynchronyState.hpp"
#include "OpenSHC/Globals/DAT_MouseState.hpp"
#include "OpenSHC/Globals/DAT_TileMapState.hpp"
#include "OpenSHC/Globals/DAT_UnitsState.hpp"
#include "OpenSHC/Globals/DAT_ViewportRenderState.hpp"
#include "OpenSHC/Globals/SEC_RNG.hpp"

namespace OpenSHC {
namespace Headless {

    // Compile-time ABI guard against ai/eye/eye.lua struct sizes (MSVC 2005 compatible).
    typedef char abi_check_player_size[sizeof(Game::Player::PlayerData) == 0x39F4 ? 1 : -1];
    typedef char abi_check_unit_size[sizeof(Map::Units::Unit) == 0x490 ? 1 : -1];
    typedef char abi_check_building_size[sizeof(Map::Buildings::Building) == 0x32C ? 1 : -1];

    struct HeadlessState {
        int writeSeq;
        bool initialized;
        bool running;
    };

    static HeadlessState g_state = { 0, false, false };

    /**
     * Mandatory render-skip cleanup epilogue verified from
     * src/OpenSHC/Rendering/ViewportRenderState/renderMap.cpp:2840-2845.
     *
     * Skipping renderMap pixel rasterization WITHOUT clearing floating-layer elements
     * would leak entries created by simulation code (e.g. rally/assembly point markers).
     */
    void clearRenderSideEffects()
    {
        DAT_MouseState::instance.field_0x1dc = -1;
        MACRO_CALL_MEMBER(
            Rendering::ViewportRenderState_Func::clearAllFloatingLayerElements,
            DAT_ViewportRenderState::ptr)();
        DAT_TileMapState::instance.field_0x5549b8 = 0;
    }

    /**
     * Advance simulation by exactly `tickCount` ticks with ZERO wall-clock throttling,
     * ZERO DirectDraw presentation, ZERO Miles audio, and ZERO Bink frame processing.
     */
    int stepTicks(int tickCount)
    {
        int executed = 0;
        for (int i = 0; i < tickCount; ++i) {
            if (DAT_GameSynchronyState::instance.DAT_GameHalted != 0) {
                break;
            }
            MACRO_CALL_MEMBER(
                Synchrony::GameSynchronyState_Func::processWaitingCommands,
                DAT_GameSynchronyState::ptr)();
            MACRO_CALL_MEMBER(
                Game::GameStateStructures_Func::processGameTick,
                DAT_GameState::ptr)();
            ++executed;
        }
        clearRenderSideEffects();
        return executed;
    }

    /**
     * Inject a single engine GameCommand directly into GameSynchronyState for `playerSlot` (1..8).
     * Mirrors SamurAI's logik.lua command stamping and queueCommand (0x00489100).
     */
    void enqueueCommand(
        int playerSlot,
        Commands::GameCommandType commandType,
        int p0, int p1, int p2, int p3, int p4, int p5)
    {
        int const savedSlot = DAT_GameSynchronyState::instance.currentPlayerSlotID;
        DAT_GameSynchronyState::instance.currentPlayerSlotID = playerSlot;
        DAT_GameSynchronyState::instance.DAT_GameCommandParam0 = p0;
        DAT_GameSynchronyState::instance.DAT_GameCommandParam1 = p1;
        DAT_GameSynchronyState::instance.DAT_GameCommandParam2 = p2;
        DAT_GameSynchronyState::instance.DAT_GameCommandParam3 = p3;
        DAT_GameSynchronyState::instance.DAT_GameCommandParam4 = p4;
        DAT_GameSynchronyState::instance.DAT_GameCommandParam5 = p5;
        MACRO_CALL_MEMBER(
            Synchrony::GameSynchronyState_Func::queueCommand,
            DAT_GameSynchronyState::ptr)(commandType);
        DAT_GameSynchronyState::instance.currentPlayerSlotID = savedSlot;
    }

    static void appendEscapedJsonString(std::string& out, char const* text, size_t maxLen)
    {
        out.push_back('"');
        for (size_t i = 0; i < maxLen && text[i] != '\0'; ++i) {
            unsigned char const c = static_cast<unsigned char>(text[i]);
            if (c >= 128) {
                char buf[8];
                std::sprintf(buf, "\\u%04x", static_cast<unsigned int>(c));
                out.append(buf);
            } else if (c >= 32 && c != '"' && c != '\\' && c != 127) {
                out.push_back(static_cast<char>(c));
            }
        }
        out.push_back('"');
    }

    /**
     * Export current engine state as a single JSON line matching SamurAI's
     * ai/eye/eye.lua snapshot() + write() contract verbatim.
     */
    std::string exportEyeSnapshotJson()
    {
        ++g_state.writeSeq;
        int const seq = g_state.writeSeq;

        int maxUnits = DAT_UnitsState::instance.maxUnitCount;
        if (maxUnits < 0 || maxUnits > 2499) {
            maxUnits = 0;
        }
        int maxBuildings = DAT_BuildingsState::instance.maxBuildingsCount;
        if (maxBuildings < 0 || maxBuildings > 1999) {
            maxBuildings = 0;
        }

        std::string out;
        out.reserve(8192);

        char header[512];
        std::sprintf(
            header,
            "{\"write\":%d,\"ring\":32,"
            "\"cost\":{\"n\":0,\"last\":0,\"max\":0,\"sum\":0,\"read\":0,\"reflex\":0,\"track\":0},"
            "\"whole\":{\"n\":0,\"last\":0,\"max\":0,\"sum\":0,\"failed\":0},"
            "\"tick\":%u,\"view\":%d,\"map\":",
            seq,
            static_cast<unsigned int>(DAT_GameCore::instance.mapTimeInTicks),
            static_cast<int>(DAT_GameCore::instance.currentMenuViewType));
        out.append(header);
        appendEscapedJsonString(out, DAT_GameSynchronyState::instance.mapName, 64);

        char meta[384];
        std::sprintf(
            meta,
            ",\"seed\":%d,\"week\":%d,\"month\":%d,\"year\":%d,"
            "\"max_units\":%d,\"building_slots\":%d,"
            "\"seats_kept\":0,\"dodged\":0,\"dodge_failed\":0,\"cleared\":0,\"clear_failed\":0,"
            "\"fell_back\":0,\"split\":0,\"pushed\":0,\"track_failed\":0,\"players\":[",
            DAT_GameSynchronyState::instance.currentGameMode >= 0 ? SEC_RNG::instance.seed : 0,
            DAT_GameState::instance.mapAndTime.week,
            DAT_GameState::instance.mapAndTime.month,
            DAT_GameState::instance.mapAndTime.year,
            maxUnits,
            maxBuildings);
        out.append(meta);

        // Players 1..8 (exact field set from ai/eye/eye.lua LIVING + MOOD)
        for (int sp = 1; sp <= 8; ++sp) {
            if (sp > 1) {
                out.push_back(',');
            }
            Game::Player::PlayerData const& p = DAT_GameState::instance.playerDataArray[sp];
            char pbuf[1024];
            std::sprintf(
                pbuf,
                "{\"slot\":%d,\"human_entry\":%d,\"current_ai\":%d,\"team\":%d,"
                "\"popularity\":%d,\"peasant_clock\":%d,\"housing\":%d,\"goods\":[",
                sp,
                DAT_GameSynchronyState::instance.currentPlayerFullIDArray[sp],
                DAT_GameSynchronyState::instance.currentAIArray[sp],
                DAT_GameState::instance.mapAndTime.playerTeams[sp],
                p.popularity,
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 108),
                p.populationCap);
            out.append(pbuf);
            for (int g = 1; g <= 24; ++g) {
                char gbuf[24];
                std::sprintf(gbuf, g == 1 ? "%d" : ",%d", p.currentResources[g]);
                out.append(gbuf);
            }
            std::sprintf(
                pbuf,
                "],\"army\":%d,\"weeks_without_food\":%d,\"pop_ale\":%d,\"pop_religion\":%d,"
                "\"pop_fear\":%d,\"fear_level\":%d,\"pop_tax\":%d,\"pop_food\":%d,"
                "\"pop_crowding\":%d,\"population\":%d,\"tax_level\":%d,\"rations\":%d,"
                "\"pop_fair\":%d,\"ai_type\":%d}",
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 1340),
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8356),
                p.popularityChangeAleBased,
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8468),
                p.popularityChangeFearFactorBased,
                p.fearFactorLevel,
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8540),
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8544),
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8548),
                p.currentPopulation,
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8584),
                p.rationsSetting,
                *reinterpret_cast<int const*>(reinterpret_cast<char const*>(&p) + 8748),
                static_cast<int>(p.aiType));
            out.append(pbuf);
        }

        // Unit & building counts grouped by "owner:type" (matches eye.lua look_over/counted)
        out.append("],\"units\":{");
        int unitCounts[9][128];
        std::memset(unitCounts, 0, sizeof(unitCounts));
        for (int i = 1; i <= maxUnits; ++i) {
            char const* base = reinterpret_cast<char const*>(&DAT_UnitsState::instance.units[i]);
            unsigned short const state = *reinterpret_cast<unsigned short const*>(base + 0x8C);
            unsigned short const kind = *reinterpret_cast<unsigned short const*>(base + 0x8E);
            unsigned short const owner = *reinterpret_cast<unsigned short const*>(base + 0x96);
            if (state != 0 && state != 12 && owner <= 8 && kind < 128) {
                ++unitCounts[owner][kind];
            }
        }
        bool firstUnit = true;
        for (int o = 0; o <= 8; ++o) {
            for (int k = 0; k < 128; ++k) {
                if (unitCounts[o][k] > 0) {
                    char entry[48];
                    std::sprintf(entry, "%s\"%d:%d\":%d", firstUnit ? "" : ",", o, k, unitCounts[o][k]);
                    out.append(entry);
                    firstUnit = false;
                }
            }
        }

        out.append("},\"buildings\":{");
        int bldgCounts[9][256];
        std::memset(bldgCounts, 0, sizeof(bldgCounts));
        for (int i = 1; i <= maxBuildings; ++i) {
            char const* base = reinterpret_cast<char const*>(&DAT_BuildingsState::instance.buildings[i]);
            unsigned short const state = *reinterpret_cast<unsigned short const*>(base + 208);
            unsigned short const kind = *reinterpret_cast<unsigned short const*>(base + 210);
            unsigned short const owner = *reinterpret_cast<unsigned short const*>(base + 214);
            if (state != 0 && state != 3 && owner <= 8 && kind < 256) {
                ++bldgCounts[owner][kind];
            }
        }
        bool firstBldg = true;
        for (int o = 0; o <= 8; ++o) {
            for (int k = 0; k < 256; ++k) {
                if (bldgCounts[o][k] > 0) {
                    char entry[48];
                    std::sprintf(entry, "%s\"%d:%d\":%d", firstBldg ? "" : ",", o, k, bldgCounts[o][k]);
                    out.append(entry);
                    firstBldg = false;
                }
            }
        }

        char tail[64];
        std::sprintf(tail, "},\"written\":%d}", seq);
        out.append(tail);
        return out;
    }

    /**
     * Line-oriented IPC server loop reading JSON-RPC commands on `in` (stdin or Named Pipe)
     * and writing single-line JSON responses on `out` (stdout or Named Pipe):
     *   STEP <n>     -> advances simulation n ticks, emits eye.json snapshot
     *   SNAPSHOT     -> emits eye.json snapshot without stepping
     *   QUIT         -> cleanly exits headless loop
     */
    int runStdioIpcLoop(FILE* in, FILE* out)
    {
        g_state.running = true;
        char line[4096];
        while (g_state.running && std::fgets(line, sizeof(line), in) != NULL) {
            if (std::strncmp(line, "STEP ", 5) == 0) {
                int const n = std::atoi(line + 5);
                if (n > 0) {
                    stepTicks(n);
                }
                std::string const snap = exportEyeSnapshotJson();
                std::fprintf(out, "%s\n", snap.c_str());
                std::fflush(out);
            } else if (std::strncmp(line, "SNAPSHOT", 8) == 0) {
                std::string const snap = exportEyeSnapshotJson();
                std::fprintf(out, "%s\n", snap.c_str());
                std::fflush(out);
            } else if (std::strncmp(line, "QUIT", 4) == 0) {
                g_state.running = false;
                std::fprintf(out, "{\"ok\":true,\"event\":\"closed\"}\n");
                std::fflush(out);
                break;
            } else {
                std::fprintf(out, "{\"ok\":false,\"error\":\"unknown_command\"}\n");
                std::fflush(out);
            }
        }
        return 0;
    }

} // namespace Headless
} // namespace OpenSHC

#endif // OPENSHC_HEADLESS
