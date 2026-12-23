import os

from dartfx.ddi import ddicodebook
from dartfx.ddi.ddicodebook import utils as cb_utils


def data_dir():
    return os.path.join(os.path.dirname(os.path.realpath(__file__)), "data")


def test_load_codebook():
    cb_path = os.path.join(data_dir(), "codebook/NES1948.xml")
    cb = ddicodebook.loadxml(cb_path)

    assert cb is not None
    assert getattr(cb, "stdyDscr", None) is not None

    # helper methods
    assert len(cb.search_variables()) == 67
    assert cb.get_title() is not None


def test_validate_codebook_xml_valid_path():
    cb_path = os.path.join(data_dir(), "codebook/NES1948.xml")

    is_valid, report = cb_utils.validate_codebook_xml(cb_path)

    assert is_valid is True
    assert report["valid"] is True
    assert report["summary"]["error_count"] == 0
    assert report["errors"] == []
    assert report["metadata"]["input_type"] == "path"


def test_validate_codebook_xml_model_input():
    cb_path = os.path.join(data_dir(), "codebook/NES1948.xml")
    cb = ddicodebook.loadxml(cb_path)

    is_valid, report = cb_utils.validate_codebook_xml(cb)

    assert is_valid is True
    assert report["valid"] is True
    assert report["metadata"]["input_type"] == "model"


def test_validate_codebook_xml_malformed_string():
    is_valid, report = cb_utils.validate_codebook_xml("<codeBook>")

    assert is_valid is False
    assert report["valid"] is False
    assert report["summary"]["error_count"] >= 1
    assert report["errors"][0]["code"] == "xml.parse_error"


def test_validate_codebook_xml_cdif_profile_errors():
    cb = ddicodebook.codeBookType.model_validate({"ID": "TEST_CB", "xml:lang": "en"})

    is_valid, report = cb_utils.validate_codebook_xml(cb, profile="cdif")

    assert is_valid is False
    assert report["valid"] is False

    error_codes = {issue["code"] for issue in report["errors"]}
    assert "codebook.missing_filedscr" in error_codes


def test_validate_codebook_xml_recommended_profile_warns():
    # Documents without @ID or fileDscr are valid under recommended profile, reporting warnings
    cb = ddicodebook.codeBookType.model_validate({"xml:lang": "en"})

    is_valid, report = cb_utils.validate_codebook_xml(cb, profile="recommended")

    assert is_valid is True
    assert report["valid"] is True
    assert report["summary"]["error_count"] == 0

    warning_codes = {issue["code"] for issue in report["warnings"]}
    assert "codebook.missing_id" in warning_codes
    assert "codebook.missing_filedscr" in warning_codes


def test_validate_codebook_xml_schema_profile():
    # Under pure schema profile, no profile rules are evaluated
    cb = ddicodebook.codeBookType.model_validate({"xml:lang": "en"})

    is_valid, report = cb_utils.validate_codebook_xml(cb, profile="schema")

    assert is_valid is True
    assert report["valid"] is True
    assert len(report["errors"]) == 0
    assert len(report["warnings"]) == 0


def test_validate_codebook_filedscr_missing_id_warning_and_error():
    # When fileDscr exists but has no ID
    xml = '<codeBook ID="CB1" xml:lang="en"><fileDscr/></codeBook>'

    # Recommended profile: warning
    is_valid_rec, report_rec = cb_utils.validate_codebook_xml(xml, profile="recommended")
    assert is_valid_rec is True
    warning_codes = {issue["code"] for issue in report_rec["warnings"]}
    assert "codebook.filedscr.missing_id" in warning_codes

    # CDIF profile: error
    is_valid_cdif, report_cdif = cb_utils.validate_codebook_xml(xml, profile="cdif")
    assert is_valid_cdif is False
    error_codes = {issue["code"] for issue in report_cdif["errors"]}
    assert "codebook.filedscr.missing_id" in error_codes


def test_validate_codebook_xml_custom_yaml_profile(tmp_path):
    custom_yaml = tmp_path / "custom_profile.yaml"
    custom_yaml.write_text(
        """profile:
  id: custom-archive
  name: Custom Archive Profile
  version: "1.0"
rules:
  - id: custom.title_required
    target: codeBook/stdyDscr/citation/titlStmt/titl
    rule: required
    severity: error
    message: "Study title is mandatory in our archive"
""",
        encoding="utf-8",
    )

    cb = ddicodebook.codeBookType.model_validate({"ID": "CB1", "xml:lang": "en"})
    is_valid, report = cb_utils.validate_codebook_xml(cb, profile=custom_yaml)

    assert is_valid is False
    error_codes = {issue["code"] for issue in report["errors"]}
    assert "custom.title_required" in error_codes
    assert report["metadata"]["profile"] == "custom-archive"


def test_validate_codebook_xml_required_recommended_optional_tiers(tmp_path):
    custom_yaml = tmp_path / "tiers_profile.yaml"
    custom_yaml.write_text(
        """profile:
  id: tiers-test
  name: Tiers Test Profile
  version: "1.0"
rules:
  - id: rule.mandatory_titl
    target: codeBook/stdyDscr/citation/titlStmt/titl
    rule: required
    message: "Title is required"

  - id: rule.recommended_id
    target: codeBook/@ID
    rule: recommended
    message: "ID is recommended"

  - id: rule.optional_abstract
    target: codeBook/stdyDscr/stdyInfo/abstract
    rule: optional
    message: "Abstract is optional"
""",
        encoding="utf-8",
    )

    cb = ddicodebook.codeBookType.model_validate({"xml:lang": "en"})
    is_valid, report = cb_utils.validate_codebook_xml(cb, profile=custom_yaml)

    assert is_valid is False
    assert report["valid"] is False

    error_codes = {issue["code"] for issue in report["errors"]}
    warning_codes = {issue["code"] for issue in report["warnings"]}
    info_codes = {issue["code"] for issue in report["infos"]}

    assert "rule.mandatory_titl" in error_codes
    assert "rule.recommended_id" in warning_codes
    assert "rule.optional_abstract" in info_codes


def test_validate_codebook_xml_unexpected_child_is_error():
    xml = '<codeBook ID="TEST_CB" xml:lang="en"><caseQnt>1</caseQnt></codeBook>'

    is_valid, report = cb_utils.validate_codebook_xml(xml)

    assert is_valid is False
    error_codes = {issue["code"] for issue in report["errors"]}
    assert "xml.unexpected_child_element" in error_codes


def test_validate_codebook_xml_invalid_id_ncname_warns_by_default():
    xml = '<codeBook ID="1BAD" xml:lang="en"><fileDscr ID="F1"/></codeBook>'

    is_valid, report = cb_utils.validate_codebook_xml(xml)

    assert is_valid is True
    warning_codes = {issue["code"] for issue in report["warnings"]}
    assert "codebook.id.invalid_ncname" in warning_codes


def test_validate_codebook_xml_invalid_id_ncname_errors_in_strict_mode():
    xml = '<codeBook ID="1BAD" xml:lang="en"><fileDscr ID="F1"/></codeBook>'

    is_valid, report = cb_utils.validate_codebook_xml(xml, strict=True)

    assert is_valid is False
    error_codes = {issue["code"] for issue in report["errors"]}
    assert "codebook.id.invalid_ncname" in error_codes


def test_validation_report_to_markdown():
    cb_path = os.path.join(data_dir(), "codebook/NES1948.xml")
    _, report = cb_utils.validate_codebook_xml(cb_path)

    markdown_report = cb_utils.validation_report_to_markdown(report)

    assert "# DDI-Codebook Validation Report" in markdown_report
    assert "## Metadata" in markdown_report
    assert "## Checked Rules" in markdown_report
    assert "## Errors" in markdown_report


def test_material_reference_type_with_citation_and_text():
    xml = """<?xml version="1.0" encoding="utf-8"?>
<codeBook version="2.6" ID="CB1" xml:lang="en" xmlns="ddi:codebook:2_6">
  <stdyDscr>
    <citation><titlStmt><titl>Test Study</titl></titlStmt></citation>
    <othrStdyMat>
      <relPubl xml:lang="en">Smith, J. (2020). Modern Surveys.
        <citation>
          <titlStmt><titl>Modern Surveys</titl></titlStmt>
          <holdings URI="https://example.com/ms">Example Link</holdings>
        </citation>
      </relPubl>
      <relMat callno="CN-123" label="Appendix A" media="online" type="supplementary">
        Documentation Appendix
        <citation>
          <titlStmt><titl>Technical Documentation</titl></titlStmt>
        </citation>
      </relMat>
      <othRefs>
        Reference text
        <citation>
          <titlStmt><titl>Other Cited Work</titl></titlStmt>
        </citation>
      </othRefs>
    </othrStdyMat>
  </stdyDscr>
</codeBook>"""

    cb = ddicodebook.loadxmlstring(xml)
    assert cb.stdyDscr
    assert cb.stdyDscr[0].othrStdyMat

    mat = cb.stdyDscr[0].othrStdyMat[0]
    assert len(mat.relPubl) == 1
    rp = mat.relPubl[0]
    assert rp.xml_lang == "en"
    assert "Smith, J. (2020). Modern Surveys." in (rp.content or "")
    assert len(rp.citation) == 1
    assert rp.citation[0].titlStmt is not None
    assert rp.citation[0].titlStmt.titl.content == "Modern Surveys"
    assert rp.citation[0].holdings[0].URI == "https://example.com/ms"

    # relMat
    assert len(mat.relMat) == 1
    rm = mat.relMat[0]
    assert rm.callno == "CN-123"
    assert rm.label == "Appendix A"
    assert rm.media == "online"
    assert rm.type == "supplementary"
    assert "Documentation Appendix" in (rm.content or "")
    assert len(rm.citation) == 1
    assert rm.citation[0].titlStmt.titl.content == "Technical Documentation"

    # othRefs
    assert len(mat.othRefs) == 1
    oref = mat.othRefs[0]
    assert isinstance(oref, ddicodebook.othRefsType)
    assert "Reference text" in (oref.content or "")
    assert len(oref.citation) == 1
    assert oref.citation[0].titlStmt.titl.content == "Other Cited Work"

    # Roundtrip serialization: verify citation is not duplicated
    exported_xml = cb.to_xml_string()
    assert exported_xml.count("<citation>") == 4  # 1 study citation + 1 relPubl + 1 relMat + 1 othRefs
    assert exported_xml.count("</citation>") == 4

    reloaded = ddicodebook.loadxmlstring(exported_xml)
    reloaded_mat = reloaded.stdyDscr[0].othrStdyMat[0]
    assert len(reloaded_mat.relPubl[0].citation) == 1
    assert reloaded_mat.relPubl[0].citation[0].titlStmt.titl.content == "Modern Surveys"


def test_fsd2961_loads_and_validates_without_unexpected_child_errors():
    eng_path = os.path.join(data_dir(), "codebook/FSD2961_eng.xml")
    cb = ddicodebook.loadxml(eng_path)
    assert cb.stdyDscr
    assert cb.stdyDscr[0].othrStdyMat

    mat = cb.stdyDscr[0].othrStdyMat[0]
    assert len(mat.relPubl) == 8
    # Every relPubl in FSD2961 has a structured citation
    for rp in mat.relPubl:
        assert len(rp.citation) == 1
        assert rp.citation[0].titlStmt is not None
        assert rp.citation[0].titlStmt.titl is not None
        assert rp.citation[0].titlStmt.titl.content is not None
        assert rp.content is not None

    # Validate XML: should not have unexpected_child_element errors for citation or ExtLink
    _, report = cb_utils.validate_codebook_xml(eng_path)
    error_codes = [e["code"] for e in report["errors"]]
    assert "xml.unexpected_child_element" not in error_codes


def test_usage_type_specific_elements_roundtrip():
    xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_6" version="2.6" ID="CB_USAGE_TEST">
  <docDscr>
    <controlledVocabUsed>
      <codeListID>CL_TIME_METH</codeListID>
      <usage>
        <specificElements refs="ICPSR4328timeMeth" authorizedCodeValue="CrossSection"/>
        <attribute>type</attribute>
      </usage>
    </controlledVocabUsed>
  </docDscr>
</codeBook>"""

    cb = ddicodebook.loadxmlstring(xml_content)
    assert len(cb.docDscr[0].controlledVocabUsed) == 1
    cv = cb.docDscr[0].controlledVocabUsed[0]
    assert len(cv.usage) == 1
    usage = cv.usage[0]

    # Verify specificElements is correctly parsed
    assert usage.specificElements is not None
    assert isinstance(usage.specificElements, ddicodebook.specificElementsType)
    assert usage.specificElements.refs == "ICPSR4328timeMeth"
    assert usage.specificElements.authorizedCodeValue == "CrossSection"

    # Verify attribute is parsed
    assert usage.attribute is not None
    assert usage.attribute.content == "type"

    # Roundtrip serialization
    xml_out = cb.to_xml_string()
    assert "<specificElements" in xml_out
    assert 'refs="ICPSR4328timeMeth"' in xml_out
    assert 'authorizedCodeValue="CrossSection"' in xml_out
    assert "<attribute>type</attribute>" in xml_out

    # Validate against DDI 2.6 XML schema
    is_valid, report = cb_utils.validate_codebook_xml(xml_out, profile="schema")
    assert is_valid is True
    assert report["valid"] is True


def test_usage_type_selector_roundtrip():
    xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_6" version="2.6" ID="CB_USAGE_SEL_TEST">
  <docDscr>
    <controlledVocabUsed>
      <codeListID>CL_TIME_METH</codeListID>
      <usage>
        <selector>/codeBook/stdyDscr/method/dataColl/timeMeth</selector>
      </usage>
    </controlledVocabUsed>
  </docDscr>
</codeBook>"""

    cb = ddicodebook.loadxmlstring(xml_content)
    cv = cb.docDscr[0].controlledVocabUsed[0]
    usage = cv.usage[0]
    assert usage.selector is not None
    assert usage.selector.content == "/codeBook/stdyDscr/method/dataColl/timeMeth"
    assert usage.specificElements is None

    xml_out = cb.to_xml_string()
    assert "<selector>/codeBook/stdyDscr/method/dataColl/timeMeth</selector>" in xml_out


def test_validation_rejects_entity_expansion_cleanly() -> None:
    from dartfx.ddi.ddicodebook.utils import validate_codebook
    from dartfx.ddi.ddilifecycle.validator import validate_lifecycle

    payload = """<?xml version="1.0"?>
<!DOCTYPE lolz [
  <!ENTITY lol "lol">
  <!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">
]>
<codeBook>&lol2;</codeBook>"""

    cb_report = validate_codebook(payload)
    assert not cb_report.summary.valid
    assert any(issue.code == "xml.parse_error" for issue in cb_report.issues)

    lc_report = validate_lifecycle(payload)
    assert not lc_report.summary.valid
    assert any(issue.code == "ddil.xml_parse_error" for issue in lc_report.issues)
