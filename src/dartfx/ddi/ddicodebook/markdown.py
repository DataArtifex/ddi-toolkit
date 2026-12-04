"""DDI-Codebook to Markdown renderer."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .extract import CodebookMetadata, extract_codebook_metadata

if TYPE_CHECKING:
    from .model import codeBookType


def _escape_md_cell(text: str | None) -> str:
    if not text:
        return "-"
    return text.replace("|", "\\|").replace("\n", " ").strip() or "-"


def codebook_to_markdown(
    source: codeBookType | CodebookMetadata,
    sections: list[str] | None = None,
) -> str:
    """Render a DDI-Codebook or ``CodebookMetadata`` into human-readable Markdown."""
    meta = source if isinstance(source, CodebookMetadata) else extract_codebook_metadata(source)
    requested = {s.strip().lower() for s in sections if s and s.strip()} if sections else None

    def _want(name: str) -> bool:
        return requested is None or name in requested

    lines: list[str] = []
    title = meta.title or meta.id or "Untitled Study"
    if meta.subtitle:
        lines.append(f"# {title}: {meta.subtitle}")
    else:
        lines.append(f"# {title}")
    lines.append("")

    if _want("links"):
        link_parts: list[str] = []
        if meta.landing_page:
            link_parts.append(f"[View online]({meta.landing_page})")
        if meta.ddi_url:
            link_parts.append(f"[DDI XML]({meta.ddi_url})")
        if meta.json_url:
            link_parts.append(f"[JSON Metadata]({meta.json_url})")
        if link_parts:
            lines.append("###### " + " | ".join(link_parts))
            lines.append("")

    if meta.abstract and _want("overview"):
        lines.append(meta.abstract.strip())
        lines.append("")

    if _want("overview"):
        overview_rows: list[tuple[str, str]] = []
        if meta.id:
            overview_rows.append(("Identifier", f"`{meta.id}`"))
        if meta.doi:
            overview_rows.append(("DOI", f"`{meta.doi}`"))
        if meta.catalog_name:
            overview_rows.append(("Catalog", meta.catalog_name))
        if meta.collection_id:
            overview_rows.append(("Collection", f"`{meta.collection_id}`"))
        if meta.resource_type:
            overview_rows.append(("Resource Type", meta.resource_type))
        if meta.version:
            overview_rows.append(("Version", meta.version))
        if meta.language:
            overview_rows.append(("Language", meta.language))
        if meta.date_published:
            overview_rows.append(("Published", meta.date_published))
        if meta.date_modified:
            overview_rows.append(("Last Modified", meta.date_modified))
        if meta.authors:
            overview_rows.append(("Authors / Originators", ", ".join(a.name for a in meta.authors)))
        if meta.producers:
            overview_rows.append(("Producers", ", ".join(p.name for p in meta.producers)))
        if meta.keywords or meta.topics:
            kws = [k.value for k in meta.topics] + [k.value for k in meta.keywords]
            overview_rows.append(("Keywords", ", ".join(dict.fromkeys(kws))))

        if overview_rows:
            lines.append("## Overview")
            lines.append("")
            for label, val in overview_rows:
                lines.append(f"- **{label}**: {val}")
            lines.append("")

    if _want("coverage") and (meta.nations or meta.geog_cover or meta.temporal_coverage or meta.universe):
        lines.append("## Coverage & Scope")
        lines.append("")
        if meta.nations:
            lines.append("- **Countries**: " + ", ".join(n.name for n in meta.nations))
        if meta.geog_cover:
            lines.append("- **Geographic Coverage**: " + "; ".join(meta.geog_cover))
        if meta.geog_unit:
            lines.append("- **Geographic Unit**: " + "; ".join(meta.geog_unit))
        if meta.temporal_coverage:
            intervals = [iso for t in meta.temporal_coverage if (iso := t.to_iso_interval())]
            if intervals:
                lines.append("- **Temporal Coverage**: " + ", ".join(intervals))
        if meta.universe:
            lines.append("- **Universe**: " + " ".join(meta.universe))
        if meta.analysis_units:
            lines.append("- **Unit of Analysis**: " + ", ".join(meta.analysis_units))
        if meta.data_kind:
            lines.append("- **Data Kind**: " + ", ".join(meta.data_kind))
        lines.append("")

    if _want("methodology") and (
        meta.collection_mode or meta.time_method or meta.sampling_procedure or meta.weighting or meta.response_rate
    ):
        lines.append("## Methodology")
        lines.append("")
        if meta.collection_mode:
            lines.append("- **Collection Mode**: " + "; ".join(meta.collection_mode))
        if meta.time_method:
            lines.append("- **Time Method**: " + "; ".join(meta.time_method))
        if meta.sampling_procedure:
            lines.append("- **Sampling Procedure**: " + " ".join(meta.sampling_procedure))
        if meta.weighting:
            lines.append("- **Weighting**: " + " ".join(meta.weighting))
        if meta.response_rate:
            lines.append("- **Response Rate**: " + "; ".join(meta.response_rate))
        lines.append("")

    if _want("access") and (
        meta.data_access_type
        or meta.license
        or meta.access_conditions
        or meta.restrictions
        or meta.citation_requirement
        or meta.disclaimer
    ):
        lines.append("## Access & Licensing")
        lines.append("")
        if meta.data_access_type:
            lines.append(f"- **Access Type**: `{meta.data_access_type}`")
        if meta.license:
            lines.append(f"- **License**: {meta.license}")
        if meta.access_conditions:
            lines.append("- **Conditions**: " + " ".join(meta.access_conditions))
        if meta.restrictions:
            lines.append("- **Restrictions**: " + " ".join(meta.restrictions))
        if meta.citation_requirement:
            lines.append(f"- **Citation Requirement**: {meta.citation_requirement}")
        if meta.disclaimer:
            lines.append(f"- **Disclaimer**: {meta.disclaimer}")
        lines.append("")

    if _want("resources") and meta.external_resources:
        lines.append("## External Resources")
        lines.append("")
        for res in meta.external_resources:
            rtype = f" ({res.resource_type})" if res.resource_type else ""
            if res.url:
                lines.append(f"- [{res.title}]({res.url}){rtype}")
            else:
                lines.append(f"- {res.title}{rtype}")
        lines.append("")

    if _want("files") and meta.files:
        lines.append("## Data Files")
        lines.append("")
        lines.append("| ID | Name | Cases | Variables | Type |")
        lines.append("|---|---|---|---|---|")
        for f in meta.files:
            cases = f"{f.case_count:,}" if f.case_count is not None else "-"
            nvars = f"{f.variable_count:,}" if f.variable_count is not None else "-"
            lines.append(
                f"| `{f.id}` | {_escape_md_cell(f.name)} | {cases} | {nvars} | {_escape_md_cell(f.file_type)} |"
            )
        lines.append("")

    if _want("variables") and meta.variables:
        lines.append("## Variables")
        lines.append("")
        lines.append("| Name | Label | Type | Info |")
        lines.append("|---|---|---|---|")
        for var in meta.variables:
            info_parts: list[str] = []
            if var.file_ids:
                info_parts.append(f"File: {', '.join(var.file_ids)}")
            if "vald" in var.summary_stats:
                info_parts.append(f"Valid: {var.summary_stats['vald']}")
            if "min" in var.summary_stats and "max" in var.summary_stats:
                info_parts.append(f"Range: {var.summary_stats['min']}–{var.summary_stats['max']}")
            if var.categories:
                sample = ", ".join(f"{c.value} ({c.label})" if c.label else c.value for c in var.categories[:3])
                suffix = f" (+{len(var.categories) - 3} more)" if len(var.categories) > 3 else ""
                info_parts.append(f"Codes: {sample}{suffix}")
            info = "<br/>".join(info_parts) if info_parts else "-"
            lines.append(f"| `{var.name}` | {_escape_md_cell(var.label)} | {var.data_type} | {_escape_md_cell(info)} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
