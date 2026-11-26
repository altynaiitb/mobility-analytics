# NYC mobility, air quality, weather and economy analytics

A medallion analytics platform on Microsoft Fabric that combines NYC yellow taxi trips, OpenAQ air quality, World Bank GDP and ECB exchange rates, with weather data, a TimescaleDB and Grafana integration, and Great Expectations reports delivered by a Telegram bot.

```mermaid
flowchart LR
    Sources[Public sources] -->|Pipelines and Dataflows Gen2| Bronze[(Bronze)]
    Bronze -->|PySpark| Silver[(Silver)]
    Silver -->|PySpark| Gold[(Gold)]
    Gold --> Warehouse[(Warehouse star schema)]
    Gold --> Dashboards[Notebook dashboards]
    Gold -->|scheduled job| TimescaleDB[(TimescaleDB)] --> Grafana
    Silver --> GX[Great Expectations] --> Telegram
    Gold --> GX
```

## Repository layout

| Path | Content |
|---|---|
| `src/mobility_platform` | PySpark library: configuration, Silver and Gold transformations, charts |
| `notebooks` | Fabric notebooks that run the library |
| `fabric/dataflows` | Dataflow Gen2 definitions (Power Query M) |
| `fabric/pipelines` | Orchestration pipeline definition |
| `warehouse` | Star schema, load procedure, analytical views, row-level security |
| `deploy` | Deployment to a Fabric workspace through the REST API |
| `src/mobility_services` | External weather synchronization job and data quality bot |
| `infra` | Docker Compose, TimescaleDB schema, Grafana provisioning |
| `tests` | Automated tests |
| `docs` | [Data dictionary](docs/data-dictionary.md), [lineage](docs/lineage.md), [governance](docs/governance.md) |

## Prerequisites

- A Microsoft Fabric capacity (the trial is enough) and an empty workspace.
- Python 3.11 or newer.
- Docker with Compose for the integrations.
- An [OpenAQ API key](https://explore.openaq.org/register).
- A Telegram bot token from `@BotFather`.

## Deploy to Fabric

1. In Fabric open **Settings → Manage connections and gateways → New → Cloud**. Create a connection of type **HTTP** (or Web) with the URL `https://d37ci6pzy34moc.cloudfront.net/` and anonymous authentication. Copy its connection ID.
2. Deploy the items.

   Windows PowerShell:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -e ".[deploy]"
   $env:OPENAQ_API_KEY = "your key"
   python -m deploy.deploy --workspace mobility-analytics --http-connection-id <id> --tenant-id <tenant id>
   ```

   Linux or macOS:

   ```bash
   python -m venv .venv && . .venv/bin/activate
   pip install -e ".[deploy]"
   OPENAQ_API_KEY="your key" python -m deploy.deploy --workspace mobility-analytics --http-connection-id <id> --tenant-id <tenant id>
   ```

   Start with `--months 2` to verify the whole flow quickly, then redeploy with `--months 24 --overwrite-dataflows` for the multi-year analysis.

3. Open each dataflow (`df_openaq`, `df_economy`, `df_weather`, `df_reference`). Configure the requested connections with anonymous authentication and privacy level **Public**, and the Lakehouse connection with your organizational account. Check that every output query has `lh_bronze` as its data destination, then **Save and run**.
4. Open the warehouse `wh_mobility` and run [01_tables.sql](warehouse/01_tables.sql) and [02_load_star.sql](warehouse/02_load_star.sql) in the SQL editor.
5. Run the pipeline `pl_medallion`.
6. Run [03_views.sql](warehouse/03_views.sql). If the editor rejects a script that contains `GO`, select and run the blocks between the `GO` lines one by one. Row-level security is optional: put your exact Fabric sign-in name into [04_row_level_security.sql](warehouse/04_row_level_security.sql) before running it, otherwise nobody sees any fact rows and the load procedure cannot replace them.
7. In the pipeline choose **Schedule** and set a daily run.

## Dashboards and analytical questions

`nb_dashboards` renders the four dashboards from the gold tables.

| Question | Where it is answered |
|---|---|
| How does traffic intensity relate to PM2.5 and NO2? | Correlation dashboard, `dbo.vw_TrafficAirCorrelation` |
| Which zones or times of day show the strongest link? | `correlation_zone`, `correlation_borough_hour` |
| Average revenue per trip in USD and EUR and the FX effect | Economic dashboard, `revenue_fx_monthly`, `dbo.vw_RevenueFxMonthly` |
| Mobility and economic growth against environmental quality | Economic dashboard, `yearly_trends`, `dbo.vw_YearlyTrends` |

Correlation does not prove causation: weather, season and sources of pollution other than taxis affect the measurements. Station coverage is sparse, so zone results exist only for zones that contain a station. Partial years are compared by daily averages and still carry seasonal bias.

## Extending the platform with a new dataset

Weather was added through the same steps that apply to traffic sensors, energy or any other open dataset.

1. Land the raw data in `lh_bronze` with a dataflow or a pipeline copy activity.
2. Add an entry to [datasets.json](src/mobility_platform/config/datasets.json): source, column mapping and types, derived columns, filters, unique keys, time column and partitions. The Silver engine needs no code changes.
3. If the data belongs in the model, add a builder in `src/mobility_platform/gold` and register it in `gold/pipeline.py`.
4. Add a suite to [rules.json](src/mobility_services/quality/rules.json). The bot picks it up without code changes.

## Integrations

Both services run outside Fabric and read Delta tables directly from OneLake.

```bash
cp .env.example .env
docker compose --env-file .env -f infra/docker-compose.yml build
docker compose --env-file .env -f infra/docker-compose.yml run --rm login
docker compose --env-file .env -f infra/docker-compose.yml up -d
```

Fill in `.env` before building. The `login` command prints a device code; sign in with the account that has access to the workspace. If your tenant blocks the device code flow, register an application in Microsoft Entra ID, add it to the workspace as Viewer or higher, allow service principals in the Fabric tenant settings, and set `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` and `AZURE_CLIENT_SECRET`.

### Weather in TimescaleDB and Grafana

`weather-sync` copies `weather_enriched_hourly` (weather joined with taxi demand and pollution) into a TimescaleDB hypertable every `SYNC_INTERVAL_MINUTES`. The copy is idempotent: only new or changed rows are written. Grafana is available at http://localhost:3000 (user `admin`), dashboard **Mobility → NYC weather, mobility and air quality**. Select a time range that contains your data.

### Data quality bot

Send any message to the bot. It answers with your chat id; add it to `TELEGRAM_ALLOWED_CHAT_IDS` and restart with `docker compose --env-file .env -f infra/docker-compose.yml up -d quality-bot`.

| Command | Result |
|---|---|
| `/quality` | Runs every suite, sends a summary and an HTML report |
| `/quality silver_weather` | Runs one suite |
| `/suites` | Lists the suites |

The suites cover missing values, value ranges, allowed sets, uniqueness, distributions (mean, median, quantiles) and freshness. Taxi checks use the latest month.

## Development

```bash
pip install -e ".[dev,services,deploy]"
ruff check .
ruff format --check .
pytest
```

Spark tests need Java 17 or newer. Set `TEST_TIMESCALE_DSN` to a disposable database to include the synchronization test; it recreates the `weather_enriched` table.
