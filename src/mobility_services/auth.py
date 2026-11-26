from pathlib import Path

from azure.identity import (
    AuthenticationRecord,
    ClientSecretCredential,
    DeviceCodeCredential,
    TokenCachePersistenceOptions,
)

from mobility_services.settings import Settings

STORAGE_SCOPE = "https://storage.azure.com/.default"


def cache_options() -> TokenCachePersistenceOptions:
    return TokenCachePersistenceOptions(name="mobility", allow_unencrypted_storage=True)


def device_code_arguments(settings: Settings) -> dict:
    arguments: dict = {"cache_persistence_options": cache_options()}
    if settings.tenant_id:
        arguments["tenant_id"] = settings.tenant_id
    return arguments


def create_credential(settings: Settings):
    if settings.client_id and settings.client_secret and settings.tenant_id:
        return ClientSecretCredential(settings.tenant_id, settings.client_id, settings.client_secret)
    record = Path(settings.auth_record_path)
    if not record.exists():
        raise RuntimeError("Sign in first: python -m mobility_services.login")
    return DeviceCodeCredential(
        authentication_record=AuthenticationRecord.deserialize(record.read_text(encoding="utf-8")),
        disable_automatic_authentication=True,
        **device_code_arguments(settings),
    )


def sign_in(settings: Settings) -> Path:
    credential = DeviceCodeCredential(**device_code_arguments(settings))
    record = credential.authenticate(scopes=[STORAGE_SCOPE])
    path = Path(settings.auth_record_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(record.serialize(), encoding="utf-8")
    return path
