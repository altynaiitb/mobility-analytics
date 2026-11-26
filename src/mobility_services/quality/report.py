from datetime import datetime
from html import escape

from mobility_services.quality.runner import SuiteReport

MESSAGE_LIMIT = 4000


def totals(reports: list[SuiteReport]) -> tuple[int, int, int]:
    checks = [check for report in reports for check in report.checks]
    passed = sum(check.success for check in checks)
    broken = sum(report.error is not None for report in reports)
    return passed, len(checks), broken


def summary(reports: list[SuiteReport]) -> str:
    passed, total, broken = totals(reports)
    healthy = all(report.success for report in reports)
    lines = [
        f"<b>Data quality: {'OK' if healthy else 'FAILED'}</b>",
        f"{passed} of {total} checks passed in {len(reports)} suites",
    ]
    if broken:
        lines.append(f"{broken} suites could not be evaluated")
    for report in reports:
        mark = "OK" if report.success else "FAIL"
        lines.append(f"\n{mark} <b>{escape(report.name)}</b> ({report.rows:,} rows)")
        if report.error:
            lines.append(escape(report.error))
        for check in report.failures:
            name = check.expectation.removeprefix("expect_").replace("_", " ")
            lines.append(f"- {escape(check.column)}: {escape(name)}. {escape(check.details[:150])}")
    text = ""
    for line in lines:
        if len(text) + len(line) > MESSAGE_LIMIT:
            return f"{text}\n... the full list is in the attached report"
        text = f"{text}\n{line}" if text else line
    return text


def html_report(reports: list[SuiteReport], created_at: datetime) -> str:
    passed, total, _ = totals(reports)
    sections = []
    for report in reports:
        rows = "".join(
            f"<tr class='{'pass' if check.success else 'fail'}'>"
            f"<td>{'PASS' if check.success else 'FAIL'}</td><td>{escape(check.column)}</td>"
            f"<td>{escape(check.expectation)}</td><td>{escape(check.details)}</td></tr>"
            for check in report.checks
        )
        body = (
            f"<p class='fail'>{escape(report.error)}</p>"
            if report.error
            else "<table><tr><th>Status</th><th>Column</th><th>Expectation</th><th>Details</th></tr>"
            f"{rows}</table>"
        )
        sections.append(f"<h2>{escape(report.name)} ({report.rows:,} rows)</h2>{body}")
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Data quality report</title>"
        "<style>body{font-family:sans-serif;margin:32px}table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #ccc;padding:6px 10px;text-align:left}"
        ".pass td:first-child{color:#1a7f37}.fail td:first-child,p.fail{color:#cf222e}"
        ".fail{background:#fff1f1}</style></head><body>"
        f"<h1>Data quality report</h1><p>{created_at:%Y-%m-%d %H:%M} UTC. "
        f"{passed} of {total} checks passed.</p>{''.join(sections)}</body></html>"
    )
