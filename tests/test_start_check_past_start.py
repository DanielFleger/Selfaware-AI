"""tools/windows/start_check.py: what it can tell about a start that is over or has just begun - which lines of UCP's
logs are errors, when a process started, and what Windows wrote down about a crash. `shc pruefe` builds on these since
23.12.2026 (the checker's findings R6 and R7 and Y3, DD-Berichte/SAI/belege/2026-12-23_shc-befehle/pruefer_pruefe.md).

The event texts follow a real "Application Error" report read from this machine's log on 23.12.2026: named fields
AppName, ModuleName, ExceptionCode, FaultingOffset and AppPath (the whole path of the program)."""

import datetime
import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32", reason="the start check uses Windows calls"
)

GAME = r"C:\Games\Stronghold Crusader Vanilla"  # a name only: nothing is read or written there
UTC = datetime.timezone.utc


def load():
    path = Path(__file__).resolve().parent.parent / "tools" / "windows" / "start_check.py"
    spec = importlib.util.spec_from_file_location("start_check_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def system_time(moment):
    """A moment (seconds since 1970) the way Windows writes it into an event: UTC with seven digits after the point."""
    return datetime.datetime.fromtimestamp(moment, UTC).strftime("%Y-%m-%dT%H:%M:%S.%f") + "0Z"


def crash_event(moment, program="Stronghold Crusader.exe", folder=GAME):
    return (
        "<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>"
        "<Provider Name='Application Error'/><EventID>1000</EventID>"
        "<TimeCreated SystemTime='%s'/><Channel>Application</Channel></System><EventData>"
        "<Data Name='AppName'>%s</Data><Data Name='AppVersion'>1.4.1.0</Data>"
        "<Data Name='ModuleName'>ucp.dll</Data><Data Name='ExceptionCode'>c0000005</Data>"
        "<Data Name='FaultingOffset'>0001a2b3</Data><Data Name='AppPath'>%s\\%s</Data>"
        "</EventData></Event>"
    ) % (system_time(moment), program, folder, program)


def other_event(moment):
    """Other programs write events with the number 1000 too, without named fields (seen in this machine's log)."""
    return (
        "<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>"
        "<Provider Name='SomeService'/><EventID Qualifiers='0'>1000</EventID>"
        "<TimeCreated SystemTime='%s'/></System><EventData><Data>The service is running.</Data>"
        "</EventData></Event>"
    ) % system_time(moment)


class EventLog:
    """Stands in for Windows' event log: hands out its events one per call, in the order given (newest first)."""

    def __init__(self, events, opens=True):
        self.events, self.opens, self.read, self.closed = events, opens, 0, []

    def EvtQuery(self, session, channel, query, flags):
        return 1 if self.opens else None

    def EvtNext(self, query, count, events, wait, flags, got):
        if self.read >= len(self.events):
            return False
        self.read += 1
        events[0] = self.read  # the handle of an event: its place in the list
        return True

    def EvtClose(self, handle):
        self.closed.append(handle)


def with_log(monkeypatch, events, opens=True):
    check = load()
    log = EventLog(events, opens)
    monkeypatch.setattr(check, "wevt", log)
    monkeypatch.setattr(check, "event_xml", lambda handle: events[handle - 1])
    return check, log


def test_err_and_fatl_lines_are_errors_and_warnings_are_not():
    # R6: UCP's logger names its levels INFO, WARN, ERR and FATL - a level is never written as FATAL
    check = load()
    assert check.is_error(
        "2026-12-23 18:25:12.366 ( 0.8s) [(main thread)] logging.cpp:102   ERR| [main]: x"
    )
    assert check.is_error(
        "2026-12-23 18:25:12.366 ( 0.8s) [(main thread)] logging.cpp:102  FATL| [main]: x"
    )
    assert check.is_error("INFO| [main]: FATAL: the load order is missing")
    assert not check.is_error(
        "2026-12-23 18:25:12.366 ( 0.8s) [(main thread)] logging.cpp:102  WARN| [x]: y"
    )
    assert not check.is_error(
        "2026-12-23 18:25:12.366 ( 0.8s) [(main thread)] logging.cpp:102  INFO| [x]: y"
    )


def system_clock_tick(check):
    """The length of one tick of Windows' system clock in seconds, as Windows itself reports it."""
    import ctypes
    from ctypes import wintypes

    adjustment, increment, disabled = wintypes.DWORD(), wintypes.DWORD(), wintypes.BOOL()
    assert check.k32.GetSystemTimeAdjustment(
        ctypes.byref(adjustment), ctypes.byref(increment), ctypes.byref(disabled)
    )
    return increment.value / check.FILETIME_PER_SECOND  # the increment counts like a FILETIME


def test_the_start_of_a_process_is_told_on_the_clock_of_time_time():
    # shc pruefe compares it with the first line of UCP's log and with the eye's file, both on that clock.
    # Windows stamps the start of a process and time.time() reads the system clock at different points of its tick, so
    # the two do not agree to the last digit. Measured on 24.12.2026: on GitHub's Windows machine a start lay 0.0009 s
    # BEFORE the reading taken before it (the check of commit 8c99f5dc was red on that), on the laptop up to 0.0062 s
    # AFTER the reading taken after it, in 39 of 200 processes (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/
    # startzeit_zwei_uhren.txt). One tick of the system clock on either side covers both; a start time on the wrong
    # clock (another start year, another unit) is off by far more.
    check = load()
    tick = system_clock_tick(check)
    before = time.time()
    child = subprocess.Popen(
        [sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE
    )
    try:
        after = time.time()
        started = check.process_started(child.pid)
    finally:
        child.communicate(b"")  # its input ends, so the child ends
    assert tick > 0
    assert before - tick <= started <= after + tick


def test_a_process_that_cannot_be_opened_has_no_start_time():
    assert load().process_started(0) is None  # Windows opens no process with the number 0


def test_the_time_of_an_event_is_read_from_its_own_stamp():
    check = load()
    xml = "<Event><System><TimeCreated SystemTime='2026-12-06T09:26:02.0067088Z'/></System></Event>"
    expected = datetime.datetime(2026, 12, 6, 9, 26, 2, 6708, tzinfo=UTC).timestamp()
    assert check.event_time(xml) == expected
    whole_second = (
        "<Event><System><TimeCreated SystemTime='2026-12-06T09:26:02Z'/></System></Event>"
    )
    assert (
        check.event_time(whole_second)
        == datetime.datetime(2026, 12, 6, 9, 26, 2, tzinfo=UTC).timestamp()
    )
    assert check.event_time("<Event><System/></Event>") is None


def test_a_crash_report_counts_only_for_the_game_in_this_folder():
    check = load()
    base = os.path.normcase(GAME)
    now = time.time()
    assert check.crash_text(crash_event(now), base) == "exception c0000005 at ucp.dll+0001a2b3"
    # Windows may write the path in another case than the caller
    assert check.crash_text(crash_event(now, folder=GAME.upper()), base) is not None
    # the same game from another folder is another instance (team-liga next to vanilla)
    assert check.crash_text(crash_event(now, folder=GAME + " Team-Liga"), base) is None
    assert check.crash_text(crash_event(now, program="LightingService.exe"), base) is None
    assert check.crash_text(other_event(now), base) is None


def test_crash_reports_since_a_start_are_listed_and_the_reading_stops_at_the_first_older_event(
    monkeypatch,
):
    since = 1_000_000  # any moment; only the order of the events around it matters
    events = [
        crash_event(since + 30),
        other_event(since + 20),
        crash_event(since + 10, folder=GAME + " Team-Liga"),
        "<Event><System/></Event>",  # an event whose time cannot be read is passed over
        crash_event(since - 1),  # before the start: everything from here on is older
        crash_event(since - 100),
    ]
    check, log = with_log(monkeypatch, events)
    found = check.crashes_since(os.path.normcase(GAME), since)
    assert found == [(since + 30, "exception c0000005 at ucp.dll+0001a2b3")]
    assert log.read == 5  # the sixth event was never asked for
    # every event that was read is closed again, and so is the query (it has the handle 1 as well)
    assert sorted(log.closed) == [1, 1, 2, 3, 4, 5]


def test_several_crash_reports_come_newest_first(monkeypatch):
    since = 1_000_000  # any moment
    check, _ = with_log(monkeypatch, [crash_event(since + 30), crash_event(since + 10)])
    found = check.crashes_since(os.path.normcase(GAME), since)
    assert [when for when, _ in found] == [since + 30, since + 10]


def test_an_event_log_that_does_not_open_gives_no_reports(monkeypatch):
    check, log = with_log(monkeypatch, [crash_event(2_000_000)], opens=False)
    assert check.crashes_since(os.path.normcase(GAME), 0) == [] and log.read == 0


def test_the_real_event_log_can_be_read_and_holds_no_report_from_the_future():
    # the calls into Windows themselves (query, next event, its text): one event is read, nothing is waited for
    check = load()
    assert check.crashes_since(os.path.normcase(GAME), time.time()) == []
