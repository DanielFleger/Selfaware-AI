"""Offline wall-clock medians for the same observation as tests/test_saladin_replay.py."""

import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_saladin_replay import castle, cover, decide, observe, snapshot  # noqa: E402


def backend(name):
    os.environ["SAMURAI_DISABLE_NATIVE"] = "1" if name == "Python" else "0"
    if cover._native.enabled() != (name == "Rust"):
        raise RuntimeError(cover._native.readiness())


def main():
    # Each backend gets independent Lines, Aim and Ways caches. No timed setup or assertions.
    counts = (12, 24, 40)
    modes = ("Python", "Rust")
    os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
    backend("Rust")
    print(cover._native.readiness())
    for count in counts:
        expected = None
        for mode in modes:
            backend(mode)
            lines, state = castle(count)
            for _ in range(3):
                result = snapshot(lines, state)
                if expected is None:
                    expected = result
                elif result != expected:
                    raise RuntimeError(f"Parity failed for {count} archers on {mode}")

    print("archers cache stage Python_ms Rust_ms speedup")
    for count in counts:
        samples = defaultdict(list)
        for rep in range(7):
            for mode in modes if rep % 2 == 0 else reversed(modes):
                backend(mode)
                lines, state = castle(count)
                for cache in ("cold", "warm", "warm"):
                    start = perf_counter_ns()
                    scene = observe(lines, state)
                    observed = perf_counter_ns()
                    decision = decide(scene, state)
                    end = perf_counter_ns()
                    samples[cache, "scene", mode].append((observed - start) / 1e6)
                    samples[cache, "full", mode].append((end - start) / 1e6)
                    del scene, decision
        for cache in ("cold", "warm"):
            for stage in ("scene", "full"):
                py, rust = (median(samples[cache, stage, mode]) for mode in modes)
                print(count, cache, stage, f"{py:.3f} {rust:.3f} {py / rust:.2f}x", flush=True)


if __name__ == "__main__":
    main()
