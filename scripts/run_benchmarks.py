#!/usr/bin/env python3
"""
Orchestrator to run `scripts/benchmark.py` across DB targets and persist results.

Usage:
  python scripts/run_benchmarks.py --db influx,mysql --points 100000 --batch-size 100 --output results/bench.csv
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import os
import logging
from datetime import datetime


def parse_args():
    p = argparse.ArgumentParser(description="Run benchmark.py across DB targets and collect results")
    p.add_argument("--db", default="influx,mysql", help="Comma-separated DBs to run: influx,mysql")
    p.add_argument("--points", type=int, default=100000)
    p.add_argument("--batch-size", type=int, default=100)
    p.add_argument("--sensors", type=int, default=100)
    p.add_argument("--output", default="results/benchmark_results.csv", help="CSV to append results to")
    return p.parse_args()


def run_single(db: str, args: argparse.Namespace) -> int:
    cmd = [
        sys.executable,
        os.path.join("scripts", "benchmark.py"),
        "--mode",
        db,
        "--points",
        str(args.points),
        "--batch-size",
        str(args.batch_size),
        "--sensors",
        str(args.sensors),
        "--output",
        args.output,
    ]
    logging.info("Running: %s", " ".join(cmd))
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

    dbs = [d.strip() for d in args.db.split(",") if d.strip()]
    if not dbs:
        logging.error("No DBs specified")
        return

    # Ensure output dir exists
    out_dir = os.path.dirname(args.output)
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    start = datetime.utcnow().isoformat()
    logging.info("Benchmark run started: %s", start)

    for db in dbs:
        rc = run_single(db, args)
        if rc != 0:
            logging.warning("Benchmark for %s exited with code %d", db, rc)

    logging.info("Benchmark run completed")


if __name__ == "__main__":
    main()
