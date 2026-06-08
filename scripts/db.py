import os
from pathlib import Path
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3, write_client_options, SYNCHRONOUS

# Load .env placed at the project root (one level above this file)
_DOTENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=_DOTENV_PATH)

# Default write options (synchronous)
WCO = write_client_options(write_options=SYNCHRONOUS)

def create_client(host=None, database=None, token=None):
    """Create and return an InfluxDBClient3 instance.

    Values are taken from parameters if provided, otherwise from environment:
    - `HOST` (default: http://localhost:8181)
    - `DATABASE` (default: my_database_demo)
    - `API_TOKEN` or `TOKEN` (no default; raises if missing)
    """
    host = host or os.environ.get("HOST", "http://localhost:8181")
    database = database or os.environ.get("DATABASE", "my_database_demo")
    token = token or os.environ.get("API_TOKEN") or os.environ.get("TOKEN")

    if not token:
        raise RuntimeError(
            "InfluxDB token not set. Set API_TOKEN in .env or environment.")

    return InfluxDBClient3(
        host=host,
        database=database,
        token=token,
        write_client_options=WCO,
    )
