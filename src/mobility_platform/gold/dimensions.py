from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from mobility_platform.geo import find_zone

AIRPORT_ZONE_IDS = (1, 132, 138)


def build_dim_date(spark, first_date, last_date) -> DataFrame:
    calendar = spark.range(1).select(
        F.explode(F.sequence(F.lit(first_date), F.lit(last_date), F.expr("INTERVAL 1 DAY"))).alias("date")
    )
    season = (
        F.when(F.month("date").isin(12, 1, 2), "Winter")
        .when(F.month("date").isin(3, 4, 5), "Spring")
        .when(F.month("date").isin(6, 7, 8), "Summer")
        .otherwise("Autumn")
    )
    return calendar.select(
        F.date_format("date", "yyyyMMdd").cast("int").alias("date_key"),
        "date",
        F.year("date").alias("year"),
        F.quarter("date").alias("quarter"),
        F.month("date").alias("month"),
        F.date_format("date", "MMMM").alias("month_name"),
        F.dayofmonth("date").alias("day"),
        F.dayofweek("date").alias("day_of_week"),
        F.date_format("date", "EEEE").alias("day_name"),
        F.dayofweek("date").isin(1, 7).alias("is_weekend"),
        season.alias("season"),
    )


def build_dim_zone(zones: DataFrame) -> DataFrame:
    return zones.select(
        F.col("zone_id").alias("zone_key"),
        "borough",
        "zone_name",
        "service_zone",
        F.col("zone_id").isin(*AIRPORT_ZONE_IDS).alias("is_airport"),
    )


def build_dim_fx(dim_date: DataFrame, rates: DataFrame) -> DataFrame:
    history = Window.orderBy("date").rowsBetween(Window.unboundedPreceding, Window.currentRow)
    joined = dim_date.select("date").join(
        rates.select(F.col("rate_date").alias("date"), "usd_per_eur"), "date", "full"
    )
    upcoming = Window.orderBy("date").rowsBetween(Window.currentRow, Window.unboundedFollowing)
    filled = joined.select(
        "date",
        F.coalesce(
            F.last("usd_per_eur", ignorenulls=True).over(history),
            F.first("usd_per_eur", ignorenulls=True).over(upcoming),
        ).alias("usd_per_eur"),
        F.col("usd_per_eur").isNull().alias("is_forward_filled"),
    )
    return filled.join(dim_date.select("date", "date_key"), "date").select(
        "date_key", "usd_per_eur", "is_forward_filled"
    )


def build_dim_gdp(gdp: DataFrame) -> DataFrame:
    previous = Window.partitionBy("country_code").orderBy("year")
    return gdp.select(
        F.row_number().over(Window.orderBy("country_code", "year")).alias("gdp_key"),
        "country_code",
        "country_name",
        "year",
        "gdp_usd",
        ((F.col("gdp_usd") / F.lag("gdp_usd").over(previous) - 1) * 100).alias("gdp_growth_pct"),
    )


def build_dim_location(spark, air_quality: DataFrame, shapes: DataFrame, dim_zone: DataFrame) -> DataFrame:
    stations = (
        air_quality.groupBy("location_id")
        .agg(
            F.first("location_name", ignorenulls=True).alias("location_name"),
            F.first("latitude", ignorenulls=True).alias("latitude"),
            F.first("longitude", ignorenulls=True).alias("longitude"),
        )
        .collect()
    )
    polygons = [(row.zone_id, row.geometry_json) for row in shapes.collect()]
    rows = [
        (
            station.location_id,
            station.location_name,
            station.latitude,
            station.longitude,
            find_zone(polygons, station.longitude, station.latitude),
        )
        for station in stations
        if station.latitude is not None and station.longitude is not None
    ]
    schema = "location_key bigint, location_name string, latitude double, longitude double, zone_key int"
    located = spark.createDataFrame(rows, schema).filter(F.col("zone_key").isNotNull())
    return located.join(dim_zone.select("zone_key", "borough"), "zone_key").select(
        "location_key", "location_name", "latitude", "longitude", "zone_key", "borough"
    )
