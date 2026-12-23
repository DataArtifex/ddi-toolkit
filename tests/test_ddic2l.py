import json
import os

import pytest
from typer.testing import CliRunner

from dartfx.ddi import ddicodebook
from dartfx.ddi.cli import app
from dartfx.ddi.ddicodebook import utils as cb_utils
from dartfx.ddi.ddilifecycle import model as m4
from dartfx.utils import xml as ET


def data_dir():
    return os.path.join(os.path.dirname(os.path.realpath(__file__)), "data")


def outputs_dir():
    out = os.path.join(os.path.dirname(os.path.realpath(__file__)), "outputs", "ddic2l")
    os.makedirs(out, exist_ok=True)
    return out


def test_codebook_to_lifecycle_simple_yndk():
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")
    cb = ddicodebook.loadxml(cb_path)

    # 1. Converter and Summary
    converter = cb_utils.codebook_to_lifecycle(cb)
    summary = converter.get_summary()

    assert summary["agency"] == "int.dartfx"
    assert summary["variable_count"] == 1
    assert summary["category_count"] == 3
    assert summary["codelist_count"] == 1
    assert summary["physical_instance_count"] == 1

    # 2. DDI 4.0 RC1 Model
    study_unit = converter.to_ddi4()
    assert isinstance(study_unit, m4.StudyUnit)
    assert study_unit.agency == "int.dartfx"
    assert study_unit.id == "simple_yndk-study"
    assert study_unit.citation is not None
    assert len(study_unit.logical_product_reference) > 0

    # 3. DDI 4.0 JSON & XML
    json_str = converter.to_ddi4_json()
    parsed_json = json.loads(json_str)
    top_ref = parsed_json.get("topLevelReferences", [{}])[0] if "topLevelReferences" in parsed_json else parsed_json
    assert top_ref.get("ID") == "simple_yndk-study" or top_ref.get("id") == "simple_yndk-study"
    assert top_ref.get("Agency") == "int.dartfx" or top_ref.get("agency") == "int.dartfx"
    assert "items" in parsed_json
    assert any(it.get("$type") == "Variable" for it in parsed_json["items"])
    assert any(it.get("$type") == "CodeList" for it in parsed_json["items"])
    assert any(it.get("$type") == "Category" for it in parsed_json["items"])

    with open(os.path.join(outputs_dir(), "simple_yndk.ddi4.json"), "w", encoding="utf-8") as f:
        f.write(json_str)

    m4_xml = converter.to_ddi4_xml()
    with open(os.path.join(outputs_dir(), "simple_yndk.ddi4.xml"), "w", encoding="utf-8") as f:
        f.write(m4_xml)

    # 4. DDI 3.3 XML
    xml_str = converter.to_ddi33_xml()
    assert "<ddi:DDIInstance" in xml_str
    assert 'xmlns:s="ddi:studyunit:3_3"' in xml_str
    assert 'xmlns:l="ddi:logicalproduct:3_3"' in xml_str
    assert "<l:VariableName" in xml_str
    assert "yesnodk" in xml_str
    assert 'isMissing="true"' in xml_str

    with open(os.path.join(outputs_dir(), "simple_yndk.ddi33.xml"), "w", encoding="utf-8") as f:
        f.write(xml_str)

    # Parse to verify valid XML syntax
    root = ET.fromstring(xml_str)
    assert root.tag.endswith("DDIInstance")

    # 5. DDI 3.3 Fragment stream
    fragments = converter.to_ddi33_fragments()
    assert len(fragments) >= 1
    assert "<ddi:FragmentInstance" in fragments[0]

    with open(os.path.join(outputs_dir(), "simple_yndk.ddi33.fragments.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(fragments))


def test_codebook_to_lifecycle_nes1948():
    cb_path = os.path.join(data_dir(), "codebook/NES1948.xml")
    cb = ddicodebook.loadxml(cb_path)

    converter = cb_utils.codebook_to_lifecycle(cb, agency="org.icpsr", version="2.0.0")
    summary = converter.get_summary()

    assert summary["agency"] == "org.icpsr"
    assert summary["version"] == "2.0.0"
    assert summary["variable_count"] == 67
    assert summary["category_count"] > 100
    assert summary["codelist_count"] == 45  # Harmonized across 67 variables

    # DDI 4.0 RC1
    study_unit = converter.to_ddi4()
    assert isinstance(study_unit, m4.StudyUnit)
    assert study_unit.agency == "org.icpsr"
    assert study_unit.version == "2.0.0"

    with open(os.path.join(outputs_dir(), "NES1948.ddi4.json"), "w", encoding="utf-8") as f:
        f.write(converter.to_ddi4_json())

    with open(os.path.join(outputs_dir(), "NES1948.ddi4.xml"), "w", encoding="utf-8") as f:
        f.write(converter.to_ddi4_xml())

    # DDI 3.3 XML
    xml_str = converter.to_ddi33_xml()
    root = ET.fromstring(xml_str)
    assert root.tag.endswith("DDIInstance")

    with open(os.path.join(outputs_dir(), "NES1948.ddi33.xml"), "w", encoding="utf-8") as f:
        f.write(xml_str)

    # DDI 3.3 Fragments
    frags = converter.to_ddi33_fragments()
    with open(os.path.join(outputs_dir(), "NES1948.ddi33.fragments.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(frags))


def test_codebook_to_lifecycle_afg_wbcs():
    cb_path = os.path.join(data_dir(), "codebook/AFG_2021_WBCS_v01_M.xml")
    cb = ddicodebook.loadxml(cb_path)

    converter = cb_utils.codebook_to_lifecycle(cb)
    summary = converter.get_summary()

    assert summary["agency"] == "DECDG"
    assert summary["version"] == "1.0.0"
    assert summary["title"] == "World Bank Group Country Survey 2021"
    assert summary["variable_count"] == 418
    assert summary["question_count"] == 415
    # Harmonized: 2096 raw category occurrences reduced to 139 unique categories and 32 shared codelists
    assert summary["category_count"] == 139
    assert summary["codelist_count"] == 32

    study_unit = converter.to_ddi4()
    assert isinstance(study_unit, m4.StudyUnit)
    assert study_unit.agency == "DECDG"
    assert len(study_unit.logical_product_reference) > 0

    with open(os.path.join(outputs_dir(), "AFG_2021_WBCS_v01_M.ddi4.json"), "w", encoding="utf-8") as f:
        f.write(converter.to_ddi4_json())

    with open(os.path.join(outputs_dir(), "AFG_2021_WBCS_v01_M.ddi4.xml"), "w", encoding="utf-8") as f:
        f.write(converter.to_ddi4_xml())

    with open(os.path.join(outputs_dir(), "AFG_2021_WBCS_v01_M.ddi33.xml"), "w", encoding="utf-8") as f:
        f.write(converter.to_ddi33_xml())

    frags = converter.to_ddi33_fragments()
    with open(os.path.join(outputs_dir(), "AFG_2021_WBCS_v01_M.ddi33.fragments.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(frags))


def test_agency_resolution_cascade():
    # 1. Explicit parameter takes top precedence
    cb_yndk = ddicodebook.loadxml(os.path.join(data_dir(), "codebook/simple_yndk.xml"))
    c1 = cb_utils.codebook_to_lifecycle(cb_yndk, agency="custom.agency")
    assert c1.context.agency == "custom.agency"

    # 2. From codeBookAgency attribute
    c2 = cb_utils.codebook_to_lifecycle(cb_yndk)
    assert c2.context.agency == "int.dartfx"

    # 3. Fallback to default
    cb_nes = ddicodebook.loadxml(os.path.join(data_dir(), "codebook/NES1948.xml"))
    c3 = cb_utils.codebook_to_lifecycle(cb_nes)
    assert c3.context.agency is not None


def test_id_strategy_options():
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")
    cb = ddicodebook.loadxml(cb_path)

    # 1. Hierarchical (DDI-L 3.3 specification compliant)
    c_hier = cb_utils.codebook_to_lifecycle(cb, id_strategy="hierarchical")
    assert c_hier.doc.study_unit.id == "simple_yndk-study"
    assert c_hier.doc.variable_scheme_id == "simple_yndk-variables"
    assert c_hier.doc.variables[0].id == "simple_yndk-variables.V1"
    assert c_hier.doc.physical_instances[0].id == "simple_yndk-files.F1"

    # 2. Prefix strategy
    c_pfx = cb_utils.codebook_to_lifecycle(cb, id_strategy="prefix")
    assert c_pfx.doc.study_unit.id == "su_simple_yndk"
    assert c_pfx.doc.variable_scheme_id == "vs_simple_yndk"
    assert c_pfx.doc.variables[0].id == "v_V1"
    assert c_pfx.doc.physical_instances[0].id == "pi_F1"

    # 3. Original strategy (preserves raw DDI-C IDs)
    c_orig = cb_utils.codebook_to_lifecycle(cb, id_strategy="original")
    assert c_orig.doc.variables[0].id == "V1"
    assert c_orig.doc.physical_instances[0].id == "F1"

    # 4. UUID strategy (deterministic UUIDv5)
    c_uuid = cb_utils.codebook_to_lifecycle(cb, id_strategy="uuid")
    assert c_uuid.doc.study_unit.id.startswith("id_")
    assert c_uuid.doc.variables[0].id.startswith("id_")
    assert len(c_uuid.doc.variables[0].id) > 20

    # 5. Sequential strategy (auto-incrementing)
    c_seq = cb_utils.codebook_to_lifecycle(cb, id_strategy="sequential")
    assert c_seq.doc.study_unit.id == "STUDY_000001"
    assert c_seq.doc.variable_scheme_id == "SCHEME_VARIABLES"
    assert c_seq.doc.variables[0].id == "VARIABLE_000001"


def test_identifier_override():
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")
    cb = ddicodebook.loadxml(cb_path)

    converter = cb_utils.codebook_to_lifecycle(cb, identifier="STUDY_CUSTOM_01", version="3.1.0")
    assert converter.context.codebook_id == "STUDY_CUSTOM_01"
    assert converter.doc.study_unit.id == "STUDY_CUSTOM_01-study"
    assert converter.doc.study_unit.urn == "urn:ddi:int.dartfx:STUDY_CUSTOM_01-study:3.1.0"
    assert converter.doc.variables[0].id == "STUDY_CUSTOM_01-variables.V1"
    assert converter.doc.variables[0].urn == "urn:ddi:int.dartfx:STUDY_CUSTOM_01-variables.V1:3.1.0"


def test_urn_only_option():
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")
    cb = ddicodebook.loadxml(cb_path)

    # Standard (with sequence elements Agency, ID, Version)
    xml_standard = cb_utils.codebook_to_ddi33_xml(cb, urn_only=False)
    assert "<r:Agency>" in xml_standard
    assert "<r:ID>" in xml_standard
    assert "<r:Version>" in xml_standard
    assert "<r:URN>" in xml_standard

    # URN only (sequence elements omitted)
    xml_urn_only = cb_utils.codebook_to_ddi33_xml(cb, urn_only=True)
    assert "<r:Agency>" not in xml_urn_only
    assert "<r:ID>" not in xml_urn_only
    assert "<r:Version>" not in xml_urn_only
    assert "<r:URN>" in xml_urn_only
    assert "<l:VariableName" in xml_urn_only


def test_harmonization_toggle():
    cb_path = os.path.join(data_dir(), "codebook/AFG_2021_WBCS_v01_M.xml")
    cb = ddicodebook.loadxml(cb_path)

    # Harmonized: shared response domains aggregated
    c_harm = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=True)
    assert c_harm.get_summary()["category_count"] == 139
    assert c_harm.get_summary()["codelist_count"] == 32

    # Non-harmonized: 1-to-1 codelist and category mapping per variable
    c_noharm = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=False)
    assert c_noharm.get_summary()["category_count"] == 2376
    assert c_noharm.get_summary()["codelist_count"] == 417


def test_cli_ddic2l(tmp_path):
    runner = CliRunner()
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")

    # Test DDI 4.0 JSON with identifier and version overrides
    out_json = tmp_path / "test.ddi40.json"
    result_json = runner.invoke(
        app,
        [
            "ddic2l",
            cb_path,
            "--output",
            str(out_json),
            "--format",
            "ddi4-json",
            "--agency",
            "test.agency",
            "--identifier",
            "OVERRIDE_ID",
            "--version",
            "9.9.9",
        ],
    )
    assert result_json.exit_code == 0
    assert out_json.exists()
    content_json = json.loads(out_json.read_text(encoding="utf-8"))
    top_ref = content_json.get("topLevelReferences", [{}])[0] if "topLevelReferences" in content_json else content_json
    assert top_ref.get("Agency") == "test.agency" or top_ref.get("agency") == "test.agency"
    assert "OVERRIDE_ID" in json.dumps(content_json)

    # Test DDI 3.3 XML with --urn-only
    out_xml = tmp_path / "test.ddi33.xml"
    result_xml = runner.invoke(
        app,
        [
            "ddic2l",
            cb_path,
            "--output",
            str(out_xml),
            "--format",
            "ddi33-xml",
            "--urn-only",
        ],
    )
    assert result_xml.exit_code == 0
    assert out_xml.exists()
    xml_txt = out_xml.read_text(encoding="utf-8")
    assert "<ddi:DDIInstance" in xml_txt
    assert "<r:URN>" in xml_txt
    assert "<r:Agency>" not in xml_txt

    # Test DDI 4.0 XML
    out_m4_xml = tmp_path / "test.ddi40.xml"
    result_m4_xml = runner.invoke(
        app,
        [
            "ddic2l",
            cb_path,
            "--output",
            str(out_m4_xml),
            "--format",
            "ddi4-xml",
        ],
    )
    assert result_m4_xml.exit_code == 0
    assert out_m4_xml.exists()
    assert "<StudyUnit" in out_m4_xml.read_text(encoding="utf-8")

    # Test DDI 3.3 Fragments
    out_frags = tmp_path / "test.fragments.xml"
    result_frags = runner.invoke(
        app,
        [
            "ddic2l",
            cb_path,
            "--output",
            str(out_frags),
            "--format",
            "ddi33-fragments",
        ],
    )
    assert result_frags.exit_code == 0
    assert out_frags.exists()
    assert "<ddi:FragmentInstance" in out_frags.read_text(encoding="utf-8")


def test_convenience_functions():
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")
    cb = ddicodebook.loadxml(cb_path)

    # 1. codebook_to_ddi4
    su = cb_utils.codebook_to_ddi4(cb)
    assert isinstance(su, m4.StudyUnit)

    # 2. codebook_to_ddi4_json
    json_str = cb_utils.codebook_to_ddi4_json(cb)
    assert "simple_yndk-study" in json_str

    # 3. codebook_to_ddi33_xml
    xml_str = cb_utils.codebook_to_ddi33_xml(cb)
    assert "<ddi:DDIInstance" in xml_str

    # 4. codebook_to_ddi33_fragments
    frags = cb_utils.codebook_to_ddi33_fragments(cb)
    assert len(frags) >= 1


def test_strict_mode_agency_error():
    # Construct empty codebook without agency or citation
    cb = ddicodebook.codeBookType()
    with pytest.raises(ValueError, match="Agency could not be determined"):
        cb_utils.codebook_to_lifecycle(cb, strict=True)


def test_harmonization_with_empty_categories_and_blank_codes():
    # Construct a codebook with empty category labels and blank code values
    cb = ddicodebook.codeBookType(
        ID="TEST_EMPTY_CODES",
        stdyDscr=[
            ddicodebook.stdyDscrType(
                citation=[
                    ddicodebook.citationType(
                        titlStmt=ddicodebook.titlStmtType(
                            titl=ddicodebook.simpleTextType(content="Study with empty/blank codes")
                        )
                    )
                ]
            )
        ],
        dataDscr=[
            ddicodebook.dataDscrType(
                var=[
                    # Variable 1: contains blank code, empty label, and fully empty category
                    ddicodebook.varType(
                        ID="VAR_A",
                        name="VAR_A",
                        catgry=[
                            ddicodebook.catgryType(
                                catValu=ddicodebook.simpleTextType(content=""),
                                labl=[ddicodebook.lablType(content="Blank Code Response")],
                            ),
                            ddicodebook.catgryType(
                                catValu=ddicodebook.simpleTextType(content="1"),
                                labl=[ddicodebook.lablType(content="")],
                            ),
                            ddicodebook.catgryType(
                                catValu=ddicodebook.simpleTextType(content=""),
                                labl=[ddicodebook.lablType(content="")],
                            ),
                        ],
                    ),
                    # Variable 2: identical response domain with empty/blank elements
                    ddicodebook.varType(
                        ID="VAR_B",
                        name="VAR_B",
                        catgry=[
                            ddicodebook.catgryType(
                                catValu=ddicodebook.simpleTextType(content=""),
                                labl=[ddicodebook.lablType(content="Blank Code Response")],
                            ),
                            ddicodebook.catgryType(
                                catValu=ddicodebook.simpleTextType(content="1"),
                                labl=[ddicodebook.lablType(content="")],
                            ),
                            ddicodebook.catgryType(
                                catValu=ddicodebook.simpleTextType(content=""),
                                labl=[ddicodebook.lablType(content="")],
                            ),
                        ],
                    ),
                ]
            )
        ],
    )

    converter = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=True)
    summary = converter.get_summary()

    # Both variables sharing 3 categories should harmonize into 3 unique categories and 1 shared codelist
    assert summary["variable_count"] == 2
    assert summary["category_count"] == 3
    assert summary["codelist_count"] == 1

    # Verify XML and DDI 4.0 generation handle empty strings without failing
    xml_str = converter.to_ddi33_xml()
    assert "<ddi:DDIInstance" in xml_str
    assert "<l:Variable" in xml_str

    json_str = converter.to_ddi4_json()
    assert "TEST_EMPTY_CODES" in json_str


def test_harmonization_user_attribute_hashes():
    cb_path = os.path.join(data_dir(), "codebook/simple_yndk.xml")
    cb = ddicodebook.loadxml(cb_path)

    converter = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=True)

    # 1. Inspect intermediate model user_attributes
    cat = converter.doc.categories[0]
    cat_keys = [k for k, _ in cat.user_attributes]
    assert "harmonization:category_hash" in cat_keys
    assert "harmonization:signature" in cat_keys

    cl = converter.doc.codelists[0]
    cl_keys = [k for k, _ in cl.user_attributes]
    assert "harmonization:codelist_hash" in cl_keys
    assert "harmonization:member_count" in cl_keys
    assert "harmonization:signature" in cl_keys

    # 2. Verify DDI 3.3 XML serialization contains <r:UserAttributePair>
    xml_str = converter.to_ddi33_xml()
    assert "<r:UserAttributePair>" in xml_str
    assert "<r:AttributeKey>harmonization:category_hash</r:AttributeKey>" in xml_str
    assert "<r:AttributeKey>harmonization:codelist_hash</r:AttributeKey>" in xml_str

    # 3. Verify DDI 4.0 model contains UserAttributePairs
    su = converter.to_ddi4()
    lp = su.logical_product_reference[0]
    cat4 = lp.category_scheme_reference[0].category_reference[0]
    assert len(cat4.user_attribute_pair) >= 2
    assert cat4.user_attribute_pair[0].attribute_key.string_value == "harmonization:category_hash"

    cl4 = lp.code_list_scheme_reference[0].code_list_reference[0]
    assert len(cl4.user_attribute_pair) >= 3
    assert cl4.user_attribute_pair[0].attribute_key.string_value == "harmonization:codelist_hash"

    # Also check JSON serialization on Category and CodeList
    cat_json = cat4.to_json()
    assert "harmonization:category_hash" in cat_json
    assert "harmonization:signature" in cat_json

    cl_json = cl4.to_json()
    assert "harmonization:codelist_hash" in cl_json
    assert "harmonization:member_count" in cl_json


def test_codebook_to_lifecycle_multilingual():
    """Verify that multilingual DDI-C codebooks preserve language tags across DDI 4.0 and DDI 3.3."""
    xml_multi = """<?xml version="1.0" encoding="utf-8"?>
<codeBook version="2.6" ID="CB_MULTI" xml:lang="en" xmlns="ddi:codebook:2_6">
  <stdyDscr>
    <citation>
      <titlStmt>
        <titl xml:lang="en">English Study Title</titl>
        <parTitl xml:lang="fr">Titre d'étude en français</parTitl>
      </titlStmt>
    </citation>
    <stdyInfo>
      <abstract xml:lang="en">English abstract description</abstract>
      <abstract xml:lang="fr">Description de résumé en français</abstract>
    </stdyInfo>
  </stdyDscr>
  <dataDscr>
    <var ID="V1" name="Q1">
      <labl xml:lang="en">English Question Label</labl>
      <labl xml:lang="fr">Libellé en français</labl>
      <txt xml:lang="en">English variable description text</txt>
      <txt xml:lang="fr">Texte de description en français</txt>
      <catgry ID="C1">
        <catValu>1</catValu>
        <labl xml:lang="en">Yes</labl>
        <labl xml:lang="fr">Oui</labl>
      </catgry>
      <catgry ID="C2">
        <catValu>2</catValu>
        <labl xml:lang="en">No</labl>
        <labl xml:lang="fr">Non</labl>
      </catgry>
    </var>
  </dataDscr>
</codeBook>"""

    cb = ddicodebook.loadxmlstring(xml_multi)
    converter = cb_utils.codebook_to_lifecycle(cb)

    # 1. DDI 4.0 RC1 Model checks
    ddi4 = converter.to_ddi4()
    # Titles
    titles = [(ls.language, ls.value) for ls in ddi4.citation.title]
    assert ("en", "English Study Title") in titles
    assert ("fr", "Titre d'étude en français") in titles

    # Abstracts
    abstracts = [(ls.language, ls.value) for ls in ddi4.abstract]
    assert ("en", "English abstract description") in abstracts
    assert ("fr", "Description de résumé en français") in abstracts

    # Variables
    lp = ddi4.logical_product_reference[0]
    var4 = lp.variable_scheme_reference[0].variable_reference[0]
    var_labels = [(ls.language, ls.value) for ls in var4.label]
    assert ("en", "English Question Label") in var_labels
    assert ("fr", "Libellé en français") in var_labels

    var_descs = [(ls.language, ls.value) for ls in var4.description]
    assert ("en", "English variable description text") in var_descs
    assert ("fr", "Texte de description en français") in var_descs

    # Categories
    cs = lp.category_scheme_reference[0]
    cat_labels_all = {cat.id: [(ls.language, ls.value) for ls in cat.label] for cat in cs.category_reference}
    # Check that both 'Yes' and 'Oui' are present in one category
    yes_cat = next(labels for labels in cat_labels_all.values() if ("en", "Yes") in labels)
    assert ("fr", "Oui") in yes_cat

    # 2. DDI 3.3 XML checks
    xml_33 = converter.to_ddi33_xml()
    assert 'xml:lang="en"' in xml_33
    assert 'xml:lang="fr"' in xml_33
    assert "English Study Title" in xml_33
    assert "Titre d'étude en français" in xml_33
    assert "English Question Label" in xml_33
    assert "Libellé en français" in xml_33
    assert "Oui" in xml_33
    assert "Non" in xml_33


def test_deduplication_metrics_and_stats_export():
    xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_5" ID="stats_test">
  <docDscr><citation><titlStmt><titl>Stats Test</titl></titlStmt></citation></docDscr>
  <stdyDscr><citation><titlStmt><titl>Stats Study</titl></titlStmt></citation></stdyDscr>
  <fileDscr ID="F1">
    <fileTxt>
      <fileName>stats_data.csv</fileName>
    </fileTxt>
  </fileDscr>
  <dataDscr>
    <var ID="v1" name="Q1">
      <labl>Question 1</labl>
      <sumStat type="vald">100</sumStat>
      <sumStat type="invd">5</sumStat>
      <catgry ID="C1">
        <catValu>1</catValu>
        <labl>Agree</labl>
        <catStat type="freq">60</catStat>
      </catgry>
      <catgry ID="C2">
        <catValu>2</catValu>
        <labl>Disagree</labl>
        <catStat type="freq">40</catStat>
      </catgry>
    </var>
    <var ID="v2" name="Q2">
      <labl>Question 2</labl>
      <sumStat type="vald">100</sumStat>
      <catgry ID="C3">
        <catValu>1</catValu>
        <labl>Agree</labl>
        <catStat type="freq">70</catStat>
      </catgry>
      <catgry ID="C4">
        <catValu>2</catValu>
        <labl>Disagree</labl>
        <catStat type="freq">30</catStat>
      </catgry>
    </var>
  </dataDscr>
</codeBook>"""

    cb = ddicodebook.loadxmlstring(xml_data)
    converter = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=True)
    summary = converter.get_summary()

    # Deduplication metrics:
    # 2 variables with identical (1=Agree, 2=Disagree)
    # Raw codelists: 2 -> Deduplicated: 1 (1 duplicate removed, 50% reduction)
    # Raw categories: 4 -> Deduplicated: 2 (2 duplicates removed, 50% reduction)
    assert summary["raw_codelist_count"] == 2
    assert summary["codelist_count"] == 1
    assert summary["codelist_duplicates_removed"] == 1
    assert summary["codelist_reduction_pct"] == 50.0

    assert summary["raw_category_count"] == 4
    assert summary["category_count"] == 2
    assert summary["category_duplicates_removed"] == 2
    assert summary["category_reduction_pct"] == 50.0

    assert summary["variable_statistics_count"] == 2
    assert summary["total_frequencies_count"] == 4
    assert summary["total_summary_statistics_count"] == 3

    # Primary DDI4 JSON has PhysicalInstance referencing VariableStatistics
    primary_json = converter.to_ddi4_json()
    assert "StatisticalSummary" in primary_json
    assert "VariableStatistics" in primary_json

    # Dedicated secondary statistics DDI4 JSON
    stats_json = converter.to_ddi4_stats_json()
    stats_data = json.loads(stats_json)
    assert "items" in stats_data
    assert len(stats_data["items"]) == 2
    item1 = stats_data["items"][0]
    assert item1["$type"] == "VariableStatistics"
    assert item1["TotalResponses"] == 100
    assert len(item1["SummaryStatistic"]) >= 1
    assert len(item1["UnfilteredCategoryStatistics"]) == 1
    var_cats = item1["UnfilteredCategoryStatistics"][0]["VariableCategory"]
    assert len(var_cats) == 2


def test_question_harmonization_and_deduplication():
    """Verify that identical questions across variables are harmonized using Merkle fingerprints."""
    xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook version="2.6" ID="CB_Q_HARM" xml:lang="en" xmlns="ddi:codebook:2_6">
  <stdyDscr>
    <citation>
      <titlStmt>
        <titl>Question Harmonization Test</titl>
      </titlStmt>
    </citation>
  </stdyDscr>
  <dataDscr>
    <var ID="V1" name="AGE_R">
      <labl>Age of respondent</labl>
      <qstn>
        <preQTxt>Next we have a few background questions.</preQTxt>
        <qstnLit>How old were you on your last birthday?</qstnLit>
        <ivuInstr>Enter whole years only.</ivuInstr>
      </qstn>
    </var>
    <var ID="V2" name="AGE_S">
      <labl>Age of spouse</labl>
      <qstn>
        <preQTxt>Next we have a few background questions.</preQTxt>
        <qstnLit>How old were you on your last birthday?</qstnLit>
        <ivuInstr>Enter whole years only.</ivuInstr>
      </qstn>
    </var>
    <var ID="V3" name="GENDER">
      <labl>Gender of respondent</labl>
      <qstn>
        <qstnLit>What is your gender?</qstnLit>
      </qstn>
    </var>
  </dataDscr>
</codeBook>"""

    cb = ddicodebook.loadxmlstring(xml_data)

    # 1. Harmonized Mode (default)
    converter = cb_utils.codebook_to_lifecycle(cb, harmonize_questions=True)
    summary = converter.get_summary()

    # 3 raw question occurrences -> 2 unique questions (1 duplicate removed, 33.3% reduction)
    assert summary["raw_question_count"] == 3
    assert summary["question_count"] == 2
    assert summary["question_duplicates_removed"] == 1
    assert round(summary["question_reduction_pct"], 1) == 33.3

    # Variables V1 and V2 reference the exact same question
    v1 = next(v for v in converter.document.variables if v.name == "AGE_R")
    v2 = next(v for v in converter.document.variables if v.name == "AGE_S")
    v3 = next(v for v in converter.document.variables if v.name == "GENDER")

    assert v1.question_id is not None
    assert v1.question_id == v2.question_id
    assert v1.question_urn == v2.question_urn
    assert v3.question_id != v1.question_id

    # Verify Merkle user attributes on ConvertedQuestionItem
    shared_q = next(q for q in converter.document.questions if q.id == v1.question_id)
    q_hashes = dict(shared_q.user_attributes)
    assert "harmonization:question_hash" in q_hashes
    assert "harmonization:signature" in q_hashes
    assert len(q_hashes["harmonization:question_hash"]) == 16

    # Verify DDI 4.0 RC1 Model includes Merkle user attributes
    study_unit = converter.to_ddi4()
    assert len(study_unit.data_collection_reference) == 1
    dc = study_unit.data_collection_reference[0]
    assert len(dc.question_scheme_reference) == 1
    qs = dc.question_scheme_reference[0]
    assert len(qs.question_item_reference) == 2

    m4_shared_q = next(q for q in qs.question_item_reference if q.id == v1.question_id)
    uap_dict = {
        uap.attribute_key.string_value: uap.attribute_value.string_value for uap in m4_shared_q.user_attribute_pair
    }
    assert "harmonization:question_hash" in uap_dict

    # Verify DDI 3.3 XML serializes deduplicated QuestionItem and UserAttributePair
    xml_33 = converter.to_ddi33_xml()
    assert xml_33.count("<d:QuestionItem ") == 2
    assert "harmonization:question_hash" in xml_33

    # 2. Non-Harmonized Mode
    conv_no_harm = cb_utils.codebook_to_lifecycle(cb, harmonize_questions=False)
    sum_no_harm = conv_no_harm.get_summary()

    assert sum_no_harm["raw_question_count"] == 3
    assert sum_no_harm["question_count"] == 3
    assert sum_no_harm["question_duplicates_removed"] == 0
    assert sum_no_harm["question_reduction_pct"] == 0.0

    v1_no = next(v for v in conv_no_harm.document.variables if v.name == "AGE_R")
    v2_no = next(v for v in conv_no_harm.document.variables if v.name == "AGE_S")
    assert v1_no.question_id != v2_no.question_id


def test_category_scheme_mode_single_vs_per_codelist(tmp_path):
    """Verify single vs per_codelist CategoryScheme modes in DDI 4.0 and DDI 3.3."""
    xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_5" ID="CB_CS_MODE">
  <stdyDscr><citation><titlStmt><titl>CS Mode Study</titl></titlStmt></citation></stdyDscr>
  <dataDscr>
    <var ID="V1" name="Q1">
      <labl>Var 1</labl>
      <catgry><catValu>1</catValu><labl>Yes</labl></catgry>
      <catgry><catValu>2</catValu><labl>No</labl></catgry>
    </var>
    <var ID="V2" name="Q2">
      <labl>Var 2 (identical CL to V1)</labl>
      <catgry><catValu>1</catValu><labl>Yes</labl></catgry>
      <catgry><catValu>2</catValu><labl>No</labl></catgry>
    </var>
    <var ID="V3" name="Q3">
      <labl>Var 3 (different CL sharing Yes)</labl>
      <catgry><catValu>1</catValu><labl>Yes</labl></catgry>
      <catgry><catValu>2</catValu><labl>No</labl></catgry>
      <catgry><catValu>3</catValu><labl>Maybe</labl></catgry>
    </var>
  </dataDscr>
</codeBook>"""
    cb = ddicodebook.loadxmlstring(xml_data)

    # 1. Single CategoryScheme mode (default): shared Yes & No collapsed across codelists
    conv_single = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=True, category_scheme_mode="single")
    sum_single = conv_single.get_summary()
    assert sum_single["category_scheme_mode"] == "single"
    assert sum_single["codelist_count"] == 2
    assert sum_single["category_scheme_count"] == 1
    assert sum_single["category_count"] == 3  # Yes, No, Maybe

    su_single = conv_single.to_ddi4()
    lp_single = su_single.logical_product_reference[0]
    assert len(lp_single.category_scheme_reference) == 1
    assert len(lp_single.category_scheme_reference[0].category_reference) == 3

    # 2. per_codelist mode: strict 1:1 between deduplicated CodeList and CategoryScheme
    conv_per = cb_utils.codebook_to_lifecycle(cb, harmonize_codes=True, category_scheme_mode="per_codelist")
    sum_per = conv_per.get_summary()
    assert sum_per["category_scheme_mode"] == "per_codelist"
    assert sum_per["codelist_count"] == 2  # V1 & V2 share CL1; V3 gets CL2
    assert sum_per["category_scheme_count"] == 2  # 1:1 with unique codelists
    assert sum_per["category_count"] == 5  # 2 in CL1 + 3 in CL2 (Yes/No not collapsed across CLs)

    su_per = conv_per.to_ddi4()
    lp_per = su_per.logical_product_reference[0]
    assert len(lp_per.category_scheme_reference) == 2
    cls_list = lp_per.code_list_scheme_reference[0].code_list_reference
    assert len(cls_list) == 2
    assert cls_list[0].category_scheme_reference is not None
    assert cls_list[1].category_scheme_reference is not None
    assert cls_list[0].category_scheme_reference.urn != cls_list[1].category_scheme_reference.urn
    assert len(cls_list[0].category_scheme_reference.category_reference) == 2
    assert len(cls_list[1].category_scheme_reference.category_reference) == 3

    # Verify JSONL container includes both CategorySchemes and all 5 distinct Categories
    jsonl_items = [json.loads(line) for line in conv_per.to_ddi4_jsonl().splitlines() if line.strip()]
    cs_items = [it for it in jsonl_items if it.get("$type") == "CategoryScheme"]
    cat_items = [it for it in jsonl_items if it.get("$type") == "Category"]
    assert len(cs_items) == 2
    assert len(cat_items) == 5
    assert len({c["URN"] for c in cat_items}) == 5

    # Verify DDI 3.3 XML output emits 2 CategorySchemes and CategorySchemeReference on CodeLists
    xml_per = conv_per.to_ddi33_xml()
    assert xml_per.count("<l:CategoryScheme ") == 2
    assert xml_per.count("<r:CategorySchemeReference>") == 2

    # Verify CLI --category-scheme-mode per-codelist
    runner = CliRunner()
    cb_file = tmp_path / "cs_mode.xml"
    cb_file.write_text(xml_data, encoding="utf-8")
    out_json = tmp_path / "cs_mode.ddi40.json"
    res = runner.invoke(
        app,
        [
            "ddic2l",
            str(cb_file),
            "-o",
            str(out_json),
            "--category-scheme-mode",
            "per-codelist",
        ],
    )
    assert res.exit_code == 0
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    cs_in_json = [it for it in parsed["items"] if it.get("$type") == "CategoryScheme"]
    assert len(cs_in_json) == 2


def test_study_description_full_metadata_ddi4(tmp_path):
    """Verify full stdyDscr metadata is preserved in DDI 4.0 RC1 StudyUnit, JSON, and XML."""
    xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_5">
  <stdyDscr>
    <citation>
      <titlStmt>
        <titl>Enquête électorale française 2024 (ENEF 2024), Vague 1</titl>
        <IDNo>doi:10.21410/7E4/AFCJAY</IDNo>
      </titlStmt>
      <rspStmt>
        <AuthEnty>Sciences Po, Centre de recherches politiques de Sciences Po (CEVIPOF), CNRS</AuthEnty>
      </rspStmt>
      <prodStmt>
        <producer affiliation="35 Rue du Val de Marne 75013 Paris">Ipsos France</producer>
        <software version="4.0.10" date="2018-05-02">Nesstar Publisher</software>
      </prodStmt>
      <distStmt>
        <distrbtr>data.sciencespo</distrbtr>
        <distrbtr>Sciences Po, Centre de données socio-politiques (CDSP), CNRS</distrbtr>
        <contact email="info.cdsp@sciencespo.fr">Sciences Po, Centre de données socio-politiques (CDSP), CNRS</contact>
        <depositr>JEONG, Jieun</depositr>
      </distStmt>
      <serStmt>
        <serName>Enquête électorale française 2024 (ENEF 2024)</serName>
        <serInfo>ENEF 2024 est un panel Internet représentatif.</serInfo>
      </serStmt>
      <holdings URI="https://doi.org/10.21410/7E4/AFCJAY"/>
    </citation>
    <stdyInfo>
      <subject>
        <keyword>Social Sciences</keyword>
        <keyword vocab="ELSST" vocabURI="https://thesauri.cessda.eu/elsst-5/en/page/64f20c2a">
          ATTITUDES POLITIQUES
        </keyword>
        <topcClas>POLITICS</topcClas>
      </subject>
      <abstract>Ce dispositif de suivi et de mesure de l’opinion.</abstract>
      <sumDscr>
        <timePrd date="2023-06" event="start" cycle="P1"/>
        <timePrd date="2023-06" event="end" cycle="P1"/>
        <collDate date="2023" event="start" cycle="P1"/>
        <collDate date="2023" event="end" cycle="P1"/>
        <nation>France</nation>
        <geogUnit>France métropolitaine</geogUnit>
        <anlyUnit>Individual</anlyUnit>
        <universe>Électeurs en France métropolitaine</universe>
        <dataKind>Numeric</dataKind>
      </sumDscr>
    </stdyInfo>
    <method>
      <dataColl>
        <timeMeth>Longitudinal: Panel</timeMeth>
        <dataCollector>Ipsos France</dataCollector>
        <frequenc>Les enquêtes ENEF 2024 sont réalisées depuis juin 2023.</frequenc>
        <sampProc>Non-probability: Quota</sampProc>
        <collMode>Self-administered questionnaire: Web-based (CAWI)</collMode>
        <resInstru>Structured questionnaire</resInstru>
        <collSitu>Durée du questionnaire estimée à 10 minutes.</collSitu>
        <weight>Liste de variables de redressement utilisées.</weight>
      </dataColl>
    </method>
    <othrStdyMat>
      <relStdy>Enquête électorale française 2017 (ENEF 2017)</relStdy>
    </othrStdyMat>
  </stdyDscr>
</codeBook>"""
    cb_file = tmp_path / "enef_study.xml"
    cb_file.write_text(xml_data, encoding="utf-8")
    cb = ddicodebook.loadxml(str(cb_file))

    converter = cb_utils.codebook_to_lifecycle(cb, agency="fr.cdsp")
    su = converter.to_ddi4()

    # Citation
    assert su.citation is not None
    assert su.citation.title[0].value == "Enquête électorale française 2024 (ENEF 2024), Vague 1"
    assert len(su.citation.international_identifier) == 1
    assert su.citation.international_identifier[0].identifier_content == "doi:10.21410/7E4/AFCJAY"
    assert su.citation.international_identifier[0].managing_agency.string_value == "DOI"
    assert len(su.citation.creator) == 1
    assert len(su.citation.publisher) == 3  # 1 producer + 2 distributors
    roles = {p.publisher_role[0].string_value for p in su.citation.publisher if p.publisher_role}
    assert roles == {"Producer", "Distributor"}
    contrib_roles = {c.contributor_role[0].string_value for c in su.citation.contributor if c.contributor_role}
    assert contrib_roles == {"Depositor", "Contact"}

    # Series
    assert len(su.series_statement) == 1
    assert su.series_statement[0].series_name[0].value == "Enquête électorale française 2024 (ENEF 2024)"
    assert su.series_statement[0].series_description[0].value == "ENEF 2024 est un panel Internet représentatif."

    # Coverage
    assert su.coverage is not None
    assert su.coverage.topical_coverage is not None
    assert len(su.coverage.topical_coverage.keyword) == 2
    assert su.coverage.topical_coverage.keyword[1].controlled_vocabulary_name == "ELSST"
    assert (
        su.coverage.topical_coverage.keyword[1].controlled_vocabulary_urn
        == "https://thesauri.cessda.eu/elsst-5/en/page/64f20c2a"
    )
    assert len(su.coverage.topical_coverage.subject) == 1
    assert su.coverage.temporal_coverage is not None
    assert len(su.coverage.temporal_coverage.reference_date) == 1
    assert su.coverage.spatial_coverage is not None
    spatial_vals = [d.value for d in su.coverage.spatial_coverage.description]
    assert "France" in spatial_vals
    assert "France métropolitaine" in spatial_vals

    # Analysis unit, Kind of data, Universe
    assert [au.string_value for au in su.analysis_unit] == ["Individual"]
    assert [kd.string_value for kd in su.kind_of_data] == ["Numeric"]
    assert su.universe_reference is not None
    assert su.universe_reference.description[0].value == "Électeurs en France métropolitaine"
    assert len(su.conceptual_component_reference) == 1

    # Other materials (relStdy + holdings)
    assert len(su.other_material_scheme_reference) == 1
    oms = su.other_material_scheme_reference[0]
    assert len(oms.other_material_reference) == 2

    # DataCollection (Methodology, CollectionEvent, Instrument, Weighting)
    assert len(su.data_collection_reference) == 1
    dc = su.data_collection_reference[0]
    assert dc.methodology_reference is not None
    assert dc.methodology_reference.time_method[0].description[0].value == "Longitudinal: Panel"
    assert dc.methodology_reference.sampling_procedure[0].description[0].value == "Non-probability: Quota"
    assert dc.methodology_reference.data_collection_software[0].software_name[0].value == "Nesstar Publisher"
    assert dc.methodology_reference.data_collection_software[0].software_version == "4.0.10"
    assert len(dc.collection_event) == 1
    ce = dc.collection_event[0]
    assert ce.mode_of_collection[0].description[0].value == "Self-administered questionnaire: Web-based (CAWI)"
    assert ce.collection_situation[0].description[0].value == "Durée du questionnaire estimée à 10 minutes."
    assert ce.data_collection_frequency[0].intended_frequency.string_value.startswith("Les enquêtes ENEF 2024")
    assert len(ce.data_collector_organization_reference) == 1
    assert len(dc.instrument_reference) == 1
    assert len(dc.processing_event_scheme_reference) == 1

    # Verify JSON and XML serialization succeed
    ddi4_json = converter.to_ddi4_json()
    parsed = json.loads(ddi4_json)
    item_types = {it.get("$type") for it in parsed["items"]}
    expected_types = {
        "StudyUnit",
        "ConceptualComponent",
        "UniverseScheme",
        "Universe",
        "OtherMaterialScheme",
        "OtherMaterial",
        "DataCollection",
        "Methodology",
        "Organization",
        "Instrument",
        "ProcessingEventScheme",
        "ProcessingEvent",
        "Weighting",
    }
    assert expected_types <= item_types
    ddi4_xml = converter.to_ddi4_xml()
    assert "StudyUnit" in ddi4_xml


def test_converter_include_variables_max_variables_and_packaging() -> None:
    from dartfx.ddi.ddicodebook.converters import CodebookToLifecycleConverter

    xml_str = """<?xml version="1.0" encoding="UTF-8"?>
    <codeBook xmlns="ddi:codebook:2_5" ID="PKG_TEST">
      <stdyDscr><citation><titlStmt><titl>Packaging Test</titl><IDNo>PKG_TEST</IDNo></titlStmt></citation></stdyDscr>
      <fileDscr ID="F1"><fileTxt><fileName>f1.csv</fileName></fileTxt></fileDscr>
      <dataDscr>
        <var ID="V1" name="v1" files="F1"><labl>Var 1</labl><catgry><catValu>1</catValu><labl>Yes</labl></catgry></var>
        <var ID="V2" name="v2" files="F1"><labl>Var 2</labl><catgry><catValu>2</catValu><labl>No</labl></catgry></var>
      </dataDscr>
    </codeBook>
    """
    cb = cb_utils.loadxmlstring(xml_str)

    # include_variables=False
    conv_no_vars = CodebookToLifecycleConverter(cb, include_variables=False)
    assert len(conv_no_vars.doc.variables) == 0
    assert len(conv_no_vars.doc.codelists) == 0
    xml_no_vars = conv_no_vars.to_ddi33_xml()
    assert "LogicalProduct" not in xml_no_vars
    assert "StudyUnit" in xml_no_vars

    # max_variables=1
    conv_one = CodebookToLifecycleConverter(cb, max_variables=1)
    assert len(conv_one.doc.variables) == 1
    assert conv_one.doc.variables[0].name == "v1"

    # packaging="resource_package" vs "instance"
    conv = CodebookToLifecycleConverter(cb)
    xml_inst = conv.to_ddi33_xml(packaging="instance")
    assert "StudyUnit" in xml_inst
    assert "ResourcePackage" not in xml_inst

    xml_rp = conv.to_ddi33_xml(packaging="resource_package")
    assert "ResourcePackage" in xml_rp
    assert "StudyUnit" not in xml_rp
    assert "VariableScheme" in xml_rp

    ddi4_inst = conv.to_ddi4_instance(packaging="instance")
    assert len(ddi4_inst.study_unit_reference) == 1
    assert len(ddi4_inst.resource_package_reference) == 0

    ddi4_rp = conv.to_ddi4_instance(packaging="resource_package")
    assert len(ddi4_rp.resource_package_reference) == 1
    assert len(ddi4_rp.study_unit_reference) == 0

    # codebook_to_cdif_graph with include_variables=False
    g_no_vars, _ = cb_utils.codebook_to_cdif_graph_with_stats(cb, include_variables=False)
    assert "InstanceVariable" not in g_no_vars.serialize(format="turtle")
