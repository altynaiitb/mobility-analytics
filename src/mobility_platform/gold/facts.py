from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def money(column: F.Column) -> F.Column:
    return F.round(column, 2).cast("decimal(18,2)")


def build_fact_taxi_daily(trips: DataFrame, dim_fx: DataFrame) -> DataFrame:
    daily = trips.groupBy("date_key", F.col("pickup_zone_id").alias("zone_key")).agg(
        F.count(F.lit(1)).alias("trip_count"),
        F.sum("passenger_count").alias("passenger_count"),
        F.sum("trip_distance_miles").alias("total_distance_miles"),
        F.sum("trip_duration_min").alias("total_duration_min"),
        F.sum("fare_amount_usd").alias("fare_usd"),
        F.sum("tip_amount_usd").alias("tip_usd"),
        F.sum("total_amount_usd").alias("total_usd"),
    )
    return daily.join(dim_fx.select("date_key", "usd_per_eur"), "date_key", "left").select(
        "date_key",
        "zone_key",
        "trip_count",
        "passenger_count",
        F.round("total_distance_miles", 2).alias("total_distance_miles"),
        F.round("total_duration_min", 2).alias("total_duration_min"),
        money(F.col("fare_usd")).alias("fare_amount_usd"),
        money(F.col("tip_usd")).alias("tip_amount_usd"),
        money(F.col("total_usd")).alias("total_amount_usd"),
        money(F.col("total_usd") / F.col("usd_per_eur")).alias("total_amount_eur"),
        money(F.col("fare_usd") / F.col("trip_count")).alias("avg_fare_usd"),
        F.round(F.col("total_duration_min") / F.col("trip_count"), 2).alias("avg_duration_min"),
    )


def build_fact_air_quality_daily(air_quality: DataFrame, dim_location: DataFrame) -> DataFrame:
    located = air_quality.join(
        dim_location.select(F.col("location_key").alias("location_id"), "zone_key"), "location_id"
    )
    return located.groupBy(
        "date_key", F.col("location_id").alias("location_key"), "zone_key", "parameter", "unit"
    ).agg(
        F.avg("value").alias("avg_value"),
        F.min("value").alias("min_value"),
        F.max("value").alias("max_value"),
        F.count(F.lit(1)).alias("measurement_count"),
    )


def build_fact_weather_daily(weather: DataFrame) -> DataFrame:
    return weather.groupBy("date_key", "borough").agg(
        F.avg("temperature_c").alias("avg_temperature_c"),
        F.min("temperature_c").alias("min_temperature_c"),
        F.max("temperature_c").alias("max_temperature_c"),
        F.sum("precipitation_mm").alias("precipitation_mm"),
        F.sum("snowfall_cm").alias("snowfall_cm"),
        F.avg("wind_speed_kmh").alias("avg_wind_speed_kmh"),
        F.avg("relative_humidity_pct").alias("avg_relative_humidity_pct"),
    )
