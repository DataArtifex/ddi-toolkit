import logging
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from dartfx.ddi.basex.cli import basex_cli
from dartfx.ddi.ddicodebook.profiles import list_builtin_profiles
from dartfx.ddi.harmonizer.cli import harmonizer_cli
from dartfx.utils import xml as ET

_BUILTIN_PROFILES_LIST = ", ".join(f"'{p}'" for p in list_builtin_profiles())

app = typer.Typer(
    name="dartfx-ddi",
    help="DDI Toolkit: Utilities for DDI-Codebook, DDI-Lifecycle, DDI-CDI metadata, and BaseX.",
    add_completion=False,
    no_args_is_help=True,
    context_settings={"help_option_names": ["-h", "--help"]},
)
app.add_typer(basex_cli, name="basex")
app.add_typer(harmonizer_cli, name="harmonizer")


class LogLevel(StrEnum):
    debug = "DEBUG"
    info = "INFO"
    warning = "WARNING"
    error = "ERROR"
    critical = "CRITICAL"


class LifecycleOutputFormat(StrEnum):
    ddi4_json = "ddi4-json"
    ddi4_jsonl = "ddi4-jsonl"
    ddi4_xml = "ddi4-xml"
    ddi33_xml = "ddi33-xml"
    ddi33_fragments = "ddi33-fragments"

    @property
    def extension(self) -> str:
        mapping = {
            LifecycleOutputFormat.ddi4_json: ".ddi40.json",
            LifecycleOutputFormat.ddi4_jsonl: ".ddi40.jsonl",
            LifecycleOutputFormat.ddi4_xml: ".ddi40.xml",
            LifecycleOutputFormat.ddi33_xml: ".ddi33.xml",
            LifecycleOutputFormat.ddi33_fragments: ".fragments.xml",
        }
        return mapping[self]


class OutputFormat(StrEnum):
    turtle = "turtle"
    xml = "xml"
    jsonld = "json-ld"
    nt = "nt"

    @property
    def extension(self) -> str:
        """Returns the common file extension for the format."""
        mapping = {
            OutputFormat.turtle: ".ttl",
            OutputFormat.xml: ".xml",
            OutputFormat.jsonld: ".jsonld",
            OutputFormat.nt: ".nt",
        }
        return mapping[self]


class ValidationReportFormat(StrEnum):
    json = "json"
    md = "md"


class StreamOutputFormat(StrEnum):
    json = "json"
    jsonl = "jsonl"
    xml = "xml"


class JsonStyle(StrEnum):
    ddi40 = "ddi40"
    substitutions = "substitutions"


class ProfileOutputFormat(StrEnum):
    md = "md"
    json = "json"
    mermaid = "mermaid"
    html = "html"
    dot = "dot"
    ttl = "ttl"


def setup_logging(level: LogLevel):
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.value))
    for h in root.handlers[:]:
        root.removeHandler(h)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s: %(message)s"))
    root.addHandler(handler)


@app.command(no_args_is_help=True)
def ddic2cdi(
    ddifile: Annotated[Path, typer.Argument(help="DDI Codebook 2.6 XML file", exists=True, dir_okay=False)],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output file path (defaults to <ddifile>.<ext> if not specified)"),
    ] = None,
    output_format: Annotated[OutputFormat, typer.Option("--format", help="Output format")] = OutputFormat.turtle,
    use_skos: Annotated[
        bool, typer.Option("--use-skos/--use-codelists", help="Use SKOS or DDI-CDI CodeLists for categories and codes")
    ] = True,
    base_uri: Annotated[str | None, typer.Option("--base-uri", "-b", help="Base URI for generated resources")] = None,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Converts DDI-Codebook 2.6 XML file to DDI-CDI RDF graph.
    """
    setup_logging(loglevel)
    from dartfx.ddi import ddicodebook as codebook
    from dartfx.ddi.ddicodebook import utils as cb_utils

    logging.info(f"Converting {ddifile} to CDI")
    cb = codebook.loadxml(str(ddifile))
    graph = cb_utils.codebook_to_cdif_graph(cb, base_uri=base_uri, use_skos=use_skos)
    serialized = graph.serialize(format=output_format.value)

    if output is None:
        output = ddifile.with_suffix(f".cdi{output_format.extension}")

    logging.info(f"Writing output to {output}")
    output.write_text(serialized, encoding="utf-8")


@app.command(name="ddic2l", no_args_is_help=True)
def ddic2l(
    ddifile: Annotated[Path, typer.Argument(help="DDI Codebook 2.6 XML file", exists=True, dir_okay=False)],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output file path (defaults to <ddifile>.<ext> if not specified)"),
    ] = None,
    output_format: Annotated[
        LifecycleOutputFormat,
        typer.Option("--format", "-f", help="Target output format: ddi4-json, ddi4-xml, ddi33-xml, ddi33-fragments"),
    ] = LifecycleOutputFormat.ddi4_json,
    agency: Annotated[str | None, typer.Option("--agency", "-a", help="DDI Agency identifier")] = None,
    version: Annotated[
        str | None, typer.Option("--version", "-v", help="Resource version identifier (default: 1.0.0)")
    ] = None,
    identifier: Annotated[
        str | None, typer.Option("--identifier", "-i", help="Explicit study/codebook identifier override")
    ] = None,
    id_strategy: Annotated[
        str,
        typer.Option(
            "--id-strategy",
            help="ID generation strategy: hierarchical, prefix, original, uuid, sequential, content_hash",
        ),
    ] = "hierarchical",
    harmonize_codes: Annotated[
        bool,
        typer.Option(
            "--harmonize-codes/--no-harmonize-codes",
            help="Aggregate and reuse identical codelists and categories across variables",
        ),
    ] = True,
    harmonize_questions: Annotated[
        bool,
        typer.Option(
            "--harmonize-questions/--no-harmonize-questions",
            help="Aggregate and reuse identical questions across variables using Merkle fingerprints",
        ),
    ] = True,
    category_scheme_mode: Annotated[
        str,
        typer.Option(
            "--category-scheme-mode",
            help="CategoryScheme grouping when deduplicating: 'single' or 'per-codelist'",
        ),
    ] = "single",
    urn_only: Annotated[
        bool,
        typer.Option(
            "--urn-only/--no-urn-only",
            help="Omit agency/id/version sequence elements when URN is present in DDI 3.3 XML",
        ),
    ] = False,
    pretty: Annotated[bool, typer.Option("--pretty/--no-pretty", "-p/-np", help="Pretty-print output")] = True,
    stats: Annotated[
        bool, typer.Option("--stats/--no-stats", "-s/-ns", help="Display conversion summary statistics")
    ] = True,
    strict: Annotated[
        bool, typer.Option("--strict/--no-strict", help="Halt on validation or agency resolution warnings")
    ] = False,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Converts DDI-Codebook 2.5/2.6 XML file to DDI-Lifecycle (DDI 4.0 RC1 JSON/XML or DDI 3.3 XML).
    """
    setup_logging(loglevel)
    from dartfx.ddi import ddicodebook as codebook
    from dartfx.ddi.ddicodebook import utils as cb_utils

    logging.info(f"Converting {ddifile} to DDI-Lifecycle ({output_format.value})")
    cb = codebook.loadxml(str(ddifile))
    converter = cb_utils.codebook_to_lifecycle(
        cb,
        agency=agency,
        version=version,
        identifier=identifier,
        id_strategy=id_strategy,
        harmonize_codes=harmonize_codes,
        harmonize_questions=harmonize_questions,
        category_scheme_mode=category_scheme_mode,
        strict=strict,
    )

    if output_format == LifecycleOutputFormat.ddi4_json:
        serialized = converter.to_ddi4_json(indent=2 if pretty else 0)
    elif output_format == LifecycleOutputFormat.ddi4_jsonl:
        serialized = converter.to_ddi4_jsonl()
    elif output_format == LifecycleOutputFormat.ddi4_xml:
        from dartfx.ddi.ddilifecycle import model_4_0_rc1 as m4

        ET.register_namespace("", m4.TARGET_NAMESPACE)
        ET.register_namespace(m4.XSI_PREFIX, m4.XSI_NAMESPACE)
        study_unit = converter.to_ddi4()
        serialized = study_unit.to_xml(xml_declaration=True)
    elif output_format == LifecycleOutputFormat.ddi33_xml:
        serialized = converter.to_ddi33_xml(pretty=pretty, urn_only=urn_only)
    elif output_format == LifecycleOutputFormat.ddi33_fragments:
        frags = converter.to_ddi33_fragments(pretty=pretty, urn_only=urn_only)
        serialized = "\n".join(frags)
    else:
        raise typer.BadParameter(f"Unsupported format: {output_format}")

    if output is None:
        output = ddifile.with_suffix(output_format.extension)

    logging.info(f"Writing output to {output}")
    output.write_text(serialized, encoding="utf-8")

    stats_file: Path | None = None
    if output_format in (LifecycleOutputFormat.ddi4_json, LifecycleOutputFormat.ddi4_jsonl):
        summary_peek = converter.get_summary()
        if summary_peek.get("variable_statistics_count", 0) > 0:
            stats_name = output.name.replace(".ddi40.jsonl", ".stats.ddi40.json").replace(
                ".ddi40.json", ".stats.ddi40.json"
            )
            stats_file = output.with_name(stats_name)
            if stats_file == output:
                stats_file = output.with_suffix(".stats.ddi40.json")
            logging.info(f"Writing empirical statistics to {stats_file}")
            stats_content = converter.to_ddi4_stats_json(indent=2 if pretty else 0)
            stats_file.write_text(stats_content, encoding="utf-8")

    if stats:
        summary = converter.get_summary()
        typer.echo("\nConversion Summary:")
        typer.echo(f"  Agency: {summary['agency']}")
        typer.echo(f"  Version: {summary['version']}")
        typer.echo(f"  Study Title: {summary['title']}")
        typer.echo(f"  Variables: {summary['variable_count']}")

        cl_str = f"{summary['codelist_count']}"
        if summary.get("codelist_duplicates_removed", 0) > 0:
            cl_rem = summary["codelist_duplicates_removed"]
            cl_pct = summary["codelist_reduction_pct"]
            cl_str += f" ({cl_rem} duplicates removed, {cl_pct:.1f}% reduction)"
        typer.echo(f"  CodeLists: {cl_str}")

        cat_str = f"{summary['category_count']}"
        if summary.get("category_duplicates_removed", 0) > 0:
            cat_rem = summary["category_duplicates_removed"]
            cat_pct = summary["category_reduction_pct"]
            cat_str += f" ({cat_rem} duplicates removed, {cat_pct:.1f}% reduction)"
        typer.echo(f"  Categories: {cat_str}")

        q_str = f"{summary['question_count']}"
        if summary.get("question_duplicates_removed", 0) > 0:
            q_rem = summary["question_duplicates_removed"]
            q_pct = summary["question_reduction_pct"]
            q_str += f" ({q_rem} duplicates removed, {q_pct:.1f}% reduction)"
        typer.echo(f"  Questions: {q_str}")
        typer.echo(f"  Variable Groups: {summary['variable_group_count']}")
        typer.echo(f"  Physical Instances: {summary['physical_instance_count']}")
        if summary.get("variable_statistics_count", 0) > 0:
            vs_cnt = summary["variable_statistics_count"]
            f_cnt = summary.get("total_frequencies_count", 0)
            s_cnt = summary.get("total_summary_statistics_count", 0)
            typer.echo(f"  Variable Statistics: {vs_cnt} ({f_cnt} frequencies, {s_cnt} summary stats)")
            if stats_file:
                typer.echo(f"  Statistics File: {stats_file}")


@app.command(name="ddic-dump", no_args_is_help=True)
def ddic_dump(
    ddifile: Annotated[Path, typer.Argument(help="DDI Codebook 2.6 XML file", exists=True, dir_okay=False)],
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Dumps the content of a DDI-Codebook to the console.
    """
    setup_logging(loglevel)
    from dartfx.ddi import ddicodebook as codebook

    cb = codebook.loadxml(str(ddifile))
    cb.dump()


@app.command(name="ddic-dd", no_args_is_help=True)
def ddic_dd(
    ddifile: Annotated[Path, typer.Argument(help="DDI Codebook 2.6 XML file", exists=True, dir_okay=False)],
    name: Annotated[str | None, typer.Option(help="Match variable name regex")] = None,
    label: Annotated[str | None, typer.Option(help="Match variable label regex")] = None,
    file: Annotated[str | None, typer.Option(help="Filter data dictionary by file ID")] = None,
    categories: Annotated[bool, typer.Option(help="Include categories and values")] = False,
    questions: Annotated[bool, typer.Option(help="Include questions")] = False,
    _stats: Annotated[
        bool, typer.Option("--stats", help="Include descriptive statistics")
    ] = False,  # Reserved for future use
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Dumps the data dictionary from a DDI-Codebook.
    """

    setup_logging(loglevel)
    from dartfx.ddi import ddicodebook as codebook

    cb = codebook.loadxml(str(ddifile))
    # Note: cb.get_data_dictionary signature doesn't take 'stats' yet in model.py,
    # but the previous argparse CLI had it, so we keep the option for future implementation.
    dd = cb.get_data_dictionary(
        file_id=file,
        name_regex=name,
        label_regex=label,
        categories=categories,
        questions=questions,
    )
    print(dd)


@app.command(no_args_is_help=True)
def ddic2sql(
    _ddifile: Annotated[Path, typer.Argument(help="DDI Codebook 2.6 XML file", exists=True, dir_okay=False)],
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Converts DDI-Codebook 2.6 XML file to SQL (Not implemented).
    """
    setup_logging(loglevel)
    logging.error("ddic2sql not implemented")


@app.command(name="ddic-validate", no_args_is_help=True)
def ddic_validate(
    ddifile: Annotated[Path, typer.Argument(help="DDI Codebook 2.6 XML file", exists=True, dir_okay=False)],
    report_format: Annotated[
        ValidationReportFormat,
        typer.Option("--report-format", "-f", help="Validation report format"),
    ] = ValidationReportFormat.md,
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            "-p",
            help=(
                f"Validation profile ({_BUILTIN_PROFILES_LIST}, default: 'recommended'), "
                "or path to a custom YAML profile file"
            ),
        ),
    ] = "recommended",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write validation report to file (default: stdout)"),
    ] = None,
    strict: Annotated[
        bool,
        typer.Option(
            "--strict/--no-strict",
            help="Treat schema-structure warnings (including invalid xs:ID/NCName values) as validation errors",
        ),
    ] = False,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Validates a DDI-Codebook XML file and emits a JSON or Markdown report.
    """
    setup_logging(loglevel)
    from dartfx.ddi.ddicodebook import utils as cb_utils

    report = cb_utils.validate_codebook(ddifile, strict=strict, profile=profile)

    if report_format == ValidationReportFormat.md:
        rendered = report.to_markdown()
    else:
        rendered = report.to_json(indent=2)

    if output is None:
        typer.echo(rendered)
    else:
        output.write_text(rendered, encoding="utf-8")
        logging.info(f"Validation report written to {output}")

    if not report.summary.valid or (report.summary.profile_conforms is False):
        raise typer.Exit(code=1)


@app.command(name="ddic-profile-info")
def ddic_profile_info(
    profile: Annotated[
        str | None,
        typer.Argument(help=f"Built-in profile name ({_BUILTIN_PROFILES_LIST}) or path to a custom YAML profile"),
    ] = None,
    list_profiles: Annotated[
        bool,
        typer.Option("--list", "-l", help="List all built-in validation profiles"),
    ] = False,
    format: Annotated[
        str,
        typer.Option("--format", "-f", help="Output format: 'md', 'html', or 'json'"),
    ] = "md",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write output to file path (default: stdout)"),
    ] = None,
) -> None:
    """List built-in DDI-Codebook validation profiles or render a profile specification as Markdown, HTML, or JSON."""
    from dartfx.ddi.ddicodebook.profiles import get_builtin_profile, load_profile

    if list_profiles or profile is None:
        lines = [
            "| Profile ID | Name | Target Standard | Rules |",
            "| --- | --- | --- | ---: |",
        ]
        for name in list_builtin_profiles():
            prof = get_builtin_profile(name)
            meta = prof.profile
            lines.append(f"| `{meta.id}` | {meta.name} | {meta.target_standard} | {len(prof.rules)} |")
        rendered = "\n".join(lines)
        if output is not None and str(output) != "-":
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered + "\n", encoding="utf-8")
            typer.echo(f"Wrote profile list to {output}")
        else:
            typer.echo(rendered)
        return

    try:
        prof = load_profile(profile)
    except (ValueError, FileNotFoundError, TypeError) as exc:
        typer.echo(f"Error loading profile '{profile}': {exc}", err=True)
        raise typer.Exit(code=1) from exc

    fmt = format.strip().lower()
    if fmt in ("md", "markdown"):
        rendered = prof.to_markdown()
    elif fmt in ("html", "htm"):
        rendered = prof.to_html()
    elif fmt == "json":
        rendered = prof.model_dump_json(indent=2)
    else:
        typer.echo(f"Unsupported format '{format}'. Expected one of: md, html, json.", err=True)
        raise typer.Exit(code=1)

    if output is not None and str(output) != "-":
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote profile documentation to {output}")
    else:
        typer.echo(rendered)


@app.command(name="ddic-profile", no_args_is_help=True)
def ddic_profile(
    xmlfile: Annotated[
        Path,
        typer.Argument(help="DDI-Codebook 2.5 or 2.6 XML file", exists=True, dir_okay=False),
    ],
    format: Annotated[
        list[str] | None,
        typer.Option(
            "--format",
            "-f",
            help="Output format: 'md', 'json', 'html', or 'all'. Repeatable / comma-separated.",
        ),
    ] = None,
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            "-p",
            help=f"Validation profile ({_BUILTIN_PROFILES_LIST}, default: 'recommended'), custom YAML path, or 'none'",
        ),
    ] = "recommended",
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Write report to output file path, directory, or '-' for stdout (default: '.')",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            "-od",
            help="Directory where reports will be saved (<stem>.profile.md, .json, .html)",
        ),
    ] = None,
    title: Annotated[
        str | None,
        typer.Option("--title", help="Custom title for the profile report"),
    ] = None,
    refresh: Annotated[
        bool,
        typer.Option(
            "--refresh",
            help="Force re-parsing XML and refresh cached JSON profile (default: False)",
        ),
    ] = False,
    detailed: Annotated[
        bool,
        typer.Option(
            "--detailed/--summary",
            help="Include detailed variable inventory in report (default: detailed)",
        ),
    ] = True,
    strict: Annotated[
        bool,
        typer.Option(
            "--strict/--no-strict",
            help="Treat validation warnings as errors",
        ),
    ] = False,
    xml_tree: Annotated[
        bool,
        typer.Option(
            "--xml-tree",
            help="Print only the BaseX-style XML structural tree analysis to console",
        ),
    ] = False,
    min_grade: Annotated[
        str | None,
        typer.Option(
            "--min-grade",
            help="Minimum required quality grade (e.g. 'A', 'B', 'C'). Exits with code 1 if failed.",
        ),
    ] = None,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """Profiles a DDI-Codebook document with data dictionary analytics and quality assurance assessment."""
    setup_logging(loglevel)
    from dartfx.ddi.ddicodebook import utils as cb_utils

    # Parse requested formats
    requested_formats: list[str] = []
    if not format:
        requested_formats = ["md"]
    else:
        for item in format:
            for piece in item.split(","):
                p = piece.strip().lower()
                if p == "all":
                    requested_formats.extend(["md", "json", "html"])
                elif p in ("md", "json", "html", "htm", "xml-tree", "tree"):
                    norm = "html" if p == "htm" else ("xml-tree" if p == "tree" else p)
                    requested_formats.append(norm)
                elif p:
                    raise typer.BadParameter(f"Unsupported format '{p}'. Choose from md, json, html, xml-tree, all.")

    # Deduplicate while preserving order
    seen: set[str] = set()
    deduped_formats: list[str] = []
    for f in requested_formats:
        if f not in seen:
            seen.add(f)
            deduped_formats.append(f)
    requested_formats = deduped_formats or ["md"]

    is_stdout = bool(output and str(output) == "-")
    if is_stdout:
        output = None
    elif output is None and output_dir is None:
        output = Path(".")

    # Determine canonical JSON cache location
    if output_dir is not None:
        cache_path = output_dir / f"{xmlfile.stem}.profile.json"
    elif output is not None:
        if output.is_dir():
            cache_path = output / f"{xmlfile.stem}.profile.json"
        elif output.suffix.lower() == ".json":
            cache_path = output
        else:
            cache_path = output.parent / f"{xmlfile.stem}.profile.json"
    else:
        cache_path = xmlfile.parent / f"{xmlfile.stem}.profile.json"

    sibling_cache_path = xmlfile.parent / f"{xmlfile.stem}.profile.json"

    existing_cache: Path | None = None
    if not refresh:
        if cache_path.exists() and cache_path.is_file():
            existing_cache = cache_path
        elif sibling_cache_path.exists() and sibling_cache_path.is_file():
            existing_cache = sibling_cache_path

    if existing_cache is not None:
        logging.info(f"Loading full profile from cache: {existing_cache}")
        full_profile = cb_utils.DdiCodebookProfile.from_json(existing_cache)
        if title:
            full_profile.title = title
        if not full_profile.source_file:
            full_profile.source_file = xmlfile.name
        if full_profile.quality:
            recomputed_grade, recomputed_status = cb_utils.calculate_quality_grade(full_profile.quality.overall_score)
            full_profile.quality.grade = recomputed_grade
            full_profile.quality.status = recomputed_status
            if full_profile.summary:
                full_profile.summary.quality_grade = recomputed_grade
        # Backfill xml_structure if cache was created before it was supported
        if full_profile.xml_structure is None and xmlfile.exists():
            try:
                tree = ET.parse(xmlfile)
                xml_root = tree.getroot()
                if xml_root is not None:
                    full_profile.xml_structure = cb_utils.build_xml_structure_tree(xml_root, doc_count=1)
                    cache_path.write_text(full_profile.to_json(indent=2), encoding="utf-8")
                    logging.info(f"[JSON] Backfilled xml_structure into cache {cache_path}")
            except Exception as err:
                logging.debug(f"Could not backfill xml_structure into cache: {err}")
        if cache_path != existing_cache and not cache_path.exists():
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(full_profile.to_json(indent=2), encoding="utf-8")
                logging.info(f"[JSON] Cached profile saved to {cache_path}")
            except OSError as err:
                logging.debug(f"Could not save JSON cache to {cache_path}: {err}")
    else:
        logging.info(f"Analyzing DDI-Codebook profile: {xmlfile}")
        full_profile = cb_utils.analyze_ddic_profile(
            xmlfile,
            profile=profile,
            strict=strict,
            source_file=xmlfile.name,
            title=title,
            detailed_variables=detailed,
        )
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(full_profile.to_json(indent=2), encoding="utf-8")
            logging.info(f"[JSON] Full profile cached to {cache_path}")
        except OSError as err:
            logging.debug(f"Could not write cache file to {cache_path}: {err}")

    # Early console output if user specifically requested --xml-tree
    if xml_tree:
        tree_text = full_profile.xml_tree_text or (
            full_profile.xml_structure.to_text() if full_profile.xml_structure else ""
        )
        typer.echo(tree_text or "No XML structural tree available.")
        return

    # Rendering helpers
    def _render(fmt_name: str) -> tuple[str, str]:
        if fmt_name == "json":
            return full_profile.to_json(indent=2), ".json"
        elif fmt_name == "html":
            return full_profile.to_html(detailed_variables=detailed), ".html"
        elif fmt_name in ("xml-tree", "tree"):
            tree_text = full_profile.xml_tree_text or (
                full_profile.xml_structure.to_text() if full_profile.xml_structure else ""
            )
            return tree_text, ".xml-tree.txt"
        return full_profile.to_markdown(detailed_variables=detailed), ".md"

    # Single-format or multi-format stdout when output is omitted or explicitly directed to '-'
    if output is None and output_dir is None:
        if len(requested_formats) == 1:
            content, _ = _render(requested_formats[0])
            typer.echo(content)
        else:
            for f in requested_formats:
                content, ext = _render(f)
                typer.echo(f"<!-- Format: {f.upper()} ({ext}) -->\n{content}\n")
    else:
        for f in requested_formats:
            content, ext = _render(f)
            if output_dir is not None:
                output_dir.mkdir(parents=True, exist_ok=True)
                dest = output_dir / f"{xmlfile.stem}.profile{ext}"
            elif output is not None:
                if output.is_dir():
                    output.mkdir(parents=True, exist_ok=True)
                    dest = output / f"{xmlfile.stem}.profile{ext}"
                elif len(requested_formats) == 1 and output.suffix.lower() == ext:
                    output.parent.mkdir(parents=True, exist_ok=True)
                    dest = output
                else:
                    base = output.parent / output.stem
                    dest = Path(f"{base}{ext}")
            else:
                dest = xmlfile.parent / f"{xmlfile.stem}.profile{ext}"

            dest.write_text(content, encoding="utf-8")
            logging.info(f"[{f.upper()}] Report written to {dest}")

    # Quality Gate check
    if min_grade:
        target_grade = min_grade.strip().upper()
        grade_order = {"A": 5, "B": 4, "C": 3, "D": 2, "F": 1}
        actual_grade = full_profile.quality.grade.upper()
        if grade_order.get(actual_grade, 0) < grade_order.get(target_grade, 0):
            logging.error(f"Quality gate failed: document grade '{actual_grade}' < required '{target_grade}'")
            raise typer.Exit(code=1)


@app.command(name="ddic-i18nmerge", no_args_is_help=True)
def ddic_i18nmerge(
    canonical: Annotated[
        Path,
        typer.Argument(help="Canonical/reference DDI Codebook XML file", exists=True, dir_okay=False),
    ],
    translated: Annotated[
        Path,
        typer.Argument(help="Translated/secondary DDI Codebook XML file", exists=True, dir_okay=False),
    ],
    lang_c: Annotated[
        str | None,
        typer.Option("--lang-c", help="Canonical language code (auto-detected from file if omitted)"),
    ] = None,
    lang_t: Annotated[
        str | None,
        typer.Option("--lang-t", help="Translated language code (auto-detected from file if omitted)"),
    ] = None,
    strategy: Annotated[
        Path | None,
        typer.Option("--strategy", help="Optional path to custom strategy YAML file", exists=True, dir_okay=False),
    ] = None,
    plan: Annotated[
        Path | None,
        typer.Option(
            "--plan",
            help="Path to merging plan YAML file (defaults to {canonical_base}.merge.plan.{lang_c}_{lang_t}.yaml)",
        ),
    ] = None,
    html: Annotated[
        Path | None,
        typer.Option(
            "--html",
            help=(
                "Path to side-by-side HTML comparison report "
                "(defaults to {canonical_base}.merged.{lang_c}_{lang_t}.html)"
            ),
        ),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Path to merged output XML file (defaults to {canonical_base}.merged.{lang_c}_{lang_t}.xml)",
        ),
    ] = None,
    refresh: Annotated[
        bool,
        typer.Option("--refresh", help="Force recalculation and regeneration of merging plan even if plan YAML exists"),
    ] = False,
    auto_approve: Annotated[
        bool,
        typer.Option(
            "--auto-approve",
            help="Auto-approve all pending issues according to strategy rules without halting",
        ),
    ] = False,
    validate: Annotated[
        bool,
        typer.Option("--validate/--no-validate", help="Validate merged XML against DDI-Codebook rules"),
    ] = True,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Assesses and merges two DDI-Codebook XML files in different languages into a single multilingual codebook.
    """
    setup_logging(loglevel)
    from rich.console import Console

    from dartfx.ddi.ddicodebook import (
        MergePlan,
        MergeStrategy,
        assess_merge,
        derive_merged_xml_path,
        derive_plan_html_path,
        derive_plan_md_path,
        derive_plan_yaml_path,
        execute_merge,
        loadxml,
    )
    from dartfx.ddi.ddicodebook import utils as cb_utils

    console = Console()

    # Load documents to determine languages if not explicitly passed
    cb_can = loadxml(str(canonical))
    cb_tra = loadxml(str(translated))

    strat: MergeStrategy
    if strategy:
        strat = MergeStrategy.from_yaml(strategy)
    else:
        strat = MergeStrategy()

    effective_lang_c = lang_c or cb_can.xml_lang or strat.canonical_language
    effective_lang_t = lang_t or cb_tra.xml_lang or strat.translated_language

    strat.canonical_language = effective_lang_c
    strat.translated_language = effective_lang_t

    plan_yaml_path = plan or derive_plan_yaml_path(canonical, effective_lang_c, effective_lang_t)
    plan_md_path = (
        plan_yaml_path.with_suffix(".md")
        if plan
        else derive_plan_md_path(canonical, effective_lang_c, effective_lang_t)
    )
    merged_output_path = output or derive_merged_xml_path(canonical, effective_lang_c, effective_lang_t)
    plan_html_path = (
        html
        if html
        else (
            merged_output_path.with_suffix(".html")
            if output
            else derive_plan_html_path(canonical, effective_lang_c, effective_lang_t)
        )
    )

    plan_obj: MergePlan
    if plan_yaml_path.exists() and not refresh:
        logging.info(f"Loading existing merge plan from {plan_yaml_path}")
        plan_obj = MergePlan.from_yaml(plan_yaml_path)
        plan_obj._cb_canonical = cb_can
        plan_obj._cb_translated = cb_tra
    else:
        logging.info("Assessing files and generating merge plan...")
        plan_obj = assess_merge(
            canonical_input=cb_can,
            translated_input=cb_tra,
            strategy=strat,
            canonical_file_path=str(canonical),
            translated_file_path=str(translated),
        )
        plan_obj.save_yaml(plan_yaml_path)
        plan_obj.save_markdown(plan_md_path)
        plan_obj.save_html(plan_html_path)
        logging.info(f"Merge plan written to {plan_yaml_path}")
        logging.info(f"Merge report written to {plan_md_path}")
        logging.info(f"Side-by-side HTML comparison written to {plan_html_path}")

    # Ensure HTML report exists even when loaded from cached YAML
    if not plan_html_path.exists():
        plan_obj.save_html(plan_html_path)

    # Safety gate check
    if not plan_obj.is_ready_to_merge() and not auto_approve:
        pending_cnt = plan_obj.summary.pending_review_count
        console.print(f"[bold red]Merge halted:[/bold red] {pending_cnt} pending issue(s) require human review.")
        console.print(f"  • Side-by-side HTML report: [bold]{plan_html_path}[/bold]")
        console.print(f"  • Markdown report: [bold]{plan_md_path}[/bold]")
        console.print(f"  • Edit plan decisions: [bold]{plan_yaml_path}[/bold]")
        console.print(
            "Set [bold]approved: true[/bold] in the plan YAML or re-run with [bold]--auto-approve[/bold] to proceed."
        )
        raise typer.Exit(code=1)

    # Execute merge
    logging.info("Executing multilingual merge...")
    merged_cb = execute_merge(plan_obj, auto_approve=auto_approve)
    merged_cb.savexml(merged_output_path, pretty=True)
    console.print(
        f"[bold green]Success:[/bold green] Merged multilingual codebook saved to [bold]{merged_output_path}[/bold]"
    )
    console.print(f"  • Side-by-side HTML report: [bold]{plan_html_path}[/bold]")
    console.print(f"  • Markdown report: [bold]{plan_md_path}[/bold]")

    if validate:
        report = cb_utils.validate_codebook(merged_output_path)
        if report.summary.valid and (report.summary.profile_conforms is not False):
            console.print("[green]✓ Merged XML validated successfully against DDI-Codebook rules.[/green]")
        else:
            err_count = report.summary.errors_count
            console.print(f"[yellow]⚠ Validation found {err_count} schema/business rule error(s).[/yellow]")


# Backward compatibility aliases for python imports
ddicvalidate = ddic_validate
ddici18nmerge = ddic_i18nmerge


@app.command(name="ddil324", no_args_is_help=True)
def ddil324(
    xmlfile: Annotated[
        Path,
        typer.Argument(
            help="DDI-Lifecycle 3.x XML file (FragmentInstance or DDIInstance)", exists=True, dir_okay=False
        ),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Output file path (defaults to <xmlfile>.<ext> if not specified)",
        ),
    ] = None,
    element_filter: Annotated[
        list[str] | None,
        typer.Option(
            "--filter",
            "-fl",
            "--resource-type",
            "-r",
            help="Filter by resource type (e.g. Concept, Category). Repeatable or comma-separated, case-insensitive.",
        ),
    ] = None,
    limit: Annotated[
        int,
        typer.Option("--limit", "-l", help="Maximum number of resources to output (default: 0 / unlimited)"),
    ] = 0,
    format: Annotated[
        StreamOutputFormat,
        typer.Option("--format", "-fmt", help="Output format for parsed resources (json or xml)"),
    ] = StreamOutputFormat.json,
    json_style: Annotated[
        JsonStyle,
        typer.Option(
            "--json-style",
            "-js",
            help="JSON style: 'ddi40' (standard format) or 'substitutions' (concrete element-keyed R&D format)",
        ),
    ] = JsonStyle.ddi40,
    pretty: Annotated[
        bool,
        typer.Option("--pretty", "-p", help="Pretty-print output (indented JSON or formatted XML)"),
    ] = False,
    stats: Annotated[
        bool,
        typer.Option(
            "--stats/--no-stats",
            "-s/-ns",
            help="Display counts grouped by resource type and performance statistics (default: enabled)",
        ),
    ] = True,
    progress: Annotated[
        bool,
        typer.Option(
            "--progress/--no-progress",
            "-pgr/-npgr",
            help="Display live progress bar while streaming (default: enabled)",
        ),
    ] = True,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Transforms DDI-Lifecycle 3.x XML files (FragmentInstance or DDIInstance) into DDI 4.0 RC1 (JSON or XML).
    """
    setup_logging(loglevel)
    from dartfx.ddi.ddilifecycle import utils as lc_utils

    if output is not None:
        logging.info(f"Streaming resources from {xmlfile} to {output}")
    else:
        logging.info(f"Streaming resources from {xmlfile}")

    file_size_bytes = xmlfile.stat().st_size
    resource_error_counter = [0]

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TextColumn("• [red]{task.fields[errors]:,} errors"),
        TimeRemainingColumn(),
        TimeElapsedColumn(),
        disable=not progress,
    ) as progress_bar:
        prog_task = progress_bar.add_task("Streaming", total=file_size_bytes, errors=0)

        def handle_progress(bytes_read: int, _total: int | None) -> None:
            progress_bar.update(prog_task, completed=bytes_read, errors=resource_error_counter[0])

        def handle_error(_r_type: str, _exc: Exception) -> None:
            resource_error_counter[0] += 1
            progress_bar.update(prog_task, errors=resource_error_counter[0])

        result = lc_utils.ddil324(
            input_file=xmlfile,
            output_file=output,
            format=format.value,
            json_style=json_style.value,
            resource_types=element_filter,
            limit=limit,
            pretty=pretty,
            on_error=handle_error,
            on_progress=handle_progress if progress else None,
        )

        progress_bar.update(prog_task, completed=file_size_bytes, errors=result["total_errors"])

    if stats:
        typer.echo("\nResource Type Statistics:")
        for r_type, count in sorted(result["counts"].items()):
            typer.echo(f"  {r_type}: {count}")
        typer.echo(f"  Total: {result['total_resources']}")

        if result["resource_errors"] or result["error_messages"]:
            typer.echo("\nParsing Error Statistics:")
            typer.echo("  By Error Message:")
            for msg, err_count in sorted(result["error_messages"].items(), key=lambda x: (-x[1], x[0])):
                typer.echo(f"    {msg}: {err_count}")
            typer.echo("  By Resource Type:")
            for r_type, err_count in sorted(result["resource_errors"].items()):
                typer.echo(f"    {r_type}: {err_count}")
            typer.echo(f"  Total Errors: {result['total_errors']}")

        file_size_bytes = result["file_size_bytes"]
        if file_size_bytes < 1024:
            size_str = f"{file_size_bytes} B"
        elif file_size_bytes < 1024 * 1024:
            size_str = f"{file_size_bytes / 1024:.2f} KB ({file_size_bytes:,} bytes)"
        else:
            size_str = f"{file_size_bytes / (1024 * 1024):.2f} MB ({file_size_bytes:,} bytes)"

        elapsed_sec = result["elapsed_seconds"]
        res_per_sec = result["processing_speed_resources_per_sec"]
        mb_per_sec = result["processing_speed_mb_per_sec"]
        total_attempted = result["total_resources"] + result["total_errors"]
        success_pct = result["success_rate_percent"]

        typer.echo("\nPerformance Statistics:")
        typer.echo(f"  File size: {size_str}")
        typer.echo(f"  Elapsed time: {elapsed_sec:.3f} seconds")
        typer.echo(f"  Processing speed: {res_per_sec:,.1f} resources/sec ({mb_per_sec:.2f} MB/sec)")
        if total_attempted > 0 or result["total_resources"] > 0:
            if result.get("total_errors", 0) > 0 and success_pct >= 99.95:
                pct_str = "< 100.0%"
            else:
                pct_str = f"{success_pct:.1f}%"
            typer.echo(f"  Success rate: {result['total_resources']:,} / {total_attempted:,} ({pct_str})")


@app.command(name="ddil-profile", no_args_is_help=True)
def ddil_profile(
    xmlfile: Annotated[
        Path,
        typer.Argument(help="DDI-Lifecycle 3.x FragmentInstance or XML file", exists=True, dir_okay=False),
    ],
    format: Annotated[
        list[str] | None,
        typer.Option(
            "--format",
            "-f",
            help=(
                "Output format: 'md', 'json', 'mermaid', 'html', 'dot', 'ttl', or 'all'. Repeatable / comma-separated."
            ),
        ),
    ] = None,
    target_class: Annotated[
        str | None,
        typer.Option("--target-class", "-t", help="Filter by target class (e.g. QuestionItem, Variable, Concept)"),
    ] = None,
    source_class: Annotated[
        str | None,
        typer.Option("--source-class", "-s", help="Filter by source class (e.g. QuestionConstruct, Sequence)"),
    ] = None,
    include: Annotated[
        list[str] | None,
        typer.Option(
            "--include",
            "-inc",
            "--include-class",
            help="Include specific resource classes (e.g. QuestionItem, Variable). Repeatable / comma-separated.",
        ),
    ] = None,
    exclude: Annotated[
        list[str] | None,
        typer.Option(
            "--exclude",
            "-exc",
            "--exclude-class",
            help="Exclude specific resource classes (e.g. OutParameter, InParameter). Repeatable / comma-separated.",
        ),
    ] = None,
    between: Annotated[
        list[str] | None,
        typer.Option(
            "--between",
            "-b",
            "--between-classes",
            help="Find multi-hop connecting paths between class pairs (e.g. -b QuestionItem,OutParameter). Repeatable.",
        ),
    ] = None,
    from_class: Annotated[
        list[str] | None,
        typer.Option(
            "--from",
            "--from-class",
            help="Discover all multi-hop paths originating from class(es) (e.g. --from QuestionItem). Repeatable.",
        ),
    ] = None,
    to_class: Annotated[
        list[str] | None,
        typer.Option(
            "--to",
            "--to-class",
            help="Discover all multi-hop paths leading into class(es) (e.g. --to Category). Repeatable.",
        ),
    ] = None,
    max_hops: Annotated[
        int,
        typer.Option("--max-hops", help="Maximum path length/hops when finding connecting paths between classes"),
    ] = 5,
    directed: Annotated[
        bool | None,
        typer.Option(
            "--directed/--undirected",
            help="Enforce directed or undirected reference traversal (default: auto)",
        ),
    ] = None,
    min_count: Annotated[
        int,
        typer.Option("--min-count", "-m", help="Minimum reference count threshold to include"),
    ] = 0,
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Write report to output file path, directory, or '-' for stdout (default: '.')",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            "-od",
            help="Directory where reports will be saved (e.g. <stem>.profile.md, .json, .mmd, .html, .dot, .ttl)",
        ),
    ] = None,
    mermaid: Annotated[
        bool,
        typer.Option("--mermaid/--no-mermaid", help="Include Mermaid diagram in Markdown report (default: disabled)"),
    ] = False,
    title: Annotated[
        str | None,
        typer.Option("--title", help="Custom title for the output report and visualizations"),
    ] = None,
    refresh: Annotated[
        bool,
        typer.Option(
            "--refresh",
            "-r",
            help="Force re-parsing XML and refresh cached JSON profile (default: False)",
        ),
    ] = False,
    progress: Annotated[
        bool,
        typer.Option(
            "--progress/--no-progress",
            "-pgr/-npgr",
            help="Display live progress bar while streaming (default: enabled)",
        ),
    ] = True,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Profiles all resource classes and reference topologies in a DDI-Lifecycle document.
    Supports generating multiple output formats (md, json, mermaid, html, dot, ttl) in a single parsing pass.
    """
    setup_logging(loglevel)
    from dartfx.ddi.ddilifecycle import utils as lc_utils

    requested_formats: list[str] = []
    if format is None or len(format) == 0:
        requested_formats = ["md"]
    else:
        for item in format:
            for piece in item.split(","):
                p = piece.strip().lower()
                if p == "all":
                    requested_formats.extend(["md", "json", "mermaid", "html", "dot", "ttl"])
                elif p in ("md", "json", "mermaid", "mmd", "html", "dot", "gv", "ttl", "turtle"):
                    norm = "mermaid" if p == "mmd" else ("dot" if p == "gv" else ("ttl" if p == "turtle" else p))
                    requested_formats.append(norm)
                elif p:
                    raise typer.BadParameter(
                        f"Unsupported format '{p}'. Choose from md, json, mermaid, html, dot, ttl, all."
                    )

    # Deduplicate while preserving order
    seen: set[str] = set()
    deduped_formats: list[str] = []
    for f in requested_formats:
        if f not in seen:
            seen.add(f)
            deduped_formats.append(f)
    requested_formats = deduped_formats or ["md"]

    is_stdout = bool(output and str(output) == "-")
    if is_stdout:
        output = None
    elif output is None and output_dir is None:
        output = Path(".")

    # Determine canonical JSON cache location
    if output_dir is not None:
        cache_path = output_dir / f"{xmlfile.stem}.profile.json"
    elif output is not None:
        if output.is_dir():
            cache_path = output / f"{xmlfile.stem}.profile.json"
        elif output.suffix.lower() == ".json":
            cache_path = output
        else:
            cache_path = output.parent / f"{xmlfile.stem}.profile.json"
    else:
        cache_path = xmlfile.parent / f"{xmlfile.stem}.profile.json"

    sibling_cache_path = xmlfile.parent / f"{xmlfile.stem}.profile.json"

    existing_cache: Path | None = None
    if not refresh:
        if cache_path.exists() and cache_path.is_file():
            existing_cache = cache_path
        elif sibling_cache_path.exists() and sibling_cache_path.is_file():
            existing_cache = sibling_cache_path

    if existing_cache is not None:
        logging.info(f"Loading full profile from cache: {existing_cache}")
        full_profile = lc_utils.DdiLifecycleProfile.from_json(existing_cache)
        if title:
            full_profile.title = title
        if not full_profile.source_file:
            full_profile.source_file = xmlfile.name
        # If loaded from sibling but output_dir / output was specified, save to target cache location
        if cache_path != existing_cache and not cache_path.exists():
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(full_profile.to_json(indent=2), encoding="utf-8")
                logging.info(f"[JSON] Cached profile saved to {cache_path}")
            except OSError as err:
                logging.debug(f"Could not save JSON cache to {cache_path}: {err}")
    else:
        # Single parsing pass with 2-phase streaming progress to build FULL profile
        file_size_bytes = xmlfile.stat().st_size if xmlfile.exists() else None
        console = Console(stderr=True)

        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            TimeRemainingColumn(),
            TimeElapsedColumn(),
            console=console,
            disable=not progress,
        ) as progress_bar:
            p1_task = progress_bar.add_task(
                "Pass 1/2: Indexing resources",
                total=file_size_bytes,
            )
            p2_task = progress_bar.add_task(
                "Pass 2/2: Profiling class topologies & mechanisms",
                total=file_size_bytes,
                visible=False,
            )

            def handle_pass_progress(pass_num: int, bytes_read: int, total_bytes: int | None) -> None:
                if pass_num == 1:
                    progress_bar.update(p1_task, completed=bytes_read, total=total_bytes or file_size_bytes)
                    if total_bytes and bytes_read >= total_bytes:
                        progress_bar.update(p1_task, completed=total_bytes)
                        progress_bar.update(p2_task, visible=True)
                else:
                    progress_bar.update(
                        p2_task, visible=True, completed=bytes_read, total=total_bytes or file_size_bytes
                    )

            full_profile = lc_utils.analyze_ddil_profile(
                xmlfile,
                source_file=xmlfile.name,
                title=title,
                on_pass_progress=handle_pass_progress if progress else None,
            )
            if file_size_bytes:
                progress_bar.update(p1_task, completed=file_size_bytes)
                progress_bar.update(p2_task, visible=True, completed=file_size_bytes)

        # Always save the full profile to JSON cache
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(full_profile.to_json(indent=2), encoding="utf-8")
            logging.info(f"[JSON] Full profile cached to {cache_path}")
        except OSError as err:
            logging.debug(f"Could not save JSON cache to {cache_path}: {err}")

    # Determine if any filters are active
    has_filters = bool(
        target_class
        or source_class
        or (include and len(include) > 0)
        or (exclude and len(exclude) > 0)
        or (between and len(between) > 0)
        or (from_class and len(from_class) > 0)
        or (to_class and len(to_class) > 0)
        or min_count > 0
    )

    if has_filters:
        active_profile = full_profile.filter(
            target_class=target_class,
            source_class=source_class,
            include_classes=include,
            exclude_classes=exclude,
            between=between,
            from_class=from_class,
            to_class=to_class,
            max_hops=max_hops,
            directed=directed,
            min_count=min_count,
        )
    else:
        active_profile = full_profile

    def _render_format(fmt: str) -> tuple[str, str]:
        if fmt == "md":
            return (
                active_profile.to_markdown(
                    include_mermaid=mermaid,
                    title=title,
                ),
                ".md",
            )
        elif fmt == "json":
            return full_profile.to_json(indent=2), ".json"
        elif fmt == "mermaid":
            return (
                active_profile.to_mermaid(
                    title=title,
                ),
                ".mmd",
            )
        elif fmt == "html":
            return (
                active_profile.to_html(
                    title=title,
                ),
                ".html",
            )
        elif fmt == "dot":
            return (
                active_profile.to_dot(
                    title=title,
                ),
                ".dot",
            )
        elif fmt == "ttl":
            return (
                active_profile.to_turtle(
                    title=title,
                ),
                ".ttl",
            )
        return (
            active_profile.to_markdown(
                include_mermaid=mermaid,
                title=title,
            ),
            ".md",
        )

    rendered_map = {fmt: _render_format(fmt) for fmt in requested_formats}

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        for fmt, (content, ext) in rendered_map.items():
            dest = output_dir / f"{xmlfile.stem}.profile{ext}"
            dest.write_text(content, encoding="utf-8")
            logging.info(f"[{fmt.upper()}] Written to {dest}")
    elif output is not None:
        if len(requested_formats) == 1 and not output.is_dir():
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered_map[requested_formats[0]][0], encoding="utf-8")
            logging.info(f"Written to {output}")
        elif output.is_dir():
            for fmt, (content, ext) in rendered_map.items():
                dest = output / f"{xmlfile.stem}.profile{ext}"
                dest.write_text(content, encoding="utf-8")
                logging.info(f"[{fmt.upper()}] Written to {dest}")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            stem = output.stem if output.suffix else output.name
            for fmt, (content, ext) in rendered_map.items():
                dest = output.parent / f"{stem}{ext}"
                dest.write_text(content, encoding="utf-8")
                logging.info(f"[{fmt.upper()}] Written to {dest}")
    else:
        if len(requested_formats) == 1:
            typer.echo(rendered_map[requested_formats[0]][0])
        else:
            for fmt, (content, ext) in rendered_map.items():
                if fmt in ("md", "html"):
                    sep = f"<!-- Format: {fmt.upper()} ({ext}) -->\n"
                elif fmt in ("ttl", "dot"):
                    sep = f"# Format: {fmt.upper()} ({ext})\n"
                else:
                    sep = f"/* Format: {fmt.upper()} ({ext}) */\n"
                typer.echo(sep + content + "\n\n" + ("=" * 60) + "\n")


def _detect_ddi_xml_standard(xmlfile: Path) -> str:
    """Detects whether an XML file is DDI-Codebook or DDI-Lifecycle."""
    try:
        for _, elem in ET.iterparse(str(xmlfile), events=("start",)):
            tag = elem.tag
            tag_name = tag.split("}", 1)[1] if "}" in tag else tag
            tag_lower = tag_name.lower()
            if tag_lower in ("codebook", "codebooktype") or "codebook" in tag.lower():
                return "ddic"
            if (
                tag_lower in ("fragmentinstance", "ddiinstance", "fragment")
                or "instance:3_" in tag.lower()
                or "lifecycle" in tag.lower()
            ):
                return "ddil"
            break
    except (ET.ParseError, ET.XMLSecurityError, OSError) as exc:
        logging.debug("XML sniffing failed for %s: %s", xmlfile, exc)
    name = xmlfile.name.lower()
    if "codebook" in name or ".ddic." in name:
        return "ddic"
    return "ddil"


@app.command(name="profile", no_args_is_help=True)
def profile(
    xmlfile: Annotated[
        Path,
        typer.Argument(
            help="DDI XML file (DDI-Codebook 2.5/2.6 or DDI-Lifecycle 3.x FragmentInstance/DDIInstance)",
            exists=True,
            dir_okay=False,
        ),
    ],
    format: Annotated[
        list[str] | None,
        typer.Option(
            "--format",
            "-f",
            help=(
                "Output format: 'md', 'json', 'mermaid', 'html', 'dot', 'ttl', or 'all'. Repeatable / comma-separated."
            ),
        ),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Write report to output file path, directory, or '-' for stdout (default: '.')",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            "-od",
            help="Directory where reports will be saved (e.g. <stem>.profile.md, .json, .html)",
        ),
    ] = None,
    title: Annotated[
        str | None,
        typer.Option("--title", help="Custom title for the profile report"),
    ] = None,
    refresh: Annotated[
        bool,
        typer.Option(
            "--refresh",
            "-r",
            help="Force re-parsing XML and refresh cached JSON profile (default: False)",
        ),
    ] = False,
    # DDI-Codebook specific options
    validation_profile: Annotated[
        str,
        typer.Option(
            "--profile",
            "-p",
            help=(
                f"[Codebook] Validation profile ({_BUILTIN_PROFILES_LIST}, default: 'recommended'), "
                "custom YAML path, or 'none'"
            ),
        ),
    ] = "recommended",
    detailed: Annotated[
        bool,
        typer.Option(
            "--detailed/--summary",
            help="[Codebook] Include detailed variable inventory in report (default: detailed)",
        ),
    ] = True,
    strict: Annotated[
        bool,
        typer.Option(
            "--strict/--no-strict",
            help="[Codebook] Treat validation warnings as errors",
        ),
    ] = False,
    xml_tree: Annotated[
        bool,
        typer.Option(
            "--xml-tree",
            help="[Codebook] Print only the BaseX-style XML structural tree analysis to console",
        ),
    ] = False,
    min_grade: Annotated[
        str | None,
        typer.Option(
            "--min-grade",
            help="[Codebook] Minimum required quality grade (e.g. 'A', 'B', 'C'). Exits with code 1 if failed.",
        ),
    ] = None,
    # DDI-Lifecycle specific options
    target_class: Annotated[
        str | None,
        typer.Option("--target-class", "-t", help="[Lifecycle] Filter by target class (e.g. QuestionItem, Variable)"),
    ] = None,
    source_class: Annotated[
        str | None,
        typer.Option(
            "--source-class", "-s", help="[Lifecycle] Filter by source class (e.g. QuestionConstruct, Sequence)"
        ),
    ] = None,
    include: Annotated[
        list[str] | None,
        typer.Option(
            "--include",
            "-inc",
            "--include-class",
            help="[Lifecycle] Include specific resource classes. Repeatable / comma-separated.",
        ),
    ] = None,
    exclude: Annotated[
        list[str] | None,
        typer.Option(
            "--exclude",
            "-exc",
            "--exclude-class",
            help="[Lifecycle] Exclude specific resource classes. Repeatable / comma-separated.",
        ),
    ] = None,
    between: Annotated[
        list[str] | None,
        typer.Option(
            "--between",
            "-b",
            "--between-classes",
            help="[Lifecycle] Find connecting paths between class pairs. Repeatable.",
        ),
    ] = None,
    from_class: Annotated[
        list[str] | None,
        typer.Option(
            "--from",
            "--from-class",
            help="[Lifecycle] Discover all paths originating from class(es). Repeatable.",
        ),
    ] = None,
    to_class: Annotated[
        list[str] | None,
        typer.Option(
            "--to",
            "--to-class",
            help="[Lifecycle] Discover all paths leading into class(es). Repeatable.",
        ),
    ] = None,
    max_hops: Annotated[
        int,
        typer.Option("--max-hops", help="[Lifecycle] Maximum path length/hops between classes"),
    ] = 5,
    directed: Annotated[
        bool | None,
        typer.Option(
            "--directed/--undirected",
            help="[Lifecycle] Enforce directed or undirected reference traversal",
        ),
    ] = None,
    min_count: Annotated[
        int,
        typer.Option("--min-count", "-m", help="[Lifecycle] Minimum reference count threshold to include"),
    ] = 0,
    mermaid: Annotated[
        bool,
        typer.Option("--mermaid/--no-mermaid", help="[Lifecycle] Include Mermaid diagram in Markdown report"),
    ] = False,
    progress: Annotated[
        bool,
        typer.Option(
            "--progress/--no-progress",
            "-pgr/-npgr",
            help="Display live progress bar while streaming",
        ),
    ] = True,
    loglevel: Annotated[LogLevel, typer.Option(help="Log level")] = LogLevel.info,
):
    """
    Profiles a DDI document (DDI-Codebook or DDI-Lifecycle).
    Auto-detects the DDI specification and generates a Markdown profile report by default
    (written to current directory, same as --output .).
    """
    standard = _detect_ddi_xml_standard(xmlfile)
    if standard == "ddic":
        ddic_profile(
            xmlfile=xmlfile,
            format=format,
            profile=validation_profile,
            output=output,
            output_dir=output_dir,
            title=title,
            refresh=refresh,
            detailed=detailed,
            strict=strict,
            xml_tree=xml_tree,
            min_grade=min_grade,
            loglevel=loglevel,
        )
    else:
        ddil_profile(
            xmlfile=xmlfile,
            format=format,
            target_class=target_class,
            source_class=source_class,
            include=include,
            exclude=exclude,
            between=between,
            from_class=from_class,
            to_class=to_class,
            max_hops=max_hops,
            directed=directed,
            min_count=min_count,
            output=output,
            output_dir=output_dir,
            mermaid=mermaid,
            title=title,
            refresh=refresh,
            progress=progress,
            loglevel=loglevel,
        )


def main():
    app()


if __name__ == "__main__":
    main()
