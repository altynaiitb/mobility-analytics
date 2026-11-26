# Data lineage

## End to end

```mermaid
flowchart LR
    TLC[TLC trip files] -->|Pipeline copy| BT[(Files/taxi)]
    ZL[TLC zone lookup] -->|Pipeline copy| BR[(Files/reference)]
    AQ[OpenAQ API] -->|df_openaq| BA[(openaq_hourly)]
    WB[World Bank API] -->|df_economy| BG[(worldbank_gdp)]
    ECB[ECB Data Portal] -->|df_economy| BF[(ecb_fx)]
    OM[Open-Meteo API] -->|df_weather| BW[(weather_hourly)]
    NYC[NYC Open Data] -->|df_reference| BS[(taxi_zone_shapes)]

    subgraph Bronze
        BT
        BR
        BA
        BG
        BF
        BW
        BS
    end

    Bronze -->|nb_silver| Silver[(lh_silver)]
    Silver -->|nb_gold| Gold[(lh_gold)]
    Gold -->|usp_load_star| WH[(wh_mobility star schema)]
    Gold -->|nb_dashboards| Dash[Notebook dashboards]
    Gold -->|weather sync job| TS[(TimescaleDB)]
    TS --> Grafana
    Silver --> GX[Great Expectations]
    Gold --> GX
    GX --> Bot[Telegram bot]
```

## Table level

| Target | Sources | Transformation |
|---|---|---|
| silver.taxi_trips | Files/taxi | Schema alignment, validity filters, deduplication, calendar columns |
| silver.air_quality | openaq_hourly | Unit normalisation, local time, validity filters, deduplication |
| silver.weather | weather_hourly | Renaming, range filters, deduplication, calendar columns |
| silver.fx_rates | ecb_fx | Typing, deduplication, calendar columns |
| silver.gdp | worldbank_gdp | Typing, empty value removal, deduplication |
| silver.taxi_zones | Files/reference | Typing |
| silver.zone_shapes | taxi_zone_shapes | Typing |
| gold.dim_location | silver.air_quality, silver.zone_shapes, dim_zone | Point-in-polygon assignment of stations to zones |
| gold.dim_fx | silver.fx_rates, dim_date | Filling dates without an ECB publication |
| gold.fact_taxi_daily | silver.taxi_trips, dim_fx | Daily aggregation and EUR conversion |
| gold.fact_air_quality_daily | silver.air_quality, dim_location | Daily aggregation |
| gold.weather_enriched_hourly | silver.weather, silver.taxi_trips, silver.air_quality | Hourly join by borough with derived weather attributes |
| warehouse.Dim*, warehouse.Fact* | gold tables with matching names | Transactional full reload |
