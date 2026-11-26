import pytest
from pyspark.sql import functions as F


def test_every_gold_table_has_rows(lakehouses):
    for name in (
        "dim_date",
        "dim_zone",
        "dim_fx",
        "dim_gdp",
        "dim_location",
        "fact_taxi_daily",
        "fact_air_quality_daily",
        "fact_weather_daily",
        "weather_enriched_hourly",
        "correlation_borough_hour",
        "correlation_zone",
        "revenue_fx_monthly",
        "yearly_trends",
    ):
        assert lakehouses["gold"].read_table(name).count() > 0, name


def test_dimension_keys_are_unique_and_facts_reference_them(lakehouses):
    gold = lakehouses["gold"]
    for table, key in {
        "dim_date": "date_key",
        "dim_zone": "zone_key",
        "dim_fx": "date_key",
        "dim_gdp": "gdp_key",
        "dim_location": "location_key",
    }.items():
        frame = gold.read_table(table)
        assert frame.count() == frame.select(key).distinct().count(), table
    for fact in ("fact_taxi_daily", "fact_air_quality_daily"):
        frame = gold.read_table(fact)
        assert frame.join(gold.read_table("dim_date"), "date_key", "left_anti").count() == 0
        assert frame.join(gold.read_table("dim_zone"), "zone_key", "left_anti").count() == 0


def test_daily_facts_preserve_totals(lakehouses):
    trips = lakehouses["silver"].read_table("taxi_trips")
    fact = lakehouses["gold"].read_table("fact_taxi_daily")
    assert fact.agg(F.sum("trip_count")).first()[0] == trips.count()
    row = fact.first()
    rate = lakehouses["gold"].read_table("dim_fx").filter(F.col("date_key") == row.date_key).first()
    assert float(row.total_amount_eur) == pytest.approx(
        float(row.total_amount_usd) / rate.usd_per_eur, abs=0.01
    )


def test_fx_is_forward_filled_for_weekends(lakehouses):
    fx = {row.date_key: row for row in lakehouses["gold"].read_table("dim_fx").collect()}
    assert fx[20250503].is_forward_filled
    assert fx[20250503].usd_per_eur == fx[20250502].usd_per_eur
    assert all(row.usd_per_eur is not None for row in fx.values())


def test_stations_are_mapped_to_zones(lakehouses):
    locations = lakehouses["gold"].read_table("dim_location").collect()
    assert {(row.location_key, row.zone_key, row.borough) for row in locations} == {
        (100, 161, "Manhattan"),
        (101, 132, "Queens"),
    }


def test_enriched_weather_has_one_row_per_borough_hour(lakehouses):
    enriched = lakehouses["gold"].read_table("weather_enriched_hourly")
    assert enriched.count() == enriched.select("borough", "observed_at").distinct().count()
    assert enriched.filter("borough = 'Manhattan' AND trip_count > 0 AND pm25 IS NOT NULL").count() > 500
    assert {row[0] for row in enriched.select("weather_condition").distinct().collect()} == {"dry", "rain"}


def test_correlations_and_trends(lakehouses):
    gold = lakehouses["gold"]
    assert gold.read_table("correlation_zone").filter("abs(correlation) > 1.000001").count() == 0
    trend = gold.read_table("yearly_trends").filter("year = 2025").first()
    assert trend.usa_gdp_growth_pct == pytest.approx((1.1 / 1.05 - 1) * 100)
    assert trend.pm25 > 0
    monthly = gold.read_table("revenue_fx_monthly").orderBy("year", "month").collect()
    assert monthly[0].fx_effect_eur == pytest.approx(0, abs=1e-4)
    assert monthly[1].fx_effect_eur < 0


def test_dashboards_render(lakehouses):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from mobility_platform import charts

    def load(name):
        return lakehouses["gold"].read_table(name).toPandas()

    taxi, air, dates, zones = (
        load(name) for name in ("fact_taxi_daily", "fact_air_quality_daily", "dim_date", "dim_zone")
    )
    for column in ("fare_amount_usd", "total_amount_usd", "total_amount_eur"):
        taxi[column] = taxi[column].astype(float)
    figures = [
        charts.mobility_dashboard(taxi, dates, zones),
        charts.air_quality_dashboard(air, dates, load("dim_location")),
        charts.correlation_dashboard(
            taxi, air, dates, load("correlation_borough_hour"), load("correlation_zone"), zones
        ),
        charts.economy_dashboard(load("revenue_fx_monthly"), load("yearly_trends")),
    ]
    output = lakehouses["root"] / "figures"
    output.mkdir(exist_ok=True)
    for index, figure in enumerate(figures):
        figure.savefig(output / f"dashboard_{index}.png", dpi=60)
        plt.close(figure)
    assert len(list(output.glob("*.png"))) == 4
