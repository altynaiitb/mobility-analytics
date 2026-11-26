import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

BLUE = "#1f77b4"
ORANGE = "#ff7f0e"
GREEN = "#2ca02c"


def daily_overview(fact_taxi: pd.DataFrame, dim_date: pd.DataFrame) -> pd.DataFrame:
    daily = fact_taxi.groupby("date_key", as_index=False)[
        ["trip_count", "fare_amount_usd", "total_amount_usd", "total_amount_eur"]
    ].sum()
    daily = daily.merge(dim_date[["date_key", "date"]], on="date_key")
    daily["date"] = pd.to_datetime(daily["date"])
    daily["avg_fare_usd"] = daily["fare_amount_usd"].astype(float) / daily["trip_count"]
    return daily.sort_values("date")


def mobility_dashboard(fact_taxi: pd.DataFrame, dim_date: pd.DataFrame, dim_zone: pd.DataFrame) -> Figure:
    daily = daily_overview(fact_taxi, dim_date)
    busiest = (
        fact_taxi.groupby("zone_key", as_index=False)["trip_count"]
        .sum()
        .merge(dim_zone[["zone_key", "zone_name"]], on="zone_key")
        .nlargest(15, "trip_count")
        .sort_values("trip_count")
    )
    figure, (trips, fares, zones) = plt.subplots(3, 1, figsize=(14, 14))
    trips.plot(daily["date"], daily["trip_count"], color=BLUE)
    trips.set_title("Trips per day")
    fares.plot(daily["date"], daily["avg_fare_usd"], color=ORANGE)
    fares.set_title("Average fare per trip, USD")
    zones.barh(busiest["zone_name"], busiest["trip_count"], color=GREEN)
    zones.set_title("Busiest pickup zones")
    figure.tight_layout()
    return figure


def air_quality_dashboard(
    fact_air: pd.DataFrame, dim_date: pd.DataFrame, dim_location: pd.DataFrame
) -> Figure:
    frame = fact_air.merge(dim_date[["date_key", "date"]], on="date_key").merge(
        dim_location[["location_key", "borough"]], on="location_key"
    )
    frame["date"] = pd.to_datetime(frame["date"])
    pollutants = [item for item in ("pm25", "no2") if item in set(frame["parameter"])]
    figure, axes = plt.subplots(len(pollutants), 2, figsize=(16, 5 * len(pollutants)), squeeze=False)
    for (trend, ranking), pollutant in zip(axes, pollutants, strict=True):
        selected = frame[frame["parameter"] == pollutant]
        unit = selected["unit"].iloc[0]
        by_day = selected.pivot_table(index="date", columns="borough", values="avg_value", aggfunc="mean")
        by_day.rolling(7, min_periods=1).mean().plot(ax=trend)
        trend.set_title(f"{pollutant.upper()} by borough, 7-day average, {unit}")
        hotspots = selected.groupby("location_key")["avg_value"].mean().nlargest(10).sort_values()
        names = dim_location.set_index("location_key").loc[hotspots.index, "location_name"]
        ranking.barh(names.astype(str), hotspots.values, color=ORANGE)
        ranking.set_title(f"{pollutant.upper()} hotspots, {unit}")
    figure.tight_layout()
    return figure


def correlation_dashboard(
    fact_taxi: pd.DataFrame,
    fact_air: pd.DataFrame,
    dim_date: pd.DataFrame,
    borough_hour: pd.DataFrame,
    by_zone: pd.DataFrame,
    dim_zone: pd.DataFrame,
) -> Figure:
    daily = daily_overview(fact_taxi, dim_date)
    pollution = fact_air.pivot_table(
        index="date_key", columns="parameter", values="avg_value", aggfunc="mean"
    )
    overlay = daily.merge(pollution, left_on="date_key", right_index=True)
    figure, axes = plt.subplots(3, 2, figsize=(18, 17))
    for row, pollutant in enumerate(("pm25", "no2")):
        timeline, scatter = axes[row]
        if pollutant not in overlay:
            continue
        timeline.plot(overlay["date"], overlay["trip_count"], color=BLUE, label="Trips")
        timeline.set_ylabel("Trips")
        secondary = timeline.twinx()
        secondary.plot(overlay["date"], overlay[pollutant], color=ORANGE, label=pollutant.upper())
        secondary.set_ylabel(pollutant.upper())
        timeline.set_title(f"Daily trips and {pollutant.upper()}")
        coefficient = overlay["trip_count"].corr(overlay[pollutant])
        scatter.scatter(overlay["trip_count"], overlay[pollutant], s=10, color=GREEN)
        scatter.set_title(f"Trips vs {pollutant.upper()}, Pearson r = {coefficient:.3f}")
        scatter.set_xlabel("Trips per day")
    heat_axis, zone_axis = axes[2]
    heat = borough_hour[borough_hour["parameter"] == "pm25"].pivot_table(
        index="borough", columns="hour", values="correlation"
    )
    if not heat.empty:
        image = heat_axis.imshow(heat, aspect="auto", cmap="coolwarm", vmin=-1, vmax=1)
        heat_axis.set_xticks(range(len(heat.columns)), heat.columns)
        heat_axis.set_yticks(range(len(heat.index)), heat.index)
        figure.colorbar(image, ax=heat_axis)
    heat_axis.set_title("Demand and PM2.5 correlation by borough and hour")
    strongest = (
        by_zone[(by_zone["sample_size"] >= 24)]
        .dropna(subset=["correlation"])
        .merge(dim_zone[["zone_key", "zone_name"]], on="zone_key")
        .nlargest(10, "correlation")
        .sort_values("correlation")
    )
    labels = strongest["zone_name"] + " (" + strongest["parameter"] + ")"
    zone_axis.barh(labels, strongest["correlation"], color=BLUE)
    zone_axis.set_title("Zones with the strongest demand and pollution link")
    figure.tight_layout()
    return figure


def economy_dashboard(monthly: pd.DataFrame, yearly: pd.DataFrame) -> Figure:
    months = monthly.sort_values(["year", "month"])
    labels = months["year"].astype(str) + "-" + months["month"].astype(str).str.zfill(2)
    figure, axes = plt.subplots(3, 2, figsize=(18, 15))
    per_trip, rate, effect, mobility, environment, gdp = axes.flatten()
    per_trip.plot(labels, months["avg_revenue_per_trip_usd"], label="USD")
    per_trip.plot(labels, months["avg_revenue_per_trip_eur"], label="EUR")
    per_trip.set_title("Average revenue per trip")
    per_trip.legend()
    rate.plot(labels, months["avg_usd_per_eur"], color=GREEN)
    rate.set_title("USD per 1 EUR")
    effect.bar(labels, months["fx_effect_eur"], color=ORANGE)
    effect.set_title("Revenue change caused by FX movement, EUR")
    for axis in (per_trip, rate, effect):
        axis.tick_params(axis="x", rotation=90)
    years = yearly.dropna(subset=["avg_daily_trips"]).sort_values("year")
    year_labels = years["year"].astype(int).astype(str)
    mobility.bar(year_labels, years["avg_daily_trips"], color=BLUE)
    mobility.set_title("Average daily trips by year")
    for pollutant in ("pm25", "no2"):
        environment.plot(year_labels, years[pollutant], marker="o", label=pollutant.upper())
    environment.set_title("Average pollution by year")
    environment.legend()
    history = yearly.dropna(subset=["usa_gdp_usd"]).sort_values("year")
    gdp.bar(history["year"].astype(int).astype(str), history["usa_gdp_usd"] / 1e12, color=GREEN)
    gdp.set_title("USA GDP, trillion USD")
    figure.tight_layout()
    return figure
