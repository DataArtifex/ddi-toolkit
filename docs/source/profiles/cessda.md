# CESSDA DDI-Codebook Recommendations

Mandatory and recommended DDI-Codebook elements and attributes based on the CESSDA CDG Essex recommendations (cessda-rec.pdf) for cross-archive search and discovery, including English language requirements, ISO 3166 country codes, and ISO 8601 dates.

## Summary

| Property | Value |
| --- | --- |
| **Profile ID** | `cessda` |
| **Version** | `1.0` |
| **Target Standard** | DDI-C 2.6 |
| **Total Rules** | 68 |
| **Errors (`required` / strict)** | 25 |
| **Warnings (`recommended`)** | 42 |
| **Info (`optional`)** | 1 |
| **Subset Allowlist** | No |

## Validation Rules

### Document Description (docDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `cessda.docdscr.titl` | `codeBook/docDscr/citation/titlStmt/titl` | `required` | `error` | — | Document title (docDscr/citation/titlStmt/titl) is mandatory for CESSDA |
| `cessda.docdscr.partitl` | `codeBook/docDscr` → `citation/titlStmt/parTitl` | `recommended` | `warning` | — | Parallel document title (docDscr/citation/titlStmt/parTitl) is recommended for second language |
| `cessda.docdscr.idno` | `codeBook/docDscr/citation/titlStmt/IDNo` | `required` | `error` | — | Document identifier (docDscr/citation/titlStmt/IDNo) is mandatory for CESSDA |
| `cessda.docdscr.idno.agency` | `codeBook/docDscr/citation/titlStmt/IDNo` → `@agency` | `recommended` | `warning` | — | Document IDNo should specify @agency attribute |
| `cessda.docdscr.producer` | `codeBook/docDscr` → `citation/prodStmt/producer` | `recommended` | `warning` | — | Document producer (docDscr/citation/prodStmt/producer) is recommended |
| `cessda.docdscr.copyright` | `codeBook/docDscr` → `citation/prodStmt/copyright` | `recommended` | `warning` | — | Document copyright (docDscr/citation/prodStmt/copyright) is recommended |
| `cessda.docdscr.proddate` | `codeBook/docDscr/citation/prodStmt/prodDate` | `required` | `error` | — | Document production date (docDscr/citation/prodStmt/prodDate) is mandatory for CESSDA |
| `cessda.docdscr.distrbtr` | `codeBook/docDscr` → `citation/distStmt/distrbtr` | `recommended` | `warning` | — | Document distributor (docDscr/citation/distStmt/distrbtr) is recommended |
| `cessda.docdscr.biblcit` | `codeBook/docDscr` → `citation/biblCit` | `recommended` | `warning` | — | Document bibliographic citation (docDscr/citation/biblCit) is recommended |
| `cessda.docsrc.titl` | `codeBook/docDscr/docSrc` → `citation/titlStmt/titl` | `recommended` | `warning` | — | Source document title (docSrc/citation/titlStmt/titl) is recommended |
| `cessda.docsrc.idno` | `codeBook/docDscr/docSrc` → `citation/titlStmt/IDNo` | `recommended` | `warning` | — | Source document identifier (docSrc/citation/titlStmt/IDNo) is recommended |
| `cessda.docsrc.authenty` | `codeBook/docDscr/docSrc` → `citation/rspStmt/AuthEnty` | `recommended` | `warning` | — | Source document author (docSrc/citation/rspStmt/AuthEnty) is recommended |
| `cessda.docsrc.producer` | `codeBook/docDscr/docSrc` → `citation/prodStmt/producer` | `recommended` | `warning` | — | Source document producer (docSrc/citation/prodStmt/producer) is recommended |
| `cessda.docsrc.copyright` | `codeBook/docDscr/docSrc` → `citation/prodStmt/copyright` | `recommended` | `warning` | — | Source document copyright (docSrc/citation/prodStmt/copyright) is recommended |

### Study Description (stdyDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `cessda.stdydscr.titl` | `codeBook/stdyDscr/citation/titlStmt/titl` | `required` | `error` | — | Study title (stdyDscr/citation/titlStmt/titl) is mandatory in original language |
| `cessda.stdydscr.titl.english` | `codeBook/stdyDscr` → `citation/titlStmt/titl \| citation/titlStmt/parTitl` | `recommended` | `warning` | lang: `en` | An English study title (titl or parTitl with xml:lang='en') is expected for CESSDA discovery |
| `cessda.stdydscr.idno` | `codeBook/stdyDscr/citation/titlStmt/IDNo` | `required` | `error` | — | Study identifier (stdyDscr/citation/titlStmt/IDNo) is mandatory for CESSDA |
| `cessda.stdydscr.idno.agency` | `codeBook/stdyDscr/citation/titlStmt/IDNo` → `@agency` | `required` | `error` | — | Study IDNo must specify an @agency attribute |
| `cessda.stdydscr.authenty` | `codeBook/stdyDscr/citation/rspStmt/AuthEnty` | `required` | `error` | — | Study author / principal investigator (AuthEnty) is mandatory for CESSDA |
| `cessda.stdydscr.authenty.affiliation` | `codeBook/stdyDscr/citation/rspStmt/AuthEnty` → `@affiliation` | `recommended` | `warning` | — | Author affiliation (@affiliation) is recommended |
| `cessda.stdydscr.distrbtr` | `codeBook/stdyDscr/citation/distStmt/distrbtr` | `required` | `error` | — | Study distributor (stdyDscr/citation/distStmt/distrbtr) is mandatory for CESSDA |
| `cessda.stdydscr.sername` | `codeBook/stdyDscr` → `citation/serStmt/serName` | `recommended` | `warning` | — | Series name (serStmt/serName) is expected if the study belongs to a series |
| `cessda.stdydscr.sername.abbr` | `codeBook/stdyDscr/citation/serStmt/serName` → `@abbr` | `required` | `error` | — | Series name (serName) must specify an @abbr attribute |
| `cessda.stdydscr.version` | `codeBook/stdyDscr/citation/verStmt/version` | `required` | `error` | — | Study version (stdyDscr/citation/verStmt/version) is mandatory for CESSDA |
| `cessda.stdydscr.abstract` | `codeBook/stdyDscr/stdyInfo/abstract` | `required` | `error` | — | Study abstract (stdyDscr/stdyInfo/abstract) is mandatory for CESSDA |
| `cessda.stdydscr.abstract.english` | `codeBook/stdyDscr` → `stdyInfo/abstract` | `required` | `error` | lang: `en` | An English study abstract (abstract with xml:lang='en') is mandatory for CESSDA |
| `cessda.stdydscr.timeprd` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/timePrd` | `recommended` | `warning` | — | Time period (stdyInfo/sumDscr/timePrd) is expected when applicable |
| `cessda.stdydscr.timeprd.event` | `codeBook/stdyDscr/stdyInfo/sumDscr/timePrd` → `@event` | `pattern` | `error` | pattern: `^(start\|end\|single)$` | timePrd/@event should be 'start', 'end', or 'single' |
| `cessda.stdydscr.timeprd.date` | `codeBook/stdyDscr/stdyInfo/sumDscr/timePrd` → `@date` | `required` | `error` | — | timePrd must specify an ISO @date attribute |
| `cessda.stdydscr.timeprd.date_iso` | `codeBook/stdyDscr/stdyInfo/sumDscr/timePrd` → `@date` | `pattern` | `error` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | timePrd/@date must follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `cessda.stdydscr.colldate` | `codeBook/stdyDscr/stdyInfo/sumDscr/collDate` | `required` | `error` | — | Collection date (stdyInfo/sumDscr/collDate) is mandatory for CESSDA |
| `cessda.stdydscr.colldate.event` | `codeBook/stdyDscr/stdyInfo/sumDscr/collDate` → `@event` | `pattern` | `error` | pattern: `^(start\|end\|single)$` | collDate/@event should be 'start', 'end', or 'single' |
| `cessda.stdydscr.colldate.date` | `codeBook/stdyDscr/stdyInfo/sumDscr/collDate` → `@date` | `required` | `error` | — | collDate must specify an ISO @date attribute |
| `cessda.stdydscr.colldate.date_iso` | `codeBook/stdyDscr/stdyInfo/sumDscr/collDate` → `@date` | `pattern` | `error` | pattern: `^\d{4}(-\d{2}(-\d{2})?)?$` | collDate/@date must follow ISO 8601 format (YYYY, YYYY-MM, or YYYY-MM-DD) |
| `cessda.stdydscr.nation` | `codeBook/stdyDscr/stdyInfo/sumDscr/nation` | `required` | `error` | — | Country / nation (stdyInfo/sumDscr/nation) is mandatory for CESSDA |
| `cessda.stdydscr.nation.abbr` | `codeBook/stdyDscr/stdyInfo/sumDscr/nation` → `@abbr` | `required` | `error` | — | nation element must specify an ISO 3166 @abbr attribute |
| `cessda.stdydscr.nation.abbr_iso3166` | `codeBook/stdyDscr/stdyInfo/sumDscr/nation` → `@abbr` | `pattern` | `error` | pattern: `^[A-Z]{2,3}$` | nation/@abbr must be an uppercase ISO 3166 country code (e.g. 'FI', 'GB', 'FIN') |
| `cessda.stdydscr.weight` | `codeBook/stdyDscr` → `method/dataColl/weight` | `recommended` | `warning` | — | Weighting criteria (method/dataColl/weight) are expected when applicable |
| `cessda.stdydscr.producer` | `codeBook/stdyDscr` → `citation/prodStmt/producer` | `recommended` | `warning` | — | Study producer (stdyDscr/citation/prodStmt/producer) is recommended |
| `cessda.stdydscr.copyright` | `codeBook/stdyDscr` → `citation/prodStmt/copyright` | `recommended` | `warning` | — | Study copyright statement is recommended |
| `cessda.stdydscr.biblcit` | `codeBook/stdyDscr` → `citation/biblCit` | `recommended` | `warning` | — | Study bibliographic citation (biblCit) is recommended |
| `cessda.stdydscr.keyword` | `codeBook/stdyDscr` → `stdyInfo/subject/keyword` | `recommended` | `warning` | — | Subject keywords (stdyInfo/subject/keyword; ELSST mapped) are recommended |
| `cessda.stdydscr.keyword.vocab` | `codeBook/stdyDscr/stdyInfo/subject/keyword` → `@vocab` | `recommended` | `warning` | — | keyword should specify @vocab (e.g. ELSST) |
| `cessda.stdydscr.keyword.vocaburi` | `codeBook/stdyDscr/stdyInfo/subject/keyword` → `@vocabURI` | `recommended` | `warning` | — | keyword should specify @vocabURI |
| `cessda.stdydscr.topcclas` | `codeBook/stdyDscr` → `stdyInfo/subject/topcClas` | `recommended` | `warning` | — | Topic classification (stdyInfo/subject/topcClas) is recommended |
| `cessda.stdydscr.topcclas.vocab` | `codeBook/stdyDscr/stdyInfo/subject/topcClas` → `@vocab` | `recommended` | `warning` | — | topcClas should specify @vocab |
| `cessda.stdydscr.topcclas.vocaburi` | `codeBook/stdyDscr/stdyInfo/subject/topcClas` → `@vocabURI` | `recommended` | `warning` | — | topcClas should specify @vocabURI |
| `cessda.stdydscr.geogcover` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/geogCover` | `recommended` | `warning` | — | Geographic coverage (stdyInfo/sumDscr/geogCover) is recommended |
| `cessda.stdydscr.anlyunit` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/anlyUnit` | `recommended` | `warning` | — | Unit of analysis (stdyInfo/sumDscr/anlyUnit) is recommended |
| `cessda.stdydscr.universe` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/universe` | `recommended` | `warning` | — | Study universe (stdyInfo/sumDscr/universe) is recommended |
| `cessda.stdydscr.timemeth` | `codeBook/stdyDscr` → `method/dataColl/timeMeth` | `recommended` | `warning` | — | Time method (method/dataColl/timeMeth) is recommended |
| `cessda.stdydscr.datacollector` | `codeBook/stdyDscr` → `method/dataColl/dataCollector` | `recommended` | `warning` | — | Data collector (method/dataColl/dataCollector) is recommended |
| `cessda.stdydscr.sampproc` | `codeBook/stdyDscr` → `method/dataColl/sampProc` | `recommended` | `warning` | — | Sampling procedure (method/dataColl/sampProc) is recommended |
| `cessda.stdydscr.collmode` | `codeBook/stdyDscr` → `method/dataColl/collMode` | `recommended` | `warning` | — | Collection mode (method/dataColl/collMode) is recommended |
| `cessda.stdydscr.accsplac` | `codeBook/stdyDscr` → `dataAccs/setAvail/accsPlac` | `recommended` | `warning` | — | Access place / repository URI (dataAccs/setAvail/accsPlac) is recommended |
| `cessda.stdydscr.avlstatus` | `codeBook/stdyDscr` → `dataAccs/setAvail/avlStatus` | `recommended` | `warning` | — | Availability status (dataAccs/setAvail/avlStatus) is recommended |
| `cessda.stdydscr.collsize` | `codeBook/stdyDscr` → `dataAccs/setAvail/collSize` | `recommended` | `warning` | — | Collection size (dataAccs/setAvail/collSize) is recommended |
| `cessda.stdydscr.restrctn` | `codeBook/stdyDscr` → `dataAccs/useStmt/restrctn` | `recommended` | `warning` | — | Access/use restrictions (dataAccs/useStmt/restrctn) are recommended |

### Data File Description (fileDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `cessda.filedscr.filename` | `codeBook/fileDscr` → `fileTxt/fileName` | `required` | `error` | — | FileDscr must specify fileTxt/fileName |
| `cessda.filedscr.caseqnty` | `codeBook/fileDscr` → `fileTxt/dimensns/caseQnty` | `recommended` | `warning` | — | FileDscr should specify case count (dimensns/caseQnty) |
| `cessda.filedscr.varqnty` | `codeBook/fileDscr` → `fileTxt/dimensns/varQnty` | `recommended` | `warning` | — | FileDscr should specify variable count (dimensns/varQnty) |

### Variable Groups (varGrp)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `cessda.datadscr.vargrp` | `codeBook/dataDscr/varGrp` | `recommended` | `warning` | — | Variable groups (dataDscr/varGrp) are recommended |
| `cessda.vargrp.labl` | `codeBook/dataDscr/varGrp` → `labl` | `recommended` | `warning` | — | Variable group (varGrp) should have a label (labl) |

### Variables (dataDscr / var)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `cessda.datadscr.has_variables` | `codeBook/dataDscr/var` | `min_count` | `error` | min_count: `1` | Codebook must include variable descriptions (dataDscr/var) |
| `cessda.var.labl_coverage` | `codeBook/dataDscr/var` → `labl` | `min_coverage` | `error` | min_coverage: `100.0%` | All variables must have a label (labl) |
| `cessda.var.qstn_coverage` | `codeBook/dataDscr/var` → `qstn` | `min_coverage` | `warning` | min_coverage: `50.0%` | Variables should include question text (qstn) |
| `cessda.var.sumstat_coverage` | `codeBook/dataDscr/var` → `sumStat` | `min_coverage` | `warning` | min_coverage: `50.0%` | Variables should include summary statistics (sumStat) |
| `cessda.var.verstmt_coverage` | `codeBook/dataDscr/var` → `verStmt` | `min_coverage` | `info` | min_coverage: `50.0%` | Variables may include version statements (verStmt) |
