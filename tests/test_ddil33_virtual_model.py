"""Tests for the virtual DDI-Lifecycle 3.3 model (model_3_3) and bidirectional 3.3 XML codec."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET

import pytest

from dartfx.ddi import ddilifecycle
from dartfx.ddi.ddilifecycle import (
    from_ddi33_xml,
    load_ddi33_manifest,
    model,
    model_3_3,
    to_ddi33_element,
    to_ddi33_xml,
    validate_ddi33_compatibility,
)


def _cso_ddi33_path() -> str:
    return os.path.join(
        os.path.dirname(os.path.realpath(__file__)),
        "data",
        "lifecycle/metadataddi.cso.ie/cso.ie_f39bf88a-e677-48c9-9c94-0e4bd654aecb_33.ddi33.xml",
    )


def test_manifest_loaded_and_structured():
    manifest = load_ddi33_manifest()
    assert manifest["schema_version"] == "3.3"
    assert manifest["namespaces"]["r"] == "ddi:reusable:3_3"
    assert manifest["namespaces"]["l"] == "ddi:logicalproduct:3_3"
    assert manifest["namespaces"]["s"] == "ddi:studyunit:3_3"
    assert "Population" in manifest["ddi40_only_types"]
    assert "Variable" in manifest["types"]
    assert manifest["types"]["Variable"]["ns"] == "l"
    assert manifest["types"]["CodeValueType"]["is_simple_content"] is True


def test_model_3_3_exclusions_and_reexports():
    # 4.0-only classes are excluded from model_3_3
    for excluded in ("Population", "PopulationGroup", "PopulationScheme", "ManagedCodeRepresentation"):
        assert not hasattr(model_3_3, excluded)
        assert excluded not in model_3_3.TYPE_REGISTRY
        assert excluded in model_3_3.DDI40_ONLY_TYPES

    # Unchanged classes are direct aliases to model_4_0_rc1 (zero duplication)
    assert model_3_3.Category is model.Category
    assert model_3_3.CodeList is model.CodeList

    # Delta subclasses remain true subclasses of model_4_0_rc1
    v = model_3_3.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
    )
    assert isinstance(v, model.Variable)
    assert isinstance(v, model_3_3.Variable)


def test_model_3_3_only_fields_and_aliases():
    # 3.3-only attributes on CodeValueType
    cv = model_3_3.CodeValueType(
        string_value="A1",
        controlled_vocabulary_id="CV-01",
        controlled_vocabulary_name="MyCV",
        controlled_vocabulary_agency_name="DDI",
    )
    assert cv.string_value == "A1"
    assert cv.controlled_vocabulary_id == "CV-01"
    assert cv.controlled_vocabulary_name == "MyCV"

    # Renamed field alias on Variable: measurement_reference -> measurement_item_reference
    meas_ref = model_3_3.MeasurementItem(
        agency="org.example",
        id="M1",
        version="1.0.0",
        urn="urn:ddi:org.example:M1:1.0.0",
    )
    v = model_3_3.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
        measurement_reference=[meas_ref],
    )
    assert len(v.measurement_reference) == 1
    assert len(v.measurement_item_reference) == 1
    assert v.measurement_reference[0].id == "M1"

    # Renamed field alias on RepresentationType: classification_level -> classification_level_code
    interval_code = model_3_3.CodeValueType(string_value="Interval")
    ratio_code = model_3_3.CodeValueType(string_value="Ratio")
    num_rep = model_3_3.NumericRepresentationBaseType(classification_level=interval_code)
    assert num_rep.classification_level == interval_code
    assert num_rep.classification_level_code == interval_code
    num_rep.classification_level = ratio_code
    assert num_rep.classification_level_code == ratio_code


def test_model_3_3_rejects_ddi40_only_fields():
    pop = model.Population(
        agency="org.example",
        id="P1",
        version="1.0.0",
        urn="urn:ddi:org.example:P1:1.0.0",
    )
    with pytest.raises(ValueError, match="DDI 4.0-only"):
        model_3_3.Variable(
            agency="org.example",
            id="V1",
            version="1.0.0",
            urn="urn:ddi:org.example:V1:1.0.0",
            population_reference=[pop],
        )

    other_concept = model_3_3.Concept(
        agency="org.example",
        id="C2",
        version="1.0.0",
        urn="urn:ddi:org.example:C2:1.0.0",
    )
    with pytest.raises(ValueError, match="DDI 4.0-only"):
        model_3_3.Concept(
            agency="org.example",
            id="C1",
            version="1.0.0",
            urn="urn:ddi:org.example:C1:1.0.0",
            broader_reference=[other_concept],
        )


def test_to_ddi40_and_from_ddi40():
    cv33 = model_3_3.CodeValueType(string_value="X", controlled_vocabulary_id="CV1")
    cv40 = model_3_3.to_ddi40(cv33)
    assert type(cv40) is model.CodeValueType
    assert cv40.string_value == "X"
    assert not hasattr(cv40, "controlled_vocabulary_id")

    back33 = model_3_3.from_ddi40(cv40)
    assert type(back33) is model_3_3.CodeValueType
    assert back33.string_value == "X"

    # 4.0-only type rejected by from_ddi40
    pop = model.Population(
        agency="org.example",
        id="P1",
        version="1.0.0",
        urn="urn:ddi:org.example:P1:1.0.0",
    )
    with pytest.raises(ValueError, match="DDI 4.0-only"):
        model_3_3.from_ddi40(pop)

    # 4.0 object with 4.0-only field rejected in strict mode
    v40 = model.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
        population_reference=[pop],
    )
    with pytest.raises(ValueError, match="DDI 4.0-only"):
        model_3_3.from_ddi40(v40, strict=True)


def test_validate_ddi33_compatibility():
    # Compatible 4.0 Variable
    v_ok = model.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
        is_temporal=True,
    )
    assert validate_ddi33_compatibility(v_ok) == []

    # 4.0-only type
    pop = model.Population(
        agency="org.example",
        id="P1",
        version="1.0.0",
        urn="urn:ddi:org.example:P1:1.0.0",
    )
    issues_pop = validate_ddi33_compatibility(pop)
    assert len(issues_pop) == 1
    assert issues_pop[0].issue_type == "unsupported_type"
    assert issues_pop[0].ddi_type == "Population"

    # 4.0-only field on a shared type
    v_bad = model.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
        population_reference=[pop],
    )
    issues_var = validate_ddi33_compatibility(v_bad)
    assert len(issues_var) == 1
    assert issues_var[0].issue_type == "unsupported_field"
    assert issues_var[0].path == "Variable.population_reference"


def test_ddi33_xml_serialization_and_roundtrip():
    concept_ref = model_3_3.Concept(
        agency="org.example",
        id="C1",
        version="1.0.0",
        urn="urn:ddi:org.example:C1:1.0.0",
    )
    var = model_3_3.Variable(
        agency="org.example",
        id="V100",
        version="1.0.0",
        urn="urn:ddi:org.example:V100:1.0.0",
        is_temporal=True,
        is_weight=False,
        label=[model.LangString(language="en", value="Age in years")],
        concept_reference=[concept_ref],
        variable_representation=model_3_3.VariableRepresentationType(
            value_representation=model_3_3.NumericRepresentationBaseType(
                classification_level=model_3_3.CodeValueType(string_value="Interval"),
            )
        ),
    )

    xml_str = to_ddi33_xml(var, pretty=True, wrap_fragment=True, strict=True)
    root = ET.fromstring(xml_str)

    # Multi-namespace structure
    assert root.tag == "{ddi:instance:3_3}FragmentInstance"
    var_el = root.find(".//{ddi:logicalproduct:3_3}Variable")
    assert var_el is not None
    # Attributes demoted properly
    assert var_el.attrib.get("isTemporal") == "true"
    assert var_el.attrib.get("isWeight") == "false"
    # Reusable identity elements in ddi:reusable:3_3
    assert var_el.findtext("{ddi:reusable:3_3}Agency") == "org.example"
    assert var_el.findtext("{ddi:reusable:3_3}ID") == "V100"
    # Substitution group restored (<r:NumericRepresentation> with classificationLevel attr)
    num_rep_el = var_el.find(".//{ddi:reusable:3_3}NumericRepresentation")
    assert num_rep_el is not None
    assert num_rep_el.attrib.get("classificationLevel") == "Interval"

    # Round-trip back into model_3_3
    parsed = from_ddi33_xml(xml_str, target_model="3.3")
    assert isinstance(parsed, model_3_3.Variable)
    assert parsed.id == "V100"
    assert parsed.agency == "org.example"
    assert parsed.is_temporal is True
    assert parsed.is_weight is False
    assert parsed.label
    assert parsed.label[0].value == "Age in years"
    assert parsed.concept_reference
    assert parsed.concept_reference[0].id == "C1"
    assert parsed.variable_representation is not None
    assert isinstance(parsed.variable_representation.value_representation, model.NumericRepresentationBaseType)
    assert parsed.variable_representation.value_representation.classification_level_code is not None
    assert parsed.variable_representation.value_representation.classification_level_code.string_value == "Interval"


def test_ddi33_only_field_roundtrip():
    cv = model_3_3.CodeValueType(
        string_value="Numeric",
        controlled_vocabulary_id="DataType",
        controlled_vocabulary_agency_name="DDI Alliance",
    )
    el = to_ddi33_element(cv, tag="RecommendedDataType")
    assert el.text == "Numeric"
    assert el.attrib["controlledVocabularyID"] == "DataType"
    assert el.attrib["controlledVocabularyAgencyName"] == "DDI Alliance"

    xml_str = ET.tostring(el, encoding="unicode")
    parsed = from_ddi33_xml(xml_str, cls=model_3_3.CodeValueType, target_model="3.3")
    assert isinstance(parsed, model_3_3.CodeValueType)
    assert parsed.string_value == "Numeric"
    assert parsed.controlled_vocabulary_id == "DataType"
    assert parsed.controlled_vocabulary_agency_name == "DDI Alliance"


def test_to_ddi33_xml_strict_rejects_40_only():
    pop = model.Population(
        agency="org.example",
        id="P1",
        version="1.0.0",
        urn="urn:ddi:org.example:P1:1.0.0",
    )
    v40 = model.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
        population_reference=[pop],
    )
    with pytest.raises(ValueError, match="not DDI-Lifecycle 3.3 compatible"):
        to_ddi33_xml(v40, strict=True)


def test_stream_ddil_model_version_3_3():
    xml_path = _cso_ddi33_path()
    concepts = list(ddilifecycle.stream_ddil(xml_path, resource_types=["Concept"], model_version="3.3"))
    assert len(concepts) > 0
    first = concepts[0]
    assert isinstance(first, model_3_3.Concept)
    assert isinstance(first, model.Concept)
    assert first.id is not None

    # Serialize streamed 3.3 Concept back to DDI 3.3 XML and parse again
    xml_out = to_ddi33_xml(first, wrap_fragment=True, strict=True)
    reparsed = from_ddi33_xml(xml_out, target_model="3.3")
    assert isinstance(reparsed, model_3_3.Concept)
    assert reparsed.id == first.id
    assert reparsed.agency == first.agency
    assert reparsed.version == first.version
