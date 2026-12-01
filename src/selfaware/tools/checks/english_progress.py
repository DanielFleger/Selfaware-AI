# -*- coding: utf-8 -*-
"""English stage 3 (#367): count the names in src/selfaware that still contain a German word from configs/english_progress.json.

Counted: distinct (file, name) pairs of function, class, argument and assigned names whose parts (split at _ and camelCase)
contain a listed word, and module files whose name parts do. Only as complete as the word list (see "_purpose" there).

Call: PYTHONPATH=src python -m selfaware.tools.checks.english_progress   (prints the counts and the 20 most frequent words)
"""

import ast
import collections
import io
import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
SRC = os.path.join(REPO, "src", "selfaware")
CONFIG = os.path.join(REPO, "configs", "english_progress.json")
SPLIT = re.compile(r"_|(?<=[a-z0-9])(?=[A-Z])")


def parts(name):
    return [p.lower() for p in SPLIT.split(name) if p]


def names_in(source):
    out = set()
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
    return out


def count(src=SRC, words=None):
    words = set(
        words if words is not None else json.load(io.open(CONFIG, encoding="utf-8"))["words"]
    )
    names, files, by_word = 0, 0, collections.Counter()
    for root, _, fs in os.walk(src):
        for f in sorted(fs):
            if not f.endswith(".py"):
                continue
            if words & set(parts(f[:-3])):
                files += 1
            for nm in names_in(io.open(os.path.join(root, f), encoding="utf-8").read()):
                hit = words & set(parts(nm))
                if hit:
                    names += 1
                    by_word.update(hit)
    return {
        "german_names": names,
        "german_module_files": files,
        "top_words": by_word.most_common(20),
    }


if __name__ == "__main__":
    print(json.dumps(count(), ensure_ascii=False))
    sys.exit(0)
