import os
import pandas as pd
from datetime import datetime, timezone
from influxdb_client_3 import Point
import random
import time
from tqdm import tqdm

from db import create_client

table_name = "climate"

# ============== Write One point to DB ============== #
# Create a point with tags, fields, and timestamp
temperature = round(random.uniform(15.0, 30.0), 1)
humidity = round(random.uniform(30.0, 70.0), 1)
point = Point(table_name) \
    .tag("location", "office") \
    .tag("sensor_id", "sensor_001") \
    .field("temperature", temperature) \
    .field("humidity", humidity) \
    .time(datetime.now(timezone.utc))

with create_client() as client:
    # Write the point
    client.write(record=point)


# ============== Batch write to DB ============== #
points = []
locations = ["office", "kitchen", "bedroom", "living_room"]
num_points = random.randint(100, 10000)  # Generate between 100 and 10000 points

# Generate sample data points
for i in range(num_points):
    point = Point(table_name) \
        .tag("location", random.choice(locations)) \
        .tag("sensor_id", f"sensor_{i:03d}") \
        .field("temperature", round(random.uniform(18.0, 28.0), 1)) \
        .field("humidity", round(random.uniform(30.0, 70.0), 1)) \
        .time(datetime.now(timezone.utc))
    points.append(point)

with create_client() as client:    
    # Write all points in batch
    client.write(record=points)
    
# ============== Query 10 reading from DB ============== #
with create_client() as client:
    # Simple SELECT query
    query = """
    SELECT humidity, temperature 
    FROM climate
    ORDER BY time DESC
    LIMIT 10
    """
    
    try:
        result = client.query(query)
        df = result.to_pandas()
        print("Latest 10 humidity and temperature readings:")
        print(df.to_string(index=False))
    except Exception as e:
        print(f"Query error: {e}")


# ============== Aggregation Query from DB ============== #
with create_client() as client:
    # Aggregation query with GROUP BY
    query = """
    SELECT 
        location,
        AVG(temperature) as avg_temperature,
        MIN(temperature) as min_temperature,
        MAX(temperature) as max_temperature,
        COUNT(*) as measurement_count
    FROM climate
    WHERE time >= NOW() - INTERVAL '1 hour'
    GROUP BY location
    ORDER BY avg_temperature DESC
    """
    
    try:
        result = client.query(query)
        df = result.to_pandas()
        print("Temperature statistics by location (last hour):")
        print(df.to_string(index=False))
    except Exception as e:
        print(f"Aggregation query error: {e}")
