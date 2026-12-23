from __future__ import annotations

import logging
import re
import urllib.parse
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from dartfx.utils import xml as ET

from .extract import (
    CategorySummary,
    CodebookMetadata,
    ExternalResource,
    FileSummary,
    GeoBoundingBox,
    StudyAgent,
    StudyFunding,
    StudyIdentifier,
    StudyKeyword,
    StudyNation,
    TemporalRange,
    VariableSummary,
    allocate_variables_per_file,
    extract_codebook_metadata,
)
from .markdown import codebook_to_markdown
from .model import codeBookType, loadxml, loadxmlstring
from .profiler import (
    CoverageTreeNode,
    DdiCodebookProfile,
    XmlStructureNode,
    analyze_ddic_profile,
    build_xml_structure_tree,
    calculate_quality_grade,
)

if TYPE_CHECKING:
    from rdflib import Graph

    from .converters import CodebookToLifecycleConverter

__all__ = [
    "CategorySummary",
    "CodebookMetadata",
    "CoverageTreeNode",
    "DdiCodebookProfile",
    "ExternalResource",
    "FileSummary",
    "GeoBoundingBox",
    "StudyAgent",
    "StudyFunding",
    "StudyIdentifier",
    "StudyKeyword",
    "StudyNation",
    "TemporalRange",
    "VariableSummary",
    "XmlStructureNode",
    "allocate_variables_per_file",
    "analyze_ddic_profile",
    "build_xml_structure_tree",
    "calculate_quality_grade",
    "codebook_to_cdif",
    "codebook_to_cdif_graph",
    "codebook_to_cdif_graph_with_stats",
    "codebook_to_cdif_with_stats",
    "codebook_to_ddi33_fragments",
    "codebook_to_ddi33_xml",
    "codebook_to_ddi4",
    "codebook_to_ddi4_json",
    "codebook_to_ddi4_xml",
    "codebook_to_lifecycle",
    "codebook_to_markdown",
    "extract_codebook_metadata",
    "validate_codebook",
    "validate_codebook_xml",
    "validation_report_to_markdown",
]

_NCNAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


def _build_issue(code: str, message: str, location: str | None = None) -> dict[str, str]:
    issue = {"code": code, "message": message}
    if location:
        issue["location"] = location
    return issue


class _ParserWarningCapture(logging.Handler):
    """Capture warning log records emitted during DDI XML parsing."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def _parser_warnings_to_errors(messages: list[str]) -> list[dict[str, str]]:
    """Convert parser structural warnings into validation errors."""
    errors: list[dict[str, str]] = []
    for message in messages:
        if message.startswith("Child element ") and " ignored on " in message:
            errors.append(_build_issue("xml.unexpected_child_element", message, "xml"))
        elif message.startswith("No DDI class found for element "):
            errors.append(_build_issue("xml.unmapped_element", message, "xml"))
        elif message.startswith("No type annotation found for child element "):
            errors.append(_build_issue("xml.untyped_child_element", message, "xml"))
    return errors


def _is_valid_ncname(value: str) -> bool:
    """Validate a practical NCName subset used for DDI @ID values."""
    return bool(_NCNAME_RE.fullmatch(value)) and ":" not in value


def _validate_ncname_ids(codebook: codeBookType) -> list[dict[str, str]]:
    """Return warnings for elements whose @ID is not a valid NCName."""
    warnings: list[dict[str, str]] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, list):
            for index, item in enumerate(node, start=1):
                walk(item, f"{path}[{index}]")
            return

        model_fields = getattr(node.__class__, "model_fields", None)
        if model_fields is None:
            return

        node_id = getattr(node, "id", None)
        if isinstance(node_id, str) and node_id and not _is_valid_ncname(node_id):
            warnings.append(
                _build_issue(
                    "codebook.id.invalid_ncname",
                    (f"@ID value '{node_id}' is not a valid NCName (xs:ID) on {node.__class__.__name__}"),
                    f"{path}/@ID",
                )
            )

        for field_name in model_fields:
            child = getattr(node, field_name, None)
            if child is not None:
                walk(child, f"{path}/{field_name}")

    walk(codebook, "codeBook")
    return warnings


def _load_codebook_from_path(path: Path) -> tuple[codeBookType | None, list[dict[str, str]]]:
    if not path.exists():
        return (
            None,
            [
                _build_issue(
                    "input.path_not_found",
                    f"Input path does not exist: {path}",
                    "path",
                )
            ],
        )
    return loadxml(str(path)), []


def _parse_codebook_input(
    data: codeBookType | Path | str,
) -> tuple[codeBookType | None, dict[str, Any], list[dict[str, str]]]:
    metadata: dict[str, Any] = {
        "input_type": "unknown",
        "generated_at": datetime.now(tz=UTC).isoformat(),
    }

    if isinstance(data, codeBookType):
        metadata["input_type"] = "model"
        return data, metadata, []

    if isinstance(data, Path):
        metadata["input_type"] = "path"
        metadata["source"] = str(data)
        codebook, errors = _load_codebook_from_path(data)
        return codebook, metadata, errors

    if isinstance(data, str):
        stripped = data.lstrip()
        if stripped.startswith("<"):
            metadata["input_type"] = "xml_string"
            return loadxmlstring(data), metadata, []

        path = Path(data)
        metadata["input_type"] = "path"
        metadata["source"] = str(path)
        codebook, errors = _load_codebook_from_path(path)
        return codebook, metadata, errors

    return (
        None,
        metadata,
        [
            _build_issue(
                "input.unsupported_type",
                f"Unsupported input type: {type(data).__name__}",
                "input",
            )
        ],
    )


def _validate_codebook_business_rules(codebook: codeBookType) -> tuple[list[dict[str, str]], list[dict[str, str]], int]:
    """Legacy helper executing CDIF conversion readiness rules."""
    from .profiles import load_profile, run_profile_rules

    profile = load_profile("cdif")
    errs, warns, _, _ = run_profile_rules(codebook, profile)
    return errs, warns, len(codebook.search_variables())


def _render_issue_section(title: str, issues: list[dict[str, Any]]) -> list[str]:
    lines = ["", title, ""]
    if not issues:
        lines.append("- None")
        return lines

    for issue in issues:
        location = issue.get("location")
        location_text = f" ({location})" if location else ""
        lines.append(f"- [{issue.get('code', 'unknown')}] {issue.get('message', '')}{location_text}")
    return lines


def validate_codebook_xml(
    data: codeBookType | Path | str,
    strict: bool = False,
    profile: str | Path | Any | None = "recommended",
) -> tuple[bool, dict[str, Any]]:
    """Validates a DDI-Codebook document and returns a JSON-serializable report.

    The validator reuses the existing XML-to-Pydantic parsing and applies
    declarative rules from the selected validation profile (any built-in
    profile discovered in ``profiles/builtin/`` or a custom YAML profile file).
    """
    from .profiles import load_profile, run_profile_rules

    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    infos: list[dict[str, str]] = []
    checked_rules = [
        "xml.parseable",
        "xml.structure.valid",
        "codebook.id.ncname",
    ]

    active_profile = load_profile(profile)

    codebook: codeBookType | None = None
    metadata: dict[str, Any] = {
        "input_type": "unknown",
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "profile": active_profile.profile.id,
        "profile_name": active_profile.profile.name,
    }
    parser_warning_handler = _ParserWarningCapture()
    root_logger = logging.getLogger()
    root_logger.addHandler(parser_warning_handler)
    try:
        codebook, parsed_meta, errors = _parse_codebook_input(data)
        metadata.update(parsed_meta)
    except (ET.ParseError, ET.XMLSecurityError) as exc:
        errors.append(_build_issue("xml.parse_error", str(exc), "xml"))
    except Exception as exc:  # pragma: no cover - defensive fallback
        errors.append(_build_issue("validation.exception", str(exc), "runtime"))
    finally:
        root_logger.removeHandler(parser_warning_handler)

    errors.extend(_parser_warnings_to_errors(parser_warning_handler.messages))

    if codebook is not None:
        ncname_warnings = _validate_ncname_ids(codebook)
        if strict:
            errors.extend(ncname_warnings)
        else:
            warnings.extend(ncname_warnings)

        prof_errors, prof_warnings, prof_infos, prof_checked = run_profile_rules(codebook, active_profile)
        checked_rules.extend(prof_checked)

        if strict:
            errors.extend(prof_errors)
            errors.extend(prof_warnings)
        else:
            errors.extend(prof_errors)
            warnings.extend(prof_warnings)

        infos.extend(prof_infos)
        metadata["variable_count"] = len(codebook.search_variables())
        metadata["strict"] = strict

    is_valid = len(errors) == 0
    report = {
        "schema_version": "1.0",
        "valid": is_valid,
        "summary": {
            "error_count": len(errors),
            "warning_count": len(warnings),
            "info_count": len(infos),
            "checked_rule_count": len(checked_rules),
        },
        "checked_rules": checked_rules,
        "errors": errors,
        "warnings": warnings,
        "infos": infos,
        "metadata": metadata,
    }
    return is_valid, report


def validate_codebook(
    data: codeBookType | Path | str,
    *,
    profile: str | Path | Any | None = "recommended",
    strict: bool = False,
    include_profile: bool = True,
    max_issues: int = 200,
    min_severity: str = "warning",
) -> Any:
    """Validate a DDI-Codebook document and return a unified ``ValidationReport``.

    Reuses the XML-to-Pydantic parser, NCName ID checks, and cached YAML
    validation profiles (``recommended``, ``cessda``, ``ddi-lite``, ``cdif``,
    ``schema``). No XSD validation is performed.
    """
    import time

    from dartfx.utils.validation import (
        ValidationIssue,
        ValidationLevel,
        ValidationReport,
        ValidationSeverity,
    )

    from .profiles import load_profile, run_profile_rules

    t0 = time.perf_counter()
    issues: list[ValidationIssue] = []
    engines_run = ["pydantic"]
    profile_id: str | None = None
    metadata: dict[str, Any] = {"engines_run": engines_run, "strict": strict}

    codebook: codeBookType | None = None
    parser_warning_handler = _ParserWarningCapture()
    root_logger = logging.getLogger()
    root_logger.addHandler(parser_warning_handler)
    try:
        codebook, parsed_meta, parse_errors = _parse_codebook_input(data)
        metadata.update(parsed_meta)
        for err in parse_errors:
            issues.append(
                ValidationIssue(
                    code=err.get("code", "xml.parse_error"),
                    level=ValidationLevel.SCHEMA,
                    severity=ValidationSeverity.ERROR,
                    message=err.get("message", "XML parse error"),
                    location=err.get("location", "xml"),
                    engine="pydantic",
                )
            )
    except (ET.ParseError, ET.XMLSecurityError) as exc:
        issues.append(
            ValidationIssue(
                code="xml.parse_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                location="xml",
                engine="pydantic",
            )
        )
    except Exception as exc:  # pragma: no cover - defensive fallback
        issues.append(
            ValidationIssue(
                code="validation.exception",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                location="runtime",
                engine="pydantic",
            )
        )
    finally:
        root_logger.removeHandler(parser_warning_handler)

    for err in _parser_warnings_to_errors(parser_warning_handler.messages):
        issues.append(
            ValidationIssue(
                code=err.get("code", "xml.structure_error"),
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=err.get("message", "Structural XML error"),
                location=err.get("location", "xml"),
                engine="pydantic",
            )
        )

    score: float | None = None
    if codebook is not None:
        ncname_issues = _validate_ncname_ids(codebook)
        for ni in ncname_issues:
            issues.append(
                ValidationIssue(
                    code=ni.get("code", "codebook.id.ncname"),
                    level=ValidationLevel.SCHEMA,
                    severity=ValidationSeverity.ERROR if strict else ValidationSeverity.WARNING,
                    message=ni.get("message", "Invalid NCName ID"),
                    location=ni.get("location", "#"),
                    engine="pydantic",
                )
            )
        metadata["variable_count"] = len(codebook.search_variables())

        if include_profile and profile is not None:
            active_profile = load_profile(profile)
            profile_id = active_profile.profile.id
            metadata["profile_name"] = active_profile.profile.name
            engines_run.append("profile-rule")

            prof_errors, prof_warnings, prof_infos, prof_checked = run_profile_rules(codebook, active_profile)
            for item in prof_errors:
                issues.append(
                    ValidationIssue(
                        code=item.get("code", "profile.error"),
                        level=ValidationLevel.PROFILE,
                        severity=ValidationSeverity.ERROR,
                        message=item.get("message", ""),
                        location=item.get("location", "#"),
                        engine="profile-rule",
                    )
                )
            for item in prof_warnings:
                issues.append(
                    ValidationIssue(
                        code=item.get("code", "profile.warning"),
                        level=ValidationLevel.PROFILE,
                        severity=ValidationSeverity.WARNING,
                        message=item.get("message", ""),
                        location=item.get("location", "#"),
                        engine="profile-rule",
                    )
                )
            for item in prof_infos:
                issues.append(
                    ValidationIssue(
                        code=item.get("code", "profile.info"),
                        level=ValidationLevel.PROFILE,
                        severity=ValidationSeverity.INFO,
                        message=item.get("message", ""),
                        location=item.get("location", "#"),
                        engine="profile-rule",
                    )
                )
            if prof_checked:
                total_rules = len(prof_checked)
                penalty = len(prof_errors) * 1.0 + len(prof_warnings) * 0.5
                score = max(0.0, (1.0 - min(penalty, float(total_rules)) / float(total_rules)) * 100.0)
                metadata["checked_rule_count"] = total_rules

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return ValidationReport.from_issues(
        spec="ddi-c@2.6",
        profile=profile_id,
        issues=issues,
        strict=strict,
        include_profile=include_profile,
        score=score,
        max_issues=max_issues,
        min_severity=min_severity,
        duration_ms=elapsed_ms,
        metadata=metadata,
    )


def validation_report_to_markdown(report: dict[str, Any]) -> str:
    """Renders a markdown report from a JSON validation payload."""
    summary = report.get("summary", {})
    errors = report.get("errors", [])
    warnings = report.get("warnings", [])
    infos = report.get("infos", [])
    metadata = report.get("metadata", {})
    checked_rules = report.get("checked_rules", [])

    status = "VALID" if report.get("valid", False) else "INVALID"

    lines = [
        "# DDI-Codebook Validation Report",
        "",
        f"- Status: **{status}**",
        f"- Profile: **{metadata.get('profile_name', 'n/a')}** ({metadata.get('profile', 'n/a')})",
        f"- Errors: {summary.get('error_count', 0)}",
        f"- Warnings: {summary.get('warning_count', 0)}",
        f"- Checked rules: {summary.get('checked_rule_count', 0)}",
        "",
        "## Metadata",
        "",
        f"- Input type: {metadata.get('input_type', 'unknown')}",
        f"- Generated at: {metadata.get('generated_at', 'n/a')}",
    ]

    if metadata.get("source"):
        lines.append(f"- Source: {metadata['source']}")
    if metadata.get("variable_count") is not None:
        lines.append(f"- Variable count: {metadata['variable_count']}")

    lines.extend(["", "## Checked Rules", ""])
    for rule in checked_rules:
        lines.append(f"- {rule}")

    lines.extend(_render_issue_section("## Errors", errors))
    lines.extend(_render_issue_section("## Warnings", warnings))
    if infos:
        lines.extend(_render_issue_section("## Info", infos))

    return "\n".join(lines)


def _codebook_to_cdif_impl(
    codebook: codeBookType,
    base_uri: str | None = None,
    files: list[str] | None = None,
    use_skos: bool = True,
    max_variables: int | None = None,
    strict_ids: bool = False,
    include_variables: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Converts a DDI-Codebook into a dictionary of DDI-CDI resources based on the CDIF Profile,
    alongside file/variable allocation statistics.
    """
    if strict_ids and not codebook.id:
        raise ValueError("Codebook has no @ID attribute")
    if not codebook.fileDscr or len(codebook.fileDscr) == 0:
        raise ValueError("Codebook has no FileDscr element")

    effective_cb_id = codebook.get_id() or base_uri or "codebook"

    # Resolve file IDs with deterministic fallbacks when strict_ids=False
    resolved_files: list[tuple[str, Any]] = []
    for idx, cb_filedscr in enumerate(codebook.fileDscr, start=1):
        if strict_ids and not cb_filedscr.id:
            raise ValueError("FileDscr element has no @ID attribute")
        fid = cb_filedscr.id or f"F{idx}"
        resolved_files.append((fid, cb_filedscr))

    if files:
        wanted = {token.strip() for token in files if token and token.strip()}
        selected_pairs = []
        for fid, fd in resolved_files:
            fname = fd.fileTxt[0].fileName[0].content if fd.fileTxt and fd.fileTxt[0].fileName else None
            if fid in wanted or (fname and fname in wanted):
                selected_pairs.append((fid, fd))
        if not selected_pairs:
            available = ", ".join(fid for fid, _ in resolved_files)
            raise ValueError(f"Requested file(s) {sorted(wanted)} not found. Available files: {available}")
    else:
        selected_pairs = resolved_files

    selected_file_ids = {fid for fid, _ in selected_pairs}

    from rdflib import URIRef

    from dartfx.rdf.pydantic import skos

    from ..ddicdi import model_1_1_0 as model
    from ..ddicdi.assistants import CdiClassAssistant
    from ..ddicdi.model_1_1_0 import TypedString

    def _get_cdi_uri(resource: model.CDIResource) -> str:
        uri = CdiClassAssistant.get_uri(resource)
        if uri is None:
            raise ValueError(f"CDI resource has no URI: {resource!r}")
        return uri

    def _register_cdi(resources_map: dict[str, Any], resource: model.CDIResource) -> str:
        uri = _get_cdi_uri(resource)
        resources_map[uri] = resource
        return uri

    # Initialize
    cdi_resources: dict[str, Any] = {}
    if not base_uri:
        base_uri = str(uuid.uuid4())

    # FILES
    datasets = {}
    logical_records = {}
    data_structures = {}
    for fid, _cb_filedscr in selected_pairs:
        # fileDscr maps into a dataset, a logical record and a data structure
        cb_filedscr_cdi_id = f"{effective_cb_id}_{fid}"
        # dataset
        cdi_dataset = CdiClassAssistant.factory(
            model.DataSet,
            id_prefix=base_uri,
            id_suffix=cb_filedscr_cdi_id,
            non_ddi_id=cb_filedscr_cdi_id,
            non_ddi_id_type="ddi-codebook",
        )
        datasets[fid] = cdi_dataset
        CdiClassAssistant.set_simple_name(cdi_dataset, "DDI-CDI DataSet")
        _register_cdi(cdi_resources, cdi_dataset)

        # logical record
        cdi_logical_record = CdiClassAssistant.factory(
            model.LogicalRecord,
            id_prefix=base_uri,
            id_suffix=cb_filedscr_cdi_id,
            non_ddi_id=cb_filedscr_cdi_id,
            non_ddi_id_type="ddi-codebook",
        )
        logical_records[fid] = cdi_logical_record
        _register_cdi(cdi_resources, cdi_logical_record)
        CdiClassAssistant.add_resources(
            cdi_dataset,
            cdi_logical_record,
            "has_LogicalRecord",
            exact_match=False,
        )

        # data structure
        cdi_data_structure = CdiClassAssistant.factory(
            model.DataStructure,
            id_prefix=base_uri,
            id_suffix=cb_filedscr_cdi_id,
            non_ddi_id=cb_filedscr_cdi_id,
            non_ddi_id_type="ddi-codebook",
        )
        data_structures[fid] = cdi_data_structure
        _register_cdi(cdi_resources, cdi_data_structure)
        CdiClassAssistant.add_data_structure(cdi_dataset, cdi_data_structure)

    # VARIABLES (filter by selected files + apply water-filling budget if max_variables is set)
    all_cb_vars = codebook.search_variables() if include_variables else []
    file_summaries = [FileSummary(id=fid) for fid, _ in selected_pairs]
    default_fid = selected_pairs[0][0] if len(selected_pairs) == 1 else None
    var_by_obj_key: dict[int, Any] = {}
    var_summaries: list[VariableSummary] = []

    for idx, cb_var in enumerate(all_cb_vars, start=1):
        raw_fids = cb_var.files.split() if cb_var.files else ([default_fid] if default_fid else [])
        matched_fids = [f for f in raw_fids if f in selected_file_ids]
        if files and not matched_fids:
            continue
        v_id = cb_var.id or cb_var.name or f"V{idx}"
        obj_key = id(cb_var)
        var_by_obj_key[obj_key] = (cb_var, v_id)
        var_summaries.append(
            VariableSummary(
                id=str(obj_key),
                name=cb_var.name or v_id,
                file_ids=matched_fids if matched_fids else raw_fids,
            )
        )

    _, allocated_summaries, alloc_stats = allocate_variables_per_file(
        file_summaries,
        var_summaries,
        selected_files=None,
        max_variables=max_variables,
    )
    selected_var_pairs = [var_by_obj_key[int(vs.id)] for vs in allocated_summaries]

    # VARIABLES
    cb_cdi_vars = {}  # to lookup CDI instance variable by DDI ID
    positions = {}  # to track varaible positions in data structures
    for file_id in datasets.keys():
        positions[file_id] = 0  # zero based index per CDi specification

    logging.debug("Processing variables")
    for cb_var, effective_var_id in selected_var_pairs:
        # instance variable
        cdi_instance_var = CdiClassAssistant.factory(
            model.InstanceVariable,
            id_prefix=base_uri,
            id_suffix=effective_var_id,
            non_ddi_id=effective_var_id,
            non_ddi_id_type="ddi-codebook",
        )
        CdiClassAssistant.set_simple_name(cdi_instance_var, cb_var.get_name())
        CdiClassAssistant.set_simple_display_label(
            cdi_instance_var,
            cb_var.get_label() or cb_var.get_name(),
        )
        _register_cdi(cdi_resources, cdi_instance_var)
        cb_cdi_vars[effective_var_id] = cdi_instance_var

        # categories and codes
        if cb_var.n_catgry:
            #
            # SUBSTANTIVE VALUE DOMAIN
            #
            if cb_var.n_non_missing_catgry > 0:
                # substantive value domain
                cdi_substantive_value_domain = CdiClassAssistant.factory(
                    model.SubstantiveValueDomain,
                    id_prefix=base_uri,
                    id_suffix=effective_var_id,
                    non_ddi_id=effective_var_id,
                    non_ddi_id_type="ddi-codebook",
                )
                _register_cdi(cdi_resources, cdi_substantive_value_domain)
                # associate substantive value domain with variable
                CdiClassAssistant.add_resources(
                    cdi_instance_var,
                    cdi_substantive_value_domain,
                    "takesSubstantiveValues",
                )
                if use_skos:
                    # SKOS substantive concept scheme
                    uri = f"urn:ddi-cdi:{base_uri}_ConceptScheme_{effective_var_id}"
                    cdi_substantive_concept_scheme = skos.ConceptScheme(id=uri)
                    cdi_resources[str(uri)] = cdi_substantive_concept_scheme
                    CdiClassAssistant.add_resources(
                        cdi_substantive_value_domain,
                        cdi_substantive_concept_scheme,
                        "takesValuesFrom",
                        exact_match=False,
                    )
                else:
                    # substantive code list
                    cdi_substantive_code_list = CdiClassAssistant.factory(
                        model.CodeList,
                        id_prefix=base_uri,
                        id_suffix=effective_var_id,
                        non_ddi_id=effective_var_id,
                        non_ddi_id_type="ddi-codebook",
                        allowsDuplicates=False,
                    )
                    _register_cdi(cdi_resources, cdi_substantive_code_list)
                    # associate code list with substantive value domain
                    CdiClassAssistant.add_resources(
                        cdi_substantive_value_domain,
                        cdi_substantive_code_list,
                        "takesValuesFrom",
                        exact_match=False,
                    )
                    # substantive category set
                    cdi_substantive_category_set = CdiClassAssistant.factory(
                        model.CategorySet,
                        id_prefix=base_uri,
                        id_suffix=effective_var_id,
                        non_ddi_id=effective_var_id,
                        non_ddi_id_type="ddi-codebook",
                        allowsDuplicates=False,
                    )
                    _register_cdi(cdi_resources, cdi_substantive_category_set)
                    # associate category set with code list
                    CdiClassAssistant.set_category_set(
                        cdi_substantive_code_list,
                        cdi_substantive_category_set,
                    )
            #
            # SENTINEL VALUE DOMAIN
            #
            if cb_var.n_missing_catgry > 0:
                # sentinel value domain
                cdi_sentinel_value_domain = CdiClassAssistant.factory(
                    model.SentinelValueDomain,
                    id_prefix=base_uri,
                    id_suffix=effective_var_id,
                    non_ddi_id=effective_var_id,
                    non_ddi_id_type="ddi-codebook",
                )
                _register_cdi(cdi_resources, cdi_sentinel_value_domain)
                # associate sentinel value domain with variable
                CdiClassAssistant.add_resources(
                    cdi_instance_var,
                    cdi_sentinel_value_domain,
                    "takesSentinelValues",
                )
                if use_skos:
                    # SKOS sentinel concept scheme
                    uri = f"urn:ddi-cdi:{base_uri}_SentinelConceptScheme_{effective_var_id}"
                    cdi_sentinel_concept_scheme = skos.ConceptScheme(id=uri)
                    cdi_resources[str(uri)] = cdi_sentinel_concept_scheme
                    CdiClassAssistant.add_resources(
                        cdi_sentinel_value_domain,
                        cdi_sentinel_concept_scheme,
                        "takesValuesFrom",
                        exact_match=False,
                    )
                else:
                    # substantive code list
                    cdi_sentinel_code_list = CdiClassAssistant.factory(
                        model.CodeList,
                        id_prefix=base_uri,
                        id_suffix=f"{effective_var_id}_sentinel",
                        non_ddi_id=effective_var_id,
                        non_ddi_id_type="ddi-codebook",
                        allowsDuplicates=False,
                    )
                    _register_cdi(cdi_resources, cdi_sentinel_code_list)
                    # associate code list with substantive value domain
                    CdiClassAssistant.add_resources(
                        cdi_sentinel_value_domain,
                        cdi_sentinel_code_list,
                        "takesValuesFrom",
                        exact_match=False,
                    )

                    # substantive category set
                    cdi_sentinel_category_set = CdiClassAssistant.factory(
                        model.CategorySet,
                        id_prefix=base_uri,
                        id_suffix=f"{effective_var_id}_sentinel",
                        non_ddi_id=effective_var_id,
                        non_ddi_id_type="ddi-codebook",
                        allowsDuplicates=False,
                    )
                    _register_cdi(cdi_resources, cdi_sentinel_category_set)
                    # associate category set with code list
                    CdiClassAssistant.set_category_set(
                        cdi_sentinel_code_list,
                        cdi_sentinel_category_set,
                    )

            # categories and codes
            for catgry in cb_var.catgry:
                # get value / label
                if catgry.catValu and catgry.catValu.content:
                    code_value = catgry.catValu.content
                else:
                    # fallback if content is empty but catValu exists? or just use string repr
                    code_value = str(catgry.catValu) if catgry.catValu else ""

                if catgry.labl and catgry.labl[0] and catgry.labl[0].content:
                    code_label = catgry.labl[0].content
                else:
                    code_label = code_value
                # set code_value_uri
                code_value_uid = urllib.parse.quote_plus(code_value.replace(" ", "_"))  # sanitize
                if use_skos:
                    # SKOS concept
                    uri = f"urn:ddi-cdi:{base_uri}_Concept_{effective_var_id}_{code_value_uid}"
                    cdi_skos_concept = skos.Concept(
                        id=uri,
                        pref_label=[code_label],
                        notation=[code_value],
                    )
                    cdi_resources[str(uri)] = cdi_skos_concept
                    if not catgry.is_missing:
                        if cdi_substantive_concept_scheme.has_top_concept is None:
                            cdi_substantive_concept_scheme.has_top_concept = [cdi_skos_concept]
                        elif isinstance(cdi_substantive_concept_scheme.has_top_concept, list):
                            cdi_substantive_concept_scheme.has_top_concept.append(cdi_skos_concept)
                    else:
                        if cdi_sentinel_concept_scheme.has_top_concept is None:
                            cdi_sentinel_concept_scheme.has_top_concept = [cdi_skos_concept]
                        elif isinstance(cdi_sentinel_concept_scheme.has_top_concept, list):
                            cdi_sentinel_concept_scheme.has_top_concept.append(cdi_skos_concept)
                else:
                    # category
                    cdi_category = CdiClassAssistant.factory(
                        model.Category,
                        id_prefix=base_uri,
                        id_suffix=f"{effective_var_id}_{code_value_uid}",
                        non_ddi_id=catgry.id or code_value,
                        non_ddi_id_type="ddi-codebook" if catgry.id else "code-value",
                    )
                    CdiClassAssistant.set_simple_name(cdi_category, code_label)
                    cdi_category_uri = _register_cdi(cdi_resources, cdi_category)

                    # code notation
                    cdi_code_notation = CdiClassAssistant.factory(
                        model.Notation,
                        id_prefix=base_uri,
                        id_suffix=f"{effective_var_id}_{code_value_uid}",
                        non_ddi_id=code_value,
                        non_ddi_id_type="code-value",
                    )
                    cdi_code_notation.content = TypedString(content=code_label)
                    cdi_code_notation_uri = _register_cdi(cdi_resources, cdi_code_notation)
                    # add inverse relation on Category
                    CdiClassAssistant.add_resources(
                        cdi_category,
                        cdi_code_notation,
                        "notation_represents_category",
                    )

                    # code
                    cdi_code = CdiClassAssistant.factory(
                        model.Code,
                        id_prefix=base_uri,
                        id_suffix=f"{effective_var_id}_{code_value_uid}",
                        denotes=URIRef(cdi_category_uri),
                        uses_Notation=URIRef(cdi_code_notation_uri),
                        non_ddi_id=code_value,
                        non_ddi_id_type="code-value",
                    )
                    _register_cdi(cdi_resources, cdi_code)

                    if not catgry.is_missing:
                        CdiClassAssistant.add_code(cdi_substantive_code_list, cdi_code)
                        CdiClassAssistant.add_categories(cdi_substantive_category_set, cdi_category)
                    else:
                        CdiClassAssistant.add_code(cdi_sentinel_code_list, cdi_code)
                        CdiClassAssistant.add_categories(cdi_sentinel_category_set, cdi_category)

        # associate the variable with logical records and data structures
        var_file_ids = cb_var.files.split() if cb_var.files else []

        # If no files associated, but only one file exists, default to it
        if not var_file_ids and len(datasets) == 1:
            var_file_ids = [next(iter(datasets))]

        if var_file_ids:
            for cb_file_id in var_file_ids:
                if cb_file_id not in datasets:
                    continue
                # logical record
                var_logical_record = logical_records.get(cb_file_id)
                if not var_logical_record:
                    logging.warning(f"Logical record {cb_file_id} not found for variable {effective_var_id}")
                    continue
                CdiClassAssistant.add_variable(var_logical_record, cdi_instance_var)

                # variable position in data structure
                var_data_structure = data_structures.get(cb_file_id)
                if not var_data_structure:
                    logging.warning(f"Data structure {cb_file_id} not found for variable {effective_var_id}")
                    continue

                component_position = CdiClassAssistant.factory(
                    model.ComponentPosition,
                    id_prefix=base_uri,
                    id_suffix=f"{cb_file_id}_{effective_var_id}",
                    value=positions[cb_file_id],
                )
                component_position.indexes = URIRef(_get_cdi_uri(cdi_instance_var))
                CdiClassAssistant.add_resources(
                    var_data_structure,
                    component_position,
                    "has_ComponentPosition",
                    exact_match=False,
                )
                _register_cdi(cdi_resources, component_position)
                positions[cb_file_id] += 1
        else:
            logging.warning(f"Variable {effective_var_id} is not associated with any files")

    return cdi_resources, alloc_stats


def codebook_to_cdif_with_stats(
    codebook: codeBookType,
    base_uri: str | None = None,
    files: list[str] | None = None,
    use_skos: bool = True,
    max_variables: int | None = None,
    strict_ids: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Convert a DDI-Codebook into DDI-CDI resources and return allocation stats."""
    return _codebook_to_cdif_impl(
        codebook=codebook,
        base_uri=base_uri,
        files=files,
        use_skos=use_skos,
        max_variables=max_variables,
        strict_ids=strict_ids,
    )


def codebook_to_cdif(
    codebook: codeBookType,
    base_uri: str | None = None,
    files: list[str] | None = None,
    use_skos: bool = True,
    max_variables: int | None = None,
    strict_ids: bool = False,
    include_variables: bool = True,
) -> dict[str, Any]:
    """
    Converts a DDI-Codebook into a dictionary of DDI-CDI resources based on the CDIF Profile.
    """
    resources, _ = _codebook_to_cdif_impl(
        codebook=codebook,
        base_uri=base_uri,
        files=files,
        use_skos=use_skos,
        max_variables=max_variables,
        strict_ids=strict_ids,
        include_variables=include_variables,
    )
    return resources


def codebook_to_cdif_graph_with_stats(
    codebook: codeBookType,
    base_uri: str | None = None,
    files: list[str] | None = None,
    use_skos: bool = True,
    max_variables: int | None = None,
    strict_ids: bool = False,
    include_variables: bool = True,
) -> tuple[Graph, dict[str, Any]]:
    """Convert a DDI-Codebook into a DDI-CDI RDF Graph and return allocation stats."""
    from ..ddicdi.utils import ddi_cdi_resources_to_graph

    resources, stats = _codebook_to_cdif_impl(
        codebook=codebook,
        base_uri=base_uri,
        files=files,
        use_skos=use_skos,
        max_variables=max_variables,
        strict_ids=strict_ids,
        include_variables=include_variables,
    )
    return ddi_cdi_resources_to_graph(resources), stats


def codebook_to_cdif_graph(
    codebook: codeBookType,
    base_uri: str | None = None,
    files: list[str] | None = None,
    use_skos: bool = True,
    max_variables: int | None = None,
    strict_ids: bool = False,
    include_variables: bool = True,
) -> Graph:
    """
    Helper to convert a stack of DdiCdiResources to a RDF Graph
    """
    graph, _ = codebook_to_cdif_graph_with_stats(
        codebook=codebook,
        base_uri=base_uri,
        files=files,
        use_skos=use_skos,
        max_variables=max_variables,
        strict_ids=strict_ids,
        include_variables=include_variables,
    )
    return graph


def codebook_to_lifecycle(
    codebook: codeBookType,
    agency: str | None = None,
    version: str | None = None,
    identifier: str | None = None,
    id_strategy: str = "hierarchical",
    harmonize_codes: bool = True,
    harmonize_questions: bool = True,
    category_scheme_mode: str = "single",
    strict: bool = False,
    include_variables: bool = True,
    max_variables: int | None = None,
) -> CodebookToLifecycleConverter:
    """Converts a DDI-Codebook document into a CodebookToLifecycleConverter instance."""
    from .converters import CodebookToLifecycleConverter

    return CodebookToLifecycleConverter(
        codebook=codebook,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,  # type: ignore[arg-type]
        strict=strict,
        include_variables=include_variables,
        max_variables=max_variables,
    )


def codebook_to_ddi4(
    codebook: codeBookType,
    agency: str | None = None,
    version: str | None = None,
    identifier: str | None = None,
    id_strategy: str = "hierarchical",
    harmonize_codes: bool = True,
    harmonize_questions: bool = True,
    category_scheme_mode: str = "single",
    strict: bool = False,
) -> Any:
    """Converts a DDI-Codebook document into a DDI 4.0 RC1 StudyUnit Pydantic model."""
    converter = codebook_to_lifecycle(
        codebook,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,
        strict=strict,
    )
    return converter.to_ddi4()


def codebook_to_ddi4_json(
    codebook: codeBookType,
    agency: str | None = None,
    version: str | None = None,
    identifier: str | None = None,
    id_strategy: str = "hierarchical",
    harmonize_codes: bool = True,
    harmonize_questions: bool = True,
    category_scheme_mode: str = "single",
    strict: bool = False,
    indent: int = 2,
) -> str:
    """Converts a DDI-Codebook document into a DDI 4.0 RC1 JSON string."""
    converter = codebook_to_lifecycle(
        codebook,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,
        strict=strict,
    )
    return converter.to_ddi4_json(indent=indent)


def codebook_to_ddi4_xml(
    codebook: codeBookType,
    agency: str | None = None,
    version: str | None = None,
    identifier: str | None = None,
    id_strategy: str = "hierarchical",
    harmonize_codes: bool = True,
    harmonize_questions: bool = True,
    category_scheme_mode: str = "single",
    strict: bool = False,
) -> str:
    """Converts a DDI-Codebook document into a DDI 4.0 RC1 XML string."""
    converter = codebook_to_lifecycle(
        codebook,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,
        strict=strict,
    )
    return converter.to_ddi4_xml()


def codebook_to_ddi33_xml(
    codebook: codeBookType,
    agency: str | None = None,
    version: str | None = None,
    identifier: str | None = None,
    id_strategy: str = "hierarchical",
    harmonize_codes: bool = True,
    harmonize_questions: bool = True,
    category_scheme_mode: str = "single",
    strict: bool = False,
    urn_only: bool = False,
    pretty: bool = True,
) -> str:
    """Converts a DDI-Codebook document into a canonical DDI-Lifecycle 3.3 XML document."""
    converter = codebook_to_lifecycle(
        codebook,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,
        strict=strict,
    )
    return converter.to_ddi33_xml(pretty=pretty, urn_only=urn_only)


def codebook_to_ddi33_fragments(
    codebook: codeBookType,
    agency: str | None = None,
    version: str | None = None,
    identifier: str | None = None,
    id_strategy: str = "hierarchical",
    harmonize_codes: bool = True,
    harmonize_questions: bool = True,
    category_scheme_mode: str = "single",
    strict: bool = False,
    urn_only: bool = False,
    pretty: bool = True,
) -> list[str]:
    """Converts a DDI-Codebook document into a list of DDI-Lifecycle 3.3 fragment XML strings."""
    converter = codebook_to_lifecycle(
        codebook,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,
        strict=strict,
    )
    return converter.to_ddi33_fragments(pretty=pretty, urn_only=urn_only)
