from pathlib import Path

import pandas as pd
from deltalake import DeltaTable

from mobility_services.auth import STORAGE_SCOPE, create_credential
from mobility_services.settings import Settings


class LakehouseReader:
    def __init__(self, settings: Settings, credential=None):
        self.settings = settings
        self.credential = credential

    def location(self, layer: str, table: str) -> str:
        if self.settings.lakehouse_mode == "local":
            return str(Path(self.settings.local_path) / f"lh_{layer}" / "Tables" / table)
        return (
            f"abfss://{self.settings.workspace}@onelake.dfs.fabric.microsoft.com/"
            f"lh_{layer}.Lakehouse/Tables/{table}"
        )

    def storage_options(self) -> dict | None:
        if self.settings.lakehouse_mode == "local":
            return None
        if self.credential is None:
            self.credential = create_credential(self.settings)
        token = self.credential.get_token(STORAGE_SCOPE).token
        return {"bearer_token": token, "use_fabric_endpoint": "true"}

    def read(
        self,
        layer: str,
        table: str,
        columns: list[str] | None = None,
        latest_partition: str | None = None,
    ) -> pd.DataFrame:
        delta = DeltaTable(self.location(layer, table), storage_options=self.storage_options())
        filters = None
        if latest_partition:
            values = [partition[latest_partition] for partition in delta.partitions()]
            if values:
                filters = [(latest_partition, "=", max(values))]
        return delta.to_pandas(columns=columns, filters=filters)
