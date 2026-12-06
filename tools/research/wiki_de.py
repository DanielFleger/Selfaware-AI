"""German layer of the SHC wiki (Daniel 01.12.2026 21:59: "ich habe hier auf deutsch umgestellt aber das wiki ist immer noch englisch ...
die seite sollte niemals springen nur weil man die sprache umstellt egal ob in einer tabelle, der breite oder hoehe").

Walks the finished page HTML and puts every text of our own that data/research/shc_wiki/de.json knows into the stacked two-language
span (both languages in the same place, only the chosen one visible - so nothing moves when the language changes). Names and texts of
the game come from the German cr.tex ({game:group/entry}), never from us. Texts it does not know stay English and are counted, so a
changed English sentence shows up at the next build instead of silently losing its German.
"""

import html
import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "..", "data", "research", "shc_wiki")
# inside these tags a span is not allowed or the text is not ours (code, game text already in two languages, balance values)
SKIP_TAGS = ("script", "style", "pre", "code", "title", "option", "textarea")
SKIP_CLASSES = ("lt2", "src", "mv", "pop")
EMPTY_TAGS = (
    "img",
    "br",
    "source",
    "input",
    "meta",
    "link",
    "hr",
    "wbr",
    "path",
    "circle",
    "rect",
    "polygon",
    "line",
    "use",
)
PREFIXES = (": ", "· ", ", ")
# a code source closing a sentence: function name, address, dump file and line numbers - the same in both languages
SOURCE_TAIL = re.compile(r"^(.+) (\(\w+ @ [0-9a-f]{8}, decompiled_\w+\.c:[0-9 ,-]+\))$")


class German:
    def __init__(self):
        from wiki_nav import cr_tex

        d = json.load(io.open(os.path.join(DATA, "de.json"), encoding="utf-8"))
        t = json.load(io.open(os.path.join(DATA, "texts.json"), encoding="utf-8"))
        self.exact = d["exact"]
        self.keep = [re.compile(k) for k in d["keep"]]
        self.patterns = [(re.compile(p["re"]), p["to"], p.get("swap", [])) for p in d["patterns"]]
        # a control character in a replacement is a broken placeholder (chr(1) instead of a backslash and 1 - seen 01.12.2026:
        # boxes on the page); stop instead of writing them
        bad = [p["to"] for p in d["patterns"] if any(ord(c) < 32 for c in p["to"])]
        if bad:
            raise SystemExit("de.json: control characters in pattern replacements: %r" % bad)
        self.goods_rt = {k: v for k, v in d["goods_rt"].items() if not k.startswith("_")}
        self.cr_de = cr_tex(t["de"], t["text_start_byte"])
        self.missing = []
        # building names (build-menu help texts) and worker names (occupations) apart: a worker key can be spelled like its
        # building ("Blacksmith", "Tanner", "Fletcher") - one dict let the worker overwrite the building (checker 02.12.2026)
        self.names, self.workers = self.game_names(t, cr_tex)

    def game_names(self, t, cr_tex):
        """German names of the buildings and workers from the German cr.tex (never translated by us): a building's page name
        -> its build-menu help text (text id low 16 bits -> DAT_TextMessageLookupTable row -> cr.tex group / entry), a worker key ->
        its occupation (group 88, entry = unit type). A help text 'Menu' (water pot) is not a name and is left out."""
        names, workers = {}, {}
        eco_path = os.path.join(DATA, "economy_buildings.json")
        menu_path = os.path.join(DATA, "build_menu.json")
        if os.path.exists(eco_path) and os.path.exists(menu_path):
            eco = json.load(io.open(eco_path, encoding="utf-8"))["buildings"]
            menu = json.load(io.open(menu_path, encoding="utf-8"))
            btn = {i["mapper_name"]: i for g in menu["groups"].values() for i in g}
            # the game shows a button's name through DAT_TextMessageLookupTable (renderConstructionMenu @ 004f64a0): text id low 16 bits
            # -> row -> cr.tex group / entry (checker 03.12.2026: 'entry of group 8' gave the statue "Triboke an/abwählen")
            rows = json.load(io.open(os.path.join(DATA, "text_message_lookup.json"), encoding="utf-8"))["rows"]
            en_tex = cr_tex(t["en"], t["text_start_byte"])
            for e in eco:
                tid = int((btn.get(e["mapper"]) or {}).get("text_id") or "0", 16) & 0xFFFF
                if not tid or tid >= len(rows) or rows[tid]["type"] == 0 or rows[tid]["group"] < 0:
                    continue
                g, n = rows[tid]["group"], rows[tid]["index"]
                gde, gen = self.cr_de(g), en_tex(g)
                if n < len(gde) and gen[n] != "Menu":
                    names[e["name"]] = gde[n]
        # castle buttons that are not buildings: their German name was read from the German cr.tex by castle_parts.py
        # (the same text id route as above, wiki_nav.game_name)
        cp_path = os.path.join(DATA, "castle_parts.json")
        if os.path.exists(cp_path):
            for p in json.load(io.open(cp_path, encoding="utf-8"))["parts"]:
                names[p["name_en"]] = p["name_de"]
        st_path = os.path.join(DATA, "..", "worker_states", "worker_states_from_code.json")
        if os.path.exists(st_path):
            g88 = self.cr_de(88)
            for k, w in json.load(io.open(st_path, encoding="utf-8"))["workers"].items():
                if w.get("type") is not None and w["type"] < len(g88):
                    workers[k] = g88[w["type"]]
        return names, workers

    def name_de(self, key):
        """German name of a worker or building-side section key (worker names first, then building names, then a game text from
        'exact')."""
        if key in self.workers:
            return self.workers[key]
        if key in self.names:
            return self.names[key]
        return self.fill(self.exact[key]) if key in self.exact else None

    def game(self, group, entry):
        items = self.cr_de(group)
        return items[entry] if entry < len(items) else ""

    def fill(self, s):
        return re.sub(
            r"\{game:(\d+)/(\d+)\}", lambda m: self.game(int(m.group(1)), int(m.group(2))), s
        )

    def good(self, name):
        """German game name of a good (cr.tex group 2 in RT order)."""
        rt = self.goods_rt.get(name)
        return self.game(2, rt) if rt is not None else name

    def text(self, en):
        """German for one text of ours, None if unknown; the same text if it needs none (code names, file paths)."""
        for p in PREFIXES:
            if en.startswith(p):
                rest = self.text(en[len(p) :])
                return None if rest is None else p + rest
        if en in self.exact:
            return self.fill(self.exact[en])
        if en in self.names:
            return self.names[en]
        if en in self.workers:
            return self.workers[en]
        # a section title "2. <building> - <worker>, <worker>" from the game names
        m = re.match(r"^2\. ([^-]+?)(?: - (.+))?$", en)
        if (
            m
            and (self.names.get(m.group(1)) or self.name_de(m.group(1)))
            and all(self.name_de(x) for x in (m.group(2) or "").split(", ") if x)
        ):
            rest = ", ".join(self.name_de(x) for x in m.group(2).split(", ")) if m.group(2) else ""
            return "2. " + (self.names.get(m.group(1)) or self.name_de(m.group(1))) + (" - " + rest if rest else "")
        if any(k.search(en) for k in self.keep):
            return en
        for rx, to, swap in self.patterns:
            m = rx.match(en)
            if m:
                out = m.expand(to)
                for a, b in swap:
                    out = out.replace(a, b)
                return self.fill(out)
        # a code source at the end ("... (UpdateHunter @ 0054f860, decompiled_workers.c:5201-5263)") stays as it is;
        # only the sentence before it is translated
        m = SOURCE_TAIL.match(en)
        if m:
            head = self.text(m.group(1))
            return None if head is None else head + " " + m.group(2)
        # "sound: <text>" -> "Ton: <German text>"
        if en.startswith("sound: "):
            rest = self.text(en[len("sound: ") :])
            return None if rest is None else "Ton: " + rest
        # a list of known parts ("a; b - c"): German only when every part is known, else it counts as missing
        for sep in (" - ", "; "):
            if sep in en:
                parts = [self.text(x) for x in en.split(sep)]
                if all(x is not None for x in parts):
                    return sep.join(parts)
        return None

    def page(self, fragment):
        """The fragment with every known text of ours in both languages."""
        out, stack, pos = [], [], 0
        for m in re.finditer(r"<(/?)([a-zA-Z0-9]+)([^>]*)>", fragment):
            out.append(self._texts(fragment[pos : m.start()], stack))
            pos = m.end()
            out.append(m.group(0))
            close, name, attrs = m.group(1), m.group(2).lower(), m.group(3)
            if name in EMPTY_TAGS or attrs.rstrip().endswith("/"):
                continue
            if close:
                while stack and stack.pop()[0] != name:
                    pass
            else:
                c = re.search(r"class=['\"]([^'\"]*)", attrs)
                stack.append((name, (c.group(1) if c else "").split()))
        out.append(self._texts(fragment[pos:], stack))
        return "".join(out)

    def _texts(self, raw, stack):
        en = html.unescape(raw).strip()
        if len(en) < 2 or not re.search("[A-Za-z]{2}", en):
            return raw
        if any(n in SKIP_TAGS for n, _ in stack) or any(
            c in SKIP_CLASSES for _, cs in stack for c in cs
        ):
            return raw
        de = self.text(en)
        if de is None:
            self.missing.append(en)
            return raw
        if de == en:
            return raw
        lead = raw[: len(raw) - len(raw.lstrip())]
        tail = raw[len(raw.rstrip()) :]
        return (
            "%s<span class='lt2'><span class='en'>%s</span><span class='de'>%s</span></span>%s"
            % (
                lead,
                html.escape(en, quote=False),
                html.escape(de, quote=False),
                tail,
            )
        )
