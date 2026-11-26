CREATE OR ALTER VIEW dbo.vw_MobilityAirDaily
AS
WITH mobility AS (
    SELECT date_key, SUM(trip_count) AS trip_count, SUM(total_amount_usd) AS revenue_usd
    FROM dbo.FactTaxiDaily
    GROUP BY date_key
),
air AS (
    SELECT
        date_key,
        AVG(CASE WHEN [parameter] = 'pm25' THEN avg_value END) AS pm25,
        AVG(CASE WHEN [parameter] = 'no2' THEN avg_value END) AS no2
    FROM dbo.FactAirQualityDaily
    GROUP BY date_key
)
SELECT d.[date], d.is_weekend, d.season, m.trip_count, m.revenue_usd, a.pm25, a.no2
FROM mobility AS m
INNER JOIN air AS a ON a.date_key = m.date_key
INNER JOIN dbo.DimDate AS d ON d.date_key = m.date_key;
GO

CREATE OR ALTER VIEW dbo.vw_RevenueFxMonthly
AS
SELECT
    d.[year],
    d.[month],
    SUM(f.trip_count) AS trip_count,
    SUM(f.total_amount_usd) / NULLIF(SUM(f.trip_count), 0) AS avg_revenue_per_trip_usd,
    SUM(f.total_amount_eur) / NULLIF(SUM(f.trip_count), 0) AS avg_revenue_per_trip_eur,
    AVG(x.usd_per_eur) AS avg_usd_per_eur
FROM dbo.FactTaxiDaily AS f
INNER JOIN dbo.DimDate AS d ON d.date_key = f.date_key
INNER JOIN dbo.DimFX AS x ON x.date_key = f.date_key
GROUP BY d.[year], d.[month];
GO

CREATE OR ALTER VIEW dbo.vw_YearlyTrends
AS
WITH mobility AS (
    SELECT d.[year], SUM(f.trip_count) / NULLIF(COUNT(DISTINCT f.date_key), 0) AS avg_daily_trips
    FROM dbo.FactTaxiDaily AS f
    INNER JOIN dbo.DimDate AS d ON d.date_key = f.date_key
    GROUP BY d.[year]
),
air AS (
    SELECT
        d.[year],
        AVG(CASE WHEN f.[parameter] = 'pm25' THEN f.avg_value END) AS pm25,
        AVG(CASE WHEN f.[parameter] = 'no2' THEN f.avg_value END) AS no2
    FROM dbo.FactAirQualityDaily AS f
    INNER JOIN dbo.DimDate AS d ON d.date_key = f.date_key
    GROUP BY d.[year]
)
SELECT m.[year], m.avg_daily_trips, a.pm25, a.no2, g.gdp_usd, g.gdp_growth_pct
FROM mobility AS m
LEFT JOIN air AS a ON a.[year] = m.[year]
LEFT JOIN dbo.DimGDP AS g ON g.[year] = m.[year] AND g.country_code = 'USA';
GO

CREATE OR ALTER VIEW dbo.vw_TrafficAirCorrelation
AS
WITH samples AS (
    SELECT 'pm25' AS [parameter], CAST(trip_count AS FLOAT) AS x, pm25 AS y
    FROM dbo.vw_MobilityAirDaily
    WHERE pm25 IS NOT NULL
    UNION ALL
    SELECT 'no2' AS [parameter], CAST(trip_count AS FLOAT) AS x, no2 AS y
    FROM dbo.vw_MobilityAirDaily
    WHERE no2 IS NOT NULL
)
SELECT
    [parameter],
    COUNT(*) AS days,
    (COUNT(*) * SUM(x * y) - SUM(x) * SUM(y))
        / NULLIF(
            SQRT(COUNT(*) * SUM(x * x) - SQUARE(SUM(x))) * SQRT(COUNT(*) * SUM(y * y) - SQUARE(SUM(y))),
            0
        ) AS pearson_correlation
FROM samples
GROUP BY [parameter];
GO
