from mobility_platform.io import Lakehouse
from mobility_platform.settings import load_datasets
from mobility_platform.silver.reader import read_source
from mobility_platform.silver.transform import standardize


def run_silver(bronze: Lakehouse, silver: Lakehouse, names: list[str] | None = None) -> list[str]:
    datasets = load_datasets()
    selected = names or list(datasets)
    for name in selected:
        dataset = datasets[name]
        frame = standardize(read_source(bronze, dataset), dataset)
        silver.write_table(frame, name, dataset["partition_by"])
    return selected
