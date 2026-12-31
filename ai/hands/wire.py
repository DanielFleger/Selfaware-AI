# -*- coding: utf-8 -*-
"""The line from SamurAI's program to the game's bridge, for two threads: her brain and her quick hand (hands.Press).

The bridge takes one list of commands a frame, so a question keeps the line busy for about 16 ms even when the game has nothing
to reckon for it. MEASURED on 27.12.2026 in team probe 40, ticks 2500 to 12500 (belege/2026-12-26_raubzug/zeit_probe40.txt):
her quick hand asks every few ticks, each time between two questions of her brain, and her brain stood waiting for it for 15 of
161 seconds. So what her quick hand asks while the line is busy goes along with the next question of her brain, in the same list."""

import threading

# A question that shows in the answers where one's own end and those for the next begin: the first bytes of the game's program. Nobody
# else asks for them.
# source: the PE format - the program lies at 0x00400000 and begins with "MZ"
BREAK = {"peek": 0x00400000, "worte": 1}
BROKEN = "PEEK 0x00400000"
# source: own choice SAI 27.12.2026, not measured - Daniel's to decide: so many seconds her quick hand waits for the next question of
# her brain once the running one is answered; then it asks by itself. A frame of the game lasts 0.016
COMPANY = 0.005


class Rider:
    """What somebody wants to ask along with the next question: the commands, and what became of them."""

    def __init__(self, commands, guard=None):
        self.commands, self.lines, self.error = commands, [], None
        self.guard = guard
        self.taken = self.over = self.cancelled = False


def parted(lines, number):
    """The answers to a list that was sent for `number` of them: the lines of each, in their order. Whom nothing was answered gets
    none."""
    parts = [[]]
    for line in lines:
        if BROKEN in line:
            parts.append([])
        else:
            parts[-1].append(line)
    return (parts + [[] for _ in range(number)])[:number]


class Line:
    """`send` takes a list of commands and gives the lines of the answer; it is called by one thread at a time."""

    def __init__(self, send):
        self.send, self.free = send, threading.Condition()
        self.busy, self.riders = False, []

    def ask(self, commands):
        """Her brain's way: as soon as the line is free, and whoever waits for company goes along."""
        with self.free:
            self.free.wait_for(lambda: not self.busy)
            queued, self.riders = self.riders, []
            riders = []
            woke = False
            for rider in queued:
                if rider.guard is not None:
                    try:
                        allowed = bool(rider.guard())
                    except BaseException as error:
                        rider.error = error
                        rider.taken = rider.over = True
                        woke = True
                        continue
                    if not allowed:
                        rider.taken = rider.cancelled = rider.over = True
                        woke = True
                        continue
                rider.taken = True
                riders.append(rider)
            self.busy = True
            if woke:
                self.free.notify_all()
        return self._sent(commands, riders)

    def ride(self, commands, guard=None):
        """Her quick hand's way: at once when the line is free. When it is busy, along with the next question of her brain - or by
        itself, when none comes within COMPANY seconds after the running one.
        When `guard` is given, it is evaluated inside the line lock immediately before dispatch; if it returns False, nothing is
        dispatched and None is returned."""
        rider = Rider(commands, guard=guard)
        with self.free:
            if self.busy:
                self.riders.append(rider)
                while not rider.taken:
                    self.free.wait_for(lambda: rider.taken or not self.busy)
                    if rider.taken:
                        break
                    self.free.wait_for(lambda: rider.taken, COMPANY)
                    if not self.busy:
                        break
                if rider.taken:
                    self.free.wait_for(lambda: rider.over)
                    if rider.error is not None:
                        raise rider.error
                    if rider.cancelled:
                        return None
                    return rider.lines
                self.riders.remove(rider)
            if guard is not None and not guard():
                return None
            self.busy = True
        return self._sent(commands, [])

    ride._supports_guard = True

    def quiet(self, work):
        """Does `work` while nobody asks anything."""
        with self.free:
            self.free.wait_for(lambda: not self.busy)
            self.busy = True
        try:
            return work()
        finally:
            self._done([])

    def _sent(self, commands, riders):
        """The one list for all of them. When it goes wrong, it has gone wrong for every one."""
        together = list(commands)
        for rider in riders:
            together += [dict(BREAK), *rider.commands]
        try:
            hers, *others = parted(self.send(together), 1 + len(riders))
            for rider, lines in zip(riders, others, strict=True):
                rider.lines = lines
            return hers
        except BaseException as error:
            for rider in riders:
                rider.error = error
            raise
        finally:
            self._done(riders)

    def _done(self, riders):
        with self.free:
            self.busy = False
            for rider in riders:
                rider.over = True
            self.free.notify_all()
