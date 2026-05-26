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
    p.add_argument("--mysql-port", type=int, default=3306)
    p.add_argument("--mysql-user", default="bench")
    p.add_argument("--mysql-password", default="benchpwd")
    p.add_argument("--mysql-db", default="benchmark")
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

    elapsed = time.perf_counter() - start
    pts_per_sec = total / elapsed if elapsed > 0 else 0
    print(f"Influx: wrote {total} points in {elapsed:.3f}s ({pts_per_sec:.1f} pts/s)")
    if latencies:
        avg_batch = sum(latencies) / len(latencies)
        print(f"Average batch latency: {avg_batch:.4f}s")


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

    finally:
        cur.close()
        conn.close()

    elapsed = time.perf_counter() - start
    pts_per_sec = total / elapsed if elapsed > 0 else 0
    print(f"MySQL: wrote {total} points in {elapsed:.3f}s ({pts_per_sec:.1f} pts/s)")
    if latencies:
        avg_batch = sum(latencies) / len(latencies)
        print(f"Average batch latency: {avg_batch:.4f}s")


def main():
    args = parse_args()

    if args.mode in ("influx", "both"):
        run_influx(args.points, args.batch_size, args.measurement, args.sensors)

    if args.mode in ("mysql", "both"):
        run_mysql(
            args.points,
            args.batch_size,
            args.sensors,
            host=args.mysql_host,
            port=args.mysql_port,
            user=args.mysql_user,
            password=args.mysql_password,
            database=args.mysql_db,
        )


if __name__ == "__main__":
    main()
