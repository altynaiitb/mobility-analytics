from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from deltalake import write_deltalake
from pyspark.sql import SparkSession

from mobility_platform.gold.pipeline import run_gold
from mobility_platform.io import Lakehouse
from mobility_platform.settings import load_datasets
from mobility_platform.silver.pipeline import run_silver
from mobility_platform.spark import configure
from tests.sample_data import write_bronze


@pytest.fixture(scope="session")
def spark():
    session = (
        SparkSession.builder.master("local[2]")
        .appName("mobility-tests")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield configure(session)
    session.stop()


@pytest.fixture(scope="session")
def lakehouses(spark, tmp_path_factory):
    root = tmp_path_factory.mktemp("onelake")
    write_bronze(root / "lh_bronze")
    bronze, silver, gold = (
        Lakehouse(spark, str(root / f"lh_{layer}"), "parquet") for layer in ("bronze", "silver", "gold")
    )
    run_silver(bronze, silver)
    run_gold(silver, gold)
    return {"root": root, "bronze": bronze, "silver": silver, "gold": gold}


@pytest.fixture(scope="session")
def delta_root(lakehouses, tmp_path_factory) -> Path:
    target = tmp_path_factory.mktemp("delta")
    datasets = load_datasets()
    partitions = {name: dataset["partition_by"] for name, dataset in datasets.items()}
    for layer in ("silver", "gold"):
        for table in sorted((lakehouses["root"] / f"lh_{layer}" / "Tables").iterdir()):
            data = pq.read_table(table)
            for index, column in enumerate(data.schema):
                if pa.types.is_dictionary(column.type):
                    values = data.column(index).cast(column.type.value_type)
                    data = data.set_column(index, column.name, values)
            write_deltalake(
                str(target / f"lh_{layer}" / "Tables" / table.name),
                data,
                partition_by=partitions.get(table.name) or None,
            )
    return target
