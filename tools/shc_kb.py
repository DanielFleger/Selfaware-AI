#!/usr/bin/env python3
"""Fast, offline-capable Stronghold Crusader Knowledge Base CLI (OpenSHC + Wiki + UCP3).

Queries the OpenSHC-verified corpus (`docs/shc_corpus/`), `openshc-facts.v1.json`,
`shc-lexicon`, UCP3 Calendar modules, scraped community wiki articles, and live
`OpenSHC/src/OpenSHC` C++ source files in <200ms using Python stdlib only.

Usage:
    uv run python tools/shc_kb.py search <query>
    uv run python tools/shc_kb.py unit <name_or_id>
    uv run python tools/shc_kb.py building <name_or_id>
    uv run python tools/shc_kb.py mechanic <topic>
    uv run python tools/shc_kb.py openshc <symbol_or_regex>
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS_DIR = REPO_ROOT / "docs" / "shc_corpus"
DEFAULT_UCP_ROOT = REPO_ROOT.parent
DEFAULT_OPENSHC_DIR = DEFAULT_UCP_ROOT / "OpenSHC" / "src" / "OpenSHC"

UNIT_ALIASES: dict[str, int] = {
    "tunneler": 5,
    "tunneller": 5,
    "archer": 22,
    "euro archer": 22,
    "european archer": 22,
    "bowman": 22,
    "xbow": 23,
    "crossbow": 23,
    "crossbowman": 23,
    "crossbowmen": 23,
    "spear": 24,
    "spearman": 24,
    "spearmen": 24,
    "pike": 25,
    "pikeman": 25,
    "pikemen": 25,
    "mace": 26,
    "maceman": 26,
    "macemen": 26,
    "sword": 27,
    "swordsman": 27,
    "swordsmen": 27,
    "euro swordsman": 27,
    "european swordsman": 27,
    "knight": 28,
    "knights": 28,
    "ladder": 29,
    "ladderman": 29,
    "laddermen": 29,
    "engineer": 30,
    "engineers": 30,
    "eng": 30,
    "monk": 37,
    "fighting monk": 37,
    "catapult": 39,
    "cat": 39,
    "trebuchet": 40,
    "treb": 40,
    "mangonel": 41,
    "lord": 55,
    "king": 55,
    "siege tower": 58,
    "ram": 59,
    "battering ram": 59,
    "shield": 60,
    "portable shield": 60,
    "ballista": 61,
    "tower ballista": 61,
    "dog": 67,
    "war dog": 67,
    "arab archer": 70,
    "arabian archer": 70,
    "arabian bowman": 70,
    "arab bow": 70,
    "slave": 71,
    "slaves": 71,
    "slinger": 72,
    "slingers": 72,
    "assassin": 73,
    "assassins": 73,
    "horse archer": 74,
    "ha": 74,
    "arab horse archer": 74,
    "arabian horse archer": 74,
    "arab swordsman": 75,
    "arabian swordsman": 75,
    "arab sword": 75,
    "fire thrower": 76,
    "firethrower": 76,
    "grenadier": 76,
    "fire ballista": 77,
    "fireballista": 77,
    "fbal": 77,
}

BUILDING_ALIASES: dict[str, int] = {
    "hovel": 1,
    "house": 1,
    "woodcutter": 3,
    "woodcutter hut": 3,
    "ox": 4,
    "ox tether": 4,
    "iron": 5,
    "iron mine": 5,
    "mine": 5,
    "pitch": 6,
    "pitch rig": 6,
    "hunter": 7,
    "hunters hut": 7,
    "hunters post": 7,
    "merc": 8,
    "mercenary post": 8,
    "barracks": 9,
    "stockpile": 10,
    "armory": 11,
    "armoury": 11,
    "fletcher": 12,
    "blacksmith": 13,
    "poleturner": 14,
    "armourer": 15,
    "armorer": 15,
    "tanner": 16,
    "bakery": 17,
    "brewery": 18,
    "granary": 19,
    "quarry": 20,
    "inn": 22,
    "apothecary": 23,
    "healer": 23,
    "engineers guild": 24,
    "engineer guild": 24,
    "tunnelers guild": 25,
    "tunneler guild": 25,
    "market": 26,
    "marketplace": 26,
    "well": 27,
    "oil": 28,
    "oil smelter": 28,
    "wheat": 30,
    "wheat farm": 30,
    "hop": 31,
    "hops": 31,
    "hop farm": 31,
    "hops farm": 31,
    "apple": 32,
    "apple farm": 32,
    "apple orchard": 32,
    "orchard": 32,
    "dairy": 33,
    "dairy farm": 33,
    "mill": 34,
    "stables": 35,
    "stable": 35,
    "chapel": 36,
    "church": 37,
    "cathedral": 38,
    "keep": 41,
    "stone keep": 41,
    "large gatehouse": 45,
    "small gatehouse": 46,
    "gatehouse": 45,
    "drawbridge": 49,
    "gallows": 62,
    "stocks": 63,
    "maypole": 65,
    "garden": 66,
    "killing pit": 67,
    "pit": 67,
    "pitch ditch": 68,
    "water pot": 70,
    "lookout tower": 74,
    "tower 1": 74,
    "perimeter turret": 75,
    "perimeter tower": 75,
    "tower 2": 75,
    "defense turret": 76,
    "defense tower": 76,
    "tower 3": 76,
    "square tower": 77,
    "tower 4": 77,
    "round tower": 78,
    "tower 5": 78,
    "dog cage": 99,
    "dogs": 99,
    "caged war dogs": 99,
}

MECHANIC_ALIASES: dict[str, str] = {
    "fear": "fear",
    "fear factor": "fear",
    "good": "fear",
    "bad": "fear",
    "good things": "fear",
    "bad things": "fear",
    "productivity": "fear",
    "tax": "tax",
    "taxes": "tax",
    "taxation": "tax",
    "bribe": "tax",
    "food": "food",
    "rations": "food",
    "ration": "food",
    "variety": "food",
    "granary": "food",
    "ale": "ale",
    "beer": "ale",
    "inn": "ale",
    "inns": "ale",
    "religion": "religion",
    "church": "religion",
    "cathedral": "religion",
    "priest": "religion",
    "blessing": "religion",
    "popularity": "popularity",
    "crowding": "popularity",
    "peasant": "popularity",
    "spawn": "popularity",
    "mill": "mill",
    "miller": "mill",
    "flour": "mill",
    "bread": "mill",
    "bakery": "mill",
    "quarry": "quarry",
    "ox": "quarry",
    "stone": "quarry",
    "market": "market",
    "trade": "market",
    "buy": "market",
    "sell": "market",
    "siege": "siege",
    "ammo": "siege",
    "catapult": "siege",
    "trebuchet": "siege",
    "ballista": "siege",
    "mangonel": "siege",
    "height": "height",
    "elevation": "height",
    "scatter": "height",
    "range": "height",
    "projectile": "height",
    "arrow": "height",
    "brazier": "height",
    "moat": "moat",
    "moats": "moat",
    "dig": "moat",
    "tunneler": "tunneler",
    "tunneller": "tunneler",
    "tunnel": "tunneler",
    "assassin": "assassin",
    "assassins": "assassin",
    "stealth": "assassin",
    "climb": "assassin",
    "ladderman": "ladderman",
    "ladder": "ladderman",
    "ladders": "ladderman",
    "fire": "fire",
    "pitch": "fire",
    "well": "fire",
    "firefighter": "fire",
    "burn": "fire",
    "keep": "keep",
    "drip": "keep",
    "start": "keep",
    "lord": "keep",
    "scoring": "scoring",
    "score": "scoring",
    "kill": "scoring",
    "killmatrix": "scoring",
    "power": "scoring",
}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _format_wsipg(vec: list[int] | None) -> str:
    if not vec:
        return "none"
    labels = ("wood", "stone", "iron", "pitch", "gold")
    parts = [f"{v} {lbl}" for v, lbl in zip(vec, labels, strict=False) if v]
    return ", ".join(parts) if parts else "free (0)"


def _match_wiki_articles(
    wiki_data: dict[str, Any], needles: list[str], limit: int = 2
) -> list[dict]:
    articles = wiki_data.get("articles", [])
    scored: list[tuple[int, dict[str, Any]]] = []
    norm_needles = [_norm(n) for n in needles if n]
    for art in articles:
        tn = _norm(art.get("title", ""))
        score = 0
        for nd in norm_needles:
            if not nd:
                continue
            if tn == nd or tn.startswith(nd + " "):
                score = max(score, 100)
            elif nd in tn:
                score = max(score, 70)
        if score > 0:
            if art.get("source") == "stronghold_fandom":
                score += 5
            scored.append((score, art))
    scored.sort(key=lambda item: (-item[0], len(item[1].get("title", ""))))
    return [a for _, a in scored[:limit]]


def _token_score(tokens: list[str], phrase: str, title: str, body: str, boost: int = 0) -> int:
    tl = title.lower()
    bl = body.lower()
    score = 0
    if phrase == tl:
        score += 120
    elif phrase in tl:
        score += 75
    elif phrase in bl:
        score += 35

    title_hits = sum(1 for t in tokens if t in tl)
    body_hits = sum(1 for t in tokens if t in bl)
    all_hits = sum(1 for t in tokens if t in tl or t in bl)
    if all_hits == 0:
        return 0
    score += title_hits * 22 + body_hits * 6
    if len(tokens) > 1 and all_hits == len(tokens):
        score += 30
    return score + boost


def _extract_snippet(text: str, tokens: list[str], max_len: int = 200) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= max_len:
        return clean
    low = clean.lower()
    pos = -1
    for t in tokens:
        idx = low.find(t)
        if idx != -1:
            pos = idx
            break
    if pos == -1 or pos < 40:
        return clean[:max_len].rstrip() + "..."
    start = max(0, pos - 40)
    snippet = clean[start : start + max_len].strip()
    return ("..." if start > 0 else "") + snippet + "..."


def cmd_search(
    query: str,
    corpus_dir: Path,
    limit: int = 12,
    as_json: bool = False,
) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    phrase = query.strip().lower()
    tokens = [t for t in re.split(r"[^a-z0-9_]+", phrase) if len(t) >= 2]
    if not tokens:
        tokens = [phrase] if phrase else []
    if not tokens:
        print("Error: empty search query.", file=sys.stderr)
        return 1

    results: list[dict[str, Any]] = []

    # 1. Curated C++-verified mechanics (highest authority over community wikis)
    for key, m in (idx.get("mechanics") or {}).items():
        body = " ".join(
            [m.get("summary", "")]
            + m.get("formulas", [])
            + m.get("wiki_corrections", [])
            + m.get("openshc_files", [])
        )
        mtitle = m.get("title", "")
        sc = _token_score(tokens, phrase, f"{key} {mtitle}", body, boost=55)
        if MECHANIC_ALIASES.get(_norm(phrase)) == key:
            sc += 50
        if sc > 0:
            prov = m["openshc_files"][0] if m.get("openshc_files") else "docs/shc_corpus"
            results.append(
                {
                    "score": sc,
                    "source": "mechanic",
                    "title": f"{key}: {m.get('title', '')}",
                    "provenance": f"OpenSHC/src/OpenSHC/{prov}",
                    "snippet": _extract_snippet(body, tokens),
                }
            )

    # 2. Units & Buildings
    for u in (idx.get("units") or {}).values():
        title = f"{u['name']} ({u['code_name']}={u['id']})"
        body = f"{u.get('role', '')} {' '.join(u.get('strong_vs', []))} {' '.join(u.get('weak_vs', []))} {u.get('update_file', '')}"
        sc = _token_score(tokens, phrase, title, body, boost=20)
        if sc > 0:
            v = u.get("vanilla", {})
            a = u.get("ascension", {})
            results.append(
                {
                    "score": sc,
                    "source": "unit",
                    "title": title,
                    "provenance": f"OpenSHC/src/OpenSHC/{u['update_file']}"
                    if u.get("update_file")
                    else "openshc_index.json#units",
                    "snippet": (
                        f"V: {v.get('gold_cost')}g HP={v.get('hp')} rng={v.get('range')} | "
                        f"A: {a.get('gold_cost')}g HP={a.get('hp')} rng={a.get('range')} | "
                        f"{u.get('role', '')[:110]}"
                    ),
                }
            )

    for b in (idx.get("buildings") or {}).values():
        title = f"{b['name']} ({b['code_name']}={b['id']})"
        body = f"{b.get('note', '')} {b.get('menu_mapper', '')} {' '.join(b.get('workers', []))} {b.get('update_file', '')}"
        sc = _token_score(tokens, phrase, title, body, boost=18)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": "building",
                    "title": title,
                    "provenance": f"OpenSHC/src/OpenSHC/{b['update_file']}"
                    if b.get("update_file")
                    else "openshc_index.json#buildings",
                    "snippet": (
                        f"size={b.get('size_tiles')} h={b.get('height')} emp={b.get('employees')} | "
                        f"V: {_format_wsipg(b.get('vanilla', {}).get('cost_wsipg'))} | "
                        f"A: {_format_wsipg(b.get('ascension', {}).get('cost_wsipg'))}"
                    ),
                }
            )

    # 3. OpenSHC C++ symbols
    for sym in idx.get("openshc_symbols") or []:
        title = f"{sym['symbol']} ({sym.get('address', '')})"
        body = f"{sym['file']} {' '.join(sym.get('topics', []))}"
        sc = _token_score(tokens, phrase, title, body, boost=16)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": "openshc_cpp",
                    "title": sym["symbol"],
                    "provenance": f"OpenSHC/src/OpenSHC/{sym['file']}:{sym['line']}"
                    + (f" ({sym['address']})" if sym.get("address") else ""),
                    "snippet": f"kind={sym['kind']} topics={','.join(sym.get('topics', []))}",
                }
            )

    # 4. Addresses & PlayerData offsets from openshc-facts.v1.json
    for group_name, mapping in (
        ("address", idx.get("addresses_shc_3bb0a8c1") or {}),
        ("player_offset", idx.get("player_data_offsets") or {}),
    ):
        for k, val in mapping.items():
            sc = _token_score(tokens, phrase, k, f"{group_name} {k} {hex(val)}", boost=14)
            if sc > 0:
                results.append(
                    {
                        "score": sc,
                        "source": "openshc_facts",
                        "title": f"{k} = {val} ({hex(val)})",
                        "provenance": "OpenSHC-Tools-AI/canonical/openshc-facts.v1.json",
                        "snippet": f"{group_name} in pinned SHC 1.41 HD binary (3BB0A8C1)",
                    }
                )

    # 5. UCP3 Calendar modules
    for mod in idx.get("ucp3_modules") or []:
        title = f"{mod['name']} v{mod['version']} ({mod['display_name']})"
        body = f"{mod.get('author', '')} {mod.get('description', '')}"
        sc = _token_score(tokens, phrase, title, body, boost=15)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": "ucp3_module",
                    "title": title,
                    "provenance": mod.get("archive", ""),
                    "snippet": _extract_snippet(mod.get("description", ""), tokens),
                }
            )

    # 6. Corpus markdown cheat sheets
    for md in sorted(corpus_dir.glob("*.md")):
        txt = md.read_text(encoding="utf-8", errors="ignore")
        lines = txt.splitlines()
        heading = lines[0].lstrip("# ").strip() if lines else md.name
        sc = _token_score(tokens, phrase, f"{md.name} {heading}", txt, boost=18)
        if sc > 0:
            # Find best matching line number
            best_ln = 1
            for i, ln in enumerate(lines, 1):
                if any(t in ln.lower() for t in tokens):
                    best_ln = i
                    break
            results.append(
                {
                    "score": sc,
                    "source": "corpus_doc",
                    "title": heading,
                    "provenance": f"docs/shc_corpus/{md.name}:{best_ln}",
                    "snippet": _extract_snippet(lines[best_ln - 1] if lines else txt, tokens),
                }
            )

    # 7. Local docs (UCP-Wiki, UCP2-wiki, sourcehold-wiki, shc-lexicon)
    for doc in idx.get("local_docs") or []:
        body = f"{' '.join(doc.get('headings', []))} {doc.get('summary', '')} {doc.get('path', '')}"
        sc = _token_score(tokens, phrase, doc.get("title", ""), body, boost=8)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": doc.get("source", "local_doc"),
                    "title": doc.get("title", ""),
                    "provenance": doc.get("path", ""),
                    "snippet": _extract_snippet(body, tokens),
                }
            )

    # 8. Scraped community Wiki articles
    for art in wiki.get("articles") or []:
        body = f"{art.get('summary', '')} {art.get('text', '')}"
        sc = _token_score(tokens, phrase, art.get("title", ""), body, boost=4)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": art.get("source", "wiki"),
                    "title": art.get("title", ""),
                    "provenance": art.get("url", ""),
                    "snippet": _extract_snippet(art.get("text", ""), tokens),
                }
            )

    results.sort(key=lambda r: (-r["score"], r["source"], r["title"]))
    top = results[:limit]

    if as_json:
        print(json.dumps({"query": query, "total_matches": len(results), "results": top}, indent=2))
        return 0

    if not top:
        print(f"No matches found for {query!r}.")
        return 0

    print(f"Search {query!r}: showing {len(top)} of {len(results)} ranked hits")
    print("-" * 80)
    for i, r in enumerate(top, 1):
        print(f"{i:>2}. [{r['source']}] {r['title']}  (score={r['score']})")
        print(f"    ref: {r['provenance']}")
        if r["snippet"]:
            print(f"    {r['snippet']}")
    return 0


def _resolve_unit(units: dict[str, dict[str, Any]], query: str) -> dict[str, Any] | None:
    q = query.strip()
    if q.isdigit() and q in units:
        return units[q]
    qn = _norm(q)
    if qn in UNIT_ALIASES and str(UNIT_ALIASES[qn]) in units:
        return units[str(UNIT_ALIASES[qn])]
    for u in units.values():
        if _norm(u["code_name"]) == qn or _norm(u["name"]) == qn:
            return u
    # Substring fallback
    candidates = [
        u for u in units.values() if qn in _norm(u["name"]) or qn in _norm(u["code_name"])
    ]
    if candidates:
        candidates.sort(key=lambda x: len(x["name"]))
        return candidates[0]
    return None


def cmd_unit(query: str, corpus_dir: Path, as_json: bool = False) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    units = idx.get("units") or {}
    if query.strip().lower() == "list":
        rows = sorted(units.values(), key=lambda x: x["id"])
        if as_json:
            print(
                json.dumps(
                    [{"id": u["id"], "code_name": u["code_name"], "name": u["name"]} for u in rows],
                    indent=2,
                )
            )
            return 0
        for u in rows:
            print(f"  {u['id']:>2}  {u['code_name']:<20}  {u['name']}")
        return 0

    u = _resolve_unit(units, query)
    if not u:
        print(
            f"Unit not found: {query!r}. Try `unit list` to see all indexed units.", file=sys.stderr
        )
        return 1

    needles = [u["name"], u["name"].replace("European ", "").replace("Arabian ", "")]
    if u["id"] == 70:
        needles.append("Arabian bowman")
    wiki_hits = _match_wiki_articles(wiki, needles, limit=2)

    if as_json:
        print(
            json.dumps(
                {
                    "unit": u,
                    "wiki_refs": [
                        {"title": a["title"], "url": a["url"], "summary": a["summary"]}
                        for a in wiki_hits
                    ],
                },
                indent=2,
            )
        )
        return 0

    v = u["vanilla"]
    a = u["ascension"]
    print(f"=== UNIT: {u['name']} ({u['code_name']} = {u['id']}) ===")
    print(f"Recruit at : {u.get('recruit_at') or 'N/A'}")
    if u.get("weapons_required"):
        print(f"Weapons    : {', '.join(u['weapons_required'])}")
    if u.get("crew_engineers"):
        print(f"Crew       : {u['crew_engineers']} Engineers")
    if u.get("update_file"):
        print(f"OpenSHC C++: OpenSHC/src/OpenSHC/{u['update_file']}")
    print()
    print(f"{'Stat':<22} | {'Vanilla 1.41':<24} | {'Ascension 1.2.0':<24}")
    print("-" * 76)
    v_cost = (
        _format_wsipg(v.get("siege_cost_wsipg"))
        if v.get("siege_cost_wsipg")
        else f"{v.get('gold_cost')} gold"
    )
    a_cost = (
        _format_wsipg(a.get("siege_cost_wsipg"))
        if a.get("siege_cost_wsipg")
        else f"{a.get('gold_cost')} gold"
    )
    rows = [
        ("Cost", v_cost, a_cost),
        ("Base HP", str(v.get("hp")), str(a.get("hp"))),
        ("Arrow Dmg Taken", str(v.get("arrow_dmg_taken")), str(a.get("arrow_dmg_taken"))),
        ("Bolt Dmg Taken", str(v.get("bolt_dmg_taken")), str(a.get("bolt_dmg_taken"))),
        ("Stone Dmg Taken", str(v.get("stone_dmg_taken")), str(a.get("stone_dmg_taken"))),
        ("Range (tiles)", str(v.get("range")), str(a.get("range"))),
        ("Speed Level (low=fast)", str(v.get("speed_level")), str(a.get("speed_level"))),
        ("Shot Cycle (ticks)", str(v.get("shot_cycle_ticks")), str(v.get("shot_cycle_ticks"))),
        (
            "Bldg/Fort/Wall Dmg",
            f"{v.get('building_dmg')}/{v.get('fortification_dmg')}/{v.get('wall_dmg')}",
            f"{a.get('building_dmg')}/{a.get('fortification_dmg')}/{a.get('wall_dmg')}",
        ),
        ("Military Power", str(v.get("power_value")), str(a.get("power_value"))),
    ]
    for label, vv, av in rows:
        print(f"{label:<22} | {vv:<24} | {av:<24}")

    if v.get("melee_damage"):
        m_str = ", ".join(f"{k}={val}" for k, val in v["melee_damage"].items())
        print(f"\nVanilla Melee Dmg : {m_str}")
    if a.get("base_melee_override") is not None or a.get("melee_vs_lord") is not None:
        print(
            f"Ascension Melee   : base={a.get('base_melee_override')}, vs_lord={a.get('melee_vs_lord')}"
        )
    if u.get("role"):
        print(f"\nRole      : {u['role']}")
    if u.get("strong_vs"):
        print(f"Strong vs : {', '.join(u['strong_vs'])}")
    if u.get("weak_vs"):
        print(f"Weak vs   : {', '.join(u['weak_vs'])}")
    if wiki_hits:
        print("\nWiki Notes (cross-check against OpenSHC stats above!):")
        for art in wiki_hits:
            print(f"  - [{art['title']}] {art['url']}")
            print(f"    {art['summary'][:260]}")
    return 0


def _resolve_building(buildings: dict[str, dict[str, Any]], query: str) -> dict[str, Any] | None:
    q = query.strip()
    if q.isdigit() and q in buildings:
        return buildings[q]
    qn = _norm(q)
    if qn in BUILDING_ALIASES and str(BUILDING_ALIASES[qn]) in buildings:
        return buildings[str(BUILDING_ALIASES[qn])]
    for b in buildings.values():
        if _norm(b["code_name"]) == qn or _norm(b["name"]) == qn:
            return b
    candidates = [
        b for b in buildings.values() if qn in _norm(b["name"]) or qn in _norm(b["code_name"])
    ]
    if candidates:
        candidates.sort(key=lambda x: len(x["name"]))
        return candidates[0]
    return None


def cmd_building(query: str, corpus_dir: Path, as_json: bool = False) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    buildings = idx.get("buildings") or {}
    if query.strip().lower() == "list":
        rows = sorted(buildings.values(), key=lambda x: x["id"])
        if as_json:
            print(
                json.dumps(
                    [{"id": b["id"], "code_name": b["code_name"], "name": b["name"]} for b in rows],
                    indent=2,
                )
            )
            return 0
        for b in rows:
            print(f"  {b['id']:>3}  {b['code_name']:<24}  {b['name']}")
        return 0

    b = _resolve_building(buildings, query)
    if not b:
        print(
            f"Building not found: {query!r}. Try `building list` to see all indexed buildings.",
            file=sys.stderr,
        )
        return 1

    wiki_hits = _match_wiki_articles(wiki, [b["name"], b["name"].replace(" hut", "")], limit=2)

    if as_json:
        print(
            json.dumps(
                {
                    "building": b,
                    "wiki_refs": [
                        {"title": a["title"], "url": a["url"], "summary": a["summary"]}
                        for a in wiki_hits
                    ],
                },
                indent=2,
            )
        )
        return 0

    v = b["vanilla"]
    a = b["ascension"]
    print(f"=== BUILDING: {b['name']} ({b['code_name']} = {b['id']}) ===")
    print(
        f"Footprint  : {b.get('size_tiles')} | Height: {b.get('height')} | AIV ID: {b.get('aiv_id')} | Mapper: {b.get('menu_mapper')}"
    )
    print(f"Employees  : {b.get('employees')} ({', '.join(b.get('workers') or []) or 'none'})")
    if b.get("update_file"):
        print(f"OpenSHC C++: OpenSHC/src/OpenSHC/{b['update_file']}")
    print()
    print(f"{'Stat':<18} | {'Vanilla 1.41':<28} | {'Ascension 1.2.0':<28}")
    print("-" * 80)
    print(
        f"{'Cost':<18} | {_format_wsipg(v.get('cost_wsipg')):<28} | {_format_wsipg(a.get('cost_wsipg')):<28}"
    )
    print(f"{'HP':<18} | {str(v.get('hp')):<28} | {str(a.get('hp')):<28}")
    print(f"{'Housing Provided':<18} | {str(v.get('housing')):<28} | {str(a.get('housing')):<28}")
    if b.get("note"):
        print(f"\nEngine Note: {b['note']}")
    if wiki_hits:
        print("\nWiki Notes (verify against OpenSHC values above!):")
        for art in wiki_hits:
            print(f"  - [{art['title']}] {art['url']}")
            print(f"    {art['summary'][:260]}")
    return 0


def cmd_mechanic(topic: str, corpus_dir: Path, as_json: bool = False) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    mechanics = idx.get("mechanics") or {}

    qn = _norm(topic)
    if qn == "list":
        if as_json:
            print(json.dumps({k: v["title"] for k, v in sorted(mechanics.items())}, indent=2))
            return 0
        print("Available verified mechanic topics:")
        for k, v in sorted(mechanics.items()):
            print(f"  {k:<12} — {v['title']}")
        return 0

    key = MECHANIC_ALIASES.get(qn, qn)
    if key not in mechanics:
        # Substring fallback across keys and titles
        for mk, mv in mechanics.items():
            if qn in mk or qn in _norm(mv["title"]):
                key = mk
                break
    if key not in mechanics:
        print(
            f"Mechanic not found: {topic!r}. Available: {', '.join(sorted(mechanics))}",
            file=sys.stderr,
        )
        return 1

    m = mechanics[key]
    wiki_hits = _match_wiki_articles(wiki, [key, m["title"]], limit=2)

    if as_json:
        print(
            json.dumps(
                {
                    "topic": key,
                    "mechanic": m,
                    "wiki_refs": [
                        {"title": a["title"], "url": a["url"], "summary": a["summary"]}
                        for a in wiki_hits
                    ],
                },
                indent=2,
            )
        )
        return 0

    print(f"=== MECHANIC: {m['title']} ({key}) ===")
    print("\nOpenSHC C++ Ground-Truth Sources:")
    for src in m.get("openshc_files", []):
        print(f"  - OpenSHC/src/OpenSHC/{src}")
    print("\nExact Engine Formulas:")
    for f in m.get("formulas", []):
        print(f"  * {f}")
    print("\nWiki Myths & Corrections:")
    for c in m.get("wiki_corrections", []):
        print(f"  ! {c}")
    print(f"\nSummary: {m.get('summary', '')}")
    if wiki_hits:
        print("\nRelated Community Wiki Pages:")
        for art in wiki_hits:
            print(f"  - [{art['title']}] {art['url']}")
    return 0


def cmd_openshc(
    pattern: str,
    openshc_dir: Path,
    corpus_dir: Path,
    limit: int = 25,
    as_json: bool = False,
) -> int:
    try:
        rx = re.compile(pattern, re.I)
    except re.error as exc:
        print(f"Invalid regex {pattern!r}: {exc}", file=sys.stderr)
        return 1

    hits: list[dict[str, Any]] = []
    mode = "index_fallback"

    if openshc_dir.is_dir():
        rg_bin = shutil.which("rg")
        git_bin = shutil.which("git")
        git_root = openshc_dir.parent.parent
        use_git_grep = (
            not rg_bin
            and git_bin is not None
            and (git_root / ".git").exists()
            and openshc_dir.is_relative_to(git_root)
        )
        if rg_bin:
            mode = "ripgrep"
            proc = subprocess.run(
                [
                    rg_bin,
                    "--no-heading",
                    "--line-number",
                    "--ignore-case",
                    "--max-count",
                    "5",
                    "-g",
                    "*.cpp",
                    "-g",
                    "*.hpp",
                    pattern,
                    str(openshc_dir),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            for raw_line in proc.stdout.splitlines():
                # Windows paths contain drive letter colon (S:\...), split after openshc_dir prefix
                rel_raw = raw_line
                prefix = str(openshc_dir)
                if rel_raw.lower().startswith(prefix.lower()):
                    rel_raw = rel_raw[len(prefix) :].lstrip("\\/")
                parts = rel_raw.split(":", 2)
                if len(parts) < 3:
                    continue
                rel_file = parts[0].replace("\\", "/")
                try:
                    ln_no = int(parts[1])
                except ValueError:
                    continue
                hits.append(
                    {
                        "file": f"OpenSHC/src/OpenSHC/{rel_file}",
                        "abs_path": str((openshc_dir / rel_file).resolve()),
                        "line": ln_no,
                        "text": parts[2].strip()[:140],
                    }
                )
                if len(hits) >= limit:
                    break
        elif use_git_grep and git_bin is not None:
            mode = "git_grep"
            rel_sub = str(openshc_dir.relative_to(git_root)).replace("\\", "/")
            proc = subprocess.run(
                [
                    git_bin,
                    "-C",
                    str(git_root),
                    "grep",
                    "-n",
                    "-i",
                    "-E",
                    pattern,
                    "--",
                    f"{rel_sub}/*.cpp",
                    f"{rel_sub}/*.hpp",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            sub_prefix = rel_sub.rstrip("/") + "/"
            for raw_line in proc.stdout.splitlines():
                parts = raw_line.split(":", 2)
                if len(parts) < 3:
                    continue
                rel_file = parts[0].replace("\\", "/")
                if rel_file.startswith(sub_prefix):
                    rel_file = rel_file[len(sub_prefix) :]
                try:
                    ln_no = int(parts[1])
                except ValueError:
                    continue
                hits.append(
                    {
                        "file": f"OpenSHC/src/OpenSHC/{rel_file}",
                        "abs_path": str((openshc_dir / rel_file).resolve()),
                        "line": ln_no,
                        "text": parts[2].strip()[:140],
                    }
                )
                if len(hits) >= limit:
                    break
        else:
            mode = "python_scan"
            # Search core gameplay dirs first for sub-200ms responsiveness
            priority_dirs = [
                "Game",
                "Map/Units",
                "Map/Buildings",
                "Map/Entities",
                "Map/TileMapState",
                "Map/Navigation",
                "AI",
                "Synchrony",
            ]
            scanned: set[Path] = set()
            roots = [openshc_dir / d for d in priority_dirs if (openshc_dir / d).is_dir()]
            roots.append(openshc_dir)
            for rdir in roots:
                for fp in sorted(rdir.rglob("*")):
                    if len(hits) >= limit:
                        break
                    if not fp.is_file() or fp.suffix not in {".cpp", ".hpp"} or fp in scanned:
                        continue
                    scanned.add(fp)
                    txt = fp.read_text(encoding="utf-8", errors="ignore")
                    if not rx.search(txt):
                        continue
                    rel = str(fp.relative_to(openshc_dir)).replace("\\", "/")
                    for i, line in enumerate(txt.splitlines(), 1):
                        if rx.search(line):
                            hits.append(
                                {
                                    "file": f"OpenSHC/src/OpenSHC/{rel}",
                                    "abs_path": str(fp.resolve()),
                                    "line": i,
                                    "text": line.strip()[:140],
                                }
                            )
                            if len(hits) >= limit:
                                break
                if len(hits) >= limit:
                    break
    else:
        # Offline fallback to openshc_index.json symbols
        idx = _load_json(corpus_dir / "openshc_index.json")
        for sym in idx.get("openshc_symbols") or []:
            hay = f"{sym['symbol']} {sym['file']} {sym.get('address', '')}"
            if rx.search(hay):
                hits.append(
                    {
                        "file": f"OpenSHC/src/OpenSHC/{sym['file']}",
                        "abs_path": f"OpenSHC/src/OpenSHC/{sym['file']}",
                        "line": sym["line"],
                        "text": f"{sym['symbol']} ({sym.get('address', '')})",
                    }
                )
                if len(hits) >= limit:
                    break

    if as_json:
        print(json.dumps({"pattern": pattern, "mode": mode, "matches": hits}, indent=2))
        return 0

    if not hits:
        print(f"No OpenSHC matches for {pattern!r} (mode={mode}).")
        return 0

    print(f"OpenSHC search {pattern!r}: {len(hits)} hits (mode={mode})")
    print("-" * 80)
    for h in hits:
        print(f"{h['file']}:{h['line']}: {h['text']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="shc_kb.py",
        description="Fast OpenSHC-verified Stronghold Crusader Knowledge Base CLI",
    )
    p.add_argument("--json", action="store_true", help="Emit JSON output")
    p.add_argument("--limit", type=int, default=12, help="Max search results (default: 12)")
    p.add_argument(
        "--corpus-dir",
        type=Path,
        default=Path(os.environ.get("SHC_KB_CORPUS_DIR", str(DEFAULT_CORPUS_DIR))),
        help="Path to docs/shc_corpus directory",
    )
    p.add_argument(
        "--openshc-dir",
        type=Path,
        default=Path(os.environ.get("SHC_KB_OPENSHC_DIR", str(DEFAULT_OPENSHC_DIR))),
        help="Path to OpenSHC/src/OpenSHC directory",
    )

    sub = p.add_subparsers(dest="command", required=True)

    s_search = sub.add_parser("search", help="Ranked search across OpenSHC, Lexicon, Wiki & UCP3")
    s_search.add_argument("query", nargs="+", help="Search keywords")

    s_unit = sub.add_parser("unit", help="Unified Vanilla + Ascension unit card")
    s_unit.add_argument(
        "name_or_id", nargs="+", help="Unit name, alias, enum, numeric ID, or 'list'"
    )

    s_bldg = sub.add_parser("building", help="Unified Vanilla + Ascension building card")
    s_bldg.add_argument(
        "name_or_id", nargs="+", help="Building name, alias, enum, numeric ID, or 'list'"
    )

    s_mech = sub.add_parser(
        "mechanic", help="Exact OpenSHC formulas & myth corrections for a topic"
    )
    s_mech.add_argument(
        "topic", nargs="+", help="Mechanic topic (e.g. fear, tax, ale, mill, siege, moat) or 'list'"
    )

    s_oshc = sub.add_parser(
        "openshc", help="Fast regex search across OpenSHC/src/OpenSHC C++ files"
    )
    s_oshc.add_argument("pattern", nargs="+", help="Symbol or regex pattern")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "search":
        return cmd_search(
            " ".join(args.query), args.corpus_dir, limit=args.limit, as_json=args.json
        )
    if args.command == "unit":
        return cmd_unit(" ".join(args.name_or_id), args.corpus_dir, as_json=args.json)
    if args.command == "building":
        return cmd_building(" ".join(args.name_or_id), args.corpus_dir, as_json=args.json)
    if args.command == "mechanic":
        return cmd_mechanic(" ".join(args.topic), args.corpus_dir, as_json=args.json)
    if args.command == "openshc":
        return cmd_openshc(
            " ".join(args.pattern),
            args.openshc_dir,
            args.corpus_dir,
            limit=args.limit if args.limit != 12 else 25,
            as_json=args.json,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
