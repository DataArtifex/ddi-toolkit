#!/usr/bin/env python3
"""Generate DDI-Lifecycle 3.3 schema manifest and virtual delta model from official XSDs.

Reads ``specifications/ddi-lifecycle-3.3/XMLSchema/*.xsd`` and compares against
``dartfx.ddi.ddilifecycle.model_4_0_rc1`` to emit:

1. ``src/dartfx/ddi/ddilifecycle/ddi33_manifest.json``
   Compact schema metadata (namespaces, elements, attributes, sequence order,
   simpleContent flags, substitution groups, renames, 3.3-only and 4.0-only deltas).
2. ``src/dartfx/ddi/ddilifecycle/model_3_3.py``
   Virtual DDI-L 3.3 Pydantic model that re-exports unchanged 4.0 classes and defines
   thin delta subclasses only for types with 3.3/4.0 differences.
"""

from __future__ import annotations

import json
import keyword
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dartfx.ddi.ddilifecycle import model_4_0_rc1 as m4

XS_NS = "{http://www.w3.org/2001/XMLSchema}"
REPO_ROOT = Path(__file__).resolve().parent.parent
XSD_DIR = REPO_ROOT / "specifications" / "ddi-lifecycle-3.3" / "XMLSchema"
OUT_DIR = REPO_ROOT / "src" / "dartfx" / "ddi" / "ddilifecycle"

NAMESPACE_PREFIXES: dict[str, str] = {
    "ddi:archive:3_3": "a",
    "ddi:comparative:3_3": "cm",
    "ddi:conceptualcomponent:3_3": "c",
    "ddi:datacollection:3_3": "d",
    "ddi:dataset:3_3": "ds",
    "ddi:ddiprofile:3_3": "pr",
    "ddi:group:3_3": "g",
    "ddi:instance:3_3": "ddi",
    "ddi:logicalproduct:3_3": "l",
    "ddi:physicaldataproduct:3_3": "p",
    "ddi:physicaldataproduct_ncube_inline:3_3": "n1",
    "ddi:physicaldataproduct_ncube_normal:3_3": "n2",
    "ddi:physicaldataproduct_ncube_tabular:3_3": "n3",
    "ddi:physicaldataproduct_proprietary:3_3": "pd",
    "ddi:physicalinstance:3_3": "pi",
    "ddi:reusable:3_3": "r",
    "ddi:studyunit:3_3": "s",
    "http://purl.org/dc/elements/1.1/": "dc",
    "http://purl.org/dc/terms/": "dcterms",
    "http://www.w3.org/XML/1998/namespace": "xml",
    "http://www.w3.org/2001/XMLSchema-instance": "xsi",
}

SKIP_XSD_FILES = {"dc.xsd", "dcmitype.xsd", "dcterms.xsd", "xml.xsd"}

# DDI 3.3 XSD base/plumbing attributes & elements that are handled by the XML codec
# rather than exposed as domain fields on every class.
BOILERPLATE_33_LOWER = {
    "inheritanceaction",
    "isuniversallyunique",
    "isversionable",
    "ismaintainable",
    "maintainableobject",
    "objectsource",
    "scopeofuniqueness",
    "isidentifiable",
    "lang",
    "space",
    "isreference",
    "isexternal",
    "latebound",
    "objectlanguage",
    "sourcecontext",
    "versiondate",
    "versionresponsibility",
    "versionrationale",
    "agency",
    "id",
    "version",
    "urn",
    "typeofobject",
}

# COGS 4.0 synthetic fields (simpleContent value wrappers, identity fields, abstract
# substitution heads) that exist in 4.0 as structural equivalents of 3.3 constructs.
COGS_SYNTHETIC_40_LOWER = {
    "urn",
    "agency",
    "id",
    "version",
    "stringvalue",
    "decimalvalue",
    "doublevalue",
    "floatvalue",
    "integervalue",
    "datetimevalue",
    "multilingualstringvalue",
    "anyurivalue",
    "booleanvalue",
    "valuerepresentation",
    "responsedomain",
    "content",
    "lang",
}

# Explicit 3.3 wire name -> candidate 4.0 wire name(s) for renamed fields.
KNOWN_FIELD_RENAMES: dict[str, tuple[str, ...]] = {
    "classificationLevel": ("ClassificationLevelCode",),
    "MeasurementReference": ("MeasurementItemReference",),
    "Representation": ("VariableRepresentation",),
    "InterviewerInstructionReference": ("InterviewerInstructionAttachment",),
    "String": ("Name", "MultilingualStringValue", "StringValue"),
    "Content": ("MultilingualStringValue", "StringValue"),
}

# Simple XSD primitive types -> Python type annotation string
XSD_TO_PY_TYPE: dict[str, str] = {
    "string": "str",
    "normalizedString": "str",
    "token": "str",
    "NMTOKEN": "str",
    "NCName": "str",
    "ID": "str",
    "anyURI": "str",
    "language": "str",
    "boolean": "bool",
    "integer": "int",
    "int": "int",
    "nonNegativeInteger": "int",
    "positiveInteger": "int",
    "long": "int",
    "short": "int",
    "decimal": "Decimal",
    "double": "float",
    "float": "float",
    "date": "str",
    "dateTime": "str",
    "BaseDateType": "str",
    "CategoryRelationCodeType": "str",
}


def to_snake_case(name: str) -> str:
    """Convert camelCase / PascalCase XML name to snake_case Python identifier."""
    s1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    s2 = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1)
    result = s2.replace("-", "_").lower()
    if keyword.iskeyword(result):
        result += "_"
    return result


def parse_xsds(xsd_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Parse all DDI-L 3.3 XSD files into global elements and complexTypes."""
    global_elements: dict[str, dict[str, Any]] = {}
    complex_types: dict[str, dict[str, Any]] = {}

    for xsd in sorted(xsd_dir.glob("*.xsd")):
        if xsd.name in SKIP_XSD_FILES or xsd.name.startswith("ddi-xhtml"):
            continue
        root = ET.parse(xsd).getroot()
        tns = root.attrib.get("targetNamespace", "")
        ns_prefix = NAMESPACE_PREFIXES.get(tns, "")

        for el in root.findall(f"{XS_NS}element"):
            en = el.attrib.get("name")
            if not en:
                continue
            etype = el.attrib.get("type", "").split(":")[-1]
            sub_group = el.attrib.get("substitutionGroup", "").split(":")[-1] or None
            global_elements[en] = {
                "ns": ns_prefix,
                "type": etype,
                "substitution_group": sub_group,
                "abstract": el.attrib.get("abstract", "false").lower() == "true",
            }

        for ct in root.findall(f"{XS_NS}complexType"):
            name = ct.attrib.get("name")
            if not name:
                continue
            is_simple_content = ct.find(f"{XS_NS}simpleContent") is not None
            base = None
            for ext in ct.findall(f".//{XS_NS}extension"):
                base = ext.attrib.get("base", "").split(":")[-1]
                break
            if base is None:
                for rest in ct.findall(f".//{XS_NS}restriction"):
                    b = rest.attrib.get("base", "").split(":")[-1]
                    if b:
                        base = b
                        break

            elems: list[dict[str, Any]] = []
            for el in ct.findall(f".//{XS_NS}element"):
                ref = el.attrib.get("ref")
                en = el.attrib.get("name")
                etype = el.attrib.get("type", "").split(":")[-1]
                max_occ = el.attrib.get("maxOccurs", "1")
                many = max_occ == "unbounded" or (max_occ.isdigit() and int(max_occ) > 1)
                if ref:
                    rname = ref.split(":")[-1]
                    elems.append({"name": rname, "ref": True, "type": etype, "many": many})
                elif en:
                    elems.append({"name": en, "ref": False, "type": etype, "many": many})

            attrs: list[dict[str, Any]] = []
            for at in ct.findall(f".//{XS_NS}attribute"):
                ref = at.attrib.get("ref")
                an = at.attrib.get("name")
                atype = at.attrib.get("type", "").split(":")[-1]
                if ref:
                    attrs.append({"name": ref.split(":")[-1], "ref": True, "type": atype})
                elif an:
                    attrs.append({"name": an, "ref": False, "type": atype})

            complex_types[name] = {
                "ns": ns_prefix,
                "base": base,
                "is_simple_content": is_simple_content,
                "abstract": ct.attrib.get("abstract", "false").lower() == "true",
                "elems": elems,
                "attrs": attrs,
            }

    # Resolve ref element types from global_elements
    for ct in complex_types.values():
        for el in ct["elems"]:
            if el["ref"] and not el["type"]:
                ge = global_elements.get(el["name"])
                if ge:
                    el["type"] = ge["type"]

    return global_elements, complex_types


def collect_inherited(
    ct_name: str,
    complex_types: dict[str, dict[str, Any]],
    seen: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    """Return (ordered_elems, attrs, is_simple_content) including inherited base types."""
    if seen is None:
        seen = set()
    if ct_name in seen or ct_name not in complex_types:
        return [], [], False
    seen.add(ct_name)
    info = complex_types[ct_name]
    elems: list[dict[str, Any]] = []
    attrs: list[dict[str, Any]] = []
    is_simple = info["is_simple_content"]
    if info["base"]:
        b_elems, b_attrs, b_simple = collect_inherited(info["base"], complex_types, seen)
        elems.extend(b_elems)
        attrs.extend(b_attrs)
        is_simple = is_simple or b_simple

    # Preserve order while deduplicating by name
    seen_el = {e["name"] for e in elems}
    for e in info["elems"]:
        if e["name"] not in seen_el:
            elems.append(e)
            seen_el.add(e["name"])
    seen_at = {a["name"] for a in attrs}
    for a in info["attrs"]:
        if a["name"] not in seen_at:
            attrs.append(a)
            seen_at.add(a["name"])
    return elems, attrs, is_simple


def build_manifest_and_model() -> None:
    global_elements, complex_types = parse_xsds(XSD_DIR)

    # Reverse lookup: complexType -> canonical global element name
    type_to_elem: dict[str, str] = {}
    for el_name, el_info in global_elements.items():
        et = el_info["type"]
        if et and (et not in type_to_elem or el_name == et or el_name + "Type" == et):
            type_to_elem[et] = el_name

    # Build substitution groups map: concrete_33_tag -> substitution_head
    substitution_groups: dict[str, str] = {}
    for el_name, el_info in global_elements.items():
        if el_info["substitution_group"]:
            substitution_groups[el_name] = el_info["substitution_group"]

    m4_types = m4.TYPE_REGISTRY
    matched_pairs: list[tuple[str, str]] = []
    for ct_name in sorted(complex_types):
        if ct_name in m4_types:
            matched_pairs.append((ct_name, ct_name))
        elif ct_name.endswith("Type") and ct_name[:-4] in m4_types:
            matched_pairs.append((ct_name, ct_name[:-4]))

    matched_m4_names = {n40 for _, n40 in matched_pairs}
    ddi40_only_types = sorted(set(m4_types.keys()) - matched_m4_names)

    types_manifest: dict[str, dict[str, Any]] = {}

    for ct_name, n40 in matched_pairs:
        cls40 = m4_types[n40]
        by_wire_40 = m4._field_by_wire_name(cls40)
        wire40_lower_map = {w.lower(): w for w in by_wire_40}
        py_fields_40 = set(cls40.model_fields.keys())

        elems_33, attrs_33, is_simple = collect_inherited(ct_name, complex_types)
        ct_info = complex_types[ct_name]

        # Build field renames (3.3 wire name -> 4.0 wire name)
        field_renames: dict[str, str] = {}
        renamed_40_targets: set[str] = set()
        all_33_wire_names = [e["name"] for e in elems_33] + [a["name"] for a in attrs_33]
        for w33 in all_33_wire_names:
            if w33.lower() in wire40_lower_map:
                continue
            candidates = KNOWN_FIELD_RENAMES.get(w33, ())
            for cand in candidates:
                if cand in by_wire_40:
                    field_renames[w33] = cand
                    renamed_40_targets.add(cand.lower())
                    break

        # Determine genuinely 3.3-only fields (excluding boilerplate, renames, and inline-vs-Reference)
        ddi33_only_fields: list[dict[str, Any]] = []
        seen_py_names: set[str] = set(py_fields_40)

        for kind, items in (("elem", elems_33), ("attr", attrs_33)):
            for item in items:
                w33 = item["name"]
                w33_l = w33.lower()
                if w33_l in wire40_lower_map:
                    continue
                if w33 in field_renames:
                    continue
                if w33_l in BOILERPLATE_33_LOWER:
                    continue
                # Inline child that became a *Reference in 4.0
                if (w33_l + "reference") in wire40_lower_map:
                    continue
                # Substitution head element whose concrete/abstract equivalent exists
                if w33 in substitution_groups and substitution_groups[w33].lower() in wire40_lower_map:
                    continue
                if w33_l in ("valuerepresentation", "responsedomain"):
                    continue

                py_name = to_snake_case(w33)
                if py_name in seen_py_names:
                    continue
                seen_py_names.add(py_name)

                ddi33_only_fields.append(
                    {
                        "wire_name": w33,
                        "py_name": py_name,
                        "kind": kind,
                        "xsd_type": item.get("type", ""),
                        "many": bool(item.get("many", False)),
                    }
                )

        # Determine genuinely 4.0-only fields
        f33_lower = {w.lower() for w in all_33_wire_names}
        # Also include substitution group heads for any 3.3 elements
        for w in all_33_wire_names:
            head = substitution_groups.get(w)
            if head:
                f33_lower.add(head.lower())

        ddi40_only_fields: list[str] = []
        for w40 in by_wire_40:
            w40_l = w40.lower()
            if w40_l in f33_lower:
                continue
            if w40_l in renamed_40_targets:
                continue
            if w40_l in COGS_SYNTHETIC_40_LOWER:
                continue
            if w40_l in BOILERPLATE_33_LOWER:
                continue
            # Reference field corresponding to inline 3.3 child
            if w40_l.endswith("reference") and w40_l[:-9] in f33_lower:
                continue
            # ControlConstructReference / ProcessingInstructionReference flatten inline subclasses
            if w40_l in ("controlconstructreference", "processinginstructionreference"):
                continue
            # Dublin Core normalized fields on Citation
            if n40 == "CitationType" and w40_l in {
                "title",
                "creator",
                "subject",
                "description",
                "publisher",
                "contributor",
                "date",
                "type",
                "format",
                "identifier",
                "source",
                "language",
                "relation",
                "coverage",
                "rights",
            }:
                continue
            ddi40_only_fields.append(w40)

        # Record 3.3 attributes (excluding xml:* which are always attributes)
        attr_names = [a["name"] for a in attrs_33 if a["name"] not in ("lang", "space")]
        elem_order = [e["name"] for e in elems_33]

        types_manifest[n40] = {
            "ddi33_name": ct_name,
            "ns": ct_info["ns"],
            "element_name": type_to_elem.get(ct_name, n40),
            "is_simple_content": is_simple,
            "attributes": attr_names,
            "elements_order": elem_order,
            "field_renames": field_renames,
            "ddi33_only_fields": ddi33_only_fields,
            "ddi40_only_fields": sorted(ddi40_only_fields),
        }

    # Build compact global elements index (only elements with known ns)
    elements_manifest: dict[str, dict[str, Any]] = {}
    for el_name in sorted(global_elements):
        ge = global_elements[el_name]
        entry: dict[str, Any] = {"ns": ge["ns"]}
        if ge["type"]:
            entry["type"] = ge["type"]
        if ge["substitution_group"]:
            entry["sub"] = ge["substitution_group"]
        elements_manifest[el_name] = entry

    manifest = {
        "schema_version": "3.3",
        "target_model": "model_4_0_rc1",
        "namespaces": {prefix: uri for uri, prefix in NAMESPACE_PREFIXES.items()},
        "ddi40_only_types": ddi40_only_types,
        "types": types_manifest,
        "elements": elements_manifest,
    }

    manifest_path = OUT_DIR / "ddi33_manifest.json"
    manifest_path.write_text(json.dumps(manifest, separators=(",", ":"), sort_keys=False) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path} ({manifest_path.stat().st_size:,} bytes)")

    # Now generate src/dartfx/ddi/ddilifecycle/model_3_3.py
    generate_model_3_3(manifest, m4_types)


def _py_type_for_33_field(field_spec: dict[str, Any], valid_33_types: set[str]) -> str:
    """Resolve Python type annotation string for a 3.3-only field."""
    xsd_type = field_spec.get("xsd_type", "")
    many = field_spec.get("many", False)

    if xsd_type in XSD_TO_PY_TYPE:
        base = XSD_TO_PY_TYPE[xsd_type]
    elif xsd_type in valid_33_types:
        base = f"m4.{xsd_type}"
    elif xsd_type.endswith("Type") and xsd_type[:-4] in valid_33_types:
        base = f"m4.{xsd_type[:-4]}"
    else:
        base = "Any"

    if many:
        return f"list[{base}]"
    return f"{base} | None"


def generate_model_3_3(manifest: dict[str, Any], m4_types: dict[str, type[m4.CogsValue]]) -> None:
    types_manifest: dict[str, dict[str, Any]] = manifest["types"]
    ddi40_only_types: list[str] = manifest["ddi40_only_types"]
    valid_33_types = set(types_manifest.keys())

    unchanged: list[str] = []
    delta_specs: list[tuple[str, dict[str, Any]]] = []

    for n40 in sorted(types_manifest):
        spec = types_manifest[n40]
        has_delta = bool(spec["ddi33_only_fields"] or spec["field_renames"] or spec["ddi40_only_fields"])
        if has_delta:
            delta_specs.append((n40, spec))
        else:
            unchanged.append(n40)

    lines: list[str] = [
        '"""Virtual DDI-Lifecycle 3.3 Pydantic model layered on top of ``model_4_0_rc1``.',
        "",
        "Generated by ``scripts/generate_ddil33_artifacts.py`` from",
        "``specifications/ddi-lifecycle-3.3/XMLSchema/*.xsd``.",
        "",
        "- Unchanged DDI 3.3 classes are re-exported directly from ``model_4_0_rc1``.",
        "- DDI 4.0-only classes (e.g., ``Population``, ``Managed*Representation``) are omitted.",
        "- Only classes with 3.3/4.0 deltas are subclassed to:",
        "  1. Add genuinely DDI 3.3-only fields,",
        "  2. Expose DDI 3.3 field names for renamed fields (on init and attribute access), and",
        "  3. Reject DDI 4.0-only fields during validation.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from decimal import Decimal",
        "from typing import Any, ClassVar",
        "",
        "from pydantic import Field, model_validator",
        "",
        "from . import model_4_0_rc1 as m4",
        "from .model_4_0_rc1 import (",
        "    CogsItem,",
        "    CogsValue,",
        "    LangString,",
        ")",
        "",
        f"DDI40_ONLY_TYPES: frozenset[str] = frozenset({sorted(ddi40_only_types)!r})",
        "",
        "",
        "class _Ddi33DeltaMixin:",
        '    """Mixin applied to DDI 3.3 delta subclasses of ``model_4_0_rc1`` classes."""',
        "",
        "    _ddi33_only_fields: ClassVar[tuple[str, ...]] = ()",
        "    _ddi40_only_fields: ClassVar[tuple[str, ...]] = ()",
        "    _ddi33_field_renames: ClassVar[dict[str, str]] = {}",
        "",
        '    @model_validator(mode="before")',
        "    @classmethod",
        "    def _translate_ddi33_aliases(cls, data: Any) -> Any:",
        "        if isinstance(data, dict) and cls._ddi33_field_renames:",
        "            updated = None",
        "            for old_name, new_name in cls._ddi33_field_renames.items():",
        "                if old_name in data and new_name not in data:",
        "                    if updated is None:",
        "                        updated = dict(data)",
        "                    updated[new_name] = updated.pop(old_name)",
        "            if updated is not None:",
        "                return updated",
        "        return data",
        "",
        '    @model_validator(mode="after")',
        "    def _reject_ddi40_only_fields(self) -> Any:",
        "        for field_name in self._ddi40_only_fields:",
        "            val = getattr(self, field_name, None)",
        "            if val is not None and val != []:",
        "                raise ValueError(",
        '                    f"Field {field_name!r} on {type(self).__name__} is DDI 4.0-only "',
        '                    "and not valid in DDI-Lifecycle 3.3."',
        "                )",
        "        return self",
        "",
        "",
        "# Re-export unchanged DDI-Lifecycle 3.3 classes directly from model_4_0_rc1",
    ]

    for name in unchanged:
        lines.append(f"{name} = m4.{name}")

    lines.append("")
    lines.append("# Thin delta subclasses for types with DDI 3.3 / 4.0 differences")
    lines.append("")

    for n40, spec in delta_specs:
        cls40 = m4_types[n40]
        by_wire_40 = m4._field_by_wire_name(cls40)

        ddi33_fields = spec["ddi33_only_fields"]
        ddi40_only_py = sorted(by_wire_40[w].name for w in spec["ddi40_only_fields"] if w in by_wire_40)

        # Map 3.3 snake_case -> 4.0 snake_case for renames
        rename_py_map: dict[str, str] = {}
        for w33, w40 in spec["field_renames"].items():
            if w40 in by_wire_40:
                py33 = to_snake_case(w33)
                py40 = by_wire_40[w40].name
                if py33 != py40 and py33 not in cls40.model_fields:
                    rename_py_map[py33] = py40

        lines.append(f"class {n40}(_Ddi33DeltaMixin, m4.{n40}):")
        if ddi33_fields:
            names_tuple = tuple(f["py_name"] for f in ddi33_fields)
            lines.append(f"    _ddi33_only_fields: ClassVar[tuple[str, ...]] = {names_tuple!r}")
        if ddi40_only_py:
            lines.append(f"    _ddi40_only_fields: ClassVar[tuple[str, ...]] = {tuple(ddi40_only_py)!r}")
        if rename_py_map:
            lines.append(f"    _ddi33_field_renames: ClassVar[dict[str, str]] = {rename_py_map!r}")

        for f in ddi33_fields:
            py_name = f["py_name"]
            py_type = _py_type_for_33_field(f, valid_33_types)
            if f["many"]:
                lines.append(f"    {py_name}: {py_type} = Field(default_factory=list)")
            else:
                lines.append(f"    {py_name}: {py_type} = None")

        for py33, py40 in rename_py_map.items():
            lines.append("")
            lines.append("    @property")
            lines.append(f"    def {py33}(self) -> Any:")
            lines.append(f"        return self.{py40}")
            lines.append("")
            lines.append(f"    @{py33}.setter")
            lines.append(f"    def {py33}(self, value: Any) -> None:")
            lines.append(f"        self.{py40} = value")

        if not ddi33_fields and not ddi40_only_py and not rename_py_map:
            lines.append("    pass")

        lines.append("")
        lines.append("")

    # Registries and conversion helpers
    lines.append("TYPE_REGISTRY: dict[str, type[CogsValue]] = {")
    for n40 in sorted(types_manifest):
        lines.append(f'    "{n40}": {n40},')
    lines.append("}")
    lines.append("")
    lines.append(
        "ITEM_TYPE_REGISTRY: dict[str, type[CogsItem]] = {"
        "name: cls for name, cls in TYPE_REGISTRY.items() if issubclass(cls, CogsItem)}"
    )
    lines.append("")
    lines.append(f"DDI33_DELTA_TYPES: frozenset[str] = frozenset({sorted(n for n, _ in delta_specs)!r})")
    lines.append("")
    lines.append("")
    lines.append("def to_ddi40(obj: CogsValue) -> CogsValue:")
    lines.append('    """Convert a DDI 3.3 model instance into a pure ``model_4_0_rc1`` instance.')
    lines.append("")
    lines.append("    Drops any DDI 3.3-only fields while preserving all 4.0-compatible data.")
    lines.append('    """')
    lines.append("    type_name = getattr(obj, '_cogs_type', type(obj).__name__)")
    lines.append("    cls40 = m4.TYPE_REGISTRY.get(type_name)")
    lines.append("    if cls40 is None:")
    lines.append('        raise TypeError(f"Unknown DDI type: {type_name!r}")')
    lines.append("    if type(obj) is cls40:")
    lines.append("        return obj")
    lines.append("    data = {name: getattr(obj, name) for name in cls40.model_fields}")
    lines.append("    return cls40.model_construct(**data)")
    lines.append("")
    lines.append("")
    lines.append("def from_ddi40(obj: CogsValue, *, strict: bool = True) -> CogsValue:")
    lines.append('    """Convert a ``model_4_0_rc1`` instance into a virtual DDI 3.3 model instance.')
    lines.append("")
    lines.append("    Raises ``ValueError`` if ``obj`` is a 4.0-only type or (when ``strict=True``)")
    lines.append("    has populated 4.0-only fields.")
    lines.append('    """')
    lines.append("    type_name = getattr(obj, '_cogs_type', type(obj).__name__)")
    lines.append("    if type_name in DDI40_ONLY_TYPES or type_name not in TYPE_REGISTRY:")
    lines.append('        raise ValueError(f"Type {type_name!r} is DDI 4.0-only and not valid in DDI-Lifecycle 3.3.")')
    lines.append("    cls33 = TYPE_REGISTRY[type_name]")
    lines.append("    if type(obj) is cls33:")
    lines.append("        return obj")
    lines.append("    data = {name: getattr(obj, name) for name in type(obj).model_fields}")
    lines.append("    if strict:")
    lines.append("        return cls33.model_validate(data)")
    lines.append("    return cls33.model_construct(**data)")
    lines.append("")

    model_path = OUT_DIR / "model_3_3.py"
    model_path.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Wrote {model_path} ({model_path.stat().st_size:,} bytes): "
        f"{len(unchanged)} re-exported, {len(delta_specs)} delta subclasses, "
        f"{len(ddi40_only_types)} 4.0-only types excluded."
    )


if __name__ == "__main__":
    build_manifest_and_model()
