import requests


class TelegramError(RuntimeError):
    pass


class TelegramClient:
    def __init__(self, token: str, session: requests.Session | None = None):
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not set")
        self.base = f"https://api.telegram.org/bot{token}"
        self.session = session or requests.Session()

    def call(self, method: str, timeout: int = 30, **kwargs):
        try:
            response = self.session.post(f"{self.base}/{method}", timeout=timeout, **kwargs)
            body = response.json()
        except (requests.RequestException, ValueError) as error:
            raise TelegramError(f"{method} failed: {type(error).__name__}") from None
        if not body.get("ok"):
            raise TelegramError(f"{method} failed: {body.get('description')}")
        return body["result"]

    def updates(self, offset: int | None, wait_seconds: int = 50) -> list[dict]:
        payload = {"timeout": wait_seconds, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        return self.call("getUpdates", timeout=wait_seconds + 10, json=payload)

    def send_message(self, chat_id: int, text: str) -> None:
        self.call("sendMessage", json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"})

    def send_document(self, chat_id: int, name: str, content: str) -> None:
        self.call(
            "sendDocument",
            data={"chat_id": chat_id},
            files={"document": (name, content.encode("utf-8"), "text/html")},
        )

    def set_commands(self, commands: dict[str, str]) -> None:
        payload = [{"command": name, "description": text} for name, text in commands.items()]
        self.call("setMyCommands", json={"commands": payload})
