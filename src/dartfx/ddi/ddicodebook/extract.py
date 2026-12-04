"""Canonical DDI-Codebook metadata extraction and multi-file variable allocation."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from .model import codeBookType, varType

_DOI_RE = re.compile(r"(?:https?://(?:dx\.)?doi\.org/|doi:\s*)(10\.\d{4,9}/[^\s]+)|^(10\.\d{4,9}/[^\s]+)$", re.I)


def _clean_text(value: Any) -> str | None:
    """Return a stripped non-empty string or ``None``."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _content(obj: Any) -> str | None:
    """Extract stripped ``.content`` (or string value) from a DDI element."""
    if obj is None:
        return None
    if hasattr(obj, "content"):
        return _clean_text(getattr(obj, "content", None))
    return _clean_text(obj)


def _first_content(items: list[Any] | Any) -> str | None:
    """Return the first non-empty content from a list of DDI elements or a single element."""
    if items is None:
        return None
    if not isinstance(items, list):
        return _content(items)
    for item in items:
        val = _content(item)
        if val:
            return val
    return None


def _all_contents(items: list[Any] | Any) -> list[str]:
    """Return all unique, non-empty content strings from a list of DDI elements."""
    if not items:
        return []
    seq = items if isinstance(items, list) else [items]
    out: list[str] = []
    seen: set[str] = set()
    for item in seq:
        val = _content(item)
        if val and val not in seen:
            seen.add(val)
            out.append(val)
    return out


def _parse_number(value: Any) -> int | float | None:
    """Parse an integer or float from a DDI text/numeric value."""
    text = _clean_text(value)
    if text is None:
        return None
    try:
        if "." not in text and "e" not in text.lower():
            return int(text)
        num = float(text)
        return int(num) if num.is_integer() else num
    except ValueError:
        return None


def _parse_int(value: Any) -> int | None:
    """Parse an integer from a DDI text/numeric value."""
    num = _parse_number(value)
    if num is None:
        return None
    return int(num)


def _extract_doi(value: str | None) -> str | None:
    """Extract normalized DOI (`10.xxxx/...`) if the value is a DOI or DOI URL."""
    if not value:
        return None
    match = _DOI_RE.search(value.strip())
    if not match:
        return None
    return (match.group(1) or match.group(2) or "").rstrip(".,;") or None


class StudyIdentifier(BaseModel):
    """Normalized identifier from DDI ``IDNo`` or platform metadata."""

    model_config = ConfigDict(extra="ignore")

    value: str
    agency: str | None = None
    is_doi: bool = False


class StudyAgent(BaseModel):
    """Normalized person or organization associated with a study."""

    model_config = ConfigDict(extra="ignore")

    name: str
    affiliation: str | None = None
    abbr: str | None = None
    role: str | None = None
    email: str | None = None
    uri: str | None = None
    ror: str | None = None


class StudyFunding(BaseModel):
    """Normalized funding agency and grant reference."""

    model_config = ConfigDict(extra="ignore")

    agency: str
    abbr: str | None = None
    role: str | None = None
    grant_number: str | None = None


class StudyKeyword(BaseModel):
    """Normalized keyword or topic classification with optional vocabulary metadata."""

    model_config = ConfigDict(extra="ignore")

    value: str
    vocab: str | None = None
    vocab_uri: str | None = None


class StudyNation(BaseModel):
    """Normalized country/nation entry."""

    model_config = ConfigDict(extra="ignore")

    name: str
    abbr: str | None = None


class GeoBoundingBox(BaseModel):
    """Normalized geographic bounding box (WGS84 decimal degrees)."""

    model_config = ConfigDict(extra="ignore")

    west: float
    east: float
    south: float
    north: float


class TemporalRange(BaseModel):
    """Normalized temporal period or collection date range."""

    model_config = ConfigDict(extra="ignore")

    start: str | None = None
    end: str | None = None
    label: str | None = None

    def to_iso_interval(self) -> str | None:
        """Return an ISO-8601 date or ``start/end`` interval string if valid."""
        s = _clean_text(self.start)
        e = _clean_text(self.end)
        if s and e:
            return s if s == e else f"{s}/{e}"
        if s:
            return s
        if e:
            return e
        return _clean_text(self.label)


class ExternalResource(BaseModel):
    """External documentation, questionnaire, report, or supplementary resource."""

    model_config = ConfigDict(extra="ignore")

    title: str
    url: str | None = None
    resource_type: str | None = None
    description: str | None = None
    filename: str | None = None
    media_type: str | None = None


class CategorySummary(BaseModel):
    """Normalized variable category/code entry."""

    model_config = ConfigDict(extra="ignore")

    value: str
    label: str | None = None
    frequency: int | float | None = None
    is_missing: bool = False


class VariableSummary(BaseModel):
    """Normalized DDI variable summary."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    label: str | None = None
    description: str | None = None
    question_text: str | None = None
    file_ids: list[str] = Field(default_factory=list)
    data_type: str = "string"
    interval: str | None = None
    decimals: int | None = None
    is_weight: bool = False
    summary_stats: dict[str, int | float] = Field(default_factory=dict)
    categories: list[CategorySummary] = Field(default_factory=list)


class FileSummary(BaseModel):
    """Normalized DDI ``fileDscr`` data file summary."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str | None = None
    description: str | None = None
    file_type: str | None = None
    case_count: int | None = None
    variable_count: int | None = None
    download_url: str | None = None
    media_type: str | None = None


class CodebookMetadata(BaseModel):
    """Canonical, version-neutral metadata contract extracted from DDI-Codebook (and/or repository JSON)."""

    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    identifiers: list[StudyIdentifier] = Field(default_factory=list)
    doi: str | None = None
    title: str | None = None
    subtitle: str | None = None
    alternate_title: str | None = None
    abstract: str | None = None
    version: str | None = None
    language: str | None = None
    series_name: str | None = None
    series_info: str | None = None
    citation: str | None = None

    date_published: str | None = None
    date_modified: str | None = None
    date_created: str | None = None

    authors: list[StudyAgent] = Field(default_factory=list)
    producers: list[StudyAgent] = Field(default_factory=list)
    distributors: list[StudyAgent] = Field(default_factory=list)
    data_collectors: list[StudyAgent] = Field(default_factory=list)
    contacts: list[StudyAgent] = Field(default_factory=list)
    funders: list[StudyFunding] = Field(default_factory=list)

    keywords: list[StudyKeyword] = Field(default_factory=list)
    topics: list[StudyKeyword] = Field(default_factory=list)

    nations: list[StudyNation] = Field(default_factory=list)
    geog_cover: list[str] = Field(default_factory=list)
    geog_unit: list[str] = Field(default_factory=list)
    geo_bounding_boxes: list[GeoBoundingBox] = Field(default_factory=list)
    temporal_coverage: list[TemporalRange] = Field(default_factory=list)

    universe: list[str] = Field(default_factory=list)
    analysis_units: list[str] = Field(default_factory=list)
    data_kind: list[str] = Field(default_factory=list)

    collection_mode: list[str] = Field(default_factory=list)
    time_method: list[str] = Field(default_factory=list)
    sampling_procedure: list[str] = Field(default_factory=list)
    frequency: list[str] = Field(default_factory=list)
    research_instrument: list[str] = Field(default_factory=list)
    weighting: list[str] = Field(default_factory=list)
    response_rate: list[str] = Field(default_factory=list)

    access_conditions: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    citation_requirement: str | None = None
    disclaimer: str | None = None
    availability_status: str | None = None
    license: str | None = None
    license_url: str | None = None
    data_access_type: str | None = None
    data_access_url: str | None = None

    collection_id: str | None = None
    resource_type: str | None = None
    landing_page: str | None = None
    ddi_url: str | None = None
    json_url: str | None = None
    catalog_name: str | None = None
    catalog_url: str | None = None
    provider_org: StudyAgent | None = None
    portal_domains: list[str] = Field(default_factory=list)
    portal_spatial: list[str] = Field(default_factory=list)
    portal_geonames: list[str] = Field(default_factory=list)

    external_resources: list[ExternalResource] = Field(default_factory=list)
    files: list[FileSummary] = Field(default_factory=list)
    variables: list[VariableSummary] = Field(default_factory=list)


def _infer_ddi_var_data_type(var: varType) -> str:
    """Map DDI ``varFormat/@type``, ``intrvl``, and ``dcml`` to a canonical type name."""
    fmt = var.varFormat
    fmt_type = _clean_text(getattr(fmt, "type", None)) if fmt else None
    fmt_name = _clean_text(getattr(fmt, "formatname", None)) if fmt else None
    dcml = _parse_int(getattr(var, "dcml", None))

    if fmt_name:
        low_fmt = fmt_name.lower()
        if any(tok in low_fmt for tok in ("datetime", "timestamp")):
            return "datetime"
        if "date" in low_fmt:
            return "date"
        if "bool" in low_fmt:
            return "boolean"

    if fmt_type:
        low_type = fmt_type.lower()
        if low_type == "numeric":
            if dcml is not None and dcml == 0:
                return "integer"
            if dcml is not None and dcml > 0:
                return "decimal"
            # Check sumStat if available to distinguish integer vs decimal
            return "numeric"
        if low_type == "character":
            return "string"
        if low_type in ("date", "datetime", "boolean", "integer", "decimal"):
            return low_type

    if var.intrvl and var.intrvl.lower() == "contin":
        return "decimal" if (dcml is None or dcml > 0) else "integer"

    return "string"


def _extract_var_summary(var: varType, idx: int, default_file_id: str | None) -> VariableSummary:
    """Extract a ``VariableSummary`` from a ``varType`` instance."""
    var_id = _clean_text(var.id) or _clean_text(var.name) or f"V{idx}"
    var_name = _clean_text(var.name) or var_id
    label = _first_content(var.labl)
    description = _first_content(var.txt)

    qstn_parts: list[str] = []
    for q in var.qstn or []:
        for attr in ("preQTxt", "qstnLit", "postQTxt"):
            val = _first_content(getattr(q, attr, None))
            if val:
                qstn_parts.append(val)
    question_text = " ".join(qstn_parts) if qstn_parts else None

    file_ids = var.files.split() if var.files else ([default_file_id] if default_file_id else [])

    stats: dict[str, int | float] = {}
    for st in var.sumStat or []:
        st_type = _clean_text(getattr(st, "otherType", None) if st.type == "other" else st.type) or "stat"
        num_val = _parse_number(_content(st))
        if num_val is not None:
            stats[st_type] = num_val

    categories: list[CategorySummary] = []
    for cat in var.catgry or []:
        cat_val = _content(cat.catValu)
        if cat_val is None:
            continue
        cat_lbl = _first_content(cat.labl)
        freq: int | float | None = None
        for cs in cat.catStat or []:
            if cs.type in (None, "freq", "vald"):
                parsed = _parse_number(_content(cs))
                if parsed is not None:
                    freq = parsed
                    break
        categories.append(
            CategorySummary(
                value=cat_val,
                label=cat_lbl,
                frequency=freq,
                is_missing=bool(cat.is_missing),
            )
        )

    decimals = _parse_int(var.dcml)
    is_weight = bool(var.wgt and var.wgt.lower() == "wgt")

    return VariableSummary(
        id=var_id,
        name=var_name,
        label=label,
        description=description,
        question_text=question_text,
        file_ids=file_ids,
        data_type=_infer_ddi_var_data_type(var),
        interval=_clean_text(var.intrvl),
        decimals=decimals,
        is_weight=is_weight,
        summary_stats=stats,
        categories=categories,
    )


def _extract_temporal_ranges(sum_dscr: Any) -> list[TemporalRange]:
    """Extract and pair ``collDate`` (start/end) and ``timePrd`` elements into ``TemporalRange``s."""
    ranges: list[TemporalRange] = []

    def _collect(elems: list[Any]) -> None:
        pending_start: TemporalRange | None = None
        for el in elems:
            date_val = _clean_text(getattr(el, "date", None)) or _content(el)
            event = (_clean_text(getattr(el, "event", None)) or "").lower()
            label = _content(el)
            if event == "start":
                if pending_start is not None:
                    ranges.append(pending_start)
                pending_start = TemporalRange(start=date_val, label=label)
            elif event == "end":
                if pending_start is not None and pending_start.end is None:
                    pending_start.end = date_val
                    ranges.append(pending_start)
                    pending_start = None
                else:
                    ranges.append(TemporalRange(end=date_val, label=label))
            elif event == "single":
                ranges.append(TemporalRange(start=date_val, end=date_val, label=label))
            else:
                if date_val:
                    ranges.append(TemporalRange(start=date_val, label=label))
        if pending_start is not None:
            ranges.append(pending_start)

    if getattr(sum_dscr, "collDate", None):
        _collect(sum_dscr.collDate)
    if getattr(sum_dscr, "timePrd", None):
        _collect(sum_dscr.timePrd)
    return ranges


def extract_codebook_metadata(codebook: codeBookType) -> CodebookMetadata:
    """Extract a canonical, version-neutral ``CodebookMetadata`` from a ``codeBookType``."""
    extra = codebook.model_extra or {}
    language = _clean_text(codebook.xml_lang) or _clean_text(extra.get("xml-lang"))

    identifiers: list[StudyIdentifier] = []
    doi: str | None = None
    title: str | None = None
    subtitle: str | None = None
    alternate_title: str | None = None
    abstract: str | None = None
    version: str | None = None
    series_name: str | None = None
    series_info: str | None = None
    citation: str | None = None
    date_published: str | None = None
    date_modified: str | None = None
    date_created: str | None = None

    authors: list[StudyAgent] = []
    producers: list[StudyAgent] = []
    distributors: list[StudyAgent] = []
    data_collectors: list[StudyAgent] = []
    contacts: list[StudyAgent] = []
    funders: list[StudyFunding] = []

    keywords: list[StudyKeyword] = []
    topics: list[StudyKeyword] = []
    nations: list[StudyNation] = []
    geog_cover: list[str] = []
    geog_unit: list[str] = []
    geo_bounding_boxes: list[GeoBoundingBox] = []
    temporal_coverage: list[TemporalRange] = []

    universe: list[str] = []
    analysis_units: list[str] = []
    data_kind: list[str] = []

    collection_mode: list[str] = []
    time_method: list[str] = []
    sampling_procedure: list[str] = []
    frequency: list[str] = []
    research_instrument: list[str] = []
    weighting: list[str] = []
    response_rate: list[str] = []

    access_conditions: list[str] = []
    restrictions: list[str] = []
    citation_requirement: str | None = None
    disclaimer: str | None = None
    availability_status: str | None = None
    license_str: str | None = None
    license_url: str | None = None

    # Fallback prodDate from docDscr
    if codebook.docDscr:
        doc0 = codebook.docDscr[0]
        if doc0.citation:
            cit = doc0.citation[0] if isinstance(doc0.citation, list) else doc0.citation
            if cit.prodStmt and cit.prodStmt.prodDate:
                pd = cit.prodStmt.prodDate[0]
                date_created = _clean_text(getattr(pd, "date", None)) or _content(pd)

    if codebook.stdyDscr:
        stdy = codebook.stdyDscr[0]
        if stdy.citation:
            cit = stdy.citation[0]
            if cit.titlStmt:
                ts = cit.titlStmt
                title = _content(ts.titl)
                subtitle = _first_content(ts.subTitl)
                alternate_title = _first_content(ts.altTitl)
                for idno in ts.IDNo or []:
                    val = _content(idno)
                    if val:
                        agency = _clean_text(getattr(idno, "agency", None))
                        parsed_doi = _extract_doi(val)
                        is_doi = parsed_doi is not None or (agency or "").lower() == "doi"
                        if is_doi and not doi:
                            doi = parsed_doi or val
                        identifiers.append(StudyIdentifier(value=val, agency=agency, is_doi=is_doi))

            if cit.rspStmt:
                for auth in cit.rspStmt.AuthEnty or []:
                    name = _content(auth)
                    if name:
                        authors.append(
                            StudyAgent(
                                name=name,
                                affiliation=_clean_text(getattr(auth, "affiliation", None)),
                                uri=_clean_text(getattr(auth, "agentIdentifier", None)),
                            )
                        )

            if cit.prodStmt:
                ps = cit.prodStmt
                for prod in ps.producer or []:
                    name = _content(prod)
                    if name:
                        producers.append(
                            StudyAgent(
                                name=name,
                                affiliation=_clean_text(getattr(prod, "affiliation", None)),
                                abbr=_clean_text(getattr(prod, "abbr", None)),
                                role=_clean_text(getattr(prod, "role", None)),
                                uri=_clean_text(getattr(prod, "agentIdentifier", None)),
                            )
                        )
                if ps.prodDate:
                    pd = ps.prodDate[0]
                    pd_val = _clean_text(getattr(pd, "date", None)) or _content(pd)
                    if pd_val:
                        date_created = pd_val
                grants = [_content(g) for g in (ps.grantNo or []) if _content(g)]
                for idx, fa in enumerate(ps.fundAg or []):
                    fa_name = _content(fa)
                    if fa_name:
                        funders.append(
                            StudyFunding(
                                agency=fa_name,
                                abbr=_clean_text(getattr(fa, "abbr", None)),
                                role=_clean_text(getattr(fa, "role", None)),
                                grant_number=grants[idx] if idx < len(grants) else None,
                            )
                        )
                if getattr(ps, "license", None):
                    lic = ps.license[0]
                    license_str = _content(lic)
                    lic_uri = _clean_text(getattr(lic, "URI", None))
                    if lic_uri:
                        license_url = lic_uri

            if cit.distStmt:
                ds = cit.distStmt
                for dist in ds.distrbtr or []:
                    name = _content(dist)
                    if name:
                        distributors.append(
                            StudyAgent(
                                name=name,
                                affiliation=_clean_text(getattr(dist, "affiliation", None)),
                                abbr=_clean_text(getattr(dist, "abbr", None)),
                                uri=_clean_text(getattr(dist, "URI", None)),
                            )
                        )
                for cnt in ds.contact or []:
                    name = _content(cnt)
                    email = _clean_text(getattr(cnt, "email", None))
                    if name or email:
                        contacts.append(
                            StudyAgent(
                                name=name or email or "",
                                affiliation=_clean_text(getattr(cnt, "affiliation", None)),
                                email=email,
                                uri=_clean_text(getattr(cnt, "URI", None)),
                            )
                        )
                if ds.distDate:
                    dd = ds.distDate[0]
                    date_published = _clean_text(getattr(dd, "date", None)) or _content(dd)

            if cit.serStmt:
                ser = cit.serStmt[0]
                series_name = _first_content(ser.serName)
                series_info = _first_content(ser.serInfo)

            if cit.verStmt:
                ver_stmt = cit.verStmt[0]
                if ver_stmt.version:
                    v0 = ver_stmt.version[0]
                    version = _content(v0)
                    ver_date = _clean_text(getattr(v0, "date", None))
                    if ver_date:
                        date_modified = ver_date

            citation = _first_content(cit.biblCit)

        if stdy.stdyInfo:
            si = stdy.stdyInfo[0]
            abstract = _first_content(si.abstract)
            for subj in si.subject or []:
                for kw in subj.keyword or []:
                    val = _content(kw)
                    if val:
                        keywords.append(
                            StudyKeyword(
                                value=val,
                                vocab=_clean_text(getattr(kw, "vocab", None)),
                                vocab_uri=_clean_text(getattr(kw, "vocabURI", None)),
                            )
                        )
                for tc in subj.topcClas or []:
                    val = _content(tc)
                    if val:
                        topics.append(
                            StudyKeyword(
                                value=val,
                                vocab=_clean_text(getattr(tc, "vocab", None)),
                                vocab_uri=_clean_text(getattr(tc, "vocabURI", None)),
                            )
                        )
            for sd in si.sumDscr or []:
                for nat in sd.nation or []:
                    n_name = _content(nat)
                    if n_name:
                        nations.append(StudyNation(name=n_name, abbr=_clean_text(getattr(nat, "abbr", None))))
                geog_cover.extend(_all_contents(sd.geogCover))
                geog_unit.extend(_all_contents(sd.geogUnit))
                for box in sd.geoBndBox or []:
                    w = _parse_number(_content(box.westBL))
                    e = _parse_number(_content(box.eastBL))
                    s = _parse_number(_content(box.southBL))
                    n = _parse_number(_content(box.northBL))
                    if None not in (w, e, s, n):
                        geo_bounding_boxes.append(
                            GeoBoundingBox(west=float(w), east=float(e), south=float(s), north=float(n))  # type: ignore[arg-type]
                        )
                temporal_coverage.extend(_extract_temporal_ranges(sd))
                universe.extend(_all_contents(sd.universe))
                analysis_units.extend(_all_contents(sd.anlyUnit))
                data_kind.extend(_all_contents(sd.dataKind))

        for meth in stdy.method or []:
            for dc in meth.dataColl or []:
                for col in dc.dataCollector or []:
                    c_name = _content(col)
                    if c_name:
                        data_collectors.append(
                            StudyAgent(
                                name=c_name,
                                affiliation=_clean_text(getattr(col, "affiliation", None)),
                                abbr=_clean_text(getattr(col, "abbr", None)),
                                role=_clean_text(getattr(col, "role", None)),
                            )
                        )
                collection_mode.extend(_all_contents(dc.collMode))
                time_method.extend(_all_contents(dc.timeMeth))
                sampling_procedure.extend(_all_contents(dc.sampProc))
                frequency.extend(_all_contents(dc.frequenc))
                research_instrument.extend(_all_contents(dc.resInstru))
                weighting.extend(_all_contents(dc.weight))
            for ai in meth.anlyInfo or []:
                response_rate.extend(_all_contents(ai.respRate))

        for da in stdy.dataAccs or []:
            for sa in da.setAvail or []:
                if not availability_status:
                    availability_status = _first_content(sa.avlStatus)
            for us in da.useStmt or []:
                access_conditions.extend(_all_contents(us.conditions))
                restrictions.extend(_all_contents(us.restrctn))
                if not citation_requirement:
                    citation_requirement = _first_content(us.citReq)
                if not disclaimer:
                    disclaimer = _first_content(us.disclaimer)

        # DDI 2.6 metadataAccs license fallback
        if not license_str and getattr(stdy, "metadataAccs", None):
            for ma in stdy.metadataAccs:
                if getattr(ma, "license", None):
                    lic = ma.license[0]
                    license_str = _content(lic)
                    lic_uri = _clean_text(getattr(lic, "URI", None))
                    if lic_uri:
                        license_url = lic_uri
                    break

    # Files
    files: list[FileSummary] = []
    for idx, fd in enumerate(codebook.fileDscr or [], start=1):
        fid = _clean_text(fd.id) or f"F{idx}"
        f_name: str | None = None
        f_desc: str | None = None
        f_type: str | None = None
        f_mime: str | None = None
        case_cnt: int | None = None
        var_cnt: int | None = None
        if fd.fileTxt:
            ft = fd.fileTxt[0]
            f_name = _first_content(ft.fileName)
            f_desc = _first_content(ft.fileCont)
            f_type = _first_content(ft.fileType)
            f_mime = _clean_text(getattr(ft, "mimeType", None))
            if ft.dimensns:
                case_cnt = _parse_int(_first_content(ft.dimensns.caseQnty))
                var_cnt = _parse_int(_first_content(ft.dimensns.varQnty))
        files.append(
            FileSummary(
                id=fid,
                name=f_name,
                description=f_desc,
                file_type=f_type,
                case_count=case_cnt,
                variable_count=var_cnt,
                download_url=_clean_text(getattr(fd, "URI", None)),
                media_type=f_mime,
            )
        )

    default_file_id = files[0].id if len(files) == 1 else None
    variables: list[VariableSummary] = []
    for idx, var in enumerate(codebook.search_variables(), start=1):
        variables.append(_extract_var_summary(var, idx, default_file_id))

    cb_id = _clean_text(codebook.id) or (identifiers[0].value if identifiers else None)

    return CodebookMetadata(
        id=cb_id,
        identifiers=identifiers,
        doi=doi,
        title=title,
        subtitle=subtitle,
        alternate_title=alternate_title,
        abstract=abstract,
        version=version,
        language=language,
        series_name=series_name,
        series_info=series_info,
        citation=citation,
        date_published=date_published,
        date_modified=date_modified or date_published or date_created,
        date_created=date_created,
        authors=authors,
        producers=producers,
        distributors=distributors,
        data_collectors=data_collectors,
        contacts=contacts,
        funders=funders,
        keywords=keywords,
        topics=topics,
        nations=nations,
        geog_cover=geog_cover,
        geog_unit=geog_unit,
        geo_bounding_boxes=geo_bounding_boxes,
        temporal_coverage=temporal_coverage,
        universe=universe,
        analysis_units=analysis_units,
        data_kind=data_kind,
        collection_mode=collection_mode,
        time_method=time_method,
        sampling_procedure=sampling_procedure,
        frequency=frequency,
        research_instrument=research_instrument,
        weighting=weighting,
        response_rate=response_rate,
        access_conditions=access_conditions,
        restrictions=restrictions,
        citation_requirement=citation_requirement,
        disclaimer=disclaimer,
        availability_status=availability_status,
        license=license_str,
        license_url=license_url,
        files=files,
        variables=variables,
    )


def allocate_variables_per_file(
    files: list[FileSummary],
    variables: list[VariableSummary],
    selected_files: list[str] | None = None,
    max_variables: int | None = None,
) -> tuple[list[FileSummary], list[VariableSummary], dict[str, Any]]:
    """Filter files and apply water-filling per-file variable budgeting.

    Every selected file is always preserved in ``filtered_files``. When ``max_variables``
    is provided and total matching variables exceed it, each non-empty file receives an
    equal base share, small files keep 100% of their variables, and unused capacity is
    redistributed evenly across larger files.
    """
    if selected_files:
        wanted = {token.strip() for token in selected_files if token and token.strip()}
        matched_files = [f for f in files if f.id in wanted or (f.name and f.name in wanted)]
        if not matched_files:
            available = ", ".join(f.id for f in files) or "(none)"
            raise ValueError(f"Requested file(s) {sorted(wanted)} not found. Available files: {available}")
        matched_ids = {f.id for f in matched_files}
        filtered_vars = [v for v in variables if any(fid in matched_ids for fid in v.file_ids)]
    else:
        matched_files = list(files)
        filtered_vars = list(variables)

    total_variables = len(filtered_vars)

    # Group variables by primary file_id while preserving original order
    file_ids_order = [f.id for f in matched_files]
    vars_by_file: dict[str, list[VariableSummary]] = {fid: [] for fid in file_ids_order}
    unassigned_vars: list[VariableSummary] = []

    for var in filtered_vars:
        assigned_fid = next((fid for fid in var.file_ids if fid in vars_by_file), None)
        if assigned_fid is not None:
            vars_by_file[assigned_fid].append(var)
        else:
            unassigned_vars.append(var)

    if max_variables is None or total_variables <= max_variables:
        per_file_stats = {fid: (len(vlist), len(vlist)) for fid, vlist in vars_by_file.items()}
        return (
            matched_files,
            filtered_vars,
            {
                "total_variables": total_variables,
                "included_variables": total_variables,
                "truncated": False,
                "max_variables": max_variables,
                "per_file": per_file_stats,
            },
        )

    # Water-filling allocation across non-empty buckets
    non_empty_fids = [fid for fid in file_ids_order if vars_by_file[fid]]
    allocations: dict[str, int] = dict.fromkeys(file_ids_order, 0)

    if non_empty_fids:
        remaining_budget = max(0, max_variables)
        active = list(non_empty_fids)
        while active and remaining_budget > 0:
            share = remaining_budget // len(active)
            if share == 0:
                # Distribute remaining 1 by 1 to active files that still have capacity
                for fid in active:
                    if remaining_budget == 0:
                        break
                    if allocations[fid] < len(vars_by_file[fid]):
                        allocations[fid] += 1
                        remaining_budget -= 1
                break

            next_active: list[str] = []
            spent = 0
            for fid in active:
                cap = len(vars_by_file[fid]) - allocations[fid]
                take = min(share, cap)
                allocations[fid] += take
                spent += take
                if allocations[fid] < len(vars_by_file[fid]):
                    next_active.append(fid)
            remaining_budget -= spent
            active = next_active

    selected_vars: list[VariableSummary] = []
    for fid in file_ids_order:
        take = allocations[fid]
        if take > 0:
            selected_vars.extend(vars_by_file[fid][:take])

    if not file_ids_order and unassigned_vars:
        selected_vars = unassigned_vars[:max_variables]

    per_file_stats = {fid: (allocations[fid], len(vars_by_file[fid])) for fid in file_ids_order}

    return (
        matched_files,
        selected_vars,
        {
            "total_variables": total_variables,
            "included_variables": len(selected_vars),
            "truncated": len(selected_vars) < total_variables,
            "max_variables": max_variables,
            "per_file": per_file_stats,
        },
    )
