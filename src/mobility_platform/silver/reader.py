import re
from functools import reduce

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from mobility_platform.io import Lakehouse


def select_columns(frame: DataFrame, columns: list[dict]) -> DataFrame:
    available = {name.lower(): name for name in frame.columns}
    selected = []
    for column in columns:
        source = next((available[item.lower()] for item in column["from"] if item.lower() in available), None)
        expression = F.col(f"`{source}`") if source else F.lit(None)
        selected.append(expression.cast(column["type"]).alias(column["name"]))
    passthrough = [name for name in ("_file_month",) if name in frame.columns]
    return frame.select(*selected, *passthrough)


def read_file(lakehouse: Lakehouse, path: str, source: dict, columns: list[dict]) -> DataFrame:
    reader = lakehouse.spark.read.format(source["format"])
    if source["format"] == "csv":
        reader = reader.option("header", "true")
    frame = reader.load(path)
    pattern = source.get("file_month_pattern")
    if pattern:
        match = re.search(pattern, path.rsplit("/", 1)[-1])
        if not match:
            raise ValueError(f"Cannot detect the month of file {path}")
        frame = frame.withColumn("_file_month", F.lit(match.group(1)))
    return select_columns(frame, columns)


def read_source(lakehouse: Lakehouse, dataset: dict) -> DataFrame:
    source = dataset["source"]
    columns = dataset["columns"]
    if source["kind"] == "table":
        return select_columns(lakehouse.read_table(source["path"].removeprefix("Tables/")), columns)
    files = lakehouse.list_files(source["path"], source["format"])
    if not files:
        raise FileNotFoundError(f"No {source['format']} files in {source['path']}")
    frames = [read_file(lakehouse, path, source, columns) for path in files]
    return reduce(DataFrame.unionByName, frames)
