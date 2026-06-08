#!/usr/bin/env python3
"""
sensor_generator.py

Continuously simulate sensor data and write to InfluxDB 3 using the
project's `create_client()` helper.

Run `python sensor_generator.py --help` for options.
"""
from __future__ import annotations

import argparse
import logging
import random
import signal
import time
from datetime import datetime, timezone
from typing import Dict

from influxdb_client_3 import Point

from db import create_client


def parse_args():
    p = argparse.ArgumentParser(
        description="Continuous sensor data generator for InfluxDB 3"
    )
    p.add_argument("--measurement", "-m", default="climate", help="measurement/table name")
    p.add_argument("--sensors", "-n", type=int, default=100, help="number of distinct sensors")
    p.add_argument(
        "--locations",
        "-L",
        default="office,kitchen,bedroom,living_room",
        help="comma-separated list of locations",
    )
    p.add_argument("--batch-size", "-b", type=int, default=50, help="points per write")
    p.add_argument("--interval", "-i", type=float, default=1.0, help="seconds between batches")
    p.add_argument(
        "--max-points",
        type=int,
        default=0,
        help="stop after this many total points (0 = run forever)",
    )
    p.add_argument("--seed", type=int, default=None, help="random seed")
    p.add_argument("--start-temp", type=float, default=20.0, help="initial temperature baseline")
    p.add_argument("--temp-drift", type=float, default=0.5, help="max temp change per step")
    return p.parse_args()


def init_sensor_states(n: int, start_temp: float = 20.0) -> Dict[str, Dict[str, float]]:
    states: Dict[str, Dict[str, float]] = {}
    for i in range(n):
        states[f"sensor_{i:03d}"] = {
            "temperature": round(random.uniform(start_temp - 2.0, start_temp + 2.0), 1),
            "humidity": round(random.uniform(30.0, 70.0), 1),
        }
    return states


def step_state(states: Dict[str, Dict[str, float]], sensor_id: str, temp_drift: float = 0.5):
    s = states[sensor_id]
    s["temperature"] = round(s["temperature"] + random.uniform(-temp_drift, temp_drift), 1)
    s["temperature"] = max(-50.0, min(60.0, s["temperature"]))
    s["humidity"] = round(s["humidity"] + random.uniform(-2.0, 2.0), 1)
    s["humidity"] = max(0.0, min(100.0, s["humidity"]))
    return s["temperature"], s["humidity"]


def build_point(measurement: str, sensor_id: str, location: str, temperature: float, humidity: float) -> Point:
    return (
        Point(measurement)
        .tag("location", location)
        .tag("sensor_id", sensor_id)
        .field("temperature", temperature)
        .field("humidity", humidity)
        .time(datetime.now(timezone.utc))
    )


def main() -> None:
    args = parse_args()
    if args.seed is not None:
        random.seed(args.seed)

    locations = [l.strip() for l in args.locations.split(",") if l.strip()]
    if not locations:
        locations = ["office", "kitchen", "bedroom", "living_room"]

    states = init_sensor_states(args.sensors, start_temp=args.start_temp)
    total_sent = 0
    stop = False

    def _signal_handler(sig, frame):
        nonlocal stop
        logging.info("Shutdown signal received, stopping generator...")
        stop = True

    signal.signal(signal.SIGINT, _signal_handler)
    try:
        signal.signal(signal.SIGTERM, _signal_handler)
    except Exception:
        # Windows may not support SIGTERM in the same way; ignore if unavailable
        pass

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    logging.info(
        "Starting sensor generator: measurement=%s sensors=%d batch=%d interval=%.2fs",
        args.measurement,
        args.sensors,
        args.batch_size,
        args.interval,
    )

    with create_client() as client:
        try:
            while not stop:
                points = []
                for _ in range(args.batch_size):
                    sensor_id = random.choice(list(states.keys()))
                    location = random.choice(locations)
                    temp, hum = step_state(states, sensor_id, temp_drift=args.temp_drift)
                    points.append(build_point(args.measurement, sensor_id, location, temp, hum))
                    total_sent += 1
                    if args.max_points and total_sent >= args.max_points:
                        stop = True
                        break

                if points:
                    client.write(record=points)
                    logging.info("Wrote %d points (total=%d)", len(points), total_sent)

                if not stop:
                    time.sleep(args.interval)

        except Exception:
            logging.exception("Generator encountered an error")
        finally:
            logging.info("Generator stopped. Total points sent: %d", total_sent)


if __name__ == "__main__":
    main()
