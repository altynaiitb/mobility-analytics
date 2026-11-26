import base64
import time

import requests

API = "https://api.fabric.microsoft.com/v1"
SCOPE = "https://api.fabric.microsoft.com/.default"


class FabricClient:
    def __init__(self, credential, session: requests.Session | None = None):
        self.credential = credential
        self.session = session or requests.Session()

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        address = url if url.startswith("https://") else f"{API}/{url}"
        headers = {"Authorization": f"Bearer {self.credential.get_token(SCOPE).token}"}
        response = self.session.request(method, address, headers=headers, timeout=120, **kwargs)
        if response.status_code >= 400:
            raise RuntimeError(f"{method} {address} failed with {response.status_code}: {response.text}")
        return response

    def wait(self, response: requests.Response) -> None:
        if response.status_code != 202:
            return
        location = response.headers["Location"]
        delay = int(response.headers.get("Retry-After", 5))
        while True:
            time.sleep(delay)
            operation = self.request("GET", location).json()
            status = operation.get("status")
            if status == "Succeeded":
                return
            if status not in ("NotStarted", "Running"):
                raise RuntimeError(f"Fabric operation ended with {operation}")

    def paged(self, url: str) -> list[dict]:
        results: list[dict] = []
        while url:
            body = self.request("GET", url).json()
            results.extend(body["value"])
            url = body.get("continuationUri")
        return results

    def workspace_id(self, name: str) -> str:
        for workspace in self.paged("workspaces"):
            if workspace["displayName"] == name:
                return workspace["id"]
        raise LookupError(f"Workspace {name} was not found")

    def find_item(self, workspace_id: str, item_type: str, name: str) -> str | None:
        items = self.paged(f"workspaces/{workspace_id}/items?type={item_type}")
        return next((item["id"] for item in items if item["displayName"] == name), None)

    def upsert_item(
        self,
        workspace_id: str,
        item_type: str,
        name: str,
        definition: dict | None = None,
        overwrite: bool = True,
    ) -> str:
        item_id = self.find_item(workspace_id, item_type, name)
        if item_id is None:
            body = {"displayName": name}
            if item_type != "Warehouse":
                body["type"] = item_type
            if definition:
                body["definition"] = definition
            collection = "warehouses" if item_type == "Warehouse" else "items"
            self.wait(self.request("POST", f"workspaces/{workspace_id}/{collection}", json=body))
            item_id = self.find_item(workspace_id, item_type, name)
            if item_id is None:
                raise RuntimeError(f"{item_type} {name} was not created")
        elif definition and overwrite:
            url = f"workspaces/{workspace_id}/items/{item_id}/updateDefinition"
            self.wait(self.request("POST", url, json={"definition": definition}))
        return item_id


def definition(parts: dict[str, str], definition_format: str | None = None) -> dict:
    body: dict = {
        "parts": [
            {
                "path": path,
                "payload": base64.b64encode(content.encode("utf-8")).decode("ascii"),
                "payloadType": "InlineBase64",
            }
            for path, content in parts.items()
        ]
    }
    if definition_format:
        body["format"] = definition_format
    return body
