from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

POLLUTANTS = ("pm25", "no2", "o3")


def hourly_zone_demand(trips: DataFrame) -> DataFrame:
    return trips.groupBy(
        F.col("pickup_zone_id").alias("zone_key"),
        F.date_trunc("hour", "pickup_at").alias("observed_at"),
    ).agg(F.count(F.lit(1)).alias("trip_count"), F.sum("fare_amount_usd").alias("fare_usd"))


def hourly_pollution(air_quality: DataFrame, dim_location: DataFrame, level: str) -> DataFrame:
    located = air_quality.join(
        dim_location.select(F.col("location_key").alias("location_id"), level), "location_id"
    )
    return (
        located.groupBy(level, F.date_trunc("hour", "measured_at").alias("observed_at"))
        .pivot("parameter", list(POLLUTANTS))
        .agg(F.avg("value"))
    )


def build_weather_enriched_hourly(
    weather: DataFrame, trips: DataFrame, air_quality: DataFrame, dim_zone: DataFrame, dim_location: DataFrame
) -> DataFrame:
    demand = (
        hourly_zone_demand(trips)
        .join(dim_zone.select("zone_key", "borough"), "zone_key")
        .groupBy("borough", "observed_at")
        .agg(F.sum("trip_count").alias("trip_count"), F.sum("fare_usd").alias("fare_usd"))
    )
    pollution = hourly_pollution(air_quality, dim_location, "borough")
    coverage = demand.agg(F.min("observed_at").alias("first"), F.max("observed_at").alias("last"))
    temperature = F.col("temperature_c")
    condition = (
        F.when(F.col("snowfall_cm") > 0, "snow").when(F.col("precipitation_mm") > 0, "rain").otherwise("dry")
    )
    band = (
        F.when(temperature < 0, "freezing")
        .when(temperature < 10, "cold")
        .when(temperature < 20, "mild")
        .when(temperature < 28, "warm")
        .otherwise("hot")
    )
    covered = weather.join(
        F.broadcast(coverage),
        (F.col("observed_at") >= F.col("first")) & (F.col("observed_at") <= F.col("last")),
    )
    return (
        covered.select(
            "borough",
            "observed_at",
            "temperature_c",
            F.round(temperature * 9 / 5 + 32, 2).alias("temperature_f"),
            "relative_humidity_pct",
            "precipitation_mm",
            "snowfall_cm",
            "wind_speed_kmh",
            condition.alias("weather_condition"),
            band.alias("temperature_band"),
            "is_weekend",
            "is_rush_hour",
        )
        .join(demand, ["borough", "observed_at"], "left")
        .join(pollution, ["borough", "observed_at"], "left")
        .fillna(0, ["trip_count", "fare_usd"])
    )


def correlate(frame: DataFrame, groups: list[str]) -> DataFrame:
    long_format = frame.unpivot([*groups, "trip_count"], list(POLLUTANTS), "parameter", "value").filter(
        F.col("value").isNotNull()
    )
    return long_format.groupBy(*groups, "parameter").agg(
        F.corr("trip_count", "value").alias("correlation"),
        F.count(F.lit(1)).alias("sample_size"),
        F.avg("trip_count").alias("avg_trip_count"),
        F.avg("value").alias("avg_value"),
    )


def build_correlation_borough_hour(enriched: DataFrame) -> DataFrame:
    return correlate(
        enriched.withColumn("hour", F.hour("observed_at")).filter(F.col("trip_count") > 0),
        ["borough", "hour"],
    )


def build_correlation_zone(trips: DataFrame, air_quality: DataFrame, dim_location: DataFrame) -> DataFrame:
    joined = hourly_zone_demand(trips).join(
        hourly_pollution(air_quality, dim_location, "zone_key"), ["zone_key", "observed_at"]
    )
    return correlate(joined, ["zone_key"])


def build_revenue_fx_monthly(fact_taxi: DataFrame, dim_fx: DataFrame, dim_date: DataFrame) -> DataFrame:
    monthly = (
        fact_taxi.join(dim_date.select("date_key", "year", "month"), "date_key")
        .join(dim_fx.select("date_key", "usd_per_eur"), "date_key")
        .groupBy("year", "month")
        .agg(
            F.sum("trip_count").alias("trip_count"),
            F.sum("total_amount_usd").cast("double").alias("revenue_usd"),
            F.sum("total_amount_eur").cast("double").alias("revenue_eur"),
        )
        .withColumn("avg_usd_per_eur", F.col("revenue_usd") / F.col("revenue_eur"))
    )
    baseline = F.first("avg_usd_per_eur").over(
        Window.orderBy("year", "month").rowsBetween(Window.unboundedPreceding, Window.currentRow)
    )
    return (
        monthly.withColumn("baseline_usd_per_eur", baseline)
        .withColumn("avg_revenue_per_trip_usd", F.col("revenue_usd") / F.col("trip_count"))
        .withColumn("avg_revenue_per_trip_eur", F.col("revenue_eur") / F.col("trip_count"))
        .withColumn("revenue_eur_constant_rate", F.col("revenue_usd") / F.col("baseline_usd_per_eur"))
        .withColumn("fx_effect_eur", F.col("revenue_eur") - F.col("revenue_eur_constant_rate"))
    )


def build_yearly_trends(
    fact_taxi: DataFrame, fact_air: DataFrame, dim_date: DataFrame, dim_gdp: DataFrame
) -> DataFrame:
    years = dim_date.select("date_key", "year")
    mobility = (
        fact_taxi.join(years, "date_key")
        .groupBy("year")
        .agg(
            (F.sum("trip_count") / F.countDistinct("date_key")).alias("avg_daily_trips"),
            (F.sum("total_amount_usd").cast("double") / F.countDistinct("date_key")).alias(
                "avg_daily_revenue_usd"
            ),
            F.countDistinct("date_key").alias("days_with_trips"),
        )
    )
    weighted = F.sum(F.col("avg_value") * F.col("measurement_count")) / F.sum("measurement_count")
    environment = (
        fact_air.join(years, "date_key").groupBy("year").pivot("parameter", list(POLLUTANTS)).agg(weighted)
    )
    economy = dim_gdp.filter(F.col("country_code") == "USA").select(
        "year", F.col("gdp_usd").alias("usa_gdp_usd"), F.col("gdp_growth_pct").alias("usa_gdp_growth_pct")
    )
    return mobility.join(environment, "year", "full").join(economy, "year", "left")
