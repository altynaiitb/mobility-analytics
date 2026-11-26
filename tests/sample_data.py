import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

BOROUGH_ZONES = {"Manhattan": (161, "Midtown Center"), "Queens": (132, "JFK Airport")}
SQUARES = {161: (-74.00, 40.74), 132: (-73.80, 40.64)}
MONTHS = ("2025-05", "2025-06")


def square(longitude: float, latitude: float, size: float = 0.05) -> str:
    ring = [
        [longitude, latitude],
        [longitude + size, latitude],
        [longitude + size, latitude + size],
        [longitude, latitude + size],
        [longitude, latitude],
    ]
    return json.dumps({"type": "MultiPolygon", "coordinates": [[ring]]})


def hours() -> pd.DatetimeIndex:
    return pd.date_range("2025-05-01", "2025-06-10 23:00", freq="h")


def trips_of_month(month: str, generator: np.random.Generator) -> pd.DataFrame:
    moments = [moment for moment in hours() if moment.strftime("%Y-%m") == month]
    rows = []
    for moment in moments:
        for zone in (161, 132):
            for number in range(1 + moment.hour // 6):
                pickup = moment + pd.Timedelta(minutes=number * 3)
                distance = float(generator.uniform(0.5, 8))
                fare = round(4 + distance * 3, 2)
                rows.append(
                    {
                        "VendorID": 1 + number % 2,
                        "tpep_pickup_datetime": pickup,
                        "tpep_dropoff_datetime": pickup
                        + pd.Timedelta(minutes=float(generator.uniform(5, 30))),
                        "passenger_count": 1,
                        "trip_distance": distance,
                        "PULocationID": zone,
                        "DOLocationID": 161,
                        "payment_type": 1,
                        "fare_amount": fare,
                        "tip_amount": 2.0,
                        "tolls_amount": 0.0,
                        "airport_fee": 1.75 if zone == 132 else 0.0,
                        "total_amount": fare + 4.0,
                    }
                )
    invalid = dict(rows[0], fare_amount=-10.0, total_amount=-5.0)
    stray = dict(rows[1], tpep_pickup_datetime=pd.Timestamp("2009-01-01"))
    return pd.DataFrame([*rows, rows[2], invalid, stray])


def write_parquet(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(frame, preserve_index=False)
    pq.write_table(table, path, coerce_timestamps="us", allow_truncated_timestamps=True)


def write_bronze(root: Path) -> None:
    generator = np.random.default_rng(7)
    for month in MONTHS:
        trips = trips_of_month(month, generator)
        if month == "2025-06":
            trips = trips.rename(columns={"airport_fee": "Airport_fee"}).astype(
                {"passenger_count": "float64"}
            )
        write_parquet(trips, root / "Files" / "taxi" / f"yellow_tripdata_{month}.parquet")

    zones = pd.DataFrame(
        [
            {"LocationID": zone, "Borough": borough, "Zone": name, "service_zone": "Yellow Zone"}
            for borough, (zone, name) in BOROUGH_ZONES.items()
        ]
    )
    (root / "Files" / "reference").mkdir(parents=True, exist_ok=True)
    zones.to_csv(root / "Files" / "reference" / "taxi_zone_lookup.csv", index=False)

    def table(name: str, frame: pd.DataFrame) -> None:
        write_parquet(frame, root / "Tables" / name / "part-0.parquet")

    table(
        "taxi_zone_shapes",
        pd.DataFrame(
            [{"zone_id": zone, "geometry_json": square(*corner)} for zone, corner in SQUARES.items()]
        ),
    )
    readings = []
    for index, (zone, (longitude, latitude)) in enumerate(SQUARES.items()):
        for moment in hours():
            for offset, (parameter, unit, base) in enumerate(
                [("pm25", "µg/m³", 8.0), ("no2", "ppm", 0.015), ("o3", "ppm", 0.03)]
            ):
                readings.append(
                    {
                        "location_id": 100 + index,
                        "location_name": f"Station {zone}",
                        "latitude": latitude + 0.01,
                        "longitude": longitude + 0.01,
                        "sensor_id": 1000 + index * 10 + offset,
                        "parameter": parameter,
                        "unit": unit,
                        "datetime_utc": moment + pd.Timedelta(hours=4),
                        "value": base * (1 + moment.hour / 48),
                    }
                )
    readings.append(dict(readings[0], value=-999.0, sensor_id=9999))
    table("openaq_hourly", pd.DataFrame(readings))
    table(
        "weather_hourly",
        pd.DataFrame(
            [
                {
                    "borough": borough,
                    "observed_at": moment,
                    "temperature_2m": 12 + moment.hour / 3,
                    "relative_humidity_2m": 60.0,
                    "precipitation": 1.0 if moment.day % 5 == 0 else 0.0,
                    "snowfall": 0.0,
                    "wind_speed_10m": 5.0 + moment.hour / 2,
                }
                for borough in ("Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island")
                for moment in hours()
            ]
        ),
    )
    business_days = pd.bdate_range("2025-04-20", "2025-06-10")
    table(
        "ecb_fx",
        pd.DataFrame(
            {
                "TIME_PERIOD": business_days.date,
                "OBS_VALUE": np.linspace(1.10, 1.16, len(business_days)),
            }
        ),
    )
    table(
        "worldbank_gdp",
        pd.DataFrame(
            [
                {"country_code": code, "country_name": code, "year": year, "gdp_usd": value * 1e12}
                for code, base in (("USA", 25.0), ("EMU", 15.0))
                for year, value in ((2023, base), (2024, base * 1.05), (2025, base * 1.1))
            ]
        ),
    )
