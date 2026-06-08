# InfluxDB 3 — Local Docker Compose

## Overview

Run a local InfluxDB 3 core node and the InfluxDB UI (explorer) via Docker Compose.

## Prerequisites

- Docker / Docker Desktop.
- Ports: 8181 (InfluxDB core), 8888 (UI).

## Quick start

1. Start services:

    ```bash
    docker compose -f compose.yml up -d
    ```

2. Create an admin token (copy the token string from the command output):

    ```bash
    docker exec influxdb3-core influxdb3 create token --admin
    ```

3. Save the token into the UI config:

    Open `.influxdb3-ui/config/config.json` and set `DEFAULT_API_TOKEN` to the token string you copied. Example:

    ```json
    {
    "DEFAULT_INFLUX_SERVER": "http://influxdb3-core:8181",
    "DEFAULT_INFLUX_DATABASE": "mydb",
    "DEFAULT_API_TOKEN": "PASTE_ADMIN_TOKEN_HERE",
    "DEFAULT_SERVER_NAME": "Local InfluxDB 3"
    }
    ```

4. Copy `.env.example` to `.env` and set `API_TOKEN` from the last step (Influx) and MySQL credentials as needed.

    ```bash
    cp .env.example .env
    # then edit .env and set API_TOKEN and MySQL credentials as needed
    ```

    ```powershell
    Copy-Item .env.example .env
    # then edit .env and set API_TOKEN and MySQL credentials as needed
    ```

5. Restart the explorer to pick up the new config:

    ```bash
    docker compose restart influxdb3-explorer
    ```

## Access

- UI (Explorer): <http://localhost:8888>
- API (InfluxDB 3 core): <http://localhost:8181>

## Notes

- Treat the admin token as a secret.
- Data and UI config persistence are stored under `./.influxdb3` and `./.influxdb3-ui` per `compose.yml`.

## Tutorial

See the step-by-step tutorial that explains how this repo works and
how to use InfluxDB 3 with the included Python examples: [TUTORIAL.md](TUTORIAL.md)

## Sensor generator

Use the provided `sensor_generator.py` to continuously simulate sensors
and write data into the local InfluxDB core brought up by the compose setup.

Example (PowerShell):

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python sensor_generator.py --sensors 200 --batch-size 100 --interval 1
```

Example (bash/macOS):

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python sensor_generator.py --sensors 200 --batch-size 100 --interval 1
```

The generator reads `API_TOKEN` (or `TOKEN`) and other connection values via
the project's `.env` / environment variables as described above.

## Benchmarking Influx vs MySQL

You can optionally run a MySQL container alongside InfluxDB and run a
simple write benchmark comparing throughput.

- Start only Influx (default):

```bash
docker compose -f compose.yml up -d
```

- Start Influx + MySQL (use the `mysql` profile):

```bash
docker compose -f compose.yml --profile mysql up -d
```

- Copy `.env.example` to `.env` and set `API_TOKEN` (Influx) and MySQL
    credentials as needed.

- Run the benchmark (examples):

```bash
# Influx-only benchmark
python benchmark.py --mode influx --points 10000 --batch-size 100

# MySQL-only benchmark
python benchmark.py --mode mysql --points 10000 --batch-size 100

# Run both sequentially
python benchmark.py --mode both --points 5000 --batch-size 50
```

The `benchmark.py` script writes synthetic `climate` readings into the
target database and prints throughput statistics. For reliable results,
make sure the containers are started and credentials are set in `.env`.

## Orchestrated runs and plotting

Use `scripts/run_benchmarks.py` to run the benchmark against multiple DBs
and append results to a CSV in `results/`:

```bash
python scripts/run_benchmarks.py --db influx,mysql --points 100000 --batch-size 100 --output results/benchmark_results.csv
```

After you have CSV results in `results/`, generate plots with:

```bash
python scripts/plot_results.py --input results/*.csv --output plots/ --plots throughput,latency
```

Generated PNGs will be written to the `plots/` directory.
