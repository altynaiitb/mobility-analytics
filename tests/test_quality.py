from datetime import UTC, date, datetime

from mobility_services.lakehouse import LakehouseReader
from mobility_services.quality.report import MESSAGE_LIMIT, html_report, summary
from mobility_services.quality.runner import Check, SuiteReport, load_rules, run_quality
from mobility_services.settings import load_settings

TODAY = date(2025, 6, 12)


def reader(delta_root):
    return LakehouseReader(
        load_settings({"LAKEHOUSE_MODE": "local", "LAKEHOUSE_LOCAL_PATH": str(delta_root)})
    )


def test_every_rule_is_evaluated_on_real_tables(delta_root):
    reports = run_quality(reader(delta_root).read, today=TODAY)
    assert [report.name for report in reports] == [suite["name"] for suite in load_rules()]
    assert [report.error for report in reports] == [None] * len(reports)
    assert all(
        len(report.checks) == len(suite["expectations"])
        for report, suite in zip(reports, load_rules(), strict=True)
    )
    failures = {
        (report.name, check.expectation, check.details) for report in reports for check in report.failures
    }
    assert all("exception" not in details.lower() for _, _, details in failures)
    unexpected = {
        (name, expectation)
        for name, expectation, _ in failures
        if expectation != "expect_table_row_count_to_be_between"
    }
    assert unexpected == set(), failures


def test_stale_data_fails_the_freshness_check(delta_root):
    report = run_quality(reader(delta_root).read, ["silver_fx_rates"], today=date(2026, 1, 1))[0]
    assert [check.column for check in report.failures] == ["date_key"]


def test_bad_values_are_reported(delta_root):
    rules = [
        {
            "name": "strict",
            "layer": "silver",
            "table": "weather",
            "expectations": [
                {"type": "ExpectColumnValuesToBeBetween", "column": "temperature_c", "max_value": 13}
            ],
        }
    ]
    report = run_quality(reader(delta_root).read, today=TODAY, rules=rules)[0]
    assert not report.success
    assert "unexpected" in report.failures[0].details


def test_missing_table_is_reported_instead_of_crashing(delta_root):
    rules = [{"name": "ghost", "layer": "gold", "table": "ghost", "expectations": []}]
    report = run_quality(reader(delta_root).read, today=TODAY, rules=rules)[0]
    assert report.error and not report.success


def test_report_is_escaped_and_fits_into_a_message():
    checks = [Check("expect_column_values_to_not_be_null", "<script>", False, "x" * 200)] * 100
    reports = [SuiteReport("suite", 10, checks)]
    text = summary(reports)
    assert len(text) <= MESSAGE_LIMIT + 100
    assert "<script>" not in text
    page = html_report(reports, datetime(2025, 6, 12, tzinfo=UTC))
    assert "&lt;script&gt;" in page and "0 of 100 checks passed" in page
