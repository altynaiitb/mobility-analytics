import pandas as pd

from mobility_platform.io import Lakehouse
from mobility_platform.silver.reader import read_source
from mobility_platform.silver.transform import standardize
from tests.sample_data import write_parquet

ENERGY = {
    "source": {"kind": "table", "path": "Tables/energy_hourly"},
    "columns": [
        {"name": "zone", "from": ["Zone"], "type": "string"},
        {"name": "measured_at", "from": ["timestamp", "Time Stamp"], "type": "timestamp"},
        {"name": "load_mw", "from": ["Load"], "type": "double"},
    ],
    "derived": {"load_gw": "load_mw / 1000"},
    "filters": ["load_mw >= 0"],
    "keys": ["zone", "measured_at"],
    "time_column": "measured_at",
    "partition_by": [],
}


def test_a_new_dataset_needs_only_a_configuration_entry(spark, tmp_path):
    rows = pd.DataFrame(
        {
            "ZONE": ["N.Y.C."] * 3,
            "Time Stamp": pd.to_datetime(["2025-06-01 08:00", "2025-06-01 08:00", "2025-06-01 09:00"]),
            "load": [5000.0, 5000.0, -1.0],
        }
    )
    write_parquet(rows, tmp_path / "Tables" / "energy_hourly" / "part-0.parquet")
    bronze = Lakehouse(spark, str(tmp_path), "parquet")
    result = standardize(read_source(bronze, ENERGY), ENERGY).collect()
    assert [(row.zone, row.load_gw, row.date_key, row.hour) for row in result] == [
        ("N.Y.C.", 5.0, 20250601, 8)
    ]
