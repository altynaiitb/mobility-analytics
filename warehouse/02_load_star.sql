CREATE OR ALTER PROCEDURE dbo.usp_load_star
AS
BEGIN
    BEGIN TRANSACTION;

    DELETE FROM dbo.DimDate;
    INSERT INTO dbo.DimDate (
        date_key,
        [date],
        [year],
        [quarter],
        [month],
        month_name,
        [day],
        day_of_week,
        day_name,
        is_weekend,
        season
    )
    SELECT
        date_key,
        [date],
        [year],
        [quarter],
        [month],
        month_name,
        [day],
        day_of_week,
        day_name,
        is_weekend,
        season
    FROM lh_gold.dbo.dim_date;

    DELETE FROM dbo.DimZone;
    INSERT INTO dbo.DimZone (
        zone_key,
        borough,
        zone_name,
        service_zone,
        is_airport
    )
    SELECT
        zone_key,
        borough,
        zone_name,
        service_zone,
        is_airport
    FROM lh_gold.dbo.dim_zone;

    DELETE FROM dbo.DimFX;
    INSERT INTO dbo.DimFX (
        date_key,
        usd_per_eur,
        is_forward_filled
    )
    SELECT
        date_key,
        usd_per_eur,
        is_forward_filled
    FROM lh_gold.dbo.dim_fx;

    DELETE FROM dbo.DimGDP;
    INSERT INTO dbo.DimGDP (
        gdp_key,
        country_code,
        country_name,
        [year],
        gdp_usd,
        gdp_growth_pct
    )
    SELECT
        gdp_key,
        country_code,
        country_name,
        [year],
        gdp_usd,
        gdp_growth_pct
    FROM lh_gold.dbo.dim_gdp;

    DELETE FROM dbo.DimLocation;
    INSERT INTO dbo.DimLocation (
        location_key,
        location_name,
        latitude,
        longitude,
        zone_key,
        borough
    )
    SELECT
        location_key,
        location_name,
        latitude,
        longitude,
        zone_key,
        borough
    FROM lh_gold.dbo.dim_location;

    DELETE FROM dbo.FactTaxiDaily;
    INSERT INTO dbo.FactTaxiDaily (
        date_key,
        zone_key,
        trip_count,
        passenger_count,
        total_distance_miles,
        total_duration_min,
        fare_amount_usd,
        tip_amount_usd,
        total_amount_usd,
        total_amount_eur,
        avg_fare_usd,
        avg_duration_min
    )
    SELECT
        date_key,
        zone_key,
        trip_count,
        passenger_count,
        total_distance_miles,
        total_duration_min,
        fare_amount_usd,
        tip_amount_usd,
        total_amount_usd,
        total_amount_eur,
        avg_fare_usd,
        avg_duration_min
    FROM lh_gold.dbo.fact_taxi_daily;

    DELETE FROM dbo.FactAirQualityDaily;
    INSERT INTO dbo.FactAirQualityDaily (
        date_key,
        location_key,
        zone_key,
        [parameter],
        unit,
        avg_value,
        min_value,
        max_value,
        measurement_count
    )
    SELECT
        date_key,
        location_key,
        zone_key,
        [parameter],
        unit,
        avg_value,
        min_value,
        max_value,
        measurement_count
    FROM lh_gold.dbo.fact_air_quality_daily;

    COMMIT TRANSACTION;
END;
