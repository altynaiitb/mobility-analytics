import argparse
import logging
import time

import pandas as pd
import psycopg

from mobility_services.lakehouse import LakehouseReader
from mobility_services.settings import Settings, load_settings
from mobility_services.weather_sync.repository import COLUMNS, KEYS, upsert

SOURCE_TIMEZONE = "America/New_York"

logger = logging.getLogger("weather_sync")


def to_utc(frame: pd.DataFrame) -> pd.DataFrame:
    moments = pd.to_datetime(frame["observed_at"])
    if moments.dt.tz is not None:
        moments = moments.dt.tz_localize(None)
    localized = moments.dt.tz_localize(
        SOURCE_TIMEZONE, ambiguous=[True] * len(moments), nonexistent="shift_forward"
    )
    converted = frame.assign(observed_at=localized.dt.tz_convert("UTC"))
    return converted.drop_duplicates(subset=list(KEYS), keep="last")


def sync_once(settings: Settings, reader: LakehouseReader) -> int:
    frame = to_utc(reader.read("gold", "weather_enriched_hourly", columns=list(COLUMNS)))
    with psycopg.connect(settings.timescale_dsn, autocommit=True) as connection:
        changed = upsert(connection, frame)
    logger.info("Read %s rows, inserted or updated %s", len(frame), changed)
    return changed


def run_forever(settings: Settings, reader: LakehouseReader, sleep=time.sleep) -> None:
    while True:
        try:
            sync_once(settings, reader)
        except Exception:
            logger.exception("Synchronization failed, the next attempt follows the schedule")
        sleep(settings.sync_interval_minutes * 60)


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy enriched weather data into TimescaleDB")
    parser.add_argument("--once", action="store_true")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    settings = load_settings()
    reader = LakehouseReader(settings)
    if options.once:
        sync_once(settings, reader)
    else:
        run_forever(settings, reader)


if __name__ == "__main__":
    main()
