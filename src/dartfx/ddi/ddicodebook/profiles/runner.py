# SPDX-FileCopyrightText: 2026 Data Artifex
# SPDX-License-Identifier: MIT

"""Rule evaluator and profile loader for DDI-Codebook validation profiles."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from pydantic import BaseModel

from .models import (
    ProfileDefinition,
    ValidationSeverity,
)

if TYPE_CHECKING:
    from ..model import codeBookType

_NCNAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
BUILTIN_PROFILES_DIR = Path(__file__).parent / "builtin"


def is_valid_ncname(value: str) -> bool:
    """Validate that a string conforms to the W3C NCName specification."""
    return bool(_NCNAME_RE.fullmatch(value)) and ":" not in value


def list_builtin_profiles() -> list[str]:
    """Return sorted names of all built-in profiles discovered in the package."""
    if not BUILTIN_PROFILES_DIR.exists():
        return []
    stems = {p.stem for pattern in ("*.yaml", "*.yml") for p in BUILTIN_PROFILES_DIR.glob(pattern) if p.is_file()}
    return sorted(stems)


def get_builtin_profile(name: str) -> ProfileDefinition:
    """Load a built-in profile by name from the package builtin profiles directory."""
    normalized = name.strip().lower()
    file_path = BUILTIN_PROFILES_DIR / f"{normalized}.yaml"
    if not file_path.exists():
        yml_path = BUILTIN_PROFILES_DIR / f"{normalized}.yml"
        if yml_path.exists():
            file_path = yml_path

    if not file_path.exists():
        valid_profiles = list_builtin_profiles()
        raise ValueError(f"Unknown built-in profile: '{name}'. Available: {', '.join(valid_profiles)}")

    content = file_path.read_text(encoding="utf-8")
    data = yaml.safe_load(content)
    return ProfileDefinition.model_validate(data)


def load_profile(source: ProfileDefinition | str | Path | None) -> ProfileDefinition:
    """Load a validation profile from a model, a built-in name, or a YAML file path."""
    if source is None:
        return get_builtin_profile("recommended")

    if isinstance(source, ProfileDefinition):
        return source

    if isinstance(source, Path):
        content = source.read_text(encoding="utf-8")
        data = yaml.safe_load(content)
        return ProfileDefinition.model_validate(data)

    if isinstance(source, str):
        normalized = source.strip().lower()
        if normalized in ("none", "null"):
            return get_builtin_profile("schema")

        path = Path(source)
        if path.exists() and path.is_file():
            content = path.read_text(encoding="utf-8")
            data = yaml.safe_load(content)
            return ProfileDefinition.model_validate(data)

        if normalized in list_builtin_profiles():
            return get_builtin_profile(normalized)

        if source.endswith((".yaml", ".yml")):
            content = path.read_text(encoding="utf-8")
            data = yaml.safe_load(content)
            return ProfileDefinition.model_validate(data)

        # Fallback to built-in lookup (raises descriptive ValueError listing available profiles)
        return get_builtin_profile(source)

    raise TypeError(f"Invalid profile source type: {type(source).__name__}")


def _normalize_name(name: str) -> str:
    return name.lstrip("@").replace(":", "_").replace("-", "_").lower()


def _get_field_name_for_token(obj: Any, token: str) -> str | None:
    """Locate the attribute or Pydantic field name for an XML element or attribute token."""
    raw = token.lstrip("@")
    if hasattr(obj, raw):
        return raw

    norm = _normalize_name(token)
    model_fields = getattr(obj.__class__, "model_fields", None)
    if model_fields:
        for f_name, f_info in model_fields.items():
            if f_name.lower() == norm:
                return f_name
            if f_info.alias and (f_info.alias == raw or _normalize_name(f_info.alias) == norm):
                return f_name

    for attr in dir(obj):
        if attr.lower() == norm and not attr.startswith("_"):
            return attr

    return None


def _resolve_context_elements(root: Any, context_path: str) -> list[tuple[Any, str]]:
    """Resolve context path into a list of (element, xpath_location) pairs."""
    tokens = [t for t in context_path.strip("/").split("/") if t]
    if tokens and tokens[0].lower() in ("codebook", "codebooktype"):
        tokens = tokens[1:]

    current: list[tuple[Any, str]] = [(root, "codeBook")]

    for token in tokens:
        next_step: list[tuple[Any, str]] = []
        for obj, current_loc in current:
            field = _get_field_name_for_token(obj, token)
            if not field:
                continue
            val = getattr(obj, field, None)
            if val is None:
                continue
            if isinstance(val, list):
                for index, item in enumerate(val, start=1):
                    next_step.append((item, f"{current_loc}/{token}[{index}]"))
            else:
                next_step.append((val, f"{current_loc}/{token}"))
        current = next_step

    return current


def _resolve_target_values(obj: Any, target_path: str, base_loc: str) -> list[tuple[Any, str]]:
    """Resolve target path starting from obj to retrieve (value, xpath_location) pairs."""
    if target_path.strip() == ".":
        return [(obj, base_loc)]

    tokens = [t for t in target_path.strip("/").split("/") if t]
    if tokens and tokens[0].lower() in ("codebook", "codebooktype") and base_loc == "codeBook":
        tokens = tokens[1:]

    current: list[tuple[Any, str]] = [(obj, base_loc)]

    for token in tokens:
        next_step: list[tuple[Any, str]] = []
        loc_token = token

        for curr_obj, curr_loc in current:
            if isinstance(curr_obj, list):
                # Intermediate or collection of objects from a prior step
                sub_items: list[Any] = []
                for sub_obj in curr_obj:
                    field = _get_field_name_for_token(sub_obj, token)
                    if field:
                        val = getattr(sub_obj, field, None)
                        if isinstance(val, list):
                            sub_items.extend(val)
                        elif val is not None:
                            sub_items.append(val)
                    elif token.lower() in ("var", "variable") and hasattr(sub_obj, "search_variables"):
                        sub_items.extend(sub_obj.search_variables())
                next_step.append((sub_items, f"{curr_loc}/{loc_token}"))
                continue

            field = _get_field_name_for_token(curr_obj, token)
            if not field:
                # Special convenience: variables search
                if token.lower() in ("var", "variable") and hasattr(curr_obj, "search_variables"):
                    vars_found = curr_obj.search_variables()
                    next_step.append((vars_found, f"{curr_loc}/{loc_token}"))
                    continue
                next_step.append((None, f"{curr_loc}/{loc_token}"))
                continue

            val = getattr(curr_obj, field, None)
            next_step.append((val, f"{curr_loc}/{loc_token}"))
        current = next_step

    return current


def _extract_text_values(val: Any) -> list[str]:
    """Extract non-empty stripped string values from scalars, lists, or model elements with .content."""
    if val is None:
        return []
    if isinstance(val, list):
        result: list[str] = []
        for item in val:
            result.extend(_extract_text_values(item))
        return result
    if isinstance(val, str):
        stripped = val.strip()
        return [stripped] if stripped else []
    content = getattr(val, "content", None)
    if content is not None:
        return _extract_text_values(content)
    text = str(val).strip()
    return [text] if text else []


def _is_value_missing(val: Any) -> bool:
    """Determine if a target value is considered absent/empty."""
    if val is None:
        return True
    if isinstance(val, str) and not val.strip():
        return True
    if isinstance(val, (list, tuple, set, dict)) and len(val) == 0:
        return True
    content = getattr(val, "content", None)
    if content is not None and not str(content).strip():
        return True
    return False


def _matches_lang(obj: Any, lang: str, fallback_lang: str | None = None) -> bool:
    """Check whether an element's xml:lang (or fallback) matches the target language prefix."""
    obj_lang = getattr(obj, "xml_lang", None) or fallback_lang
    if not obj_lang:
        return False
    ol = str(obj_lang).strip().lower()
    target = lang.strip().lower()
    return ol == target or ol.startswith(f"{target}-") or ol.startswith(f"{target}_")


def _emit_issue(
    severity: ValidationSeverity | None,
    issue: dict[str, str],
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
    infos: list[dict[str, str]],
) -> None:
    """Route a validation issue to the appropriate severity list."""
    if severity == ValidationSeverity.ERROR:
        errors.append(issue)
    elif severity == ValidationSeverity.WARNING:
        warnings.append(issue)
    else:
        infos.append(issue)


def run_profile_rules(
    codebook: codeBookType,
    profile: ProfileDefinition,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], list[str]]:
    """Evaluate profile rules against a codeBookType model.

    Returns:
        tuple containing (errors, warnings, infos, checked_rule_ids)
    """
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    infos: list[dict[str, str]] = []
    checked_rules: list[str] = []
    root_lang: str | None = getattr(codebook, "xml_lang", None)

    for rule in profile.rules:
        checked_rules.append(rule.id)

        # 1. Resolve context elements
        if rule.context:
            contexts = _resolve_context_elements(codebook, rule.context)
        else:
            contexts = [(codebook, "codeBook")]

        # Handle aggregate min_coverage rules across context items
        if rule.rule == "min_coverage" and rule.min_coverage is not None:
            total_ctx = len(contexts)
            if total_ctx == 0:
                continue
            matching_ctx = 0
            for ctx_obj, ctx_loc in contexts:
                target_results = _resolve_target_values(ctx_obj, rule.target, ctx_loc)
                if any(not _is_value_missing(tv[0]) for tv in target_results):
                    matching_ctx += 1
            pct = round((matching_ctx / total_ctx) * 100.0, 1)
            if pct < rule.min_coverage:
                msg = f"{rule.message} ({pct}% < {rule.min_coverage}%)"
                issue = {
                    "code": rule.id,
                    "message": msg,
                    "location": rule.context or "codeBook",
                }
                _emit_issue(rule.severity, issue, errors, warnings, infos)
            continue

        rule_type = rule.rule.strip().lower()

        for ctx_obj, ctx_loc in contexts:
            # Check conditional guard 'when' if specified
            if rule.when:
                guard_vals = _resolve_target_values(ctx_obj, rule.when, ctx_loc)
                if not guard_vals or all(_is_value_missing(gv[0]) for gv in guard_vals):
                    continue

            # Handle union targets ("a | b") or language-qualified presence checks
            if rule_type in ("required", "mandatory", "recommended", "optional") and (
                rule.lang is not None or "|" in rule.target
            ):
                branches = [b.strip() for b in rule.target.split("|") if b.strip()]
                candidate_items: list[Any] = []
                first_loc = ctx_loc
                for branch in branches:
                    for val, loc in _resolve_target_values(ctx_obj, branch, ctx_loc):
                        if first_loc == ctx_loc:
                            first_loc = loc
                        if isinstance(val, list):
                            candidate_items.extend(val)
                        elif val is not None:
                            candidate_items.append(val)

                non_missing = [item for item in candidate_items if not _is_value_missing(item)]
                if rule.lang is not None:
                    passed = any(_matches_lang(item, rule.lang, fallback_lang=root_lang) for item in non_missing)
                else:
                    passed = len(non_missing) > 0

                if not passed:
                    issue = {
                        "code": rule.id,
                        "message": rule.message,
                        "location": first_loc,
                    }
                    _emit_issue(rule.severity, issue, errors, warnings, infos)
                continue

            # Resolve targets on this context
            target_results = _resolve_target_values(ctx_obj, rule.target, ctx_loc)

            for target_val, target_loc in target_results:
                violation = False

                if rule_type in ("required", "mandatory", "recommended", "optional"):
                    if _is_value_missing(target_val):
                        violation = True

                elif rule.rule == "min_count":
                    min_c = rule.min_count if rule.min_count is not None else 1
                    if isinstance(target_val, (list, tuple, set)):
                        count = len(target_val)
                    else:
                        count = 0 if target_val is None else 1
                    if count < min_c:
                        violation = True

                elif rule.rule == "ncname":
                    text_vals = _extract_text_values(target_val)
                    if any(not is_valid_ncname(v) for v in text_vals):
                        violation = True

                elif rule.rule == "pattern" and rule.pattern:
                    text_vals = _extract_text_values(target_val)
                    if any(not re.search(rule.pattern, v) for v in text_vals):
                        violation = True

                elif rule.rule == "enum" and rule.values is not None:
                    if rule.case_sensitive:
                        allowed = {v.strip() for v in rule.values}
                        text_vals = _extract_text_values(target_val)
                        if any(v not in allowed for v in text_vals):
                            violation = True
                    else:
                        allowed = {v.strip().lower() for v in rule.values}
                        text_vals = _extract_text_values(target_val)
                        if any(v.lower() not in allowed for v in text_vals):
                            violation = True

                elif rule.rule == "prohibited":
                    if not _is_value_missing(target_val):
                        violation = True

                if violation:
                    msg = rule.message
                    if rule.id == "codebook.filedscr.missing_id":
                        fn_id: str | None = None
                        if hasattr(ctx_obj, "fileTxt") and ctx_obj.fileTxt:
                            for ft in ctx_obj.fileTxt:
                                for fn in getattr(ft, "fileName", []):
                                    cid = getattr(fn, "id", None) or getattr(fn, "ID", None)
                                    if cid:
                                        fn_id = str(cid)
                                        break
                                if fn_id:
                                    break
                                cid = getattr(ft, "id", None) or getattr(ft, "ID", None)
                                if cid:
                                    fn_id = str(cid)
                                    break
                        if fn_id:
                            msg = f"{rule.message} (note: @ID '{fn_id}' is defined on child fileName)"

                    issue = {
                        "code": rule.id,
                        "message": msg,
                        "location": target_loc,
                    }
                    _emit_issue(rule.severity, issue, errors, warnings, infos)

    # Evaluate subset allowlist if defined on the profile
    if profile.allowed_elements:
        checked_rules.append("profile.allowed_elements")
        for parent_path, allowed_children in profile.allowed_elements.items():
            allowed_norm = {_normalize_name(c) for c in allowed_children}
            parent_contexts = _resolve_context_elements(codebook, parent_path)
            for parent_obj, parent_loc in parent_contexts:
                model_fields = getattr(parent_obj.__class__, "model_fields", {})
                for field_name in model_fields:
                    val = getattr(parent_obj, field_name, None)
                    if val is None:
                        continue
                    is_element = isinstance(val, BaseModel) or (
                        isinstance(val, list) and any(isinstance(x, BaseModel) for x in val)
                    )
                    if is_element and _normalize_name(field_name) not in allowed_norm:
                        issue = {
                            "code": f"{profile.profile.id}.outside_subset.{field_name}",
                            "message": f"Element '{field_name}' is outside the {profile.profile.name} subset",
                            "location": f"{parent_loc}/{field_name}",
                        }
                        _emit_issue(profile.allowed_elements_severity, issue, errors, warnings, infos)

    return errors, warnings, infos, checked_rules
