# SPDX-FileCopyrightText: 2026 Data Artifex
# SPDX-License-Identifier: MIT

from pathlib import Path

from typer.testing import CliRunner

from dartfx.ddi.cli import app
from dartfx.ddi.ddicodebook.model import (
    IDNoType,
    abstractType,
    citationType,
    codeBookType,
    collDateType,
    conceptualTextType,
    dataCollType,
    dataDscrType,
    dataKindType,
    methodType,
    nationType,
    simpleTextType,
    stdyDscrType,
    stdyInfoType,
    sumDscrType,
    titlStmtType,
    varGrpType,
    varType,
)
from dartfx.ddi.ddicodebook.profiler import analyze_ddic_profile
from dartfx.ddi.ddicodebook.profiles import (
    ProfileDefinition,
    ValidationProfile,
    generate_builtin_profile_docs,
    list_builtin_profiles,
    load_profile,
    profile_to_html,
    profile_to_markdown,
    run_profile_rules,
)
from dartfx.ddi.ddicodebook.utils import validate_codebook_xml

runner = CliRunner()


def data_dir() -> Path:
    return Path(__file__).parent / "data" / "codebook"


def test_list_builtin_profiles_dynamic_discovery():
    profiles = list_builtin_profiles()
    assert isinstance(profiles, list)
    assert profiles == sorted(profiles)
    for expected in ("cdif", "cessda", "ddi-lite", "recommended", "schema", "wb-ihsn"):
        assert expected in profiles


def test_load_profile_builtin_and_local_path(tmp_path):
    ddi_lite = load_profile("ddi-lite")
    assert ddi_lite.profile.id == "ddi-lite"
    assert ddi_lite.allowed_elements is not None

    cessda = load_profile("cessda")
    assert cessda.profile.id == "cessda"
    assert len(cessda.rules) > 10

    custom_yaml = tmp_path / "custom_local.yaml"
    custom_yaml.write_text(
        """
profile:
  id: custom-local
  name: Custom Local Profile
rules:
  - id: custom.id
    target: codeBook/@ID
    rule: required
    message: "Missing @ID"
""",
        encoding="utf-8",
    )
    loaded_custom = load_profile(str(custom_yaml))
    assert loaded_custom.profile.id == "custom-local"
    assert len(loaded_custom.rules) == 1


def test_ddi_lite_profile_and_outside_subset_info_notices():
    fsd_eng = data_dir() / "FSD2961_eng.xml"
    valid, report = validate_codebook_xml(fsd_eng, profile="ddi-lite")
    assert valid is True
    assert report["metadata"]["profile"] == "ddi-lite"

    info_codes = [item["code"] for item in report["infos"]]
    assert any(code.startswith("ddi-lite.outside_subset.") for code in info_codes)
    # Elements in FSD2961_eng outside DDI Lite (e.g., docDscr/citation/biblCit or othrStdyMat)
    assert "ddi-lite.outside_subset.biblCit" in info_codes

    # QA scoring should be normalized (not collapsed to 0.0 on rich archival files)
    fsd_fin_prof = analyze_ddic_profile(data_dir() / "FSD2961_fin.xml", profile="ddi-lite")
    assert fsd_fin_prof.quality.overall_score > 60.0
    assert fsd_fin_prof.quality.grade in ("A", "B", "C")


def test_cessda_profile_language_and_empty_context_handling():
    # FSD2961_eng has English title & abstract and 0 variables:
    # - cessda.stdydscr.abstract.english should PASS
    # - cessda.var.labl_coverage (min_coverage) should NOT spuriously fire on 0 variables
    valid_eng, rep_eng = validate_codebook_xml(data_dir() / "FSD2961_eng.xml", profile="cessda")
    assert valid_eng is False  # Missing docDscr/prodDate, serName/@abbr, dataDscr/var
    eng_err_codes = {item["code"] for item in rep_eng["errors"]}
    eng_warn_codes = {item["code"] for item in rep_eng["warnings"]}
    assert "cessda.stdydscr.abstract.english" not in eng_err_codes
    assert "cessda.stdydscr.titl.english" not in eng_warn_codes
    assert "cessda.var.labl_coverage" not in eng_err_codes

    # FSD2961_fin has Finnish abstract only:
    # - cessda.stdydscr.abstract.english should FAIL
    _, rep_fin = validate_codebook_xml(data_dir() / "FSD2961_fin.xml", profile="cessda")
    fin_err_codes = {item["code"] for item in rep_fin["errors"]}
    assert "cessda.stdydscr.abstract.english" in fin_err_codes

    # Normalized QA score on rich archival file should remain meaningful
    fin_prof = analyze_ddic_profile(data_dir() / "FSD2961_fin.xml", profile="cessda")
    assert fin_prof.quality.overall_score > 50.0


def test_cessda_iso_patterns():
    cb = codeBookType(
        stdyDscr=[
            stdyDscrType(
                citation=[
                    citationType(
                        titlStmt=titlStmtType(
                            titl=simpleTextType(content="Test Study", xml_lang="en"),
                            IDNo=[IDNoType(content="123", agency="TEST")],
                        )
                    )
                ],
                stdyInfo=[
                    stdyInfoType(
                        abstract=[abstractType(content="English abstract", xml_lang="en")],
                        sumDscr=[
                            sumDscrType(
                                collDate=[collDateType(event="invalid_event", date="not-a-date")],
                                nation=[nationType(content="Finland", abbr="finland")],
                            )
                        ],
                    )
                ],
            )
        ]
    )
    cessda = load_profile("cessda")
    errs, _, _, _ = run_profile_rules(cb, cessda)
    err_codes = {e["code"] for e in errs}
    assert "cessda.stdydscr.colldate.event" in err_codes
    assert "cessda.stdydscr.colldate.date_iso" in err_codes
    assert "cessda.stdydscr.nation.abbr_iso3166" in err_codes


def test_cli_ddic_validate_and_profile_new_profiles(tmp_path):
    xml_path = data_dir() / "FSD2961_eng.xml"

    res_lite = runner.invoke(app, ["ddic-validate", str(xml_path), "--profile", "ddi-lite", "-f", "json"])
    assert res_lite.exit_code == 0
    assert '"profile": "ddi-lite"' in res_lite.stdout

    res_cessda = runner.invoke(app, ["ddic-validate", str(xml_path), "--profile", "cessda", "-f", "json"])
    assert res_cessda.exit_code == 1  # expected errors on FSD2961_eng (no variables, etc.)
    assert '"profile": "cessda"' in res_cessda.stdout

    out_md = tmp_path / "cessda.profile.md"
    res_prof = runner.invoke(app, ["ddic-profile", str(xml_path), "--profile", "cessda", "-o", str(out_md)])
    assert res_prof.exit_code == 0
    assert out_md.exists()
    assert "CESSDA DDI-Codebook Recommendations" in out_md.read_text(encoding="utf-8")


def test_enum_and_self_target_pattern_rules():
    profile = ProfileDefinition.model_validate(
        {
            "profile": {"id": "test-enum", "name": "Test Enum Profile"},
            "rules": [
                {
                    "id": "test.idno.nospace",
                    "context": "codeBook/stdyDscr/citation/titlStmt/IDNo",
                    "target": ".",
                    "rule": "pattern",
                    "pattern": r"^\S+$",
                    "severity": "warning",
                    "message": "IDNo must not contain spaces",
                },
                {
                    "id": "test.event.cs",
                    "context": "codeBook/stdyDscr/stdyInfo/sumDscr/collDate",
                    "target": "@event",
                    "rule": "enum",
                    "values": ["start", "end", "single"],
                    "case_sensitive": True,
                    "severity": "warning",
                    "message": "Invalid event",
                },
                {
                    "id": "test.datakind.ci",
                    "context": "codeBook/stdyDscr/stdyInfo/sumDscr/dataKind",
                    "target": ".",
                    "rule": "enum",
                    "values": ["ssd", "cen"],
                    "case_sensitive": False,
                    "severity": "warning",
                    "message": "Invalid dataKind",
                },
            ],
        }
    )

    cb_bad = codeBookType(
        stdyDscr=[
            stdyDscrType(
                citation=[
                    citationType(
                        titlStmt=titlStmtType(
                            titl=simpleTextType(content="Test"),
                            IDNo=[IDNoType(content="BAD ID")],
                        )
                    )
                ],
                stdyInfo=[
                    stdyInfoType(
                        sumDscr=[
                            sumDscrType(
                                collDate=[collDateType(event="START")],
                                dataKind=[dataKindType(content="unknown")],
                            )
                        ]
                    )
                ],
            )
        ]
    )
    errs, warns, _, _ = run_profile_rules(cb_bad, profile)
    assert errs == []
    warn_codes = {w["code"] for w in warns}
    assert warn_codes == {"test.idno.nospace", "test.event.cs", "test.datakind.ci"}

    cb_good = codeBookType(
        stdyDscr=[
            stdyDscrType(
                citation=[
                    citationType(
                        titlStmt=titlStmtType(
                            titl=simpleTextType(content="Test"),
                            IDNo=[IDNoType(content="OK_ID_01")],
                        )
                    )
                ],
                stdyInfo=[
                    stdyInfoType(
                        sumDscr=[
                            sumDscrType(
                                collDate=[collDateType(event="start"), collDateType()],
                                dataKind=[dataKindType(content="SSD")],
                            )
                        ]
                    )
                ],
            )
        ]
    )
    errs_ok, warns_ok, _, _ = run_profile_rules(cb_good, profile)
    assert errs_ok == []
    assert warns_ok == []


def test_wb_ihsn_profile_validation_and_cli(tmp_path):
    prof_by_str = load_profile("wb-ihsn")
    prof_by_enum = load_profile(ValidationProfile.WB_IHSN.value)
    assert prof_by_str.profile.id == "wb-ihsn"
    assert prof_by_enum.profile.id == "wb-ihsn"
    assert prof_by_str.profile.target_standard == "DDI-C 2.5 / 2.6"

    cb = codeBookType(
        stdyDscr=[
            stdyDscrType(
                citation=[
                    citationType(
                        titlStmt=titlStmtType(
                            titl=simpleTextType(content=""),
                            IDNo=[IDNoType(content="BAD ID")],
                        )
                    )
                ],
                stdyInfo=[
                    stdyInfoType(
                        sumDscr=[
                            sumDscrType(
                                collDate=[collDateType(date="2020/01/01", event="bogus")],
                                dataKind=[dataKindType(content="invalid_kind")],
                            )
                        ]
                    )
                ],
                method=[
                    methodType(
                        dataColl=[
                            dataCollType(
                                collMode=[conceptualTextType(content="carrier_pigeon")],
                            )
                        ]
                    )
                ],
            )
        ],
        dataDscr=[
            dataDscrType(
                varGrp=[varGrpType(id="VG1", type="invalid_group")],
                var=[varType(id="V1", files="F1")],
            )
        ],
    )

    errs, warns, _, _ = run_profile_rules(cb, prof_by_str)
    err_codes = {e["code"] for e in errs}
    warn_codes = {w["code"] for w in warns}

    # Required errors
    assert "wb_ihsn.stdydscr.titl" in err_codes
    assert "wb_ihsn.var.name" in err_codes
    assert "wb_ihsn.var.labl" in err_codes

    # Recommended warnings
    assert "wb_ihsn.docdscr.present" in warn_codes
    assert "wb_ihsn.stdydscr.abstract" in warn_codes
    assert "wb_ihsn.stdydscr.nation" in warn_codes

    # Formalized regex & enum warnings
    assert "wb_ihsn.stdydscr.idno.no_whitespace" in warn_codes
    assert "wb_ihsn.stdydscr.colldate.iso8601" in warn_codes
    assert "wb_ihsn.stdydscr.colldate.event" in warn_codes
    assert "wb_ihsn.stdydscr.datakind.vocab" in warn_codes
    assert "wb_ihsn.stdydscr.collmode.vocab" in warn_codes
    assert "wb_ihsn.vargrp.type.vocab" in warn_codes

    # CLI smoke test
    xml_path = data_dir() / "FSD2961_eng.xml"
    res_val = runner.invoke(app, ["ddic-validate", str(xml_path), "--profile", "wb-ihsn", "-f", "json"])
    assert '"profile": "wb-ihsn"' in res_val.stdout

    out_md = tmp_path / "wb_ihsn.profile.md"
    res_prof = runner.invoke(app, ["ddic-profile", str(xml_path), "--profile", "wb-ihsn", "-o", str(out_md)])
    assert res_prof.exit_code == 0
    assert out_md.exists()
    assert "World Bank / IHSN DDI-Codebook Profile" in out_md.read_text(encoding="utf-8")


def test_profile_to_markdown_and_html():
    wb = load_profile("wb-ihsn")
    md_wb = profile_to_markdown(wb)
    assert md_wb == wb.to_markdown()
    assert "# World Bank / IHSN DDI-Codebook Profile" in md_wb
    assert "wb_ihsn.stdydscr.titl" in md_wb
    assert "## Controlled Vocabularies" in md_wb
    assert "<details>" in md_wb

    html_wb = profile_to_html(wb)
    assert html_wb == wb.to_html()
    assert "<!DOCTYPE html>" in html_wb
    assert "wb_ihsn.stdydscr.datakind.vocab" in html_wb
    assert "badge-warning" in html_wb
    assert "badge-error" in html_wb

    lite = load_profile("ddi-lite")
    assert "Allowed Element Subset" in lite.to_markdown()
    assert "Allowed Element Subset" in lite.to_html()

    schema = load_profile("schema")
    assert "no additional rules" in schema.to_markdown()
    assert "no additional rules" in schema.to_html()


def test_generate_builtin_profile_docs(tmp_path):
    written = generate_builtin_profile_docs(tmp_path)
    names = {p.name for p in written}
    assert "index.md" in names
    for prof_id in list_builtin_profiles():
        assert f"{prof_id}.md" in names
        assert (tmp_path / f"{prof_id}.md").exists()
    index_text = (tmp_path / "index.md").read_text(encoding="utf-8")
    assert "```{toctree}" in index_text
    assert "wb-ihsn" in index_text


def test_cli_ddic_profile_info(tmp_path):
    res_list = runner.invoke(app, ["ddic-profile-info", "--list"])
    assert res_list.exit_code == 0
    assert "wb-ihsn" in res_list.stdout
    assert "cessda" in res_list.stdout

    res_md = runner.invoke(app, ["ddic-profile-info", "wb-ihsn"])
    assert res_md.exit_code == 0
    assert "# World Bank / IHSN DDI-Codebook Profile" in res_md.stdout

    out_html = tmp_path / "ddi-lite.html"
    res_html = runner.invoke(app, ["ddic-profile-info", "ddi-lite", "--format", "html", "-o", str(out_html)])
    assert res_html.exit_code == 0
    assert out_html.exists()
    assert "<!DOCTYPE html>" in out_html.read_text(encoding="utf-8")

    res_json = runner.invoke(app, ["ddic-profile-info", "schema", "--format", "json"])
    assert res_json.exit_code == 0
    assert '"id": "schema"' in res_json.stdout
