from pyspark.sql import functions as F

from mobility_platform.gold import analytics, dimensions, facts
from mobility_platform.io import Lakehouse


def run_gold(silver: Lakehouse, gold: Lakehouse) -> list[str]:
    spark = silver.spark
    trips = silver.read_table("taxi_trips")
    air_quality = silver.read_table("air_quality")
    weather = silver.read_table("weather")

    bounds = (
        trips.select("date")
        .unionByName(air_quality.select("date"))
        .unionByName(weather.select("date"))
        .agg(F.min("date").alias("first"), F.max("date").alias("last"))
        .first()
    )
    written: list[str] = []

    def publish(name, frame):
        gold.write_table(frame, name)
        written.append(name)
        return gold.read_table(name)

    dim_date = publish("dim_date", dimensions.build_dim_date(spark, bounds.first, bounds.last))
    dim_zone = publish("dim_zone", dimensions.build_dim_zone(silver.read_table("taxi_zones")))
    dim_fx = publish("dim_fx", dimensions.build_dim_fx(dim_date, silver.read_table("fx_rates")))
    dim_gdp = publish("dim_gdp", dimensions.build_dim_gdp(silver.read_table("gdp")))
    dim_location = publish(
        "dim_location",
        dimensions.build_dim_location(spark, air_quality, silver.read_table("zone_shapes"), dim_zone),
    )
    fact_taxi = publish("fact_taxi_daily", facts.build_fact_taxi_daily(trips, dim_fx))
    fact_air = publish(
        "fact_air_quality_daily", facts.build_fact_air_quality_daily(air_quality, dim_location)
    )
    publish("fact_weather_daily", facts.build_fact_weather_daily(weather))
    enriched = publish(
        "weather_enriched_hourly",
        analytics.build_weather_enriched_hourly(weather, trips, air_quality, dim_zone, dim_location),
    )
    publish("correlation_borough_hour", analytics.build_correlation_borough_hour(enriched))
    publish("correlation_zone", analytics.build_correlation_zone(trips, air_quality, dim_location))
    publish("revenue_fx_monthly", analytics.build_revenue_fx_monthly(fact_taxi, dim_fx, dim_date))
    publish("yearly_trends", analytics.build_yearly_trends(fact_taxi, fact_air, dim_date, dim_gdp))
    return written
