"""Bidirectional DDI-Lifecycle 3.3 XML codec and compatibility validator.

Uses the XSD-derived ``ddi33_manifest.json`` to:
1. Validate whether a DDI 4.0 / 3.3 model instance is DDI-Lifecycle 3.3 compatible.
2. Serialize ``model_3_3`` or ``model_4_0_rc1`` instances into multi-namespace DDI-L 3.3 XML.
3. Parse DDI-L 3.3 XML fragments into ``model_3_3`` (preserving 3.3-only fields) or ``model_4_0_rc1``.
"""

from __future__ import annotations

import copy
import json
import logging
import os
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from dartfx.utils import xml as ET

from . import model_3_3, model_4_0_rc1
from .model_4_0_rc1 import (
    XML_NAMESPACE,
    CogsItem,
    CogsValue,
    LangString,
    _cogs_fields,
    _field_by_wire_name,
)

MANIFEST_PATH = Path(__file__).with_name("ddi33_manifest.json")

_VALUE_WRAPPER_WIRES = frozenset(
    {
        "StringValue",
        "DecimalValue",
        "DoubleValue",
        "FloatValue",
        "IntegerValue",
        "DateTimeValue",
        "MultilingualStringValue",
        "AnyURIValue",
        "BooleanValue",
    }
)

_IDENTIFICATION_WIRES = ("URN", "Agency", "ID", "Version")

_CONTENT_WRAPPED_33_TYPES = frozenset(
    {
        "StructuredStringType",
        "LabelType",
        "TextType",
        "CellLabelType",
    }
)


@lru_cache(maxsize=1)
def load_ddi33_manifest() -> dict[str, Any]:
    """Load and cache the XSD-derived DDI-Lifecycle 3.3 schema manifest."""
    data: dict[str, Any] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for prefix, uri in data.get("namespaces", {}).items():
        if prefix and prefix not in ("xml", "xsi"):
            ET.register_namespace(prefix, uri)
    return data


def _ns_uri(prefix: str, manifest: dict[str, Any]) -> str:
    namespaces: dict[str, str] = manifest["namespaces"]
    return namespaces.get(prefix, namespaces["r"])


def _element_ns_uri(local_name: str, fallback_ns_prefix: str, manifest: dict[str, Any]) -> str:
    el_info = manifest["elements"].get(local_name)
    if el_info and el_info.get("ns"):
        return _ns_uri(el_info["ns"], manifest)
    if local_name in _IDENTIFICATION_WIRES or local_name == "TypeOfObject":
        return _ns_uri("r", manifest)
    return _ns_uri(fallback_ns_prefix, manifest)


class Ddi33CompatibilityIssue(BaseModel):
    """Describes a DDI 4.0-only type or field that is not valid in DDI-Lifecycle 3.3."""

    path: str
    issue_type: Literal["unsupported_type", "unsupported_field"]
    ddi_type: str
    field: str | None = None
    message: str


def validate_ddi33_compatibility(obj: CogsValue) -> list[Ddi33CompatibilityIssue]:
    """Recursively check whether a model instance is compatible with DDI-Lifecycle 3.3.

    Returns a list of ``Ddi33CompatibilityIssue`` objects (empty if fully compatible).
    """
    manifest = load_ddi33_manifest()
    ddi40_only_types = set(manifest["ddi40_only_types"])
    types_manifest: dict[str, dict[str, Any]] = manifest["types"]
    issues: list[Ddi33CompatibilityIssue] = []

    def _walk(value: Any, path: str, is_root: bool = False) -> None:
        if value is None:
            return
        if isinstance(value, list):
            for idx, item in enumerate(value):
                _walk(item, f"{path}[{idx}]")
            return
        if not isinstance(value, CogsValue):
            return

        type_name = getattr(value, "_cogs_type", type(value).__name__)
        current_path = type_name if is_root else path

        if type_name in ddi40_only_types or type_name not in types_manifest:
            issues.append(
                Ddi33CompatibilityIssue(
                    path=current_path,
                    issue_type="unsupported_type",
                    ddi_type=type_name,
                    message=f"Type '{type_name}' is DDI 4.0-only and not valid in DDI-Lifecycle 3.3.",
                )
            )
            return

        spec = types_manifest[type_name]
        ddi40_only_wires = set(spec.get("ddi40_only_fields", ()))

        for field_item in _cogs_fields(value):
            if "cogs_name" not in field_item.metadata:
                continue
            fval = getattr(value, field_item.name, None)
            if fval is None or fval == []:
                continue
            wire = field_item.metadata["cogs_name"]
            field_path = f"{current_path}.{field_item.name}"
            if wire in ddi40_only_wires:
                issues.append(
                    Ddi33CompatibilityIssue(
                        path=field_path,
                        issue_type="unsupported_field",
                        ddi_type=type_name,
                        field=field_item.name,
                        message=(
                            f"Field '{field_item.name}' ({wire}) on '{type_name}' is DDI 4.0-only "
                            "and not valid in DDI-Lifecycle 3.3."
                        ),
                    )
                )
                continue

            # Do not recurse deeply into reference stubs other than checking their target type
            if field_item.metadata.get("kind") == "item":
                refs = fval if isinstance(fval, list) else [fval]
                for idx, ref in enumerate(refs):
                    if isinstance(ref, CogsItem):
                        ref_type = getattr(ref, "_cogs_type", type(ref).__name__)
                        if ref_type in ddi40_only_types:
                            ref_path = f"{field_path}[{idx}]" if isinstance(fval, list) else field_path
                            issues.append(
                                Ddi33CompatibilityIssue(
                                    path=ref_path,
                                    issue_type="unsupported_type",
                                    ddi_type=ref_type,
                                    field=field_item.name,
                                    message=(
                                        f"Referenced type '{ref_type}' in '{field_item.name}' "
                                        "is DDI 4.0-only and not valid in DDI-Lifecycle 3.3."
                                    ),
                                )
                            )
                continue

            _walk(fval, field_path)

    _walk(obj, "", is_root=True)
    return issues


def _format_scalar(value: Any) -> str:
    if hasattr(value, "to_xml_text"):
        return str(value.to_xml_text())
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, LangString):
        return value.value
    if isinstance(value, CogsValue):
        str_val = getattr(value, "string_value", None)
        if str_val is not None:
            return str(str_val)
    return str(value)


def _reverse_substitutions() -> dict[tuple[str, str], str]:
    from .utils import REVERSE_XML_SUBSTITUTIONS

    return REVERSE_XML_SUBSTITUTIONS


def _reverse_reference_renames() -> dict[str, str]:
    from .utils import REFERENCE_TYPE_RENAMES

    return {v: k for k, v in REFERENCE_TYPE_RENAMES.items()}


def _build_reference_element(
    ref_obj: CogsItem,
    tag_name: str,
    parent_ns_prefix: str,
    manifest: dict[str, Any],
) -> ET.Element:
    ref_ns = _element_ns_uri(tag_name, parent_ns_prefix, manifest)
    r_ns = _ns_uri("r", manifest)
    ref_el = ET.Element(f"{{{ref_ns}}}{tag_name}")

    urn = getattr(ref_obj, "urn", None)
    agency = getattr(ref_obj, "agency", None)
    id_val = getattr(ref_obj, "id", None)
    version = getattr(ref_obj, "version", None)

    if urn:
        u = ET.SubElement(ref_el, f"{{{r_ns}}}URN")
        u.text = str(urn)
    if agency:
        a = ET.SubElement(ref_el, f"{{{r_ns}}}Agency")
        a.text = str(agency)
    if id_val:
        i = ET.SubElement(ref_el, f"{{{r_ns}}}ID")
        i.text = str(id_val)
    if version:
        v = ET.SubElement(ref_el, f"{{{r_ns}}}Version")
        v.text = str(version)

    ref_type = getattr(ref_obj, "_cogs_type", type(ref_obj).__name__)
    rev_renames = _reverse_reference_renames()
    ref_type = rev_renames.get(ref_type, ref_type)
    t = ET.SubElement(ref_el, f"{{{r_ns}}}TypeOfObject")
    t.text = ref_type
    return ref_el


def _build_langstring_element(
    value: LangString,
    tag_name: str,
    parent_ns_prefix: str,
    manifest: dict[str, Any],
) -> ET.Element:
    el_ns = _element_ns_uri(tag_name, parent_ns_prefix, manifest)
    r_ns = _ns_uri("r", manifest)
    el = ET.Element(f"{{{el_ns}}}{tag_name}")

    el_info = manifest["elements"].get(tag_name, {})
    xsd_type = el_info.get("type", "")
    lang_attr = f"{{{XML_NAMESPACE}}}lang"

    if xsd_type in _CONTENT_WRAPPED_33_TYPES:
        inner = ET.SubElement(el, f"{{{r_ns}}}Content")
        if value.language:
            inner.set(lang_attr, value.language)
        inner.text = value.value
    elif xsd_type in ("InternationalStringType", "NameType", "LocationNameType"):
        inner = ET.SubElement(el, f"{{{r_ns}}}String")
        if value.language:
            inner.set(lang_attr, value.language)
        inner.text = value.value
    else:
        if value.language:
            el.set(lang_attr, value.language)
        el.text = value.value
    return el


def to_ddi33_element(
    obj: CogsValue,
    *,
    tag: str | None = None,
    strict: bool = False,
) -> ET.Element:
    """Serialize a DDI 3.3 or 4.0 model instance to a DDI-Lifecycle 3.3 ``ET.Element``."""
    manifest = load_ddi33_manifest()
    if strict:
        issues = validate_ddi33_compatibility(obj)
        if issues:
            summary = "; ".join(f"{i.path}: {i.message}" for i in issues[:5])
            raise ValueError(f"Object is not DDI-Lifecycle 3.3 compatible: {summary}")

    type_name = getattr(obj, "_cogs_type", type(obj).__name__)
    types_manifest: dict[str, dict[str, Any]] = manifest["types"]
    spec = types_manifest.get(type_name)
    if spec is None:
        raise ValueError(f"Type '{type_name}' is not part of DDI-Lifecycle 3.3.")

    el_name = tag or spec.get("element_name") or type_name
    ns_prefix = spec.get("ns") or "r"
    el_ns = _element_ns_uri(el_name, ns_prefix, manifest)
    element = ET.Element(f"{{{el_ns}}}{el_name}")

    attr_names_lower = {a.lower(): a for a in spec.get("attributes", ())}
    ddi40_only_wires = set(spec.get("ddi40_only_fields", ()))
    # Reverse rename map: 4.0 wire -> 3.3 wire
    rev_field_renames = {v: k for k, v in spec.get("field_renames", {}).items()}
    is_simple_content = bool(spec.get("is_simple_content", False))
    rev_subs = _reverse_substitutions()
    lang_attr = f"{{{XML_NAMESPACE}}}lang"

    # 1. Serialize 4.0/shared COGS fields
    for field_item in _cogs_fields(obj):
        if "cogs_name" not in field_item.metadata:
            continue
        fval = getattr(obj, field_item.name, None)
        if fval is None or (field_item.metadata.get("many") and not fval):
            continue

        wire = str(field_item.metadata["cogs_name"])
        if wire in ddi40_only_wires:
            continue

        target_wire: str = rev_field_renames.get(wire, wire)

        # SimpleContent text value (e.g. CodeValueType.string_value -> element.text)
        if is_simple_content and wire in _VALUE_WRAPPER_WIRES:
            if isinstance(fval, LangString):
                if fval.language:
                    element.set(lang_attr, fval.language)
                element.text = fval.value
            else:
                element.text = _format_scalar(fval)
            continue

        # Language attribute
        if wire == "Lang" and isinstance(fval, str):
            element.set(lang_attr, fval)
            continue

        # Demote 4.0 child element back to 3.3 XML attribute (including simpleContent wrappers like CodeValueType)
        if target_wire.lower() in attr_names_lower and not isinstance(fval, list):
            if not isinstance(fval, CogsValue) or getattr(fval, "string_value", None) is not None:
                exact_attr = attr_names_lower[target_wire.lower()]
                element.set(exact_attr, _format_scalar(fval))
                continue

        # Special unwrap: InterviewerInstructionAttachment -> InterviewerInstructionReference
        if wire == "InterviewerInstructionAttachment" and target_wire == "InterviewerInstructionReference":
            attachments = fval if isinstance(fval, list) else [fval]
            for att in attachments:
                inst_ref = getattr(att, "interviewer_instruction_reference", None)
                if isinstance(inst_ref, CogsItem):
                    element.append(
                        _build_reference_element(inst_ref, "InterviewerInstructionReference", ns_prefix, manifest)
                    )
            continue

        items = fval if isinstance(fval, list) else [fval]
        kind = field_item.metadata.get("kind")

        for item in items:
            if kind == "item" and isinstance(item, CogsItem):
                element.append(_build_reference_element(item, target_wire, ns_prefix, manifest))
            elif isinstance(item, LangString):
                element.append(_build_langstring_element(item, target_wire, ns_prefix, manifest))
            elif isinstance(item, CogsValue):
                child_type = getattr(item, "_cogs_type", type(item).__name__)
                sub_tag = rev_subs.get((wire, child_type))
                child_tag = sub_tag or target_wire
                child_el = to_ddi33_element(item, tag=child_tag, strict=strict)
                element.append(child_el)
            else:
                child_ns = _element_ns_uri(target_wire, ns_prefix, manifest)
                child_el = ET.SubElement(element, f"{{{child_ns}}}{target_wire}")
                child_el.text = _format_scalar(item)

    # 2. Serialize genuinely DDI 3.3-only fields (if present on a model_3_3 subclass)
    for field_spec in spec.get("ddi33_only_fields", ()):
        py_name = field_spec["py_name"]
        if not hasattr(obj, py_name):
            continue
        fval = getattr(obj, py_name)
        if fval is None or (field_spec.get("many") and not fval):
            continue
        w33 = field_spec["wire_name"]
        if field_spec["kind"] == "attr":
            element.set(w33, _format_scalar(fval))
        else:
            items = fval if isinstance(fval, list) else [fval]
            for item in items:
                if isinstance(item, CogsItem):
                    element.append(_build_reference_element(item, w33, ns_prefix, manifest))
                elif isinstance(item, CogsValue):
                    element.append(to_ddi33_element(item, tag=w33, strict=strict))
                elif isinstance(item, LangString):
                    element.append(_build_langstring_element(item, w33, ns_prefix, manifest))
                else:
                    child_ns = _element_ns_uri(w33, ns_prefix, manifest)
                    child_el = ET.SubElement(element, f"{{{child_ns}}}{w33}")
                    child_el.text = _format_scalar(item)

    # 3. Order child elements according to DDI 3.3 XSD sequence
    elem_order = spec.get("elements_order", ())
    if elem_order and len(element) > 1:
        order_index: dict[str, int] = {}
        # Identification elements always come first in DDI 3.3
        for idx, ident in enumerate(_IDENTIFICATION_WIRES):
            order_index[ident] = idx
        offset = len(_IDENTIFICATION_WIRES)
        for idx, ename in enumerate(elem_order):
            if ename not in order_index:
                order_index[ename] = offset + idx
        # Also map concrete substitution tags to their substitution head's position
        for el_key, el_meta in manifest["elements"].items():
            sub_head = el_meta.get("sub")
            if sub_head and sub_head in order_index and el_key not in order_index:
                order_index[el_key] = order_index[sub_head]

        children = list(element)
        children.sort(key=lambda c: order_index.get(c.tag.rsplit("}", 1)[-1], 999999))
        del element[:]
        element.extend(children)

    return element


def to_ddi33_xml(
    obj: CogsValue,
    *,
    tag: str | None = None,
    pretty: bool = False,
    xml_declaration: bool = True,
    strict: bool = False,
    wrap_fragment: bool = False,
) -> str:
    """Serialize a DDI 3.3 or 4.0 model instance to a DDI-Lifecycle 3.3 XML string."""
    manifest = load_ddi33_manifest()
    root = to_ddi33_element(obj, tag=tag, strict=strict)

    if wrap_fragment:
        ddi_ns = _ns_uri("ddi", manifest)
        frag_inst = ET.Element(f"{{{ddi_ns}}}FragmentInstance")
        frag = ET.SubElement(frag_inst, f"{{{ddi_ns}}}Fragment")
        frag.append(root)
        root = frag_inst

    if pretty:
        ET.indent(root, space="  ")

    xml_str = ET.tostring(root, encoding="unicode", xml_declaration=xml_declaration)
    return xml_str


def _extract_ddi33_only_values(
    element: ET.Element,
    type_name: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    """Extract DDI 3.3-only field values from an XML element and strip unknown 3.3-only children."""
    spec = manifest["types"].get(type_name)
    if not spec:
        return {}
    ddi33_fields = spec.get("ddi33_only_fields", ())
    if not ddi33_fields:
        return {}

    extracted: dict[str, Any] = {}
    attr_fields = {f["wire_name"].lower(): f for f in ddi33_fields if f["kind"] == "attr"}
    elem_fields = {f["wire_name"].lower(): f for f in ddi33_fields if f["kind"] == "elem"}

    # Extract 3.3-only attributes
    for attr_key, attr_val in list(element.attrib.items()):
        local = attr_key.rsplit("}", 1)[-1].lower()
        if local in attr_fields:
            fspec = attr_fields[local]
            extracted[fspec["py_name"]] = _coerce_33_scalar(attr_val, fspec.get("xsd_type", ""))

    # Extract and remove 3.3-only child elements so 4.0 parsing won't choke on them
    for child in list(element):
        local = child.tag.rsplit("}", 1)[-1].lower()
        if local in elem_fields:
            fspec = elem_fields[local]
            py_name = fspec["py_name"]
            val = _parse_33_only_child(child, fspec, manifest)
            if fspec.get("many"):
                extracted.setdefault(py_name, []).append(val)
            else:
                extracted[py_name] = val
            element.remove(child)

    return extracted


def _coerce_33_scalar(raw: str, xsd_type: str) -> Any:
    if xsd_type == "boolean":
        return raw.strip().lower() in ("true", "1")
    if xsd_type in ("integer", "int", "nonNegativeInteger", "positiveInteger", "long", "short"):
        try:
            return int(raw.strip())
        except ValueError:
            return raw
    if xsd_type == "decimal":
        try:
            return Decimal(raw.strip())
        except Exception:
            return raw
    if xsd_type in ("double", "float"):
        try:
            return float(raw.strip())
        except ValueError:
            return raw
    return raw


def _parse_33_only_child(
    child: ET.Element,
    fspec: dict[str, Any],
    manifest: dict[str, Any],
) -> Any:
    xsd_type = fspec.get("xsd_type", "")
    # If the child's XSD type corresponds to a known 3.3/4.0 complex model, parse recursively
    target_type = (
        xsd_type
        if xsd_type in manifest["types"]
        else (xsd_type[:-4] if xsd_type.endswith("Type") and xsd_type[:-4] in manifest["types"] else None)
    )
    if target_type and target_type in model_3_3.TYPE_REGISTRY:
        try:
            return from_ddi33_element(child, cls=model_3_3.TYPE_REGISTRY[target_type], target_model="3.3")
        except Exception as exc:
            logging.debug("Typed DDI 3.3 fallback for %s: %s", target_type, exc)
    # Fallback to text content
    text = (child.text or "").strip()
    if not text and len(child) > 0:
        return ET.tostring(child, encoding="unicode")
    return _coerce_33_scalar(text, xsd_type)


def _extract_nested_ddi33_extras(
    element: ET.Element,
    type_name: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    """Recursively extract 3.3-only fields from root and nested complex children before 4.0 normalization."""
    result: dict[str, Any] = {
        "__self__": _extract_ddi33_only_values(element, type_name, manifest),
        "__children__": {},
    }
    cls40 = model_4_0_rc1.TYPE_REGISTRY.get(type_name)
    if cls40 is None:
        return result

    by_wire = _field_by_wire_name(cls40)
    spec = manifest["types"].get(type_name, {})
    field_renames: dict[str, str] = spec.get("field_renames", {})

    child_counters: dict[str, int] = {}
    for child in element:
        local = child.tag.rsplit("}", 1)[-1]
        mapped_wire = field_renames.get(local, local)
        f_item = by_wire.get(mapped_wire)
        if f_item is None:
            continue
        if f_item.metadata.get("kind") == "item":
            continue
        child_type = f_item.metadata.get("type_name")
        if child_type and child_type in manifest["types"]:
            idx = child_counters.get(f_item.name, 0)
            child_counters[f_item.name] = idx + 1
            nested = _extract_nested_ddi33_extras(child, child_type, manifest)
            if nested["__self__"] or nested["__children__"]:
                result["__children__"].setdefault(f_item.name, {})[idx] = nested

    return result


def _upgrade_to_model_3_3(obj: CogsValue, extras: dict[str, Any] | None = None) -> CogsValue:
    """Recursively upgrade a ``model_4_0_rc1`` instance to ``model_3_3`` and attach 3.3-only fields."""
    type_name = getattr(obj, "_cogs_type", type(obj).__name__)
    cls33 = model_3_3.TYPE_REGISTRY.get(type_name)
    if cls33 is None:
        return obj

    self_extras = (extras or {}).get("__self__", {})
    child_extras = (extras or {}).get("__children__", {})

    data: dict[str, Any] = {}
    for fname in type(obj).model_fields:
        val = getattr(obj, fname)
        f_child_extras = child_extras.get(fname, {})
        if isinstance(val, list):
            upgraded_list = []
            for idx, item in enumerate(val):
                if isinstance(item, CogsValue):
                    upgraded_list.append(_upgrade_to_model_3_3(item, f_child_extras.get(idx)))
                else:
                    upgraded_list.append(item)
            data[fname] = upgraded_list
        elif isinstance(val, CogsValue):
            data[fname] = _upgrade_to_model_3_3(val, f_child_extras.get(0))
        else:
            data[fname] = val

    for k, v in self_extras.items():
        if k in cls33.model_fields:
            data[k] = v

    if type(obj) is cls33 and not self_extras:
        for k, v in data.items():
            setattr(obj, k, v)
        return obj

    return cls33.model_construct(**data)


def from_ddi33_element(
    element: ET.Element,
    cls: type[CogsValue] | None = None,
    *,
    target_model: Literal["3.3", "4.0"] = "3.3",
) -> CogsValue:
    """Parse a DDI-Lifecycle 3.3 ``ET.Element`` into a ``model_3_3`` or ``model_4_0_rc1`` instance."""
    from .utils import _prepare_element_for_model

    manifest = load_ddi33_manifest()
    work_el = copy.deepcopy(element)

    # Unwrap FragmentInstance / Fragment wrappers automatically when cls is not explicitly given
    if cls is None:
        local = work_el.tag.rsplit("}", 1)[-1]
        if local == "FragmentInstance":
            for child in work_el:
                if child.tag.rsplit("}", 1)[-1] == "Fragment" and len(child) > 0:
                    work_el = child[0]
                    break
        elif local == "Fragment" and len(work_el) > 0:
            work_el = work_el[0]

    local_name = work_el.tag.rsplit("}", 1)[-1]
    if cls is not None:
        type_name = getattr(cls, "_cogs_type", cls.__name__)
    else:
        el_info = manifest["elements"].get(local_name)
        if local_name in model_4_0_rc1.TYPE_REGISTRY:
            type_name = local_name
        elif el_info and el_info.get("type"):
            xt = el_info["type"]
            type_name = xt if xt in model_4_0_rc1.TYPE_REGISTRY else (xt[:-4] if xt.endswith("Type") else xt)
        else:
            type_name = local_name

    cls40 = model_4_0_rc1.TYPE_REGISTRY.get(type_name)
    if cls40 is None:
        raise ValueError(f"Unknown DDI-Lifecycle type for element <{local_name}> (resolved: {type_name!r}).")

    # Apply classificationLevel -> ClassificationLevelCode and other manifest renames on attributes
    extras = _extract_nested_ddi33_extras(work_el, type_name, manifest) if target_model == "3.3" else None
    _apply_manifest_attribute_renames(work_el, type_name, manifest)

    _prepare_element_for_model(work_el, cls40)
    parsed_40 = cls40.from_element(work_el)

    if target_model == "4.0":
        return parsed_40
    return _upgrade_to_model_3_3(parsed_40, extras)


def _apply_manifest_attribute_renames(
    element: ET.Element,
    type_name: str,
    manifest: dict[str, Any],
) -> None:
    """Rename DDI 3.3 attributes to their 4.0 wire names (e.g. classificationLevel -> ClassificationLevelCode)."""
    spec = manifest["types"].get(type_name, {})
    renames: dict[str, str] = spec.get("field_renames", {})
    if renames:
        lower_renames = {k.lower(): v for k, v in renames.items()}
        for attr_key, attr_val in list(element.attrib.items()):
            local = attr_key.rsplit("}", 1)[-1]
            if local.lower() in lower_renames:
                new_wire = lower_renames[local.lower()]
                del element.attrib[attr_key]
                element.attrib[new_wire] = attr_val

    from .utils import XML_SUBSTITUTIONS

    cls40 = model_4_0_rc1.TYPE_REGISTRY.get(type_name)
    if cls40 is None:
        return
    by_wire = _field_by_wire_name(cls40)
    for child in element:
        local = child.tag.rsplit("}", 1)[-1]
        mapped_wire = renames.get(local, local)
        child_type: str | None = None
        if local in XML_SUBSTITUTIONS:
            _, child_type = XML_SUBSTITUTIONS[local]
        else:
            f_item = by_wire.get(mapped_wire)
            if f_item and f_item.metadata.get("kind") != "item":
                child_type = f_item.metadata.get("type_name")
        if child_type and child_type in manifest["types"]:
            _apply_manifest_attribute_renames(child, child_type, manifest)


def from_ddi33_xml(
    source: str | bytes | os.PathLike[str],
    cls: type[CogsValue] | None = None,
    *,
    target_model: Literal["3.3", "4.0"] = "3.3",
) -> CogsValue:
    """Parse a DDI-Lifecycle 3.3 XML string, bytes, or file path into a ``model_3_3`` or ``model_4_0_rc1`` instance."""
    if isinstance(source, os.PathLike):
        root = ET.parse(source).getroot()
    elif isinstance(source, bytes):
        root = ET.fromstring(source)
    elif isinstance(source, str):
        stripped = source.lstrip()
        if stripped.startswith("<"):
            root = ET.fromstring(source)
        else:
            root = ET.parse(source).getroot()
    else:
        raise TypeError(f"Unsupported XML source type: {type(source).__name__}")

    if root is None:
        raise ValueError(f"XML source has no root element: {source}")

    return from_ddi33_element(root, cls=cls, target_model=target_model)


__all__ = [
    "Ddi33CompatibilityIssue",
    "from_ddi33_element",
    "from_ddi33_xml",
    "load_ddi33_manifest",
    "to_ddi33_element",
    "to_ddi33_xml",
    "validate_ddi33_compatibility",
]
