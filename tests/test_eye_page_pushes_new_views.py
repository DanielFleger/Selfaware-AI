"""ai/eye/eye_page.py --serve: the live page gets every new view of the eye, and a view is new when its tick, its map or
its screen is.

The checker's finding R5 of 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/pruefer_pruefe.md): the page sent
a view only when the tick was new. The eye also writes when only the screen changes (a saved game loaded through the
menu stands at its tick), and that view never reached the page. Logic only: Windows' change notice, the eye's file and
the browser's connection are stand-ins; nothing is served and no file outside the test's folder is written."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32", reason="the page server uses Windows calls"
)

PATH = Path(__file__).resolve().parent.parent / "ai" / "eye" / "eye_page.py"


def eye_view(tick, screen, map_name="A"):
    return {"tick": tick, "view": screen, "map": map_name}


def pushed(monkeypatch, tmp_path, views):
    """Open the page's event stream against stand-ins and hand back what it was sent. `views` is what the eye's file
    holds at each read: the first one when the page connects, then one per change notice; None stands for a read that
    fell into the eye's swap of the file. After the last view the browser closes the page."""
    spec = importlib.util.spec_from_file_location("eye_page_under_test", PATH)
    page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(page)
    reads = iter(views)
    woken = []

    class Kernel:
        """Stands in for kernel32: a change notice comes as often as there are views left, then the page is closed."""

        class Call:
            def __init__(self, answer):
                self.answer = answer

            def __call__(self, *arguments):
                return self.answer()

        def __init__(self):
            self.FindFirstChangeNotificationW = self.Call(lambda: "change handle")
            self.FindNextChangeNotification = self.Call(lambda: True)
            self.FindCloseChangeNotification = self.Call(lambda: True)
            self.WaitForSingleObject = self.Call(self.wait)

        @staticmethod
        def wait():
            woken.append(1)
            if len(woken) >= len(views):
                raise ConnectionError("the page was closed")

    served = {}

    class Server:
        server_address = ("127.0.0.1", 0)

        def __init__(self, address, handler):
            served["handler"] = handler

        def serve_forever(self):
            pass

    monkeypatch.setattr(page.ctypes, "WinDLL", lambda name, **more: Kernel())
    monkeypatch.setattr(page, "ThreadingHTTPServer", Server)
    monkeypatch.setattr(page, "OUT", str(tmp_path / "page" / "SAI_auge_live.html"))
    monkeypatch.setattr(page, "read_eye", lambda src: next(reads))
    # the page's own picture of a view is not the subject here: each view is sent as its tick, map and screen
    monkeypatch.setattr(
        page, "view", lambda data, *more: [data["tick"], data.get("map"), data.get("view")]
    )
    # who writes the lives down reads the same files beside the page: here he would take the views away from it
    monkeypatch.setattr(page.Newest, "follow", lambda *arguments: None)
    page.serve(str(tmp_path / "eye.json"), {}, {}, {})

    sent = []

    class Connection:
        @staticmethod
        def write(data):
            sent.append(data)

        @staticmethod
        def flush():
            pass

    handler = object.__new__(served["handler"])  # the handler without a real connection behind it
    handler.path = "/events"
    handler.wfile = Connection
    handler.send_response = handler.send_header = lambda *arguments: None
    handler.end_headers = lambda: None
    handler.do_GET()
    return [tuple(json.loads(message.decode("utf-8")[len("data: ") :])) for message in sent]


def test_the_page_gets_a_view_whose_screen_or_map_is_new_while_the_tick_stands(
    monkeypatch, tmp_path
):
    views = [
        eye_view(50, 41),  # what the file holds when the page connects: sent at once
        eye_view(50, 41),  # nothing new
        eye_view(50, 14),  # the same tick, now the match screen
        None,
        eye_view(50, 14),
        eye_view(50, 14, "B"),  # the next match, held at the same tick on another map
        eye_view(51, 14, "B"),
    ]
    assert pushed(monkeypatch, tmp_path, views) == [
        (50, "A", 41),
        (50, "A", 14),
        (50, "B", 14),
        (51, "B", 14),
    ]


def test_a_page_that_connects_while_the_eye_swaps_its_file_gets_the_next_view(
    monkeypatch, tmp_path
):
    assert pushed(monkeypatch, tmp_path, [None, eye_view(7, 14)]) == [(7, "A", 14)]


def test_game_folder_accepts_direct_directory_path_in_shc_instanz(monkeypatch, tmp_path):
    """SHC_INSTANZ pointing directly at a game directory resolves immediately without instanzen.json."""
    spec = importlib.util.spec_from_file_location("eye_page_game_folder_test", PATH)
    page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(page)

    direct_dir = tmp_path / "LiveDemo-Vanilla"
    direct_dir.mkdir()
    monkeypatch.setenv("SHC_INSTANZ", str(direct_dir))
    monkeypatch.setattr(page, "INSTANCES", str(tmp_path / "missing_instanzen.json"))
    assert page.game_folder() == str(direct_dir)

    # Named instance still resolves through instanzen.json
    stamm = tmp_path / "games"
    inst_file = tmp_path / "instanzen.json"
    inst_file.write_text(
        json.dumps(
            {"stamm": str(stamm), "instanzen": [{"name": "vanilla", "nummer": 1, "ordner": "SHC"}]}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SHC_INSTANZ", "vanilla")
    monkeypatch.setattr(page, "INSTANCES", str(inst_file))
    assert page.game_folder() == str(stamm / "SHC")
