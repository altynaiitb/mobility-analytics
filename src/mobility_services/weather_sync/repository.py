import pandas as pd
import psycopg
from psycopg import sql

TABLE = "weather_enriched"
KEYS = ("borough", "observed_at")
COLUMNS = (
    *KEYS,
    "temperature_c",
    "temperature_f",
    "relative_humidity_pct",
    "precipitation_mm",
    "snowfall_cm",
    "wind_speed_kmh",
    "weather_condition",
    "temperature_band",
    "is_weekend",
    "is_rush_hour",
    "trip_count",
    "fare_usd",
    "pm25",
    "no2",
    "o3",
)


def to_rows(frame: pd.DataFrame) -> list[tuple]:
    prepared = frame[list(COLUMNS)].astype(object)
    prepared = prepared.where(pd.notna(prepared), None)
    return list(prepared.itertuples(index=False, name=None))


def upsert(connection: psycopg.Connection, frame: pd.DataFrame) -> int:
    columns = sql.SQL(", ").join(map(sql.Identifier, COLUMNS))
    values = [name for name in COLUMNS if name not in KEYS]
    assignments = sql.SQL(", ").join(
        sql.SQL("{0} = EXCLUDED.{0}").format(sql.Identifier(name)) for name in values
    )
    current = sql.SQL(", ").join(sql.Identifier(TABLE, name) for name in values)
    incoming = sql.SQL(", ").join(sql.Identifier("excluded", name) for name in values)
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute(
            sql.SQL("CREATE TEMPORARY TABLE staging (LIKE {}) ON COMMIT DROP").format(sql.Identifier(TABLE))
        )
        with cursor.copy(sql.SQL("COPY staging ({}) FROM STDIN").format(columns)) as copy:
            for row in to_rows(frame):
                copy.write_row(row)
        cursor.execute(
            sql.SQL(
                "INSERT INTO {table} ({columns}) SELECT {columns} FROM staging "
                "ON CONFLICT (borough, observed_at) DO UPDATE SET {assignments} "
                "WHERE ({current}) IS DISTINCT FROM ({incoming})"
            ).format(
                table=sql.Identifier(TABLE),
                columns=columns,
                assignments=assignments,
                current=current,
                incoming=incoming,
            )
        )
        return cursor.rowcount
