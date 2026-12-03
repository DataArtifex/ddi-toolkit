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
    nationType,
    simpleTextType,
    stdyDscrType,
    stdyInfoType,
    sumDscrType,
    titlStmtType,
)
from dartfx.ddi.ddicodebook.profiler import analyze_ddic_profile
from dartfx.ddi.ddicodebook.profiles import (
    list_builtin_profiles,
    load_profile,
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
    for expected in ("cdif", "cessda", "ddi-lite", "recommended", "schema"):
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
