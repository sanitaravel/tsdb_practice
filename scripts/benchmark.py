#!/usr/bin/env python3
"""
Simple benchmark to compare write throughput between InfluxDB 3 and MySQL.

Usage examples:
  python benchmark.py --mode influx --points 10000 --batch-size 100
  python benchmark.py --mode mysql --points 10000 --batch-size 100
  python benchmark.py --mode both --points 5000 --batch-size 50

Before running:
 - Start Influx only: `docker compose up -d`
 - Start both (Influx + MySQL): `docker compose up -d --profile mysql`
 - Ensure `API_TOKEN` (Influx) and MySQL creds are set in environment or .env
"""
from __future__ import annotations

import argparse
import random
import time
from datetime import datetime, timezone
from typing import List
import numpy as np
import csv
import os
from tqdm import tqdm

from influxdb_client_3 import Point

from db import create_client

import mysql.connector


def parse_args():
    p = argparse.ArgumentParser(description="Benchmark InfluxDB vs MySQL writes")
    p.add_argument("--mode", choices=("influx", "mysql", "both"), default="influx")
    p.add_argument("--points", type=int, default=10000)
    p.add_argument("--batch-size", type=int, default=100)
    p.add_argument("--sensors", type=int, default=100)
    p.add_argument("--measurement", "-m", default="climate")
    p.add_argument("--mysql-host", default="localhost")
    p.add_argument("--mysql-port", type=int, default=3307)
    p.add_argument("--mysql-user", default="bench")
    p.add_argument("--mysql-password", default="benchpwd")
    p.add_argument("--mysql-db", default="benchmark")
    p.add_argument("--output", default=None, help="Path to CSV file to append results")
    return p.parse_args()


def gen_sample(sensor_id: str):
    temperature = round(random.uniform(18.0, 28.0), 1)
    humidity = round(random.uniform(30.0, 70.0), 1)
    ts = datetime.now(timezone.utc)
    return temperature, humidity, ts


def run_influx(points: int, batch_size: int, measurement: str, sensors: int):
    print(f"Running Influx benchmark: points={points} batch_size={batch_size}")
    sensors_list = [f"sensor_{i:03d}" for i in range(sensors)]
    locations = ["office", "kitchen", "bedroom", "living_room"]

    total = 0
    start = time.perf_counter()
    latencies: List[float] = []

    with create_client() as client:
        with tqdm(total=points, desc="Influx", unit="pt") as pbar:
            while total < points:
                batch = []
                take = min(batch_size, points - total)
                for _ in range(take):
                    sensor_id = random.choice(sensors_list)
                    location = random.choice(locations)
                    temp, hum, ts = gen_sample(sensor_id)
                    p = (
                        Point(measurement)
                        .tag("location", location)
                        .tag("sensor_id", sensor_id)
                        .field("temperature", temp)
                        .field("humidity", hum)
                        .time(ts)
                    )
                    batch.append(p)

                t0 = time.perf_counter()
                client.write(record=batch)
                t1 = time.perf_counter()
                latencies.append(t1 - t0)
                total += take
                pbar.update(take)

    elapsed = time.perf_counter() - start
    pts_per_sec = total / elapsed if elapsed > 0 else 0
    if latencies:
        avg_batch = sum(latencies) / len(latencies)
        p50, p95, p99 = (1000.0 * x for x in np.percentile(latencies, [50, 95, 99]))
    else:
        avg_batch = 0.0
        p50 = p95 = p99 = 0.0

    print(f"Influx: wrote {total} points in {elapsed:.3f}s ({pts_per_sec:.1f} pts/s)")
    print(f"Average batch latency: {avg_batch:.4f}s")

    return {
        "db": "influx",
        "points": total,
        "batch_size": batch_size,
        "sensors": sensors,
        "pts_per_sec": pts_per_sec,
        "p50_ms": p50,
        "p95_ms": p95,
        "p99_ms": p99,
        "avg_batch_s": avg_batch,
        "elapsed_s": elapsed,
    }


def ensure_mysql_table(conn, db_name: str):
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
    cur.execute(f"USE {db_name}")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS climate (
            ts DATETIME(6) NOT NULL,
            location VARCHAR(64),
            sensor_id VARCHAR(64),
            temperature DOUBLE,
            humidity DOUBLE,
            PRIMARY KEY (ts, sensor_id)
        )
        """
    )
    conn.commit()
    cur.close()


def run_mysql(points: int, batch_size: int, sensors: int, host: str, port: int, user: str, password: str, database: str):
    print(f"Running MySQL benchmark: points={points} batch_size={batch_size}")
    sensors_list = [f"sensor_{i:03d}" for i in range(sensors)]
    locations = ["office", "kitchen", "bedroom", "living_room"]

    conn = mysql.connector.connect(host=host, port=port, user=user, password=password)
    ensure_mysql_table(conn, database)

    total = 0
    start = time.perf_counter()
    latencies: List[float] = []

    # Use an upsert to avoid failing on duplicate primary-key (ts, sensor_id)
    insert_sql = (
        "INSERT INTO climate (ts, location, sensor_id, temperature, humidity) "
        "VALUES (%s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE temperature=VALUES(temperature), humidity=VALUES(humidity)"
    )
    cur = conn.cursor()

    try:
        with tqdm(total=points, desc="MySQL", unit="pt") as pbar:
            while total < points:
                batch_rows = []
                take = min(batch_size, points - total)
                for _ in range(take):
                    sensor_id = random.choice(sensors_list)
                    location = random.choice(locations)
                    temp, hum, ts = gen_sample(sensor_id)
                    # MySQL expects naive datetime in local timezone; convert to string with microseconds
                    batch_rows.append((ts.strftime("%Y-%m-%d %H:%M:%S.%f"), location, sensor_id, temp, hum))

                t0 = time.perf_counter()
                cur.executemany(insert_sql, batch_rows)
                conn.commit()
                t1 = time.perf_counter()
                latencies.append(t1 - t0)
                total += take
                pbar.update(take)

    finally:
        cur.close()
        conn.close()

    elapsed = time.perf_counter() - start
    pts_per_sec = total / elapsed if elapsed > 0 else 0
    if latencies:
        avg_batch = sum(latencies) / len(latencies)
        p50, p95, p99 = (1000.0 * x for x in np.percentile(latencies, [50, 95, 99]))
    else:
        avg_batch = 0.0
        p50 = p95 = p99 = 0.0

    print(f"MySQL: wrote {total} points in {elapsed:.3f}s ({pts_per_sec:.1f} pts/s)")
    print(f"Average batch latency: {avg_batch:.4f}s")

    return {
        "db": "mysql",
        "points": total,
        "batch_size": batch_size,
        "sensors": sensors,
        "pts_per_sec": pts_per_sec,
        "p50_ms": p50,
        "p95_ms": p95,
        "p99_ms": p99,
        "avg_batch_s": avg_batch,
        "elapsed_s": elapsed,
    }


def main():
    args = parse_args()

    results = []

    if args.mode in ("influx", "both"):
        r = run_influx(args.points, args.batch_size, args.measurement, args.sensors)
        results.append(r)

    if args.mode in ("mysql", "both"):
        r = run_mysql(
            args.points,
            args.batch_size,
            args.sensors,
            host=args.mysql_host,
            port=args.mysql_port,
            user=args.mysql_user,
            password=args.mysql_password,
            database=args.mysql_db,
        )
        results.append(r)

    # Optionally write results to CSV
    if args.output and results:
        fieldnames = [
            "run_id",
            "timestamp",
            "db",
            "points",
            "batch_size",
            "sensors",
            "pts_per_sec",
            "p50_ms",
            "p95_ms",
            "p99_ms",
            "avg_batch_s",
            "elapsed_s",
            "notes",
        ]

        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        is_new = not os.path.exists(args.output)

        with open(args.output, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if is_new:
                writer.writeheader()
            for r in results:
                row = {
                    "run_id": run_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "db": r.get("db"),
                    "points": r.get("points"),
                    "batch_size": r.get("batch_size"),
                    "sensors": r.get("sensors"),
                    "pts_per_sec": r.get("pts_per_sec"),
                    "p50_ms": r.get("p50_ms"),
                    "p95_ms": r.get("p95_ms"),
                    "p99_ms": r.get("p99_ms"),
                    "avg_batch_s": r.get("avg_batch_s"),
                    "elapsed_s": r.get("elapsed_s"),
                    "notes": "",
                }
                writer.writerow(row)


if __name__ == "__main__":
    main()
