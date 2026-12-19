# DDI-CDI / CDIF Readiness Profile

Requirements needed to convert DDI-Codebook into DDI-CDI / CDIF RDF.

## Summary

| Property | Value |
| --- | --- |
| **Profile ID** | `cdif` |
| **Version** | `1.0` |
| **Target Standard** | DDI-C 2.6 |
| **Total Rules** | 4 |
| **Errors (`required` / strict)** | 3 |
| **Warnings (`recommended`)** | 1 |
| **Info (`optional`)** | 0 |
| **Subset Allowlist** | No |

## Validation Rules

### Data File Description (fileDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `codebook.missing_filedscr` | `codeBook/fileDscr` | `min_count` | `error` | min_count: `1` | Codebook has no FileDscr element |
| `codebook.filedscr.missing_id` | `codeBook/fileDscr` → `@ID` | `required` | `error` | — | FileDscr element has no @ID attribute |

### Variables (dataDscr / var)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `codebook.no_variables` | `codeBook/dataDscr/var` | `min_count` | `warning` | min_count: `1` | Codebook has no variables |

### CodeBook Root & General

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `codebook.missing_id` | `codeBook/@ID` | `required` | `error` | — | Codebook has no @ID attribute |
