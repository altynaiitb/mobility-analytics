import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    lakehouse_mode: str
    workspace: str
    local_path: str
    tenant_id: str | None
    client_id: str | None
    client_secret: str | None
    auth_record_path: str
    timescale_dsn: str
    sync_interval_minutes: int
    telegram_token: str
    telegram_allowed_chats: frozenset[int]


def load_settings(environment: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if environment is None else environment
    chats = env.get("TELEGRAM_ALLOWED_CHAT_IDS", "")
    return Settings(
        lakehouse_mode=env.get("LAKEHOUSE_MODE", "onelake"),
        workspace=env.get("FABRIC_WORKSPACE", ""),
        local_path=env.get("LAKEHOUSE_LOCAL_PATH", ".lakehouse"),
        tenant_id=env.get("AZURE_TENANT_ID") or None,
        client_id=env.get("AZURE_CLIENT_ID") or None,
        client_secret=env.get("AZURE_CLIENT_SECRET") or None,
        auth_record_path=env.get("AUTH_RECORD_PATH", ".auth/record.json"),
        timescale_dsn=env.get("TIMESCALE_DSN", ""),
        sync_interval_minutes=int(env.get("SYNC_INTERVAL_MINUTES", "60")),
        telegram_token=env.get("TELEGRAM_BOT_TOKEN", ""),
        telegram_allowed_chats=frozenset(int(item) for item in chats.split(",") if item.strip()),
    )
