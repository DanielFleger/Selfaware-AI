"""Shared singleton module loader for SamurAI's ai/ modules.

Eliminates repeated importlib.util.spec_from_file_location() reloads across
ai/brain/, ai/hands/, ai/record/, and ai/run.py by caching every loaded module
in sys.modules under the shared "samurai_<name>" naming contract before calling
spec.loader.exec_module(module).
"""

import importlib.util
import os
import sys


def load_file(key, path):
    """Load the Python source file at `path` once and cache it in `sys.modules[key]`.

    Registers `sys.modules[key] = module` BEFORE `exec_module(module)` so
    diamond dependencies reuse the same singleton and removes the entry if
    module execution raises.
    """
    existing = sys.modules.get(key)
    if existing is not None:
        return existing
    resolved = os.path.abspath(path)
    spec = importlib.util.spec_from_file_location(key, resolved)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load module {key!r} from {resolved!r}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def beside(caller_file, name):
    """Load sibling module `<name>.py` beside `caller_file` as singleton `samurai_<name>`."""
    key = "samurai_" + name
    existing = sys.modules.get(key)
    if existing is not None:
        return existing
    path = os.path.join(os.path.dirname(os.path.abspath(caller_file)), name + ".py")
    return load_file(key, path)


def load_facts():
    """Load `ai/facts.py` once as singleton `samurai_facts`."""
    existing = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if existing is not None:
        sys.modules.setdefault("samurai_facts", existing)
        sys.modules.setdefault("ai.facts", existing)
        return existing
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "facts.py")
    module = load_file("samurai_facts", path)
    sys.modules.setdefault("ai.facts", module)
    return module


def load_native():
    """Load `ai/_native.py` once as singleton `samurai__native` / `ai._native`, returning None if unavailable."""
    existing = sys.modules.get("samurai__native") or sys.modules.get("ai._native")
    if existing is not None:
        sys.modules.setdefault("samurai__native", existing)
        sys.modules.setdefault("ai._native", existing)
        return existing
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_native.py")
    if not os.path.isfile(path):
        return None
    try:
        module = load_file("samurai__native", path)
        sys.modules.setdefault("ai._native", module)
        return module
    except BaseException:
        return None


if __name__ in sys.modules:
    sys.modules.setdefault("samurai__loader", sys.modules[__name__])
