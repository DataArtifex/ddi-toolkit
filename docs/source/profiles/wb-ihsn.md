# World Bank / IHSN DDI-Codebook Profile

Validation profile derived from the canonical World Bank / IHSN JSON schemas (ddi-schema.json, datafile-schema.json, variable-schema.json, variable-group-schema.json) and survey_template_ihsn_2.5_v1.json in worldbank/metadata-editor. Compatible with both DDI-Codebook 2.5 and 2.6. Format and controlled-vocabulary rules formalized from template help_text and embedded enums are emitted as warnings.

## Summary

| Property | Value |
| --- | --- |
| **Profile ID** | `wb-ihsn` |
| **Version** | `1.0` |
| **Target Standard** | DDI-C 2.5 / 2.6 |
| **Total Rules** | 50 |
| **Errors (`required` / strict)** | 9 |
| **Warnings (`recommended`)** | 41 |
| **Info (`optional`)** | 0 |
| **Subset Allowlist** | No |

## Validation Rules

### Document Description (docDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `wb_ihsn.docdscr.present` | `codeBook/docDscr` | `min_count` | `warning` | min_count: `1` | Document Description (docDscr) is recommended for metadata provenance and versioning |
| `wb_ihsn.docdscr.producer` | `codeBook/docDscr` → `citation/prodStmt/producer` | `recommended` | `warning` | — | Metadata producer (docDscr/citation/prodStmt/producer) is recommended by the IHSN template |
| `wb_ihsn.docdscr.proddate` | `codeBook/docDscr` → `citation/prodStmt/prodDate` | `recommended` | `warning` | — | Metadata production date (docDscr/citation/prodStmt/prodDate) is recommended by the IHSN template |
| `wb_ihsn.docdscr.idno.no_whitespace` | `codeBook/docDscr/citation/titlStmt/IDNo` → `.` | `pattern` | `warning` | pattern: `^\S+$` | Document IDNo should not contain whitespace (IHSN convention) |
| `wb_ihsn.docdscr.proddate.iso8601` | `codeBook/docDscr/citation/prodStmt/prodDate` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | Document prodDate/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `wb_ihsn.docdscr.version.iso8601` | `codeBook/docDscr/citation/verStmt/version` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | Document version/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |

### Study Description (stdyDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `wb_ihsn.stdydscr.titl` | `codeBook/stdyDscr/citation/titlStmt` → `titl` | `required` | `error` | — | Study title (stdyDscr/citation/titlStmt/titl) is required by the World Bank / IHSN profile |
| `wb_ihsn.stdydscr.idno` | `codeBook/stdyDscr/citation/titlStmt` → `IDNo` | `required` | `error` | — | Study primary identifier (stdyDscr/citation/titlStmt/IDNo) is required by the World Bank / IHSN profile |
| `wb_ihsn.stdydscr.authenty` | `codeBook/stdyDscr` → `citation/rspStmt/AuthEnty` | `recommended` | `warning` | — | Authoring entity / principal investigator (AuthEnty) is recommended |
| `wb_ihsn.stdydscr.abstract` | `codeBook/stdyDscr` → `stdyInfo/abstract` | `recommended` | `warning` | — | Study abstract (stdyInfo/abstract) is recommended by the IHSN template |
| `wb_ihsn.stdydscr.keywords` | `codeBook/stdyDscr` → `stdyInfo/subject/keyword` | `recommended` | `warning` | — | Study keywords (stdyInfo/subject/keyword) are recommended by the IHSN template |
| `wb_ihsn.stdydscr.nation` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/nation` | `recommended` | `warning` | — | Country / nation (stdyInfo/sumDscr/nation) is recommended by the IHSN template |
| `wb_ihsn.stdydscr.colldate` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/collDate` | `recommended` | `warning` | — | Data collection dates (stdyInfo/sumDscr/collDate) are recommended by the IHSN template |
| `wb_ihsn.stdydscr.geogcover` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/geogCover` | `recommended` | `warning` | — | Geographic coverage description (stdyInfo/sumDscr/geogCover) is recommended |
| `wb_ihsn.stdydscr.universe` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/universe` | `recommended` | `warning` | — | Study universe (stdyInfo/sumDscr/universe) is recommended |
| `wb_ihsn.stdydscr.datakind` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/dataKind` | `recommended` | `warning` | — | Kind of data (stdyInfo/sumDscr/dataKind) is recommended |
| `wb_ihsn.stdydscr.sampproc` | `codeBook/stdyDscr` → `method/dataColl/sampProc` | `recommended` | `warning` | — | Sampling procedure (method/dataColl/sampProc) is recommended |
| `wb_ihsn.stdydscr.collmode` | `codeBook/stdyDscr` → `method/dataColl/collMode` | `recommended` | `warning` | — | Mode of data collection (method/dataColl/collMode) is recommended |
| `wb_ihsn.stdydscr.idno.no_whitespace` | `codeBook/stdyDscr/citation/titlStmt/IDNo` → `.` | `pattern` | `warning` | pattern: `^\S+$` | Study Primary IDNo should not contain whitespace (IHSN convention) |
| `wb_ihsn.stdydscr.version.iso8601` | `codeBook/stdyDscr/citation/verStmt/version` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | Study version/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `wb_ihsn.stdydscr.depdate.iso8601` | `codeBook/stdyDscr/citation/distStmt/depDate` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | Deposit date depDate/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `wb_ihsn.stdydscr.distdate.iso8601` | `codeBook/stdyDscr/citation/distStmt/distDate` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | Distribution date distDate/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `wb_ihsn.stdydscr.timeprd.iso8601` | `codeBook/stdyDscr/stdyInfo/sumDscr/timePrd` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | timePrd/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `wb_ihsn.stdydscr.colldate.iso8601` | `codeBook/stdyDscr/stdyInfo/sumDscr/collDate` → `@date` | `pattern` | `warning` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | collDate/@date should follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `wb_ihsn.stdydscr.timeprd.event` | `codeBook/stdyDscr/stdyInfo/sumDscr/timePrd` → `@event` | `enum` | `warning` | values: `start`, `end`, `single` | timePrd/@event should be one of: start, end, single |
| `wb_ihsn.stdydscr.colldate.event` | `codeBook/stdyDscr/stdyInfo/sumDscr/collDate` → `@event` | `enum` | `warning` | values: `start`, `end`, `single` | collDate/@event should be one of: start, end, single |
| `wb_ihsn.stdydscr.nation.iso3166` | `codeBook/stdyDscr/stdyInfo/sumDscr/nation` → `@abbr` | `pattern` | `warning` | pattern: `^[A-Z]{2,3}$` | nation/@abbr should be an uppercase ISO 3166 2- or 3-letter country code (e.g. 'KEN', 'KE') |
| `wb_ihsn.stdydscr.accsplac.uri` | `codeBook/stdyDscr/dataAccs/setAvail/accsPlac` → `@URI` | `pattern` | `warning` | pattern: `^https?://\S+$` | accsPlac/@URI should be a valid HTTP(S) URL |
| `wb_ihsn.stdydscr.contact.uri` | `codeBook/stdyDscr/citation/distStmt/contact` → `@URI` | `pattern` | `warning` | pattern: `^https?://\S+$` | contact/@URI should be a valid HTTP(S) URL |
| `wb_ihsn.stdydscr.distrbtr.uri` | `codeBook/stdyDscr/citation/distStmt/distrbtr` → `@URI` | `pattern` | `warning` | pattern: `^https?://\S+$` | distrbtr/@URI should be a valid HTTP(S) URL |
| `wb_ihsn.stdydscr.sername.vocab` | `codeBook/stdyDscr/citation/serStmt/serName` → `.` | `enum` | `warning` | 86 allowed values (case-insensitive) — see Controlled Vocabularies below | serStmt/serName should use a value from the IHSN Study Type vocabulary (code or label) |
| `wb_ihsn.stdydscr.datakind.vocab` | `codeBook/stdyDscr/stdyInfo/sumDscr/dataKind` → `.` | `enum` | `warning` | 18 allowed values (case-insensitive) — see Controlled Vocabularies below | sumDscr/dataKind should use a value from the IHSN Kind of Data vocabulary (code or label) |
| `wb_ihsn.stdydscr.timemeth.vocab` | `codeBook/stdyDscr/method/dataColl/timeMeth` → `.` | `enum` | `warning` | 8 allowed values (case-insensitive) — see Controlled Vocabularies below | method/dataColl/timeMeth should use a value from the IHSN Time Method vocabulary (code or label) |
| `wb_ihsn.stdydscr.collmode.vocab` | `codeBook/stdyDscr/method/dataColl/collMode` → `.` | `enum` | `warning` | 16 allowed values (case-insensitive) — see Controlled Vocabularies below | method/dataColl/collMode should use a value from the IHSN Mode of Data Collection vocabulary (code or label) |

### Data File Description (fileDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `wb_ihsn.filedscr.id` | `codeBook/fileDscr` → `@ID` | `required` | `error` | — | Data file @ID (file_id) is required by datafile-schema.json and the IHSN template |
| `wb_ihsn.filedscr.filename` | `codeBook/fileDscr` → `fileTxt/fileName` | `required` | `error` | — | Data file name (fileTxt/fileName) is required by datafile-schema.json and the IHSN template |
| `wb_ihsn.filedscr.caseqnty.numeric` | `codeBook/fileDscr/fileTxt/dimensns/caseQnty` → `.` | `pattern` | `warning` | pattern: `^\d+$` | fileTxt/dimensns/caseQnty should be a non-negative integer |
| `wb_ihsn.filedscr.varqnty.numeric` | `codeBook/fileDscr/fileTxt/dimensns/varQnty` → `.` | `pattern` | `warning` | pattern: `^\d+$` | fileTxt/dimensns/varQnty should be a non-negative integer |

### Variable Groups (varGrp)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `wb_ihsn.vargrp.id` | `codeBook/dataDscr/varGrp` → `@ID` | `required` | `error` | — | Variable group @ID (vgid) is required by variable-group-schema.json |
| `wb_ihsn.vargrp.type.vocab` | `codeBook/dataDscr/varGrp` → `@type` | `enum` | `warning` | 15 allowed values (case-insensitive) — see Controlled Vocabularies below | varGrp/@type should use a DDI-C / IHSN variable group type (prefer 'multipleResp' over 'multiResp') |

### Variables (dataDscr / var)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `wb_ihsn.var.id` | `codeBook/dataDscr/var` → `@ID` | `required` | `error` | — | Variable @ID (vid) is required by variable-schema.json and the IHSN template |
| `wb_ihsn.var.files` | `codeBook/dataDscr/var` → `@files` | `required` | `error` | — | Variable @files (file_id) is required by variable-schema.json and the IHSN template |
| `wb_ihsn.var.name` | `codeBook/dataDscr/var` → `@name` | `required` | `error` | — | Variable @name is required by variable-schema.json and the IHSN template |
| `wb_ihsn.var.labl` | `codeBook/dataDscr/var` → `labl` | `required` | `error` | — | Variable label (var/labl) is required by the canonical variable-schema.json |
| `wb_ihsn.var.location.startpos.numeric` | `codeBook/dataDscr/var/location` → `@StartPos` | `pattern` | `warning` | pattern: `^\d+$` | var/location/@StartPos should be a non-negative integer |
| `wb_ihsn.var.location.endpos.numeric` | `codeBook/dataDscr/var/location` → `@EndPos` | `pattern` | `warning` | pattern: `^\d+$` | var/location/@EndPos should be a non-negative integer |
| `wb_ihsn.var.location.width.numeric` | `codeBook/dataDscr/var/location` → `@width` | `pattern` | `warning` | pattern: `^\d+$` | var/location/@width should be a non-negative integer |
| `wb_ihsn.var.location.recsegno.numeric` | `codeBook/dataDscr/var/location` → `@RecSegNo` | `pattern` | `warning` | pattern: `^\d+$` | var/location/@RecSegNo should be a non-negative integer |
| `wb_ihsn.var.intrvl.vocab` | `codeBook/dataDscr/var` → `@intrvl` | `enum` | `warning` | values: `discrete`, `contin`, `disc`, `cont` (case-insensitive) | var/@intrvl should be 'discrete'/'contin' (DDI-C XSD) or 'disc'/'cont' (IHSN template) |
| `wb_ihsn.var.wgt.vocab` | `codeBook/dataDscr/var` → `@wgt` | `enum` | `warning` | values: `wgt`, `not-wgt`, `0`, `1` (case-insensitive) | var/@wgt should be 'wgt'/'not-wgt' (DDI-C XSD) or '1'/'0' (IHSN template) |

## Controlled Vocabularies

### `wb_ihsn.stdydscr.sername.vocab`

- **Target:** `codeBook/stdyDscr/citation/serStmt/serName` → `.`
- **Matching:** case-insensitive (86 values)

<details>
<summary>Show all 86 allowed values</summary>

- `hh/123-1`
- `1-2-3 Survey, phase 1`
- `hh/123-2`
- `1-2-3 Survey, phase 2`
- `hh/123-3`
- `1-2-3 Survey, phase 3`
- `ad/hea`
- `Administrative Records, Health`
- `ad/edu`
- `Administrative Records, Education`
- `ad/oth`
- `Administrative Records, Other`
- `ag/census`
- `Agricultural Census`
- `ag/oth`
- `Agricultural Survey`
- `hh/cls`
- `Child Labor Survey`
- `hh/cwiq`
- `Core Welfare Indicators Questionnaire`
- `hh/dhs`
- `Demographic and Health Survey`
- `hh/dhs-1`
- `Demographic and Health Survey, Round 1`
- `hh/dhs-2`
- `Demographic and Health Survey, Round 2`
- `hh/dhs-3`
- `Demographic and Health Survey, Round 3`
- `hh/dhs-4`
- `Demographic and Health Survey, Round 4`
- `hh/dhs-5`
- `Demographic and Health Survey, Round 5`
- `hh/dhs-6`
- `Demographic and Health Survey, Round 6`
- `hh/dhs-7`
- `Demographic and Health Survey, Round 7`
- `en/oth`
- `Enterprise Survey`
- `en/census`
- `Enterprise Census`
- `hh/ies`
- `Income/Expenditure/Household Survey`
- `hh/iss`
- `Informal Sector Survey`
- `hh/is`
- `Integrated Survey (non-LSMS)`
- `hh/mics-1`
- `Multiple Indicator Cluster Survey, Round 1`
- `hh/mics-2`
- `Multiple Indicator Cluster Survey, Round 2`
- `hh/mics-3`
- `Multiple Indicator Cluster Survey, Round 3`
- `hh/mics-4`
- `Multiple Indicator Cluster Survey, Round 4`
- `hh/mics5`
- `Multiple Indicator Cluster Survey, Round 5`
- `hh/mics6`
- `Multiple Indicator Cluster Survey, Round 6`
- `hh/mics7`
- `Multiple Indicator Cluster Survey, Round 7`
- `hh/lfs`
- `Labor Force Survey`
- `hh/lsms`
- `Living Standards Measurement Study`
- `hh/hea`
- `Other Household Health Survey`
- `hh/oth`
- `Other Household Survey`
- `hh/prc`
- `Price Survey`
- `hh/ps`
- `Priority Survey`
- `hh/popcen`
- `Population and Housing Census`
- `sf/hh`
- `Sample Frame, Households`
- `sf/en`
- `Sample Frame, Enterprises`
- `hh/spa`
- `Service Provision Assessments`
- `hh/sems`
- `Socio-Economic/Monitoring Survey`
- `hh/simpoc`
- `Statistical Info. & Monitoring Prog.`
- `hh/wfs`
- `World Fertility Survey`

</details>

### `wb_ihsn.stdydscr.datakind.vocab`

- **Target:** `codeBook/stdyDscr/stdyInfo/sumDscr/dataKind` → `.`
- **Matching:** case-insensitive (18 values)

<details>
<summary>Show all 18 allowed values</summary>

- `ssd`
- `Sample survey data`
- `cen`
- `Census/enumeration data`
- `adm`
- `Administrative records data`
- `agg`
- `Aggregate data`
- `cli`
- `Clinical data`
- `evn`
- `Event/transaction data`
- `obs`
- `Observation data/ratings`
- `pro`
- `Process-produced data`
- `tbd`
- `Time budget diaries`

</details>

### `wb_ihsn.stdydscr.timemeth.vocab`

- **Target:** `codeBook/stdyDscr/method/dataColl/timeMeth` → `.`
- **Matching:** case-insensitive (8 values)

<details>
<summary>Show all 8 allowed values</summary>

- `pan_svy`
- `Panel survey`
- `crs_svy`
- `Cross-section`
- `trd_svy`
- `Trend study`
- `tim_ser`
- `Time-series`

</details>

### `wb_ihsn.stdydscr.collmode.vocab`

- **Target:** `codeBook/stdyDscr/method/dataColl/collMode` → `.`
- **Matching:** case-insensitive (16 values)

<details>
<summary>Show all 16 allowed values</summary>

- `cati`
- `Computer-aided telephone interviews`
- `capi`
- `Face-to-face computer-assisted interviews`
- `papi`
- `Face-to-face paper and pen interview`
- `mail`
- `Mail questionnaire`
- `sensor`
- `Measurement by sensor`
- `web`
- `Self-administered web forms`
- `tel`
- `Telephone interview`
- `other`
- `Other`

</details>

### `wb_ihsn.vargrp.type.vocab`

- **Target:** `codeBook/dataDscr/varGrp` → `@type`
- **Matching:** case-insensitive (15 values)

<details>
<summary>Show all 15 allowed values</summary>

- `subject`
- `section`
- `multipleResp`
- `multiResp`
- `grid`
- `display`
- `repetition`
- `version`
- `iteration`
- `analysis`
- `pragmatic`
- `record`
- `file`
- `randomized`
- `other`

</details>
