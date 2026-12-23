"""Two-level Pydantic and profile QA validator for DDI-Lifecycle (3.3 XML and 4.0 JSON)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from dartfx.utils import xml as ET
from dartfx.utils.validation import (
    DimensionScore,
    ValidationIssue,
    ValidationLevel,
    ValidationReport,
    ValidationSeverity,
    dimension_status_from_score,
)

from .codec_3_3 import from_ddi33_xml, validate_ddi33_compatibility
from .model_4_0_rc1 import CogsValue, DDIInstance, ResourcePackage


def _detect_version(data: Any, requested: str | None) -> str:
    if requested:
        return requested
    if isinstance(data, str):
        stripped = data.lstrip()
        if stripped.startswith("<"):
            return "3.3"
        if stripped.startswith("{"):
            return "4.0"
    if isinstance(data, Path) and data.suffix.lower() == ".xml":
        return "3.3"
    return "4.0"


def _evaluate_lifecycle_profile(
    obj: CogsValue | None,
    raw_dict: dict[str, Any] | None,
    *,
    version: str,
) -> tuple[list[ValidationIssue], dict[str, DimensionScore], float]:
    issues: list[ValidationIssue] = []
    dim_passed: dict[str, int] = {"identity": 0, "structure": 0}
    dim_total: dict[str, int] = {"identity": 0, "structure": 0}
    dim_labels = {
        "identity": "Agency / ID / Version Integrity",
        "structure": "Lifecycle Structure & Content",
    }

    def check(dim: str, code: str, cond: bool, severity: ValidationSeverity, msg: str, loc: str = "#") -> None:
        dim_total[dim] = dim_total.get(dim, 0) + 1
        if cond:
            dim_passed[dim] = dim_passed.get(dim, 0) + 1
        else:
            issues.append(
                ValidationIssue(
                    code=code,
                    level=ValidationLevel.PROFILE,
                    severity=severity,
                    message=msg,
                    location=loc,
                    dimension=dim,
                    engine="profile-rule",
                )
            )

    if obj is not None:
        agency = getattr(obj, "agency", None) or getattr(obj, "Agency", None)
        ident = getattr(obj, "id", None) or getattr(obj, "ID", None)
        ver = getattr(obj, "version", None) or getattr(obj, "Version", None)
        check(
            "identity",
            "ddil.missing_agency",
            bool(agency),
            ValidationSeverity.WARNING,
            "Root object lacks Agency.",
            "$.agency",
        )
        check("identity", "ddil.missing_id", bool(ident), ValidationSeverity.WARNING, "Root object lacks ID.", "$.id")
        check(
            "identity",
            "ddil.missing_version",
            bool(ver),
            ValidationSeverity.WARNING,
            "Root object lacks Version.",
            "$.version",
        )
        check(
            "structure",
            "ddil.root_packaging",
            isinstance(obj, (DDIInstance, ResourcePackage)),
            ValidationSeverity.INFO,
            f"Root object is {type(obj).__name__} (expected DDIInstance or ResourcePackage).",
            "$",
        )
    elif raw_dict is not None:
        check(
            "identity",
            "ddil.missing_agency",
            bool(raw_dict.get("Agency") or raw_dict.get("agency")),
            ValidationSeverity.WARNING,
            "Root object lacks Agency.",
            "$.Agency",
        )
        check(
            "identity",
            "ddil.missing_id",
            bool(raw_dict.get("ID") or raw_dict.get("id")),
            ValidationSeverity.WARNING,
            "Root object lacks ID.",
            "$.ID",
        )
        check(
            "identity",
            "ddil.missing_version",
            bool(raw_dict.get("Version") or raw_dict.get("version")),
            ValidationSeverity.WARNING,
            "Root object lacks Version.",
            "$.Version",
        )

    if version.startswith("3") and obj is not None:
        compat_issues = validate_ddi33_compatibility(obj)
        dim_total["structure"] += max(1, len(compat_issues))
        if not compat_issues:
            dim_passed["structure"] += 1
        else:
            for ci in compat_issues:
                issues.append(
                    ValidationIssue(
                        code="ddil.ddi33_compatibility",
                        level=ValidationLevel.PROFILE,
                        severity=ValidationSeverity.WARNING,
                        message=ci.message,
                        location=ci.path,
                        dimension="structure",
                        engine="ddi33-compat",
                    )
                )

    dimensions: dict[str, DimensionScore] = {}
    total_passed = 0
    total_checks = 0
    for dim_key, label in dim_labels.items():
        tot = dim_total.get(dim_key, 0)
        pas = dim_passed.get(dim_key, 0)
        if tot == 0:
            continue
        dim_score = round((pas / tot) * 100.0, 2)
        dimensions[dim_key] = DimensionScore(
            dimension=dim_key,
            label=label,
            score=dim_score,
            status=dimension_status_from_score(dim_score),
            passed_checks=pas,
            total_checks=tot,
        )
        total_passed += pas
        total_checks += tot

    overall = round((total_passed / total_checks) * 100.0, 2) if total_checks else 100.0
    return issues, dimensions, overall


def validate_lifecycle(
    data: CogsValue | dict[str, Any] | str | Path,
    *,
    version: str | None = None,
    profile: str | None = "recommended",
    strict: bool = False,
    include_profile: bool = True,
    max_issues: int = 200,
    min_severity: ValidationSeverity | str = ValidationSeverity.WARNING,
) -> ValidationReport:
    """Validate a DDI-Lifecycle artifact (4.0 JSON or 3.3 XML) without XSD."""
    t0 = time.perf_counter()
    resolved_ver = _detect_version(data, version)
    issues: list[ValidationIssue] = []
    engines_run: list[str] = ["pydantic"]
    obj: CogsValue | None = None
    raw_dict: dict[str, Any] | None = None

    try:
        if isinstance(data, CogsValue):
            obj = data
        elif isinstance(data, dict):
            raw_dict = data
            if not raw_dict:
                raise ValueError("DDI-Lifecycle JSON payload is empty.")
        elif isinstance(data, Path):
            content = data.read_text(encoding="utf-8")
            if content.lstrip().startswith("<"):
                resolved_ver = "3.3"
                obj = from_ddi33_xml(content)
            else:
                resolved_ver = version or "4.0"
                raw_dict = json.loads(content)
                if not isinstance(raw_dict, dict):
                    raise ValueError("Expected a JSON object for DDI-Lifecycle 4.0.")
        elif isinstance(data, str):
            stripped = data.lstrip()
            if stripped.startswith("<"):
                resolved_ver = "3.3"
                obj = from_ddi33_xml(data)
            elif stripped.startswith("{"):
                resolved_ver = version or "4.0"
                raw_dict = json.loads(data)
                if not isinstance(raw_dict, dict):
                    raise ValueError("Expected a JSON object for DDI-Lifecycle 4.0.")
            else:
                p = Path(data)
                if not p.is_file():
                    raise ValueError(f"DDI-Lifecycle file not found: {data}")
                return validate_lifecycle(
                    p,
                    version=version,
                    profile=profile,
                    strict=strict,
                    include_profile=include_profile,
                    max_issues=max_issues,
                )
        else:
            raise ValueError(f"Unsupported DDI-Lifecycle payload type: {type(data).__name__}")
    except (ET.ParseError, ET.XMLSecurityError) as exc:
        issues.append(
            ValidationIssue(
                code="ddil.xml_parse_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                location="xml",
                engine="pydantic",
            )
        )
    except Exception as exc:
        issues.append(
            ValidationIssue(
                code="ddil.parse_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                engine="pydantic",
            )
        )

    dimensions: dict[str, DimensionScore] = {}
    score: float | None = None
    if include_profile and (obj is not None or raw_dict is not None):
        engines_run.append("profile-rule")
        if resolved_ver.startswith("3"):
            engines_run.append("ddi33-compat")
        prof_issues, dimensions, score = _evaluate_lifecycle_profile(obj, raw_dict, version=resolved_ver)
        issues.extend(prof_issues)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return ValidationReport.from_issues(
        spec=f"ddi-l@{resolved_ver}",
        profile=profile if include_profile else None,
        issues=issues,
        dimensions=dimensions,
        strict=strict,
        include_profile=include_profile,
        score=score,
        max_issues=max_issues,
        min_severity=min_severity,
        duration_ms=elapsed_ms,
        metadata={"engines_run": engines_run, "strict": strict},
    )
