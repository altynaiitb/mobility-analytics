import base64
import json
import zipfile
from io import BytesIO

from deploy.deploy import deploy, library_archive, parse_arguments
from deploy.fabric_client import FabricClient


class Response:
    def __init__(self, body=None, status_code=200):
        self.body = body or {}
        self.status_code = status_code
        self.headers = {}
        self.text = json.dumps(self.body)

    def json(self):
        return self.body


class FakeFabric:
    def __init__(self):
        self.items = []
        self.definitions = {}
        self.updates = []

    def request(self, method, url, headers, timeout, json=None):
        if url.endswith("/workspaces"):
            return Response({"value": [{"displayName": "ws", "id": "workspace-1"}]})
        if "/warehouses/" in url:
            return Response({"properties": {"connectionString": "host.datawarehouse.fabric.microsoft.com"}})
        if "items?type=" in url:
            kind = url.rsplit("=", 1)[1]
            return Response({"value": [item for item in self.items if item["type"] == kind]})
        if url.endswith("/updateDefinition"):
            self.updates.append(url)
            return Response()
        kind = "Warehouse" if url.endswith("/warehouses") else json["type"]
        item = {"id": f"id-{json['displayName']}", "displayName": json["displayName"], "type": kind}
        self.items.append(item)
        self.definitions[json["displayName"]] = json.get("definition")
        return Response(item, 201)


class Credential:
    def get_token(self, scope):
        return type("Token", (), {"token": "t"})()


def decoded(definition, path):
    part = next(item for item in definition["parts"] if item["path"] == path)
    return base64.b64decode(part["payload"]).decode()


def test_deployment_resolves_every_placeholder(monkeypatch):
    monkeypatch.setenv("OPENAQ_API_KEY", "key-123")
    options = parse_arguments(["--workspace", "ws", "--http-connection-id", "connection-1", "--months", "2"])
    fabric = FakeFabric()
    credential = Credential()
    deploy(FabricClient(credential, fabric), credential, options, upload=lambda *arguments: None)
    assert len(fabric.items) == 12
    pipeline = decoded(fabric.definitions["pl_medallion"], "pipeline-content.json")
    assert "{{" not in pipeline and "connection-1" in pipeline and "id-nb_gold" in pipeline
    assert json.loads(pipeline)["properties"]["parameters"]["months_to_load"]["defaultValue"] == 2
    mashup = decoded(fabric.definitions["df_openaq"], "mashup.pq")
    assert "{{workspace_id}}" not in mashup and "key-123" in mashup and "id-lh_bronze" in mashup

    deploy(FabricClient(credential, fabric), credential, options, upload=lambda *arguments: None)
    assert len(fabric.items) == 12
    assert len(fabric.updates) == 4


def test_library_archive_contains_code_and_configuration():
    names = zipfile.ZipFile(BytesIO(library_archive())).namelist()
    assert "mobility_platform/config/datasets.json" in names
    assert "mobility_platform/gold/pipeline.py" in names
    assert not any("__pycache__" in name for name in names)
