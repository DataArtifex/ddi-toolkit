"""Tests for dartfx.ddi.ddilifecycle.validator."""

from __future__ import annotations

from dartfx.ddi.ddilifecycle import validate_lifecycle
from dartfx.utils.validation import ValidationReport


def test_validate_lifecycle_json_dict() -> None:
    payload = {
        "Agency": "org.example",
        "ID": "inst-1",
        "Version": "1.0.0",
    }
    report = validate_lifecycle(payload, version="4.0")
    assert isinstance(report, ValidationReport)
    assert report.spec == "ddi-l@4.0"
    assert report.summary.valid is True
    assert report.summary.score == 100.0
    assert "Validation Report" in report.to_markdown()


def test_validate_lifecycle_malformed_xml_fails_schema() -> None:
    report = validate_lifecycle("<DDIInstance><broken>", version="3.3")
    assert report.summary.valid is False
    assert report.summary.errors_count >= 1
