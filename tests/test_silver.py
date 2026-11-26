import pytest
from pyspark.sql import functions as F

from tests.sample_data import trips_of_month


def test_taxi_trips_are_cleaned_and_deduplicated(lakehouses):
    import numpy as np

    trips = lakehouses["silver"].read_table("taxi_trips")
    generator = np.random.default_rng(7)
    expected = sum(len(trips_of_month(month, generator)) - 3 for month in ("2025-05", "2025-06"))
    assert trips.count() == expected
    assert trips.filter("fare_amount_usd < 0 OR year(pickup_at) < 2025").count() == 0
    assert {row.pickup_month for row in trips.select("pickup_month").distinct().collect()} == {
        "2025-05",
        "2025-06",
    }


def test_schema_drift_between_months_is_unified(lakehouses):
    trips = lakehouses["silver"].read_table("taxi_trips")
    fees = trips.filter("pickup_zone_id = 132").groupBy("pickup_month").agg(F.max("airport_fee_usd"))
    assert {row[1] for row in fees.collect()} == {1.75}
    assert dict(trips.dtypes)["passenger_count"] == "int"
    assert dict(trips.dtypes)["pickup_at"] == "timestamp"


def test_wall_clock_time_and_calendar_columns(lakehouses):
    trips = lakehouses["silver"].read_table("taxi_trips")
    first = trips.orderBy("pickup_at").selectExpr("cast(pickup_at as string)", "date_key", "hour").first()
    assert tuple(first) == ("2025-05-01 00:00:00", 20250501, 0)


def test_air_quality_units_and_local_time(lakehouses):
    air = lakehouses["silver"].read_table("air_quality")
    assert air.filter("value < 0").count() == 0
    no2 = air.filter("parameter = 'no2'").orderBy("measured_at").first()
    assert no2.unit == "ppb"
    assert no2.value == pytest.approx(15.0)
    assert (no2.hour, no2.date_key) == (0, 20250501)


def test_silver_keys_are_unique(lakehouses):
    for table, keys in {
        "air_quality": ["sensor_id", "measured_at_utc"],
        "weather": ["borough", "observed_at"],
        "gdp": ["country_code", "year"],
        "fx_rates": ["rate_date"],
    }.items():
        frame = lakehouses["silver"].read_table(table)
        assert frame.count() == frame.select(*keys).distinct().count()
