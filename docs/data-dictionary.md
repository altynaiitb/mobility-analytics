# Data dictionary

Types are Spark types. Warehouse tables `DimDate`, `DimZone`, `DimFX`, `DimGDP`, `DimLocation`, `FactTaxiDaily` and `FactAirQualityDaily` have the same columns as the gold tables with the matching names; their SQL types are defined in [01_tables.sql](../warehouse/01_tables.sql).

## Silver lakehouse `lh_silver`

### taxi_trips

Grain: one valid, unique yellow taxi trip. Source: TLC parquet files.

| Column | Type | Description |
|---|---|---|
| vendor_id | int | TPEP provider code |
| pickup_at | timestamp | Pickup time, New York wall clock |
| dropoff_at | timestamp | Drop-off time, New York wall clock |
| passenger_count | int | Passengers reported by the driver, may be empty |
| trip_distance_miles | double | Trip distance in miles |
| pickup_zone_id | int | TLC pickup zone |
| dropoff_zone_id | int | TLC drop-off zone |
| payment_type | int | TLC payment type code |
| fare_amount_usd | double | Metered fare, USD |
| tip_amount_usd | double | Tip, USD |
| tolls_amount_usd | double | Tolls, USD |
| airport_fee_usd | double | Airport fee, USD |
| total_amount_usd | double | Total charged, USD |
| trip_duration_min | double | Drop-off minus pickup, minutes |
| date | date | Calendar date |
| date_key | int | Date as yyyymmdd |
| year | int | Calendar year |
| month | int | Month number |
| day_of_week | int | 1 is Sunday, 7 is Saturday |
| is_weekend | boolean | Saturday or Sunday |
| hour | int | Hour of day, 0 to 23 |
| is_rush_hour | boolean | Weekday 07:00-09:59 or 16:00-18:59 |
| pickup_month | string | Partition column, yyyy-MM |

### air_quality

Grain: one sensor and hour. Source: OpenAQ API v3.

| Column | Type | Description |
|---|---|---|
| location_id | bigint | OpenAQ location identifier |
| location_name | string | Monitoring station name |
| latitude | double | WGS84 latitude |
| longitude | double | WGS84 longitude |
| sensor_id | bigint | OpenAQ sensor identifier |
| parameter | string | Pollutant: pm25, no2 or o3 |
| unit | string | µg/m³ for pm25, ppb for no2 and o3 |
| measured_at_utc | timestamp | Start of the measured hour, UTC |
| value | double | Hourly mean concentration |
| measured_at | timestamp | Start of the measured hour, New York time |
| date | date | Calendar date |
| date_key | int | Date as yyyymmdd |
| month | int | Month number |
| day_of_week | int | 1 is Sunday, 7 is Saturday |
| is_weekend | boolean | Saturday or Sunday |
| hour | int | Hour of day, 0 to 23 |
| is_rush_hour | boolean | Weekday 07:00-09:59 or 16:00-18:59 |
| year | int | Calendar year |

### weather

Grain: one borough and hour. Source: Open-Meteo archive API.

| Column | Type | Description |
|---|---|---|
| borough | string | New York borough or EWR |
| observed_at | timestamp | Observation hour, New York time |
| temperature_c | double | Air temperature at 2 m, °C |
| relative_humidity_pct | double | Relative humidity, % |
| precipitation_mm | double | Precipitation, mm |
| snowfall_cm | double | Snowfall, cm |
| wind_speed_kmh | double | Wind speed at 10 m, km/h |
| date | date | Calendar date |
| date_key | int | Date as yyyymmdd |
| month | int | Month number |
| day_of_week | int | 1 is Sunday, 7 is Saturday |
| is_weekend | boolean | Saturday or Sunday |
| hour | int | Hour of day, 0 to 23 |
| is_rush_hour | boolean | Weekday 07:00-09:59 or 16:00-18:59 |
| year | int | Calendar year |

### fx_rates

Grain: one ECB publication date. Source: ECB Data Portal.

| Column | Type | Description |
|---|---|---|
| rate_date | date | ECB publication date |
| usd_per_eur | double | US dollars for one euro |
| date | date | Calendar date |
| date_key | int | Date as yyyymmdd |
| year | int | Calendar year |
| month | int | Month number |
| day_of_week | int | 1 is Sunday, 7 is Saturday |
| is_weekend | boolean | Saturday or Sunday |

### gdp

Grain: one country and year. Source: World Bank API.

| Column | Type | Description |
|---|---|---|
| country_code | string | ISO 3 code or World Bank aggregate |
| country_name | string | Country or aggregate name |
| year | int | Calendar year |
| gdp_usd | double | GDP in current US dollars |

### taxi_zones

Grain: one taxi zone. Source: TLC zone lookup CSV.

| Column | Type | Description |
|---|---|---|
| zone_id | int | TLC taxi zone identifier |
| borough | string | New York borough or EWR |
| zone_name | string | Taxi zone name |
| service_zone | string | TLC service zone |

### zone_shapes

Grain: one zone polygon. Source: NYC Open Data.

| Column | Type | Description |
|---|---|---|
| zone_id | int | TLC taxi zone identifier |
| geometry_json | string | Zone polygon as GeoJSON |

## Gold lakehouse `lh_gold`

### dim_date

Grain: one date. Source: Generated from the range of the facts.

| Column | Type | Description |
|---|---|---|
| date_key | int | Date as yyyymmdd |
| date | date | Calendar date |
| year | int | Calendar year |
| quarter | int | Calendar quarter |
| month | int | Month number |
| month_name | string | Month name |
| day | int | Day of month |
| day_of_week | int | 1 is Sunday, 7 is Saturday |
| day_name | string | Weekday name |
| is_weekend | boolean | Saturday or Sunday |
| season | string | Meteorological season |

### dim_zone

Grain: one taxi zone. Source: silver.taxi_zones.

| Column | Type | Description |
|---|---|---|
| zone_key | int | TLC taxi zone identifier |
| borough | string | New York borough or EWR |
| zone_name | string | Taxi zone name |
| service_zone | string | TLC service zone |
| is_airport | boolean | Newark, JFK or LaGuardia |

### dim_fx

Grain: one date. Source: silver.fx_rates.

| Column | Type | Description |
|---|---|---|
| date_key | int | Date as yyyymmdd |
| usd_per_eur | double | US dollars for one euro |
| is_forward_filled | boolean | No ECB publication on that date, a neighbouring rate is used |

### dim_gdp

Grain: one country and year. Source: silver.gdp.

| Column | Type | Description |
|---|---|---|
| gdp_key | int | Surrogate key |
| country_code | string | ISO 3 code or World Bank aggregate |
| country_name | string | Country or aggregate name |
| year | int | Calendar year |
| gdp_usd | double | GDP in current US dollars |
| gdp_growth_pct | double | Change against the previous year, % |

### dim_location

Grain: one air quality station inside a taxi zone. Source: silver.air_quality, silver.zone_shapes.

| Column | Type | Description |
|---|---|---|
| location_key | bigint | OpenAQ location identifier |
| location_name | string | Monitoring station name |
| latitude | double | WGS84 latitude |
| longitude | double | WGS84 longitude |
| zone_key | int | TLC taxi zone identifier |
| borough | string | New York borough or EWR |

### fact_taxi_daily

Grain: one date and pickup zone. Source: silver.taxi_trips, dim_fx.

| Column | Type | Description |
|---|---|---|
| date_key | int | Date as yyyymmdd |
| zone_key | int | TLC taxi zone identifier |
| trip_count | bigint | Number of trips |
| passenger_count | bigint | Passengers reported by the driver, may be empty |
| total_distance_miles | double | Sum of distances |
| total_duration_min | double | Sum of durations, minutes |
| fare_amount_usd | decimal(18,2) | Metered fare, USD |
| tip_amount_usd | decimal(18,2) | Tip, USD |
| total_amount_usd | decimal(18,2) | Total charged, USD |
| total_amount_eur | decimal(18,2) | Total charged converted with the daily ECB rate |
| avg_fare_usd | decimal(18,2) | Fare divided by trips |
| avg_duration_min | double | Duration divided by trips |

### fact_air_quality_daily

Grain: one date, station and pollutant. Source: silver.air_quality, dim_location.

| Column | Type | Description |
|---|---|---|
| date_key | int | Date as yyyymmdd |
| location_key | bigint | OpenAQ location identifier |
| zone_key | int | TLC taxi zone identifier |
| parameter | string | Pollutant: pm25, no2 or o3 |
| unit | string | µg/m³ for pm25, ppb for no2 and o3 |
| avg_value | double | Mean concentration |
| min_value | double | Lowest hourly value |
| max_value | double | Highest hourly value |
| measurement_count | bigint | Hourly measurements behind the row |

### fact_weather_daily

Grain: one date and borough. Source: silver.weather.

| Column | Type | Description |
|---|---|---|
| date_key | int | Date as yyyymmdd |
| borough | string | New York borough or EWR |
| avg_temperature_c | double | Mean temperature, °C |
| min_temperature_c | double | Lowest temperature, °C |
| max_temperature_c | double | Highest temperature, °C |
| precipitation_mm | double | Precipitation, mm |
| snowfall_cm | double | Snowfall, cm |
| avg_wind_speed_kmh | double | Mean wind speed, km/h |
| avg_relative_humidity_pct | double | Mean relative humidity, % |

### weather_enriched_hourly

Grain: one borough and hour. Source: silver.weather, silver.taxi_trips, silver.air_quality.

| Column | Type | Description |
|---|---|---|
| borough | string | New York borough or EWR |
| observed_at | timestamp | Observation hour, New York time |
| temperature_c | double | Air temperature at 2 m, °C |
| temperature_f | double | Air temperature at 2 m, °F |
| relative_humidity_pct | double | Relative humidity, % |
| precipitation_mm | double | Precipitation, mm |
| snowfall_cm | double | Snowfall, cm |
| wind_speed_kmh | double | Wind speed at 10 m, km/h |
| weather_condition | string | dry, rain or snow |
| temperature_band | string | freezing, cold, mild, warm or hot |
| is_weekend | boolean | Saturday or Sunday |
| is_rush_hour | boolean | Weekday 07:00-09:59 or 16:00-18:59 |
| trip_count | bigint | Number of trips |
| fare_usd | double | Sum of fares, USD |
| pm25 | double | Mean PM2.5, µg/m³ |
| no2 | double | Mean NO2, ppb |
| o3 | double | Mean ozone, ppb |

### correlation_borough_hour

Grain: one borough, hour of day and pollutant. Source: weather_enriched_hourly.

| Column | Type | Description |
|---|---|---|
| borough | string | New York borough or EWR |
| hour | int | Hour of day, 0 to 23 |
| parameter | string | Pollutant: pm25, no2 or o3 |
| correlation | double | Pearson correlation between hourly trips and concentration |
| sample_size | bigint | Hours used |
| avg_trip_count | double | Mean hourly trips |
| avg_value | double | Mean concentration |

### correlation_zone

Grain: one zone with a station and pollutant. Source: silver.taxi_trips, silver.air_quality.

| Column | Type | Description |
|---|---|---|
| zone_key | int | TLC taxi zone identifier |
| parameter | string | Pollutant: pm25, no2 or o3 |
| correlation | double | Pearson correlation between hourly trips and concentration |
| sample_size | bigint | Hours used |
| avg_trip_count | double | Mean hourly trips |
| avg_value | double | Mean concentration |

### revenue_fx_monthly

Grain: one month. Source: fact_taxi_daily, dim_fx.

| Column | Type | Description |
|---|---|---|
| year | int | Calendar year |
| month | int | Month number |
| trip_count | bigint | Number of trips |
| revenue_usd | double | Total charged, USD |
| revenue_eur | double | Total charged, EUR |
| avg_usd_per_eur | double | Revenue-weighted rate of the month |
| baseline_usd_per_eur | double | Rate of the first loaded month |
| avg_revenue_per_trip_usd | double | USD revenue per trip |
| avg_revenue_per_trip_eur | double | EUR revenue per trip |
| revenue_eur_constant_rate | double | EUR revenue at the baseline rate |
| fx_effect_eur | double | Actual EUR revenue minus constant-rate revenue |

### yearly_trends

Grain: one year. Source: fact_taxi_daily, fact_air_quality_daily, dim_gdp.

| Column | Type | Description |
|---|---|---|
| year | int | Calendar year |
| avg_daily_trips | double | Trips per day with data |
| avg_daily_revenue_usd | double | Revenue per day with data |
| days_with_trips | bigint | Days covered by taxi data |
| pm25 | double | Mean PM2.5, µg/m³ |
| no2 | double | Mean NO2, ppb |
| o3 | double | Mean ozone, ppb |
| usa_gdp_usd | double | USA GDP, current USD |
| usa_gdp_growth_pct | double | USA GDP growth, % |
