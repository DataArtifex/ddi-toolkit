# SPDX-FileCopyrightText: 2026 Data Artifex
# SPDX-License-Identifier: MIT

"""Human-friendly Markdown and HTML documentation generators for DDI-Codebook profiles."""

from __future__ import annotations

import html
from pathlib import Path
from typing import TYPE_CHECKING

from .models import ProfileRule, ValidationSeverity

if TYPE_CHECKING:
    from .models import ProfileDefinition

_SECTION_ORDER: tuple[str, ...] = (
    "Document Description (docDscr)",
    "Study Description (stdyDscr)",
    "Data File Description (fileDscr)",
    "Variable Groups (varGrp)",
    "Variables (dataDscr / var)",
    "Other Material (otherMat)",
    "CodeBook Root & General",
)

_INLINE_ENUM_LIMIT = 6


def _section_for_rule(rule: ProfileRule) -> str:
    """Map a rule's context/target path to its canonical DDI-Codebook section heading."""
    combined = f"{rule.context or ''} {rule.target}".lower()
    if "docdscr" in combined:
        return "Document Description (docDscr)"
    if "stdydscr" in combined:
        return "Study Description (stdyDscr)"
    if "filedscr" in combined:
        return "Data File Description (fileDscr)"
    if "vargrp" in combined:
        return "Variable Groups (varGrp)"
    if "datadscr" in combined or "/var" in combined or "var" in combined:
        return "Variables (dataDscr / var)"
    if "othermat" in combined:
        return "Other Material (otherMat)"
    return "CodeBook Root & General"


def _severity_value(severity: ValidationSeverity | None) -> str:
    """Return lowercase severity string."""
    if severity is None:
        return ValidationSeverity.ERROR.value
    return severity.value


def _count_by_severity(profile: ProfileDefinition) -> tuple[int, int, int]:
    """Return (error_count, warning_count, info_count) for rules in a profile."""
    errors = 0
    warnings = 0
    infos = 0
    for rule in profile.rules:
        sev = _severity_value(rule.severity)
        if sev == ValidationSeverity.ERROR.value:
            errors += 1
        elif sev == ValidationSeverity.WARNING.value:
            warnings += 1
        else:
            infos += 1
    return errors, warnings, infos


def _escape_md_cell(text: str) -> str:
    """Escape pipe characters and normalize whitespace for Markdown table cells."""
    return " ".join(text.split()).replace("|", "\\|")


def _format_scope_md(rule: ProfileRule) -> str:
    if rule.context:
        return f"`{rule.context}` → `{rule.target}`"
    return f"`{rule.target}`"


def _format_constraints_md(rule: ProfileRule) -> str:
    parts: list[str] = []
    if rule.pattern:
        parts.append(f"pattern: `{_escape_md_cell(rule.pattern)}`")
    if rule.min_count is not None:
        parts.append(f"min_count: `{rule.min_count}`")
    if rule.min_coverage is not None:
        parts.append(f"min_coverage: `{rule.min_coverage}%`")
    if rule.when:
        parts.append(f"when: `{_escape_md_cell(rule.when)}`")
    if rule.lang:
        parts.append(f"lang: `{_escape_md_cell(rule.lang)}`")
    if rule.values is not None:
        cs_note = "" if rule.case_sensitive else " (case-insensitive)"
        if len(rule.values) <= _INLINE_ENUM_LIMIT:
            vals = ", ".join(f"`{_escape_md_cell(v)}`" for v in rule.values)
            parts.append(f"values: {vals}{cs_note}")
        else:
            parts.append(f"{len(rule.values)} allowed values{cs_note} — see Controlled Vocabularies below")
    return "; ".join(parts) if parts else "—"


def _group_rules(profile: ProfileDefinition) -> list[tuple[str, list[ProfileRule]]]:
    buckets: dict[str, list[ProfileRule]] = {}
    for rule in profile.rules:
        section = _section_for_rule(rule)
        buckets.setdefault(section, []).append(rule)
    return [(sec, buckets[sec]) for sec in _SECTION_ORDER if sec in buckets]


def profile_to_markdown(profile: ProfileDefinition) -> str:
    """Render a DDI-Codebook validation profile as human-friendly Markdown.

    Args:
        profile: Loaded ``ProfileDefinition`` instance.

    Returns:
        Markdown document string (compatible with GitHub and Sphinx MyST).
    """
    meta = profile.profile
    errors, warnings, infos = _count_by_severity(profile)
    has_subset = "Yes" if profile.allowed_elements else "No"

    lines: list[str] = [f"# {meta.name}", ""]
    if meta.description:
        lines.extend([" ".join(meta.description.split()), ""])

    lines.extend(
        [
            "## Summary",
            "",
            "| Property | Value |",
            "| --- | --- |",
            f"| **Profile ID** | `{meta.id}` |",
            f"| **Version** | `{meta.version}` |",
            f"| **Target Standard** | {meta.target_standard} |",
            f"| **Total Rules** | {len(profile.rules)} |",
            f"| **Errors (`required` / strict)** | {errors} |",
            f"| **Warnings (`recommended`)** | {warnings} |",
            f"| **Info (`optional`)** | {infos} |",
            f"| **Subset Allowlist** | {has_subset} |",
            "",
        ]
    )

    if not profile.rules:
        lines.extend(
            [
                "This profile enforces **no additional rules** beyond base schema conformance.",
                "",
            ]
        )
    else:
        lines.extend(["## Validation Rules", ""])
        for section, rules in _group_rules(profile):
            lines.extend(
                [
                    f"### {section}",
                    "",
                    "| Rule ID | Scope / Target | Check | Severity | Constraints | Message |",
                    "| --- | --- | --- | --- | --- | --- |",
                ]
            )
            for rule in rules:
                sev = _severity_value(rule.severity)
                scope = _escape_md_cell(_format_scope_md(rule))
                constraints = _format_constraints_md(rule)
                msg = _escape_md_cell(rule.message)
                lines.append(f"| `{rule.id}` | {scope} | `{rule.rule}` | `{sev}` | {constraints} | {msg} |")
            lines.append("")

    long_enum_rules = [r for r in profile.rules if r.values is not None and len(r.values) > _INLINE_ENUM_LIMIT]
    if long_enum_rules:
        lines.extend(["## Controlled Vocabularies", ""])
        for rule in long_enum_rules:
            values = rule.values or []
            cs_label = "case-sensitive" if rule.case_sensitive else "case-insensitive"
            scope = _format_scope_md(rule)
            lines.extend(
                [
                    f"### `{rule.id}`",
                    "",
                    f"- **Target:** {scope}",
                    f"- **Matching:** {cs_label} ({len(values)} values)",
                    "",
                    "<details>",
                    f"<summary>Show all {len(values)} allowed values</summary>",
                    "",
                ]
            )
            for val in values:
                lines.append(f"- `{val}`")
            lines.extend(["", "</details>", ""])

    if profile.allowed_elements:
        sev = profile.allowed_elements_severity.value
        lines.extend(
            [
                "## Allowed Element Subset (`allowed_elements`)",
                "",
                f"Elements populated outside these allowlists emit `{sev}` notices.",
                "",
                "| Parent Path | Allowed Child Elements |",
                "| --- | --- |",
            ]
        )
        for parent_path, children in profile.allowed_elements.items():
            children_md = ", ".join(f"`{c}`" for c in children)
            lines.append(f"| `{_escape_md_cell(parent_path)}` | {children_md} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _format_constraints_html(rule: ProfileRule) -> str:
    parts: list[str] = []
    if rule.pattern:
        parts.append(f"pattern: <code>{html.escape(rule.pattern)}</code>")
    if rule.min_count is not None:
        parts.append(f"min_count: <code>{rule.min_count}</code>")
    if rule.min_coverage is not None:
        parts.append(f"min_coverage: <code>{rule.min_coverage}%</code>")
    if rule.when:
        parts.append(f"when: <code>{html.escape(rule.when)}</code>")
    if rule.lang:
        parts.append(f"lang: <code>{html.escape(rule.lang)}</code>")
    if rule.values is not None:
        cs_note = "" if rule.case_sensitive else " (case-insensitive)"
        if len(rule.values) <= _INLINE_ENUM_LIMIT:
            vals = ", ".join(f"<code>{html.escape(v)}</code>" for v in rule.values)
            parts.append(f"values: {vals}{cs_note}")
        else:
            parts.append(
                f'{len(rule.values)} allowed values{cs_note} — <a href="#vocab-{html.escape(rule.id)}">view list</a>'
            )
    return "; ".join(parts) if parts else "&mdash;"


def profile_to_html(profile: ProfileDefinition) -> str:
    """Render a DDI-Codebook validation profile as a standalone HTML5 document.

    Args:
        profile: Loaded ``ProfileDefinition`` instance.

    Returns:
        Self-contained HTML document string with inline CSS.
    """
    meta = profile.profile
    errors, warnings, infos = _count_by_severity(profile)
    has_subset = "Yes" if profile.allowed_elements else "No"
    title = html.escape(meta.name)
    desc = html.escape(" ".join(meta.description.split())) if meta.description else ""

    sections_html: list[str] = []
    if not profile.rules:
        sections_html.append(
            "<p class='empty-note'>This profile enforces <strong>no additional rules</strong> "
            "beyond base schema conformance.</p>"
        )
    else:
        for section, rules in _group_rules(profile):
            rows: list[str] = []
            for rule in rules:
                sev = _severity_value(rule.severity)
                scope_html = (
                    f"<code>{html.escape(rule.context)}</code> &rarr; <code>{html.escape(rule.target)}</code>"
                    if rule.context
                    else f"<code>{html.escape(rule.target)}</code>"
                )
                rows.append(
                    "<tr>"
                    f"<td><code>{html.escape(rule.id)}</code></td>"
                    f"<td>{scope_html}</td>"
                    f"<td><code>{html.escape(rule.rule)}</code></td>"
                    f"<td><span class='badge badge-{html.escape(sev)}'>{html.escape(sev)}</span></td>"
                    f"<td>{_format_constraints_html(rule)}</td>"
                    f"<td>{html.escape(rule.message)}</td>"
                    "</tr>"
                )
            sections_html.append(
                f"<h3>{html.escape(section)}</h3>"
                "<div class='table-wrap'><table>"
                "<thead><tr>"
                "<th>Rule ID</th><th>Scope / Target</th><th>Check</th>"
                "<th>Severity</th><th>Constraints</th><th>Message</th>"
                "</tr></thead>"
                f"<tbody>{''.join(rows)}</tbody>"
                "</table></div>"
            )

    vocab_html: list[str] = []
    long_enum_rules = [r for r in profile.rules if r.values is not None and len(r.values) > _INLINE_ENUM_LIMIT]
    if long_enum_rules:
        vocab_html.append("<h2>Controlled Vocabularies</h2>")
        for rule in long_enum_rules:
            values = rule.values or []
            cs_label = "case-sensitive" if rule.case_sensitive else "case-insensitive"
            scope_html = (
                f"<code>{html.escape(rule.context)}</code> &rarr; <code>{html.escape(rule.target)}</code>"
                if rule.context
                else f"<code>{html.escape(rule.target)}</code>"
            )
            items = "".join(f"<li><code>{html.escape(v)}</code></li>" for v in values)
            vocab_html.append(
                f"<section class='vocab-block' id='vocab-{html.escape(rule.id)}'>"
                f"<h3><code>{html.escape(rule.id)}</code></h3>"
                f"<p><strong>Target:</strong> {scope_html} &middot; "
                f"<strong>Matching:</strong> {cs_label} ({len(values)} values)</p>"
                f"<details><summary>Show all {len(values)} allowed values</summary>"
                f"<ul class='vocab-list'>{items}</ul></details>"
                "</section>"
            )

    subset_html: list[str] = []
    if profile.allowed_elements:
        sev = html.escape(profile.allowed_elements_severity.value)
        s_rows = "".join(
            "<tr>"
            f"<td><code>{html.escape(parent)}</code></td>"
            f"<td>{', '.join(f'<code>{html.escape(c)}</code>' for c in children)}</td>"
            "</tr>"
            for parent, children in profile.allowed_elements.items()
        )
        subset_html.append(
            "<h2>Allowed Element Subset (<code>allowed_elements</code>)</h2>"
            f"<p>Elements populated outside these allowlists emit "
            f"<span class='badge badge-{sev}'>{sev}</span> notices.</p>"
            "<div class='table-wrap'><table>"
            "<thead><tr><th>Parent Path</th><th>Allowed Child Elements</th></tr></thead>"
            f"<tbody>{s_rows}</tbody></table></div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} — DDI-Codebook Profile</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --card: #ffffff;
      --text: #0f172a;
      --muted: #475569;
      --border: #e2e8f0;
      --accent: #2563eb;
      --err-bg: #fee2e2;
      --err-fg: #991b1b;
      --warn-bg: #fef3c7;
      --warn-fg: #92400e;
      --info-bg: #dbeafe;
      --info-fg: #1e40af;
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 2rem;
      line-height: 1.5;
    }}
    main {{
      max-width: 1200px;
      margin: 0 auto;
    }}
    header {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1.5rem 2rem;
      margin-bottom: 1.5rem;
    }}
    h1 {{ margin: 0 0 0.5rem; font-size: 1.75rem; }}
    h2 {{
      margin: 2rem 0 0.75rem;
      font-size: 1.35rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.35rem;
    }}
    h3 {{ margin: 1.25rem 0 0.5rem; font-size: 1.05rem; color: var(--muted); }}
    .desc {{ color: var(--muted); margin: 0 0 1.25rem; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 0.75rem;
    }}
    .kpi {{
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.75rem 1rem;
    }}
    .kpi-label {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
    .kpi-value {{ font-size: 1.1rem; font-weight: 600; margin-top: 0.2rem; }}
    .table-wrap {{
      overflow-x: auto;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      margin-bottom: 1.25rem;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.875rem; }}
    th, td {{ text-align: left; padding: 0.6rem 0.75rem; border-bottom: 1px solid var(--border); vertical-align: top; }}
    th {{ background: #f1f5f9; font-weight: 600; white-space: nowrap; }}
    tr:last-child td {{ border-bottom: none; }}
    code {{
      background: #f1f5f9;
      padding: 0.1rem 0.3rem;
      border-radius: 4px;
      font-size: 0.82rem;
    }}
    .badge {{
      display: inline-block;
      padding: 0.15rem 0.5rem;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
    }}
    .badge-error {{ background: var(--err-bg); color: var(--err-fg); }}
    .badge-warning {{ background: var(--warn-bg); color: var(--warn-fg); }}
    .badge-info {{ background: var(--info-bg); color: var(--info-fg); }}
    .vocab-block {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.25rem;
      margin-bottom: 0.75rem;
    }}
    .vocab-block h3 {{ margin-top: 0; color: var(--text); }}
    summary {{ cursor: pointer; color: var(--accent); font-weight: 500; }}
    .vocab-list {{
      column-count: 3;
      column-gap: 1.5rem;
      padding-left: 1.25rem;
      margin: 0.75rem 0 0;
    }}
    .empty-note {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.25rem;
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>{title}</h1>
      {f"<p class='desc'>{desc}</p>" if desc else ""}
      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">Profile ID</div>
          <div class="kpi-value"><code>{html.escape(meta.id)}</code></div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Version</div>
          <div class="kpi-value">{html.escape(meta.version)}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Target Standard</div>
          <div class="kpi-value">{html.escape(meta.target_standard)}</div>
        </div>
        <div class="kpi"><div class="kpi-label">Total Rules</div><div class="kpi-value">{len(profile.rules)}</div></div>
        <div class="kpi"><div class="kpi-label">Errors</div><div class="kpi-value">{errors}</div></div>
        <div class="kpi"><div class="kpi-label">Warnings</div><div class="kpi-value">{warnings}</div></div>
        <div class="kpi"><div class="kpi-label">Info</div><div class="kpi-value">{infos}</div></div>
        <div class="kpi"><div class="kpi-label">Subset Allowlist</div><div class="kpi-value">{has_subset}</div></div>
      </div>
    </header>
    <h2>Validation Rules</h2>
    {"".join(sections_html)}
    {"".join(vocab_html)}
    {"".join(subset_html)}
  </main>
</body>
</html>
"""


def generate_builtin_profile_docs(output_dir: Path) -> list[Path]:
    """Generate MyST Markdown reference pages for all built-in DDI-Codebook profiles.

    Writes ``<output_dir>/<profile_id>.md`` for each built-in profile discovered
    via ``list_builtin_profiles()`` plus an ``index.md`` overview page with a
    comparison table and Sphinx ``{toctree}``.

    Args:
        output_dir: Destination directory (created if it does not exist).

    Returns:
        List of paths to all generated Markdown files.
    """
    from .runner import get_builtin_profile, list_builtin_profiles

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    profile_names = list_builtin_profiles()
    profiles: list[ProfileDefinition] = [get_builtin_profile(name) for name in profile_names]

    for prof in profiles:
        out_path = output_dir / f"{prof.profile.id}.md"
        out_path.write_text(profile_to_markdown(prof), encoding="utf-8")
        written.append(out_path)

    index_lines: list[str] = [
        "# Built-in DDI-Codebook Validation Profiles",
        "",
        "These reference pages are auto-generated from the declarative YAML files in "
        "`src/dartfx/ddi/ddicodebook/profiles/builtin/`.",
        "",
        "You can also inspect any built-in or custom YAML profile from the CLI:",
        "",
        "```bash",
        "# List all built-in profiles",
        "dartfx-ddi ddic-profile-info --list",
        "",
        "# Render a profile as Markdown (stdout) or standalone HTML",
        "dartfx-ddi ddic-profile-info wb-ihsn",
        "dartfx-ddi ddic-profile-info wb-ihsn --format html -o wb-ihsn.html",
        "```",
        "",
        "## Profile Comparison",
        "",
        "| Profile ID | Name | Target Standard | Rules | Errors | Warnings | Info | Subset Check |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]

    for prof in profiles:
        meta = prof.profile
        errors, warnings, infos = _count_by_severity(prof)
        subset = "Yes" if prof.allowed_elements else "No"
        index_lines.append(
            f"| [`{meta.id}`]({meta.id}.md) | {_escape_md_cell(meta.name)} | "
            f"{_escape_md_cell(meta.target_standard)} | {len(prof.rules)} | "
            f"{errors} | {warnings} | {infos} | {subset} |"
        )

    index_lines.extend(
        [
            "",
            "```{toctree}",
            ":maxdepth: 1",
            ":hidden:",
            "",
        ]
    )
    for prof in profiles:
        index_lines.append(prof.profile.id)
    index_lines.extend(["```", ""])

    index_path = output_dir / "index.md"
    index_path.write_text("\n".join(index_lines), encoding="utf-8")
    written.append(index_path)

    return written
