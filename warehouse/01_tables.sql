CREATE TABLE dbo.DimDate (
    date_key INT NOT NULL,
    [date] DATE NOT NULL,
    [year] INT NOT NULL,
    [quarter] INT NOT NULL,
    [month] INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    [day] INT NOT NULL,
    day_of_week INT NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    is_weekend BIT NOT NULL,
    season VARCHAR(10) NOT NULL
);

CREATE TABLE dbo.DimZone (
    zone_key INT NOT NULL,
    borough VARCHAR(50) NULL,
    zone_name VARCHAR(100) NULL,
    service_zone VARCHAR(50) NULL,
    is_airport BIT NOT NULL
);

CREATE TABLE dbo.DimFX (
    date_key INT NOT NULL,
    usd_per_eur DECIMAL(10, 6) NULL,
    is_forward_filled BIT NOT NULL
);

CREATE TABLE dbo.DimGDP (
    gdp_key INT NOT NULL,
    country_code VARCHAR(3) NOT NULL,
    country_name VARCHAR(100) NULL,
    [year] INT NOT NULL,
    gdp_usd FLOAT NOT NULL,
    gdp_growth_pct FLOAT NULL
);

CREATE TABLE dbo.DimLocation (
    location_key BIGINT NOT NULL,
    location_name VARCHAR(200) NULL,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    zone_key INT NOT NULL,
    borough VARCHAR(50) NULL
);

CREATE TABLE dbo.FactTaxiDaily (
    date_key INT NOT NULL,
    zone_key INT NOT NULL,
    trip_count BIGINT NOT NULL,
    passenger_count BIGINT NULL,
    total_distance_miles FLOAT NULL,
    total_duration_min FLOAT NULL,
    fare_amount_usd DECIMAL(18, 2) NULL,
    tip_amount_usd DECIMAL(18, 2) NULL,
    total_amount_usd DECIMAL(18, 2) NULL,
    total_amount_eur DECIMAL(18, 2) NULL,
    avg_fare_usd DECIMAL(18, 2) NULL,
    avg_duration_min FLOAT NULL
);

CREATE TABLE dbo.FactAirQualityDaily (
    date_key INT NOT NULL,
    location_key BIGINT NOT NULL,
    zone_key INT NOT NULL,
    [parameter] VARCHAR(10) NOT NULL,
    unit VARCHAR(10) NOT NULL,
    avg_value FLOAT NOT NULL,
    min_value FLOAT NOT NULL,
    max_value FLOAT NOT NULL,
    measurement_count BIGINT NOT NULL
);

ALTER TABLE dbo.DimDate ADD CONSTRAINT PK_DimDate PRIMARY KEY NONCLUSTERED (date_key) NOT ENFORCED;
ALTER TABLE dbo.DimZone ADD CONSTRAINT PK_DimZone PRIMARY KEY NONCLUSTERED (zone_key) NOT ENFORCED;
ALTER TABLE dbo.DimFX ADD CONSTRAINT PK_DimFX PRIMARY KEY NONCLUSTERED (date_key) NOT ENFORCED;
ALTER TABLE dbo.DimGDP ADD CONSTRAINT PK_DimGDP PRIMARY KEY NONCLUSTERED (gdp_key) NOT ENFORCED;
ALTER TABLE dbo.DimLocation ADD CONSTRAINT PK_DimLocation PRIMARY KEY NONCLUSTERED (location_key) NOT ENFORCED;

ALTER TABLE dbo.FactTaxiDaily ADD CONSTRAINT FK_Taxi_Date FOREIGN KEY (date_key) REFERENCES dbo.DimDate (date_key) NOT ENFORCED;
ALTER TABLE dbo.FactTaxiDaily ADD CONSTRAINT FK_Taxi_Zone FOREIGN KEY (zone_key) REFERENCES dbo.DimZone (zone_key) NOT ENFORCED;
ALTER TABLE dbo.FactTaxiDaily ADD CONSTRAINT FK_Taxi_FX FOREIGN KEY (date_key) REFERENCES dbo.DimFX (date_key) NOT ENFORCED;
ALTER TABLE dbo.FactAirQualityDaily ADD CONSTRAINT FK_Air_Date FOREIGN KEY (date_key) REFERENCES dbo.DimDate (date_key) NOT ENFORCED;
ALTER TABLE dbo.FactAirQualityDaily ADD CONSTRAINT FK_Air_Zone FOREIGN KEY (zone_key) REFERENCES dbo.DimZone (zone_key) NOT ENFORCED;
ALTER TABLE dbo.FactAirQualityDaily ADD CONSTRAINT FK_Air_Location FOREIGN KEY (location_key) REFERENCES dbo.DimLocation (location_key) NOT ENFORCED;
