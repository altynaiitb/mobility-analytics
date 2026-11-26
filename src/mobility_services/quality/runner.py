import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import resources

import great_expectations as gx
import pandas as pd

logger = logging.getLogger("quality")


@dataclass(frozen=True)
class Check:
    expectation: str
    column: str
    success: bool
    details: str


@dataclass(frozen=True)
class SuiteReport:
    name: str
    rows: int = 0
    checks: list[Check] = field(default_factory=list)
    error: str | None = None

    @property
    def success(self) -> bool:
        return self.error is None and all(check.success for check in self.checks)

    @property
    def failures(self) -> list[Check]:
        return [check for check in self.checks if not check.success]


def load_rules() -> list[dict]:
    rules = resources.files("mobility_services.quality") / "rules.json"
    return json.loads(rules.read_text(encoding="utf-8"))["suites"]


def build_expectation(definition: dict, today: date):
    arguments = {key: value for key, value in definition.items() if key not in ("type", "max_age_days")}
    if "max_age_days" in definition:
        oldest = today - timedelta(days=definition["max_age_days"])
        arguments["min_value"] = int(oldest.strftime("%Y%m%d"))
    return getattr(gx.expectations, definition["type"])(**arguments)


def required_columns(suite: dict) -> list[str]:
    columns: set[str] = set(suite.get("where", {}))
    for definition in suite["expectations"]:
        if "column" in definition:
            columns.add(definition["column"])
        columns.update(definition.get("column_list", []))
    return sorted(columns)


def describe(result: dict, success: bool, exception: dict) -> str:
    message = exception.get("exception_message")
    if message:
        return str(message)
    if "unexpected_percent" in result and result["unexpected_percent"] is not None:
        sample = result.get("partial_unexpected_list", [])[:3]
        text = f"{result['unexpected_percent']:.3f}% unexpected"
        return text if success or not sample else f"{text}, for example {sample}"
    if "observed_value" in result:
        return f"observed {result['observed_value']}"
    return ""


def validate(frame: pd.DataFrame, suite: dict, today: date) -> list[Check]:
    context = gx.get_context(mode="ephemeral")
    batch = (
        context.data_sources.add_pandas(suite["name"])
        .add_dataframe_asset(suite["table"])
        .add_batch_definition_whole_dataframe("batch")
        .get_batch(batch_parameters={"dataframe": frame})
    )
    expectations = gx.ExpectationSuite(name=suite["name"])
    for definition in suite["expectations"]:
        expectations.add_expectation(build_expectation(definition, today))
    outcome = batch.validate(expectations)
    checks = []
    for item in outcome.results:
        configuration = item.expectation_config
        arguments = configuration.kwargs
        column = arguments.get("column") or ", ".join(arguments.get("column_list", [])) or "table"
        checks.append(
            Check(
                expectation=configuration.type,
                column=column,
                success=bool(item.success),
                details=describe(item.result or {}, bool(item.success), item.exception_info or {}),
            )
        )
    return checks


def run_suite(suite: dict, load: Callable[..., pd.DataFrame], today: date) -> SuiteReport:
    try:
        frame = load(
            suite["layer"],
            suite["table"],
            columns=required_columns(suite) or None,
            latest_partition=suite.get("latest_partition"),
        )
        for column, value in suite.get("where", {}).items():
            frame = frame[frame[column] == value]
        return SuiteReport(suite["name"], len(frame), validate(frame, suite, today))
    except Exception as error:
        logger.exception("Suite %s could not be evaluated", suite["name"])
        return SuiteReport(suite["name"], error=f"{type(error).__name__}: {error}"[:300])


def run_quality(
    load: Callable[..., pd.DataFrame],
    names: list[str] | None = None,
    today: date | None = None,
    rules: list[dict] | None = None,
) -> list[SuiteReport]:
    suites = rules if rules is not None else load_rules()
    selected = [suite for suite in suites if not names or suite["name"] in names]
    if not selected:
        raise LookupError("No quality suite matches the request")
    return [run_suite(suite, load, today or date.today()) for suite in selected]
