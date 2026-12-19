"""Tests for DDI-Codebook version-aligned XML namespace and schemaLocation."""

from __future__ import annotations

from dartfx.ddi.ddicodebook.model import codeBookType, loadxmlstring


def test_codebook_25_emits_25_namespace_and_schema_location() -> None:
    xml = (
        '<codeBook xmlns="ddi:codebook:2_5" version="2.5">'
        "<stdyDscr><citation><titlStmt><titl>Study 2.5</titl></titlStmt></citation></stdyDscr>"
        "</codeBook>"
    )
    cb = loadxmlstring(xml)
    out = cb.to_xml_string(pretty=True)

    assert 'xmlns="ddi:codebook:2_5"' in out
    assert 'version="2.5"' in out
    assert "ddi:codebook:2_5 https://ddialliance.org/Specification/DDI-Codebook/2.5/XMLSchema/codebook.xsd" in out
    assert "ddi:codebook:2_6" not in out


def test_codebook_26_and_default_emit_26_namespace_and_schema_location() -> None:
    cb_default = codeBookType()
    out_default = cb_default.to_xml_string(pretty=True)
    assert 'xmlns="ddi:codebook:2_6"' in out_default
    assert 'version="2.6"' in out_default
    assert (
        "ddi:codebook:2_6 https://ddialliance.org/Specification/DDI-Codebook/2.6/XMLSchema/codebook.xsd" in out_default
    )

    cb_26 = codeBookType(version="2.6")
    out_26 = cb_26.to_xml_string(pretty=True)
    assert 'xmlns="ddi:codebook:2_6"' in out_26
    assert 'version="2.6"' in out_26


def test_codebook_to_xml_does_not_clobber_ddi4_default_namespace() -> None:
    from dartfx.ddi.ddicodebook.utils import codebook_to_lifecycle

    cb = codeBookType(version="2.6")
    cb_xml = cb.to_xml_string(pretty=True)
    assert 'xmlns="ddi:codebook:2_6"' in cb_xml

    converter = codebook_to_lifecycle(cb)
    study_unit_xml = converter.to_ddi4().to_xml(xml_declaration=True)
    assert "<StudyUnit" in study_unit_xml
    assert "<ns0:" not in study_unit_xml

    container_xml = converter.to_ddi4_xml()
    assert "<ItemContainer" in container_xml
    assert "<ns0:" not in container_xml
