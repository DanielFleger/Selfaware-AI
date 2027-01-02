"""Pack SamurAI so that somebody else can play against her on his own PC (#409).

    py -3.11 tools/windows/play_package/build.py <game folder her bridge is taken from> <zip to write>

What goes in: her program (ai/, src/selfaware, her character), the building table from VillageStudio, the bridge as it runs in
that game folder, the settings of UCP, and install.py with the two files to double-click. What stays out: the game itself and
the modules of UCP - whoever plays has both, and install.py says which modules are missing.

The bridge goes in without its comments: they are notes of the people who built it, and the package is public."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ROOT = "SamurAI"
WHOLE = ("ai", "assets/ai/SamurAI", "src/selfaware")
SINGLE = ("pyproject.toml", "docs/relocations.json", "tools/windows/start_check.py", "README.md")
MODULE = "ucp/modules/villagestudio-0.1.0"
FRONT = "The window of the game stays in front. Without this file the bridge sends it behind the others.\n"
CORE_DLL_CANDIDATES = (
    ("x64", "crates/samurai-core/target/release/samurai_core.dll"),
    ("x64", "crates/samurai-core/target/x86_64-pc-windows-msvc/release/samurai_core.dll"),
    ("x86", "crates/samurai-core/target/i686-pc-windows-msvc/release/samurai_core.dll"),
    ("x64", "ai/_native_bin/x64/samurai_core.dll"),
    ("x86", "ai/_native_bin/x86/samurai_core.dll"),
    ("any", "ai/_native_bin/samurai_core.dll"),
)
KERN_DLL_CANDIDATES = (
    ("x86", "crates/samurai-kern/target/i686-pc-windows-msvc/release/samurai_kern.dll"),
    ("x86", "crates/samurai-kern/target/release/samurai_kern.dll"),
)


def without_comments(text):
    """Lua without its comments; every line keeps its number, so that an error in the log can still be found."""
    out, at, size = [], 0, len(text)

    def long_end(start):
        """Where the long bracket that opens at `start` ends, or None when none opens there."""
        level = start + 1
        while level < size and text[level] == "=":
            level += 1
        if level >= size or text[level] != "[":
            return None
        close = text.find("]" + "=" * (level - start - 1) + "]", level)
        return size if close < 0 else close + level - start + 1

    while at < size:
        here = text[at]
        if here in "\"'":
            end = at + 1
            while end < size and text[end] != here:
                end += 2 if text[end] == "\\" else 1
            out.append(text[at : end + 1])
            at = end + 1
        elif text.startswith("--", at):
            end = long_end(at + 2) if text.startswith("[", at + 2) else None
            if end is None:
                end = text.find("\n", at)
                end = size if end < 0 else end
            newlines = text.count("\n", at, end)
            if newlines:
                out.append("\n" * newlines)
            else:
                prev = out[-1][-1] if out and out[-1] else ""
                nxt = text[end] if end < size else ""
                if (prev.isalnum() or prev == "_") and (nxt.isalnum() or nxt == "_"):
                    out.append(" ")
            at = end
        elif here == "[" and (end := long_end(at)):
            out.append(text[at:end])
            at = end
        else:
            out.append(here)
            at += 1
    return "\n".join(line.rstrip() for line in "".join(out).split("\n"))


def read(*path):
    with io.open(os.path.join(*path), encoding="utf-8", newline="") as file:
        return file.read().replace("\r\n", "\n")


def contents(game, *, allow_missing_native=False, include_kern=False):
    """{path in the package: bytes}

    Requires at least one compiled `samurai_core.dll` unless `allow_missing_native=True`
    is explicitly passed. Optional `samurai_kern.dll` is bundled only when `include_kern=True`.
    """
    listed = subprocess.run(
        ["git", "ls-files", "-z", *WHOLE, *SINGLE], cwd=REPO, capture_output=True, check=True
    )
    files = {}
    for name in listed.stdout.decode("utf-8").split("\0"):
        if name:
            with open(os.path.join(REPO, name), "rb") as file:
                files["Selfaware-AI/" + name] = file.read()
    # Include compiled Rust native acceleration libraries (`samurai_core.dll`);
    # missing required core DLL is an explicit error unless allow_missing_native=True.
    bundled_core = []
    for arch, rel_dll in CORE_DLL_CANDIDATES:
        dll_path = os.path.join(REPO, *rel_dll.split("/"))
        if os.path.isfile(dll_path):
            with open(dll_path, "rb") as file:
                data = file.read()
            files["Selfaware-AI/" + rel_dll] = data
            bundled_core.append(
                {
                    "name": "samurai_core",
                    "arch": arch,
                    "path": "Selfaware-AI/" + rel_dll,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
    if not bundled_core and not allow_missing_native:
        tried = ", ".join(rel for _arch, rel in CORE_DLL_CANDIDATES)
        raise FileNotFoundError(
            "Missing required native library samurai_core.dll "
            f"(checked: {tried}); build crates/samurai-core or pass "
            "allow_missing_native=True / --allow-missing-native."
        )

    bundled_kern = []
    if include_kern:
        for arch, rel_dll in KERN_DLL_CANDIDATES:
            dll_path = os.path.join(REPO, *rel_dll.split("/"))
            if os.path.isfile(dll_path):
                with open(dll_path, "rb") as file:
                    data = file.read()
                files["Selfaware-AI/" + rel_dll] = data
                bundled_kern.append(
                    {
                        "name": "samurai_kern",
                        "arch": arch,
                        "path": "Selfaware-AI/" + rel_dll,
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                )
        if not bundled_kern:
            tried_k = ", ".join(rel for _arch, rel in KERN_DLL_CANDIDATES)
            raise FileNotFoundError(
                "Requested optional samurai_kern.dll (--include-kern) was not found "
                f"(checked: {tried_k})."
            )

    native_manifest = {
        "allow_missing_native": bool(allow_missing_native),
        "include_kern": bool(include_kern),
        "core": bundled_core,
        "kern": bundled_kern,
    }
    files["Selfaware-AI/native_manifest.json"] = (
        json.dumps(native_manifest, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    # her program tells an own checkout of the project by these two files (selfaware/workspace.py)
    assert {"Selfaware-AI/" + name for name in SINGLE} <= set(files)
    vs_dir = os.environ.get("SELFAWARE_VILLAGE_STUDIO_PATH") or os.path.join(
        os.path.dirname(REPO), "VillageStudio"
    )
    table = read(vs_dir, "lib", "gebaeude.json")
    files["VillageStudio/lib/gebaeude.json"] = table.encode("utf-8")
    repo_bridge = os.path.join(REPO, "bridge", "villagestudio")
    init_src = (
        os.path.join(repo_bridge, "init.lua")
        if os.path.isfile(os.path.join(repo_bridge, "init.lua"))
        else os.path.join(game, MODULE, "init.lua")
    )
    logik_src = (
        os.path.join(repo_bridge, "logik.lua")
        if os.path.isfile(os.path.join(repo_bridge, "logik.lua"))
        else os.path.join(game, "ucp", "villagestudio", "logik.lua")
    )
    bridge = {
        MODULE + "/definition.yml": read(game, MODULE, "definition.yml"),
        MODULE + "/init.lua": without_comments(read(init_src)),
        "ucp/villagestudio/logik.lua": without_comments(read(logik_src)),
        "ucp/villagestudio/vorn.txt": FRONT,
        "ucp-config.yml": read(game, "ucp-config.yml"),
    }
    files.update(("game/" + name, text.encode("utf-8")) for name, text in bridge.items())
    for name in ("install.py", "Install.cmd", "Play.cmd", "HOW_TO_PLAY.md"):
        with open(os.path.join(HERE, name), "rb") as file:
            files[name] = file.read()
    return files


def private(files):
    """The files that name a folder of the user who packs them."""
    user = os.path.basename(os.path.expanduser("~")).lower().encode()
    return [
        n
        for n, data in files.items()
        for sep in (b"\\", b"/")
        if b"users" + sep + user in data.lower()
    ]


def main(game, target, *, allow_missing_native=False, include_kern=False):
    files = contents(
        game,
        allow_missing_native=allow_missing_native,
        include_kern=include_kern,
    )
    found = private(files)
    if found:
        sys.exit("a folder of yours is named in: %s" % ", ".join(sorted(set(found))))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as pack:
        for name in sorted(files):
            pack.writestr("%s/%s" % (ROOT, name), files[name])
    print("%d files, %d KB: %s" % (len(files), os.path.getsize(target) // 1024, target))


def _cli(argv=None):
    parser = argparse.ArgumentParser(
        prog="play_package.build",
        description="Pack SamurAI play package with verified native libraries.",
    )
    parser.add_argument("game", help="Game folder her bridge/config is taken from")
    parser.add_argument("target", help="Output zip path")
    parser.add_argument(
        "--allow-missing-native",
        action="store_true",
        default=False,
        help="Explicitly allow building without compiled samurai_core.dll.",
    )
    parser.add_argument(
        "--include-kern",
        action="store_true",
        default=False,
        help="Opt in to bundling samurai_kern.dll into the package.",
    )
    args = parser.parse_args(argv)
    main(
        args.game,
        args.target,
        allow_missing_native=args.allow_missing_native,
        include_kern=args.include_kern,
    )


if __name__ == "__main__":
    _cli()
