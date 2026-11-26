import os
from pathlib import Path

import pandas as pd
import psycopg
import pytest

from mobility_services.lakehouse import LakehouseReader
from mobility_services.settings import load_settings
from mobility_services.weather_sync.job import sync_once, to_utc

DSN = os.environ.get("TEST_TIMESCALE_DSN")


def test_local_time_is_converted_to_utc_without_duplicate_keys():
    frame = pd.DataFrame(
        {
            "borough": ["Queens"] * 3,
            "observed_at": pd.to_datetime(["2025-03-09 02:00", "2025-03-09 03:00", "2025-06-01 12:00"]),
        }
    )
    converted = to_utc(frame)
    assert len(converted) == 2
    assert str(converted["observed_at"].iloc[-1]) == "2025-06-01 16:00:00+00:00"


@pytest.mark.skipif(not DSN, reason="TEST_TIMESCALE_DSN is not set")
def test_synchronization_is_idempotent(delta_root):
    schema = Path("infra/timescale/init.sql").read_text(encoding="utf-8")
    with psycopg.connect(DSN, autocommit=True) as connection:
        connection.execute("DROP TABLE IF EXISTS weather_enriched")
        timescale = connection.execute(
            "SELECT 1 FROM pg_available_extensions WHERE name = 'timescaledb'"
        ).fetchone()
        if not timescale:
            schema = schema[schema.index("CREATE TABLE") : schema.index("SELECT create_hypertable")]
        connection.execute(schema)
    settings = load_settings(
        {"LAKEHOUSE_MODE": "local", "LAKEHOUSE_LOCAL_PATH": str(delta_root), "TIMESCALE_DSN": DSN}
    )
    reader = LakehouseReader(settings)
    first = sync_once(settings, reader)
    assert first > 0
    assert sync_once(settings, reader) == 0
    with psycopg.connect(DSN, autocommit=True) as connection:
        connection.execute(
            "UPDATE weather_enriched SET trip_count = -1 WHERE borough = 'Queens' AND observed_at = "
            "(SELECT MIN(observed_at) FROM weather_enriched)"
        )
    assert sync_once(settings, reader) == 1
