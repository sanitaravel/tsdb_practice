#!/usr/bin/env python3
"""
Smoke test: run a very small benchmark for each DB to validate end-to-end.

This assumes the required containers are up and credentials set.
"""
from __future__ import annotations

import subprocess
import sys
import os


def run_quick(mode: str) -> int:
    cmd = [
        sys.executable,
        os.path.join("..", "benchmark.py"),
        "--mode",
        mode,
        "--points",
        "1000",
        "--batch-size",
        "100",
        "--sensors",
        "10",
        "--output",
        os.path.join("..", "..", "results", f"smoke_{mode}.csv"),
    ]
    print("Running:", " ".join(cmd))
    return subprocess.run(cmd).returncode


def main() -> None:
    for m in ("influx", "mysql"):
        rc = run_quick(m)
        if rc != 0:
            print(f"Smoke test for {m} failed (rc={rc})")
        else:
            print(f"Smoke test for {m} succeeded")


if __name__ == "__main__":
    main()
