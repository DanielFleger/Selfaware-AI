"""Pack SamurAI so that somebody else can play against her on his own PC (#409).

    py -3.11 tools/windows/play_package/build.py <game folder her bridge is taken from> <zip to write>

What goes in: her program (ai/, src/selfaware, her character), the building table from VillageStudio, the bridge as it runs in
that game folder, the settings of UCP, and install.py with the two files to double-click. What stays out: the game itself and
the modules of UCP - whoever plays has both, and install.py says which modules are missing.

The bridge goes in without its comments: they are notes of the people who built it, and the package is public."""

import io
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


def contents(game):
    """{path in the package: bytes}"""
    listed = subprocess.run(
        ["git", "ls-files", "-z", *WHOLE, *SINGLE], cwd=REPO, capture_output=True, check=True
    )
    files = {}
    for name in listed.stdout.decode("utf-8").split("\0"):
        if name:
            with open(os.path.join(REPO, name), "rb") as file:
                files["Selfaware-AI/" + name] = file.read()
    # Include compiled Rust native acceleration libraries (x64 & x86) when present in the checkout
    for rel_dll in (
        "crates/samurai-core/target/release/samurai_core.dll",
        "crates/samurai-core/target/i686-pc-windows-msvc/release/samurai_core.dll",
    ):
        dll_path = os.path.join(REPO, *rel_dll.split("/"))
        if os.path.isfile(dll_path):
            with open(dll_path, "rb") as file:
                files["Selfaware-AI/" + rel_dll] = file.read()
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


def main(game, target):
    files = contents(game)
    found = private(files)
    if found:
        sys.exit("a folder of yours is named in: %s" % ", ".join(sorted(set(found))))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as pack:
        for name in sorted(files):
            pack.writestr("%s/%s" % (ROOT, name), files[name])
    print("%d files, %d KB: %s" % (len(files), os.path.getsize(target) // 1024, target))


if __name__ == "__main__":
    main(*sys.argv[1:])
