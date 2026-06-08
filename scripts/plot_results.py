#!/usr/bin/env python3
"""
Simple plotting utilities for benchmark CSV results using matplotlib (and seaborn if available).

Usage:
  python scripts/plot_results.py --input results/benchmark_results.csv --output plots/ --plots throughput,latency
"""
from __future__ import annotations

import argparse
import glob
import os
import pandas as pd
import matplotlib.pyplot as plt

try:
    import seaborn as sns  # optional
    sns.set()
except Exception:
    pass


def parse_args():
    p = argparse.ArgumentParser(description="Plot benchmark results CSVs")
    p.add_argument("--input", default="results/*.csv", help="Glob for result CSV files")
    p.add_argument("--output", default="plots", help="Output directory for PNGs")
    p.add_argument("--plots", default="throughput,latency", help="Comma-separated plots to generate")
    return p.parse_args()


def load_results(glob_pattern: str) -> pd.DataFrame:
    files = sorted(glob.glob(glob_pattern))
    if not files:
        raise FileNotFoundError(f"No result files found for pattern: {glob_pattern}")
    dfs = [pd.read_csv(f) for f in files]
    df = pd.concat(dfs, ignore_index=True)
    return df


def plot_throughput(df: pd.DataFrame, out_dir: str) -> str:
    df = df.copy()
    df["points"] = pd.to_numeric(df["points"], errors="coerce")
    df["pts_per_sec"] = pd.to_numeric(df["pts_per_sec"], errors="coerce")

    plt.figure(figsize=(8, 5))
    for db in df["db"].unique():
        sub = df[df["db"] == db].sort_values("points")
        if len(sub) == 1:
            plt.scatter(sub["points"], sub["pts_per_sec"], label=db)
        else:
            plt.plot(sub["points"], sub["pts_per_sec"], marker="o", label=db)

    plt.xlabel("points")
    plt.ylabel("throughput (pts/s)")
    plt.title("Throughput vs Points")
    plt.legend()
    plt.grid(True)
    out_path = os.path.join(out_dir, "throughput.png")
    plt.tight_layout()
    plt.savefig(out_path)
    plt.close()
    return out_path


def plot_latency(df: pd.DataFrame, out_dir: str) -> str:
    df = df.copy()
    for col in ["p50_ms", "p95_ms", "p99_ms"]:
        if col not in df.columns:
            df[col] = None

    df["p50_ms"] = pd.to_numeric(df["p50_ms"], errors="coerce")
    df["p95_ms"] = pd.to_numeric(df["p95_ms"], errors="coerce")
    df["p99_ms"] = pd.to_numeric(df["p99_ms"], errors="coerce")

    agg = df.groupby("db")[ ["p50_ms", "p95_ms", "p99_ms"] ].mean()

    ax = agg.plot(kind="bar", figsize=(8, 5))
    ax.set_ylabel("latency (ms)")
    ax.set_title("Latency percentiles by DB (mean over runs)")
    plt.tight_layout()
    out_path = os.path.join(out_dir, "latency_percentiles.png")
    plt.savefig(out_path)
    plt.close()
    return out_path


def main():
    args = parse_args()
    os.makedirs(args.output, exist_ok=True)
    df = load_results(args.input)
    plots = [p.strip() for p in args.plots.split(",") if p.strip()]

    generated = []
    if "throughput" in plots:
        generated.append(plot_throughput(df, args.output))
    if "latency" in plots:
        generated.append(plot_latency(df, args.output))

    print("Generated plots:")
    for p in generated:
        print(" -", p)


if __name__ == "__main__":
    main()
