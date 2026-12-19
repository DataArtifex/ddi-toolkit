# DDI-C Archival Best Practices

Recommended practices for preservation, indexing, and FAIR data discovery.

## Summary

| Property | Value |
| --- | --- |
| **Profile ID** | `recommended` |
| **Version** | `1.0` |
| **Target Standard** | DDI-C 2.6 |
| **Total Rules** | 4 |
| **Errors (`required` / strict)** | 0 |
| **Warnings (`recommended`)** | 4 |
| **Info (`optional`)** | 0 |
| **Subset Allowlist** | No |

## Validation Rules

### Data File Description (fileDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `codebook.missing_filedscr` | `codeBook/fileDscr` | `min_count` | `warning` | min_count: `1` | Codebook has no FileDscr element |
| `codebook.filedscr.missing_id` | `codeBook/fileDscr` → `@ID` | `recommended` | `warning` | — | FileDscr element has no @ID attribute |

### Variables (dataDscr / var)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `codebook.no_variables` | `codeBook/dataDscr/var` | `min_count` | `warning` | min_count: `1` | Codebook has no variables |

### CodeBook Root & General

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `codebook.missing_id` | `codeBook/@ID` | `recommended` | `warning` | — | Codebook has no @ID attribute |
