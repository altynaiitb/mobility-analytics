import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from html import escape

from mobility_services.lakehouse import LakehouseReader
from mobility_services.quality.report import html_report, summary
from mobility_services.quality.runner import SuiteReport, load_rules, run_quality
from mobility_services.quality.telegram import TelegramClient, TelegramError
from mobility_services.settings import load_settings

COMMANDS = {
    "quality": "Run data quality checks, optionally for one suite",
    "suites": "List the available suites",
    "help": "Show how to use the bot",
}
HELP = (
    "Send /quality to check all tables or /quality &lt;suite&gt; to check one of them. "
    "Send /suites to see the names."
)

logger = logging.getLogger("quality.bot")


class QualityBot:
    def __init__(
        self,
        telegram: TelegramClient,
        allowed_chats: frozenset[int],
        evaluate: Callable[[list[str] | None], list[SuiteReport]],
        suite_names: list[str],
    ):
        self.telegram = telegram
        self.allowed_chats = allowed_chats
        self.evaluate = evaluate
        self.suite_names = suite_names

    def handle(self, update: dict) -> None:
        message = update.get("message") or {}
        words = (message.get("text") or "").split()
        if not words:
            return
        chat_id = message["chat"]["id"]
        if chat_id not in self.allowed_chats:
            self.telegram.send_message(
                chat_id, f"Access denied. Add chat id <code>{chat_id}</code> to the allowed list."
            )
            return
        command = words[0].split("@")[0].lower()
        if command == "/quality":
            self.report(chat_id, words[1:])
        elif command == "/suites":
            self.telegram.send_message(chat_id, "\n".join(map(escape, self.suite_names)))
        else:
            self.telegram.send_message(chat_id, HELP)

    def report(self, chat_id: int, requested: list[str]) -> None:
        unknown = [name for name in requested if name not in self.suite_names]
        if unknown:
            self.telegram.send_message(chat_id, f"Unknown suite: {escape(', '.join(unknown))}. Try /suites")
            return
        self.telegram.send_message(chat_id, "⏳ Running data quality checks…")
        try:
            reports = self.evaluate(requested or None)
        except Exception as error:
            logger.exception("Quality run failed")
            self.telegram.send_message(chat_id, f"❌ Quality run failed: {type(error).__name__}")
            return
        created_at = datetime.now(UTC)
        self.telegram.send_message(chat_id, summary(reports))
        self.telegram.send_document(
            chat_id, f"quality-{created_at:%Y%m%d-%H%M}.html", html_report(reports, created_at)
        )

    def poll_once(self, offset: int | None) -> int | None:
        for update in self.telegram.updates(offset):
            offset = update["update_id"] + 1
            try:
                self.handle(update)
            except TelegramError:
                logger.exception("Could not answer update %s", update["update_id"])
        return offset


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    settings = load_settings()
    reader = LakehouseReader(settings)
    telegram = TelegramClient(settings.telegram_token)
    bot = QualityBot(
        telegram,
        settings.telegram_allowed_chats,
        lambda names: run_quality(reader.read, names),
        [suite["name"] for suite in load_rules()],
    )
    offset = None
    registered = False
    logger.info("Quality bot is running")
    while True:
        try:
            if not registered:
                telegram.set_commands(COMMANDS)
                registered = True
            offset = bot.poll_once(offset)
        except TelegramError:
            logger.exception("Telegram is unavailable, retrying")
            time.sleep(5)


if __name__ == "__main__":
    main()
