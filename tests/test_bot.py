from mobility_services.quality.bot import QualityBot
from mobility_services.quality.runner import Check, SuiteReport
from mobility_services.quality.telegram import TelegramClient, TelegramError


class FakeTelegram:
    def __init__(self, updates=()):
        self.messages = []
        self.documents = []
        self.pending = list(updates)

    def updates(self, offset):
        pending, self.pending = self.pending, []
        return pending

    def send_message(self, chat_id, text):
        self.messages.append((chat_id, text))

    def send_document(self, chat_id, name, content):
        self.documents.append((chat_id, name, content))


def update(text, chat=1, identifier=10):
    return {"update_id": identifier, "message": {"chat": {"id": chat}, "text": text}}


def build(telegram, evaluate=None):
    requests = []

    def default(names):
        requests.append(names)
        return [SuiteReport("silver_weather", 5, [Check("expect_x", "a", True, "")])]

    bot = QualityBot(telegram, frozenset({1}), evaluate or default, ["silver_weather"])
    return bot, requests


def test_quality_command_sends_summary_and_report():
    telegram = FakeTelegram([update("/quality@mobility_bot silver_weather")])
    bot, requests = build(telegram)
    assert bot.poll_once(None) == 11
    assert requests == [["silver_weather"]]
    assert "1 of 1 checks passed" in telegram.messages[-1][1]
    assert telegram.documents[0][1].endswith(".html")


def test_unknown_chat_is_rejected():
    telegram = FakeTelegram()
    bot, requests = build(telegram)
    bot.handle(update("/quality", chat=2))
    assert requests == [] and "Access denied" in telegram.messages[0][1]


def test_unknown_suite_and_help():
    telegram = FakeTelegram()
    bot, requests = build(telegram)
    bot.handle(update("/quality nothing"))
    bot.handle(update("hello"))
    assert requests == []
    assert "Unknown suite" in telegram.messages[0][1]
    assert "/quality" in telegram.messages[1][1]


def test_failed_run_is_reported_to_the_user():
    def broken(names):
        raise RuntimeError("secret details")

    telegram = FakeTelegram()
    bot, _ = build(telegram, broken)
    bot.handle(update("/quality"))
    assert "Quality run failed" in telegram.messages[-1][1]
    assert "secret" not in telegram.messages[-1][1]


def test_network_errors_do_not_leak_the_token():
    import requests

    class Failing:
        def post(self, url, **kwargs):
            raise requests.ConnectionError(url)

    client = TelegramClient("123:secret-token", Failing())
    try:
        client.send_message(1, "x")
    except TelegramError as error:
        assert "secret-token" not in str(error)
        assert error.__suppress_context__
    else:
        raise AssertionError("TelegramError was expected")
