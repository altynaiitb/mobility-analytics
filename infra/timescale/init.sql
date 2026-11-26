CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS weather_enriched (
    borough TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    temperature_c DOUBLE PRECISION,
    temperature_f DOUBLE PRECISION,
    relative_humidity_pct DOUBLE PRECISION,
    precipitation_mm DOUBLE PRECISION,
    snowfall_cm DOUBLE PRECISION,
    wind_speed_kmh DOUBLE PRECISION,
    weather_condition TEXT,
    temperature_band TEXT,
    is_weekend BOOLEAN,
    is_rush_hour BOOLEAN,
    trip_count BIGINT,
    fare_usd DOUBLE PRECISION,
    pm25 DOUBLE PRECISION,
    no2 DOUBLE PRECISION,
    o3 DOUBLE PRECISION,
    PRIMARY KEY (borough, observed_at)
);

SELECT create_hypertable('weather_enriched', 'observed_at', if_not_exists => TRUE, migrate_data => TRUE);
