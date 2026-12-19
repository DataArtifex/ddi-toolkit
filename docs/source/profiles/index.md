# Built-in DDI-Codebook Validation Profiles

These reference pages are auto-generated from the declarative YAML files in `src/dartfx/ddi/ddicodebook/profiles/builtin/`.

You can also inspect any built-in or custom YAML profile from the CLI:

```bash
# List all built-in profiles
dartfx-ddi ddic-profile-info --list

# Render a profile as Markdown (stdout) or standalone HTML
dartfx-ddi ddic-profile-info wb-ihsn
dartfx-ddi ddic-profile-info wb-ihsn --format html -o wb-ihsn.html
```

## Profile Comparison

| Profile ID | Name | Target Standard | Rules | Errors | Warnings | Info | Subset Check |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| [`cdif`](cdif.md) | DDI-CDI / CDIF Readiness Profile | DDI-C 2.6 | 4 | 3 | 1 | 0 | No |
| [`cessda`](cessda.md) | CESSDA DDI-Codebook Recommendations | DDI-C 2.6 | 68 | 25 | 42 | 1 | No |
| [`ddi-lite`](ddi-lite.md) | DDI-Codebook Lite | DDI-C 2.6 | 51 | 2 | 45 | 4 | Yes |
| [`recommended`](recommended.md) | DDI-C Archival Best Practices | DDI-C 2.6 | 4 | 0 | 4 | 0 | No |
| [`schema`](schema.md) | Base DDI-C 2.6 Schema Conformance | DDI-C 2.6 | 0 | 0 | 0 | 0 | No |
| [`wb-ihsn`](wb-ihsn.md) | World Bank / IHSN DDI-Codebook Profile | DDI-C 2.5 / 2.6 | 50 | 9 | 41 | 0 | No |

```{toctree}
:maxdepth: 1
:hidden:

cdif
cessda
ddi-lite
recommended
schema
wb-ihsn
```
