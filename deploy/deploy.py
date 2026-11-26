import argparse
import io
import json
import os
import re
import zipfile
from pathlib import Path

from deploy.fabric_client import FabricClient, definition

ROOT = Path(__file__).resolve().parents[1]
LAKEHOUSES = ("lh_bronze", "lh_silver", "lh_gold")
WAREHOUSE = "wh_mobility"
NOTEBOOKS = ("nb_silver", "nb_gold", "nb_dashboards")
DATAFLOWS = ("df_openaq", "df_economy", "df_weather", "df_reference")
PIPELINE = "pl_medallion"
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


def render(template: str, values: dict[str, str]) -> str:
    def replace(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"No value for placeholder {key}")
        return values[key]

    return PLACEHOLDER.sub(replace, template)


def render_pipeline(template: str, values: dict[str, str]) -> str:
    pipeline = json.loads(render(template, values))
    for parameter in pipeline["properties"]["parameters"].values():
        parameter["defaultValue"] = int(parameter["defaultValue"])
    return json.dumps(pipeline)


def library_archive() -> bytes:
    buffer = io.BytesIO()
    source = ROOT / "src"
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((source / "mobility_platform").rglob("*")):
            if path.suffix in (".py", ".json"):
                archive.write(path, path.relative_to(source).as_posix())
    return buffer.getvalue()


def upload_library(credential, workspace_id: str, lakehouse_id: str) -> None:
    from azure.storage.filedatalake import DataLakeServiceClient

    service = DataLakeServiceClient("https://onelake.dfs.fabric.microsoft.com", credential=credential)
    file_system = service.get_file_system_client(workspace_id)
    target = file_system.get_file_client(f"{lakehouse_id}/Files/libs/mobility_platform.zip")
    target.upload_data(library_archive(), overwrite=True)


def warehouse_endpoint(client: FabricClient, workspace_id: str, warehouse_id: str) -> str:
    warehouse = client.request("GET", f"workspaces/{workspace_id}/warehouses/{warehouse_id}").json()
    properties = warehouse["properties"]
    return properties.get("connectionString") or properties["connectionInfo"]


def deploy(client: FabricClient, credential, options: argparse.Namespace, upload=upload_library) -> dict:
    workspace_id = client.workspace_id(options.workspace)
    values = {
        "workspace_id": workspace_id,
        "http_connection_id": options.http_connection_id,
        "months_to_load": str(options.months),
        "lag_months": str(options.lag),
        "openaq_api_key": options.openaq_api_key,
    }
    for name in LAKEHOUSES:
        values[f"{name}_id"] = client.upsert_item(workspace_id, "Lakehouse", name)
        print(f"Lakehouse {name} is ready")
    values[f"{WAREHOUSE}_id"] = client.upsert_item(workspace_id, "Warehouse", WAREHOUSE)
    values["warehouse_endpoint"] = warehouse_endpoint(client, workspace_id, values[f"{WAREHOUSE}_id"])
    print(f"Warehouse {WAREHOUSE} is ready")

    upload(credential, workspace_id, values["lh_bronze_id"])
    print("Python library is uploaded")

    for name in NOTEBOOKS:
        content = (ROOT / "notebooks" / f"{name}.ipynb").read_text(encoding="utf-8")
        body = definition({"notebook-content.ipynb": content}, "ipynb")
        values[f"{name}_id"] = client.upsert_item(workspace_id, "Notebook", name, body)
        print(f"Notebook {name} is deployed")

    for name in DATAFLOWS:
        folder = ROOT / "fabric" / "dataflows" / name
        parts = {
            file_name: render((folder / file_name).read_text(encoding="utf-8"), values)
            for file_name in ("queryMetadata.json", "mashup.pq")
        }
        values[f"{name}_id"] = client.upsert_item(
            workspace_id, "Dataflow", name, definition(parts), overwrite=options.overwrite_dataflows
        )
        print(f"Dataflow {name} is deployed")

    template = (ROOT / "fabric" / "pipelines" / f"{PIPELINE}.json").read_text(encoding="utf-8")
    body = definition({"pipeline-content.json": render_pipeline(template, values)})
    values[f"{PIPELINE}_id"] = client.upsert_item(workspace_id, "DataPipeline", PIPELINE, body)
    print(f"Pipeline {PIPELINE} is deployed")
    return values


def parse_arguments(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deploy the project to a Microsoft Fabric workspace")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--http-connection-id", required=True)
    parser.add_argument("--months", type=int, default=24)
    parser.add_argument("--lag", type=int, default=3)
    parser.add_argument("--tenant-id")
    parser.add_argument("--overwrite-dataflows", action="store_true")
    options = parser.parse_args(arguments)
    options.openaq_api_key = os.environ.get("OPENAQ_API_KEY", "")
    if not options.openaq_api_key:
        parser.error("Set the OPENAQ_API_KEY environment variable")
    return options


def main() -> None:
    from azure.identity import InteractiveBrowserCredential

    options = parse_arguments()
    credential = InteractiveBrowserCredential(tenant_id=options.tenant_id)
    deploy(FabricClient(credential), credential, options)


if __name__ == "__main__":
    main()
