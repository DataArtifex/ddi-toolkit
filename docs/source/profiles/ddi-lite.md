# DDI-Codebook Lite

Lightweight DDI-Codebook profile based on the DDI Alliance DDI Lite recommended element subset for core data documentation and discovery, with informational notices for elements outside the DDI Lite subset.

## Summary

| Property | Value |
| --- | --- |
| **Profile ID** | `ddi-lite` |
| **Version** | `1.0` |
| **Target Standard** | DDI-C 2.6 |
| **Total Rules** | 51 |
| **Errors (`required` / strict)** | 2 |
| **Warnings (`recommended`)** | 45 |
| **Info (`optional`)** | 4 |
| **Subset Allowlist** | Yes |

## Validation Rules

### Document Description (docDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `ddilite.docdscr.present` | `codeBook/docDscr` | `min_count` | `warning` | min_count: `1` | Document Description (docDscr) is recommended by DDI Lite |
| `ddilite.docdscr.titl` | `codeBook/docDscr` → `citation/titlStmt/titl` | `recommended` | `warning` | — | Document title (docDscr/citation/titlStmt/titl) is recommended |
| `ddilite.docdscr.idno` | `codeBook/docDscr` → `citation/titlStmt/IDNo` | `recommended` | `warning` | — | Document identifier (docDscr/citation/titlStmt/IDNo) is recommended |
| `ddilite.docdscr.producer` | `codeBook/docDscr` → `citation/prodStmt/producer` | `recommended` | `warning` | — | Document producer (docDscr/citation/prodStmt/producer) is recommended |
| `ddilite.docdscr.proddate` | `codeBook/docDscr` → `citation/prodStmt/prodDate` | `recommended` | `warning` | — | Document production date (docDscr/citation/prodStmt/prodDate) is recommended |
| `ddilite.docdscr.proddate.date` | `codeBook/docDscr/citation/prodStmt/prodDate` → `@date` | `recommended` | `warning` | — | Document prodDate should carry a @date attribute |
| `ddilite.docdscr.software.version` | `codeBook/docDscr/citation/prodStmt/software` → `@version` | `recommended` | `warning` | — | Document software element should carry a @version attribute |
| `ddilite.docdscr.version` | `codeBook/docDscr` → `citation/verStmt/version` | `recommended` | `warning` | — | Document version statement (docDscr/citation/verStmt/version) is recommended |
| `ddilite.docdscr.version.date` | `codeBook/docDscr/citation/verStmt/version` → `@date` | `recommended` | `warning` | — | Document version should carry a @date attribute |

### Study Description (stdyDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `ddilite.stdydscr.titl` | `codeBook/stdyDscr` → `citation/titlStmt/titl` | `required` | `error` | — | Study title (stdyDscr/citation/titlStmt/titl) is required |
| `ddilite.stdydscr.idno` | `codeBook/stdyDscr` → `citation/titlStmt/IDNo` | `recommended` | `warning` | — | Study identifier (stdyDscr/citation/titlStmt/IDNo) is recommended |
| `ddilite.stdydscr.authenty` | `codeBook/stdyDscr` → `citation/rspStmt/AuthEnty` | `recommended` | `warning` | — | Study author / principal investigator (AuthEnty) is recommended |
| `ddilite.stdydscr.authenty.affiliation` | `codeBook/stdyDscr/citation/rspStmt/AuthEnty` → `@affiliation` | `optional` | `info` | — | Author affiliation (@affiliation) is recommended when available |
| `ddilite.stdydscr.producer` | `codeBook/stdyDscr` → `citation/prodStmt/producer` | `recommended` | `warning` | — | Study producer (stdyDscr/citation/prodStmt/producer) is recommended |
| `ddilite.stdydscr.proddate` | `codeBook/stdyDscr` → `citation/prodStmt/prodDate` | `recommended` | `warning` | — | Study production date (stdyDscr/citation/prodStmt/prodDate) is recommended |
| `ddilite.stdydscr.proddate.date` | `codeBook/stdyDscr/citation/prodStmt/prodDate` → `@date` | `recommended` | `warning` | — | Study prodDate should carry a @date attribute |
| `ddilite.stdydscr.copyright` | `codeBook/stdyDscr` → `citation/prodStmt/copyright` | `optional` | `info` | — | Study copyright statement is part of DDI Lite |
| `ddilite.stdydscr.fundag` | `codeBook/stdyDscr` → `citation/prodStmt/fundAg` | `optional` | `info` | — | Funding agency (fundAg) is part of DDI Lite |
| `ddilite.stdydscr.distrbtr` | `codeBook/stdyDscr` → `citation/distStmt/distrbtr` | `recommended` | `warning` | — | Study distributor (stdyDscr/citation/distStmt/distrbtr) is recommended |
| `ddilite.stdydscr.distdate` | `codeBook/stdyDscr` → `citation/distStmt/distDate` | `recommended` | `warning` | — | Study distribution date (distDate) is recommended |
| `ddilite.stdydscr.distdate.date` | `codeBook/stdyDscr/citation/distStmt/distDate` → `@date` | `recommended` | `warning` | — | Study distDate should carry a @date attribute |
| `ddilite.stdydscr.version` | `codeBook/stdyDscr` → `citation/verStmt/version` | `recommended` | `warning` | — | Study version (stdyDscr/citation/verStmt/version) is recommended |
| `ddilite.stdydscr.version.date` | `codeBook/stdyDscr/citation/verStmt/version` → `@date` | `recommended` | `warning` | — | Study version should carry a @date attribute |
| `ddilite.stdydscr.biblcit` | `codeBook/stdyDscr` → `citation/biblCit` | `recommended` | `warning` | — | Bibliographic citation (biblCit) is recommended |
| `ddilite.stdydscr.keyword` | `codeBook/stdyDscr` → `stdyInfo/subject/keyword` | `recommended` | `warning` | — | Subject keywords (stdyInfo/subject/keyword) are recommended |
| `ddilite.stdydscr.abstract` | `codeBook/stdyDscr` → `stdyInfo/abstract` | `recommended` | `warning` | — | Study abstract (stdyInfo/abstract) is recommended |
| `ddilite.stdydscr.timeprd` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/timePrd` | `recommended` | `warning` | — | Time period covered (stdyInfo/sumDscr/timePrd) is recommended |
| `ddilite.stdydscr.colldate` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/collDate` | `recommended` | `warning` | — | Data collection dates (stdyInfo/sumDscr/collDate) are recommended |
| `ddilite.stdydscr.nation` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/nation` | `recommended` | `warning` | — | Country / nation covered (stdyInfo/sumDscr/nation) is recommended |
| `ddilite.stdydscr.geogcover` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/geogCover` | `recommended` | `warning` | — | Geographic coverage (stdyInfo/sumDscr/geogCover) is recommended |
| `ddilite.stdydscr.anlyunit` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/anlyUnit` | `recommended` | `warning` | — | Unit of analysis (stdyInfo/sumDscr/anlyUnit) is recommended |
| `ddilite.stdydscr.universe` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/universe` | `recommended` | `warning` | — | Study universe (stdyInfo/sumDscr/universe) is recommended |
| `ddilite.stdydscr.datakind` | `codeBook/stdyDscr` → `stdyInfo/sumDscr/dataKind` | `recommended` | `warning` | — | Kind of data (stdyInfo/sumDscr/dataKind) is recommended |
| `ddilite.stdydscr.timemeth` | `codeBook/stdyDscr` → `method/dataColl/timeMeth` | `recommended` | `warning` | — | Time method (method/dataColl/timeMeth) is recommended |
| `ddilite.stdydscr.datacollector` | `codeBook/stdyDscr` → `method/dataColl/dataCollector` | `recommended` | `warning` | — | Data collector (method/dataColl/dataCollector) is recommended |
| `ddilite.stdydscr.sampproc` | `codeBook/stdyDscr` → `method/dataColl/sampProc` | `recommended` | `warning` | — | Sampling procedure (method/dataColl/sampProc) is recommended |
| `ddilite.stdydscr.collmode` | `codeBook/stdyDscr` → `method/dataColl/collMode` | `recommended` | `warning` | — | Mode of data collection (method/dataColl/collMode) is recommended |
| `ddilite.stdydscr.setavail` | `codeBook/stdyDscr` → `dataAccs/setAvail` | `recommended` | `warning` | — | Data set availability (dataAccs/setAvail) is recommended |
| `ddilite.stdydscr.restrctn` | `codeBook/stdyDscr` → `dataAccs/useStmt/restrctn` | `recommended` | `warning` | — | Access/use restrictions (dataAccs/useStmt/restrctn) are recommended |

### Data File Description (fileDscr)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `ddilite.filedscr.present` | `codeBook/fileDscr` | `min_count` | `warning` | min_count: `1` | At least one file description (fileDscr) is recommended |
| `ddilite.filedscr.filename` | `codeBook/fileDscr` → `fileTxt/fileName` | `recommended` | `warning` | — | FileDscr should specify fileTxt/fileName |
| `ddilite.filedscr.caseqnty` | `codeBook/fileDscr` → `fileTxt/dimensns/caseQnty` | `recommended` | `warning` | — | FileDscr should specify case count (dimensns/caseQnty) |
| `ddilite.filedscr.varqnty` | `codeBook/fileDscr` → `fileTxt/dimensns/varQnty` | `recommended` | `warning` | — | FileDscr should specify variable count (dimensns/varQnty) |
| `ddilite.filedscr.filetype` | `codeBook/fileDscr` → `fileTxt/fileType` | `recommended` | `warning` | — | FileDscr should specify file type (fileTxt/fileType) |

### Variables (dataDscr / var)

| Rule ID | Scope / Target | Check | Severity | Constraints | Message |
| --- | --- | --- | --- | --- | --- |
| `ddilite.datadscr.has_variables` | `codeBook/dataDscr/var` | `min_count` | `warning` | min_count: `1` | Codebook has no variable descriptions (dataDscr/var) |
| `ddilite.var.name_coverage` | `codeBook/dataDscr/var` → `@name` | `min_coverage` | `error` | min_coverage: `100.0%` | All variables must have a @name attribute |
| `ddilite.var.labl_coverage` | `codeBook/dataDscr/var` → `labl` | `min_coverage` | `warning` | min_coverage: `80.0%` | Variables should have descriptive labels (labl) |
| `ddilite.var.varformat_coverage` | `codeBook/dataDscr/var` → `varFormat` | `min_coverage` | `warning` | min_coverage: `80.0%` | Variables should declare format (varFormat) |
| `ddilite.var.qstn_coverage` | `codeBook/dataDscr/var` → `qstn` | `min_coverage` | `info` | min_coverage: `50.0%` | Variables should include question text (qstn) when applicable |
| `ddilite.catgry.catvalu` | `codeBook/dataDscr/var/catgry` → `catValu` | `recommended` | `warning` | — | Category (catgry) should have a catValu |
| `ddilite.catgry.labl` | `codeBook/dataDscr/var/catgry` → `labl` | `recommended` | `warning` | — | Category (catgry) should have a label (labl) |

## Allowed Element Subset (`allowed_elements`)

Elements populated outside these allowlists emit `info` notices.

| Parent Path | Allowed Child Elements |
| --- | --- |
| `codeBook` | `docDscr`, `stdyDscr`, `fileDscr`, `dataDscr`, `otherMat` |
| `codeBook/docDscr` | `citation`, `notes` |
| `codeBook/docDscr/citation` | `titlStmt`, `prodStmt`, `verStmt` |
| `codeBook/docDscr/citation/titlStmt` | `titl`, `IDNo` |
| `codeBook/docDscr/citation/prodStmt` | `producer`, `copyright`, `prodDate`, `software` |
| `codeBook/docDscr/citation/verStmt` | `version`, `notes` |
| `codeBook/stdyDscr` | `citation`, `stdyInfo`, `method`, `dataAccs`, `notes` |
| `codeBook/stdyDscr/citation` | `titlStmt`, `rspStmt`, `prodStmt`, `distStmt`, `serStmt`, `verStmt`, `biblCit` |
| `codeBook/stdyDscr/citation/titlStmt` | `titl`, `IDNo` |
| `codeBook/stdyDscr/citation/rspStmt` | `AuthEnty`, `othId` |
| `codeBook/stdyDscr/citation/prodStmt` | `producer`, `copyright`, `prodDate`, `fundAg` |
| `codeBook/stdyDscr/citation/distStmt` | `distrbtr`, `distDate` |
| `codeBook/stdyDscr/citation/serStmt` | `serName` |
| `codeBook/stdyDscr/citation/verStmt` | `version`, `notes` |
| `codeBook/stdyDscr/stdyInfo` | `subject`, `abstract`, `sumDscr`, `notes` |
| `codeBook/stdyDscr/stdyInfo/subject` | `keyword` |
| `codeBook/stdyDscr/stdyInfo/sumDscr` | `timePrd`, `collDate`, `nation`, `geogCover`, `anlyUnit`, `universe`, `dataKind` |
| `codeBook/stdyDscr/method` | `dataColl`, `notes` |
| `codeBook/stdyDscr/method/dataColl` | `timeMeth`, `dataCollector`, `sampProc`, `collMode`, `sources`, `weight`, `cleanOps` |
| `codeBook/stdyDscr/dataAccs` | `setAvail`, `useStmt` |
| `codeBook/stdyDscr/dataAccs/setAvail` | `collSize`, `fileQnty` |
| `codeBook/stdyDscr/dataAccs/useStmt` | `restrctn` |
| `codeBook/fileDscr` | `fileTxt`, `notes` |
| `codeBook/fileDscr/fileTxt` | `fileName`, `dimensns`, `fileType` |
| `codeBook/fileDscr/fileTxt/dimensns` | `caseQnty`, `varQnty`, `logRecL`, `recPrCase` |
| `codeBook/dataDscr` | `varGrp`, `var` |
| `codeBook/dataDscr/varGrp` | `labl` |
| `codeBook/dataDscr/var` | `location`, `labl`, `qstn`, `invalrng`, `universe`, `sumStat`, `txt`, `catgryGrp`, `catgry`, `concept`, `derivation`, `varFormat`, `notes` |
| `codeBook/dataDscr/var/qstn` | `qstnLit` |
| `codeBook/dataDscr/var/invalrng` | `range`, `item`, `notes` |
| `codeBook/dataDscr/var/catgryGrp` | `labl`, `catStat` |
| `codeBook/dataDscr/var/catgry` | `catValu`, `labl`, `txt`, `catStat` |
| `codeBook/dataDscr/var/derivation` | `drvdesc` |
| `codeBook/otherMat` | `labl`, `txt`, `notes`, `table`, `citation` |
