"""Tests for canonical DDI-Codebook extraction, water-filling allocation, Markdown, and DDI-CDI options."""

from __future__ import annotations

from pathlib import Path

import pytest

from dartfx.ddi.ddicodebook import (
    FileSummary,
    VariableSummary,
    allocate_variables_per_file,
    codebook_to_markdown,
    loadxml,
    loadxmlstring,
)
from dartfx.ddi.ddicodebook.utils import codebook_to_cdif_graph_with_stats

AFG_XML_PATH = Path(__file__).parent / "data" / "codebook" / "AFG_2021_WBCS_v01_M.xml"

MULTI_FILE_DDI_XML = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook version="2.5" ID="SYNTH_MULTI_2025" xml:lang="en" xmlns="ddi:codebook:2_5">
  <stdyDscr>
    <citation>
      <titlStmt>
        <titl>Synthetic Multi-File Survey 2025</titl>
        <subTitl>Household and Individual Modules</subTitl>
        <IDNo agency="doi">10.1234/synth.2025</IDNo>
      </titlStmt>
      <rspStmt>
        <AuthEnty affiliation="National Statistics Office">Survey Division</AuthEnty>
      </rspStmt>
      <prodStmt>
        <producer abbr="NSO">National Statistics Office</producer>
        <fundAg abbr="WB">World Bank</fundAg>
        <grantNo>GR-99</grantNo>
      </prodStmt>
      <distStmt>
        <contact email="data@example.org">Data Helpdesk</contact>
        <distDate date="2025-05-01">2025-05-01</distDate>
      </distStmt>
      <verStmt>
        <version date="2025-06-15">v1.1</version>
      </verStmt>
    </citation>
    <stdyInfo>
      <subject>
        <keyword vocab="ELSST" vocabURI="https://elsst.cessda.eu">demographics</keyword>
        <topcClas>Population</topcClas>
      </subject>
      <abstract>Synthetic survey used to test multi-file DDI extraction.</abstract>
      <sumDscr>
        <collDate date="2025-01-10" event="start"/>
        <collDate date="2025-03-20" event="end"/>
        <nation abbr="KEN">Kenya</nation>
        <geogCover>National</geogCover>
        <geoBndBox>
          <westBL>33.9</westBL>
          <eastBL>41.9</eastBL>
          <southBL>-4.7</southBL>
          <northBL>5.0</northBL>
        </geoBndBox>
        <universe>All households</universe>
      </sumDscr>
    </stdyInfo>
    <dataAccs>
      <useStmt>
        <conditions>Public use microdata.</conditions>
      </useStmt>
    </dataAccs>
  </stdyDscr>
  <fileDscr ID="F1">
    <fileTxt>
      <fileName>household.csv</fileName>
      <fileCont>Household roster</fileCont>
      <dimensns>
        <caseQnty>100</caseQnty>
        <varQnty>2</varQnty>
      </dimensns>
      <fileType>text/csv</fileType>
    </fileTxt>
  </fileDscr>
  <fileDscr ID="F2">
    <fileTxt>
      <fileName>individual.csv</fileName>
      <fileCont>Individual respondents</fileCont>
      <dimensns>
        <caseQnty>400</caseQnty>
        <varQnty>4</varQnty>
      </dimensns>
      <fileType>text/csv</fileType>
    </fileTxt>
  </fileDscr>
  <dataDscr>
    <var ID="V1" name="hh_id" files="F1" intrvl="discrete" dcml="0">
      <labl>Household ID</labl>
      <sumStat type="vald">100</sumStat>
      <sumStat type="invd"/>
      <varFormat type="numeric"/>
    </var>
    <var ID="V2" name="region" files="F1" intrvl="discrete">
      <labl>Region</labl>
      <qstn><qstnLit>Which region?</qstnLit></qstn>
      <catgry><catValu>1</catValu><labl>North</labl><catStat type="freq">40</catStat></catgry>
      <catgry><catValu>2</catValu><labl>South</labl><catStat type="freq">60</catStat></catgry>
      <varFormat type="numeric"/>
    </var>
    <var ID="V3" name="person_id" files="F2" intrvl="discrete" dcml="0">
      <labl>Person ID</labl>
      <varFormat type="numeric"/>
    </var>
    <var ID="V4" name="age" files="F2" intrvl="contin" dcml="0">
      <labl>Age in years</labl>
      <sumStat type="min">0</sumStat>
      <sumStat type="max">99</sumStat>
      <varFormat type="numeric"/>
    </var>
    <var ID="V5" name="sex" files="F2" intrvl="discrete">
      <labl>Sex</labl>
      <catgry><catValu>1</catValu><labl>Female</labl></catgry>
      <catgry><catValu>2</catValu><labl>Male</labl></catgry>
      <varFormat type="numeric"/>
    </var>
    <var ID="V6" name="weight" files="F2" wgt="wgt" intrvl="contin" dcml="2">
      <labl>Sample weight</labl>
      <varFormat type="numeric"/>
    </var>
  </dataDscr>
</codeBook>
"""


def test_extract_afg_ddi_122() -> None:
    cb = loadxml(str(AFG_XML_PATH))
    meta = cb.extract_metadata()
    assert meta.id == "AFG_2021_WBCS_v01_M"
    assert meta.title == "World Bank Group Country Survey 2021"
    assert meta.language == "en"
    assert len(meta.files) == 1
    assert meta.files[0].id == "F1"
    assert len(meta.variables) == 418
    assert meta.nations[0].name == "Afghanistan"
    assert meta.temporal_coverage[0].to_iso_interval() == "2020-12/2021-02"


def test_extract_and_search_variables_multifile() -> None:
    cb = loadxmlstring(MULTI_FILE_DDI_XML)
    assert cb.get_id() == "SYNTH_MULTI_2025"
    assert len(cb.search_variables(file_id="F1")) == 2
    assert len(cb.search_variables(file_id="F2")) == 4
    assert len(cb.search_variables(has_catgry=True)) == 2
    assert len(cb.search_variables(has_qstn=True)) == 1
    assert len(cb.search_variables(name="age")) == 1

    meta = cb.extract_metadata()
    assert meta.doi == "10.1234/synth.2025"
    assert meta.date_modified == "2025-06-15"
    assert meta.date_published == "2025-05-01"
    assert meta.geo_bounding_boxes[0].west == 33.9
    assert meta.temporal_coverage[0].to_iso_interval() == "2025-01-10/2025-03-20"
    assert meta.variables[0].summary_stats == {"vald": 100}  # empty invd ignored
    assert meta.variables[1].question_text == "Which region?"
    assert meta.variables[5].is_weight is True
    assert meta.variables[5].data_type == "decimal"


def test_water_filling_allocation() -> None:
    files = [
        FileSummary(id="F1"),
        FileSummary(id="F2"),
        FileSummary(id="F3"),
        FileSummary(id="F4"),
    ]
    variables = (
        [VariableSummary(id=f"a{i}", name=f"a{i}", file_ids=["F1"]) for i in range(10)]
        + [VariableSummary(id=f"b{i}", name=f"b{i}", file_ids=["F2"]) for i in range(30)]
        + [VariableSummary(id=f"c{i}", name=f"c{i}", file_ids=["F3"]) for i in range(120)]
        + [VariableSummary(id=f"d{i}", name=f"d{i}", file_ids=["F4"]) for i in range(200)]
    )

    f_out, v_out, stats = allocate_variables_per_file(files, variables, max_variables=200)
    assert len(f_out) == 4
    assert len(v_out) == 200
    assert stats["truncated"] is True
    assert stats["per_file"] == {
        "F1": (10, 10),
        "F2": (30, 30),
        "F3": (80, 120),
        "F4": (80, 200),
    }


def test_water_filling_unknown_file_raises() -> None:
    files = [FileSummary(id="F1")]
    variables = [VariableSummary(id="v1", name="v1", file_ids=["F1"])]
    with pytest.raises(ValueError, match="not found"):
        allocate_variables_per_file(files, variables, selected_files=["NOPE"])


def test_codebook_to_cdif_graph_with_files_and_limit() -> None:
    cb = loadxmlstring(MULTI_FILE_DDI_XML)
    graph, stats = codebook_to_cdif_graph_with_stats(cb, files=["F1"], max_variables=10, use_skos=True)
    assert len(graph) > 0
    assert stats["included_variables"] == 2
    assert stats["truncated"] is False

    graph_lim, stats_lim = codebook_to_cdif_graph_with_stats(cb, max_variables=3, use_skos=True)
    assert len(graph_lim) > 0
    assert stats_lim["truncated"] is True
    assert stats_lim["included_variables"] == 3
    assert stats_lim["per_file"] == {"F1": (2, 2), "F2": (1, 4)}


def test_codebook_to_markdown() -> None:
    cb = loadxmlstring(MULTI_FILE_DDI_XML)
    md = codebook_to_markdown(cb)
    assert "# Synthetic Multi-File Survey 2025: Household and Individual Modules" in md
    assert "## Data Files" in md
    assert "household.csv" in md
    assert "## Variables" in md
    assert "`hh_id`" in md

    md_vars_only = codebook_to_markdown(cb, sections=["variables"])
    assert "## Variables" in md_vars_only
    assert "## Coverage" not in md_vars_only


def test_concept_vocab_uri_attribute_parses() -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_5" version="2.5">
  <stdyDscr><citation><titlStmt><titl>VocabURI Test</titl></titlStmt></citation></stdyDscr>
  <dataDscr>
    <var ID="V1" name="sex">
      <concept vocab="ELSST" vocabURI="https://vocab.example.org/sex">Sex</concept>
    </var>
  </dataDscr>
</codeBook>"""
    cb = loadxmlstring(xml)
    assert cb.dataDscr
    var = cb.dataDscr[0].var[0]
    assert var.concept
    assert var.concept[0].vocab == "ELSST"
    assert var.concept[0].vocabUri == "https://vocab.example.org/sex"
