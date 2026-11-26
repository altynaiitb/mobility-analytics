# Governance policies

## Ownership and access

| Role | Access | Purpose |
|---|---|---|
| Data engineer | Workspace Admin or Contributor | Develops pipelines, notebooks and the warehouse |
| Analyst | Warehouse read access, filtered by borough | Builds reports on the star schema |
| Viewer | Dashboards only | Consumes results |

- Access is granted to named users and follows the least privilege principle.
- Borough-level row-level security is defined in `warehouse/04_row_level_security.sql`. A user sees fact rows only for the boroughs listed in `security.UserBorough`. The value `ALL` grants every borough.
- The identity that runs the pipeline needs the `ALL` entry, because the load procedure replaces every fact row.

## Layers

| Layer | Rule |
|---|---|
| Bronze | Data as delivered by the source. Written only by pipelines and dataflows |
| Silver | Typed, validated and unique records. Written only by `nb_silver` |
| Gold | Aggregates and dimensions for consumption. Written only by `nb_gold` |
| Warehouse | Star schema. Written only by `dbo.usp_load_star` |

## Data quality

- Rules are versioned in `src/mobility_services/quality/rules.json`.
- Silver filters remove records that can never be valid. Great Expectations suites detect unexpected completeness, range, uniqueness, distribution and freshness changes.
- Any allowed chat can request a report with `/quality`. A failed check is investigated before the data is used for decisions.

## Refresh and retention

- `pl_medallion` runs daily. Silver, gold and warehouse tables are rebuilt from bronze, so a rerun is safe.
- Air quality data is limited to OpenAQ reference monitors.
- Air quality, weather and FX data cover a rolling window defined by `months_to_load` and `lag_months`.
- Taxi files stay in bronze after they leave the window. Delete old files to shorten the taxi history.

## Secrets

- Secrets are never committed. External services read them from `.env`, which Git ignores.
- The OpenAQ key is injected into the `df_openaq` parameter during deployment. If workspace items are ever committed through Fabric Git integration, exclude that dataflow or replace the parameter first.

## Sensitivity and licensing

All sources are public open data without personal identifiers. Attribute NYC TLC, NYC Open Data, OpenAQ, Open-Meteo, the European Central Bank and the World Bank when publishing results.

## Lineage

Lineage is documented in [lineage.md](lineage.md). Fabric also shows item-level lineage in the workspace lineage view. Microsoft Purview integration is optional in the project scope and is not configured.
