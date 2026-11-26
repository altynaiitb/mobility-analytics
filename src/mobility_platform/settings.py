import json
from importlib import resources


def load_datasets() -> dict:
    config = resources.files("mobility_platform") / "config" / "datasets.json"
    return json.loads(config.read_text(encoding="utf-8"))
