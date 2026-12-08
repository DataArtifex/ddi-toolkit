from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..models import ConvertedStudyUnit

if TYPE_CHECKING:
    from ...model import codeBookType
    from ..context import ConversionContext


def _extract_date_range(items: Sequence[object]) -> tuple[str, str] | None:
    """Extract a (start, end) date range from DDI-C timePrd or collDate elements."""
    start_date = ""
    end_date = ""
    for item in items:
        date_val = (getattr(item, "date", None) or getattr(item, "content", None) or "").strip()
        if not date_val:
            continue
        event = (getattr(item, "event", None) or "").lower()
        if "start" in event or not start_date:
            start_date = date_val
        if "end" in event:
            end_date = date_val
    if start_date or end_date:
        return (start_date or end_date, end_date or start_date)
    return None


def map_study_unit(codebook: codeBookType, context: ConversionContext) -> ConvertedStudyUnit:
    su_id = context.make_study_unit_id()
    su_urn = context.make_urn(su_id)

    title = "Untitled Study"
    sub_title = None
    alt_title = None
    abstract = None
    titles: list[tuple[str, str]] = []
    sub_titles: list[tuple[str, str]] = []
    alt_titles: list[tuple[str, str]] = []
    abstracts: list[tuple[str, str]] = []
    creators: list[str] = []
    publishers: list[str] = []
    distributors: list[str] = []
    contributors: list[tuple[str, str | None]] = []
    contacts: list[tuple[str, str | None, str | None]] = []
    depositors: list[str] = []
    identifiers: list[tuple[str | None, str, str | None]] = []
    software: list[tuple[str, str | None, str | None]] = []
    series: list[tuple[str | None, str | None, str | None]] = []
    holdings: list[tuple[str | None, str | None, str | None]] = []
    copyrights: list[tuple[str, str]] = []
    prod_dates: list[str] = []
    dist_dates: list[str] = []
    keywords: list[tuple[str, str, str | None, str | None]] = []
    topics: list[tuple[str, str, str | None, str | None]] = []
    temporal_coverage: tuple[str, str] | None = None
    collection_dates: tuple[str, str] | None = None
    spatial_coverage: list[str] = []
    geographic_units: list[tuple[str, str]] = []
    analysis_unit = None
    analysis_units: list[tuple[str, str]] = []
    universe = None
    universes: list[tuple[str, str]] = []
    data_kinds: list[tuple[str, str]] = []
    methodology = None
    sampling_procedure = None
    collection_mode = None
    data_collectors: list[str] = []
    collection_frequency = None
    research_instrument = None
    collection_situation = None
    weighting = None
    related_studies: list[str] = []

    stdy_dscr = codebook.stdyDscr[0] if getattr(codebook, "stdyDscr", None) else None
    if stdy_dscr:
        # Citation
        cit = stdy_dscr.citation[0] if getattr(stdy_dscr, "citation", None) else None
        if cit:
            if cit.titlStmt:
                if cit.titlStmt.titl and cit.titlStmt.titl.content:
                    title = cit.titlStmt.titl.content.strip()
                    titles.append((cit.titlStmt.titl.xml_lang or context.language, title))
                if cit.titlStmt.parTitl:
                    for pt in cit.titlStmt.parTitl:
                        if pt.content:
                            pt_txt = pt.content.strip()
                            titles.append((pt.xml_lang or context.language, pt_txt))
                if cit.titlStmt.subTitl:
                    for st in cit.titlStmt.subTitl:
                        if st.content:
                            st_txt = st.content.strip()
                            if sub_title is None:
                                sub_title = st_txt
                            sub_titles.append((st.xml_lang or context.language, st_txt))
                if cit.titlStmt.altTitl:
                    for at in cit.titlStmt.altTitl:
                        if at.content:
                            at_txt = at.content.strip()
                            if alt_title is None:
                                alt_title = at_txt
                            alt_titles.append((at.xml_lang or context.language, at_txt))
                if cit.titlStmt.IDNo:
                    for idno in cit.titlStmt.IDNo:
                        if idno.content and idno.content.strip():
                            identifiers.append(
                                (
                                    getattr(idno, "agency", None),
                                    idno.content.strip(),
                                    getattr(idno, "isPersistentIdentifier", None),
                                )
                            )

            if cit.rspStmt:
                if cit.rspStmt.AuthEnty:
                    for auth in cit.rspStmt.AuthEnty:
                        if auth.content:
                            creators.append(auth.content.strip())
                if cit.rspStmt.othId:
                    for oth in cit.rspStmt.othId:
                        if oth.content and oth.content.strip():
                            contributors.append((oth.content.strip(), getattr(oth, "role", None)))

            if cit.prodStmt:
                if cit.prodStmt.producer:
                    for prod in cit.prodStmt.producer:
                        if prod.content:
                            publishers.append(prod.content.strip())
                if cit.prodStmt.software:
                    for sw in cit.prodStmt.software:
                        if sw.content and sw.content.strip():
                            software.append(
                                (
                                    sw.content.strip(),
                                    getattr(sw, "version", None),
                                    getattr(sw, "date", None),
                                )
                            )
                if cit.prodStmt.copyright:
                    for cp in cit.prodStmt.copyright:
                        if cp.content and cp.content.strip():
                            copyrights.append((cp.xml_lang or context.language, cp.content.strip()))
                if cit.prodStmt.prodDate:
                    for pd in cit.prodStmt.prodDate:
                        pd_val = (getattr(pd, "date", None) or getattr(pd, "content", None) or "").strip()
                        if pd_val:
                            prod_dates.append(pd_val)

            if cit.distStmt:
                if cit.distStmt.distrbtr:
                    for dist in cit.distStmt.distrbtr:
                        if dist.content:
                            distributors.append(dist.content.strip())
                if cit.distStmt.contact:
                    for ct in cit.distStmt.contact:
                        ct_name = ct.content.strip() if ct.content else ""
                        ct_email = getattr(ct, "email", None)
                        ct_aff = getattr(ct, "affiliation", None)
                        if ct_name or ct_email:
                            contacts.append((ct_name, ct_email, ct_aff))
                if cit.distStmt.depositr:
                    for dep in cit.distStmt.depositr:
                        if dep.content and dep.content.strip():
                            depositors.append(dep.content.strip())
                if cit.distStmt.distDate:
                    for dd in cit.distStmt.distDate:
                        dd_val = (getattr(dd, "date", None) or getattr(dd, "content", None) or "").strip()
                        if dd_val:
                            dist_dates.append(dd_val)

            if cit.serStmt:
                for ser in cit.serStmt:
                    ser_name = None
                    if ser.serName:
                        names = [sn.content.strip() for sn in ser.serName if sn.content and sn.content.strip()]
                        if names:
                            ser_name = " / ".join(names)
                    ser_info = None
                    if ser.serInfo:
                        infos = [si.content.strip() for si in ser.serInfo if si.content and si.content.strip()]
                        if infos:
                            ser_info = "\n".join(infos)
                    ser_uri = getattr(ser, "URI", None)
                    if ser_name or ser_info or ser_uri:
                        series.append((ser_name, ser_info, ser_uri))

            if cit.holdings:
                for h in cit.holdings:
                    h_uri = getattr(h, "URI", None)
                    h_loc = getattr(h, "location", None)
                    h_txt = h.content.strip() if h.content and h.content.strip() else None
                    if h_uri or h_loc or h_txt:
                        holdings.append((h_uri, h_loc, h_txt))

        # Study info
        stdy_info = stdy_dscr.stdyInfo[0] if getattr(stdy_dscr, "stdyInfo", None) else None
        if stdy_info:
            if stdy_info.subject:
                for subj in stdy_info.subject:
                    for kw in subj.keyword:
                        if kw.content and kw.content.strip():
                            vocab_uri = getattr(kw, "vocabUri", None) or getattr(kw, "vocabURI", None)
                            keywords.append(
                                (
                                    kw.xml_lang or context.language,
                                    kw.content.strip(),
                                    getattr(kw, "vocab", None),
                                    vocab_uri,
                                )
                            )
                    for tc in subj.topcClas:
                        if tc.content and tc.content.strip():
                            vocab_uri = getattr(tc, "vocabUri", None) or getattr(tc, "vocabURI", None)
                            topics.append(
                                (
                                    tc.xml_lang or context.language,
                                    tc.content.strip(),
                                    getattr(tc, "vocab", None),
                                    vocab_uri,
                                )
                            )

            if stdy_info.abstract:
                for ab in stdy_info.abstract:
                    if ab.content:
                        ab_txt = ab.content.strip()
                        if abstract is None:
                            abstract = ab_txt
                        abstracts.append((ab.xml_lang or context.language, ab_txt))

            sum_dscr = stdy_info.sumDscr[0] if getattr(stdy_info, "sumDscr", None) else None
            if sum_dscr:
                if sum_dscr.timePrd:
                    temporal_coverage = _extract_date_range(sum_dscr.timePrd)

                if getattr(sum_dscr, "collDate", None):
                    collection_dates = _extract_date_range(sum_dscr.collDate)
                    if not temporal_coverage:
                        temporal_coverage = collection_dates

                if sum_dscr.nation:
                    for nat in sum_dscr.nation:
                        if nat.content:
                            spatial_coverage.append(nat.content.strip())

                if sum_dscr.geogCover:
                    for gc in sum_dscr.geogCover:
                        if gc.content:
                            spatial_coverage.append(gc.content.strip())

                if getattr(sum_dscr, "geogUnit", None):
                    for gu in sum_dscr.geogUnit:
                        if gu.content and gu.content.strip():
                            geographic_units.append((gu.xml_lang or context.language, gu.content.strip()))

                if sum_dscr.anlyUnit:
                    for au in sum_dscr.anlyUnit:
                        if au.content and au.content.strip():
                            au_txt = au.content.strip()
                            if analysis_unit is None:
                                analysis_unit = au_txt
                            analysis_units.append((au.xml_lang or context.language, au_txt))

                if sum_dscr.universe:
                    for univ in sum_dscr.universe:
                        if univ.content and univ.content.strip():
                            u_txt = univ.content.strip()
                            if universe is None:
                                universe = u_txt
                            universes.append((univ.xml_lang or context.language, u_txt))

                if getattr(sum_dscr, "dataKind", None):
                    for dk in sum_dscr.dataKind:
                        if dk.content and dk.content.strip():
                            data_kinds.append((dk.xml_lang or context.language, dk.content.strip()))

        # Methodology & Data Collection
        method = stdy_dscr.method[0] if getattr(stdy_dscr, "method", None) else None
        if method and method.dataColl:
            data_coll = method.dataColl[0]
            if data_coll.timeMeth and data_coll.timeMeth[0].content:
                methodology = data_coll.timeMeth[0].content.strip()
            if data_coll.dataCollector:
                for dc_item in data_coll.dataCollector:
                    if dc_item.content and dc_item.content.strip():
                        data_collectors.append(dc_item.content.strip())
            if data_coll.frequenc and data_coll.frequenc[0].content:
                collection_frequency = data_coll.frequenc[0].content.strip()
            if data_coll.sampProc and data_coll.sampProc[0].content:
                sampling_procedure = data_coll.sampProc[0].content.strip()
            if data_coll.collMode and data_coll.collMode[0].content:
                collection_mode = data_coll.collMode[0].content.strip()
            if data_coll.resInstru and data_coll.resInstru[0].content:
                research_instrument = data_coll.resInstru[0].content.strip()
            if data_coll.collSitu and data_coll.collSitu[0].content:
                collection_situation = data_coll.collSitu[0].content.strip()
            if data_coll.weight and data_coll.weight[0].content:
                weighting = data_coll.weight[0].content.strip()

        # Other Study Materials
        if getattr(stdy_dscr, "othrStdyMat", None):
            for osm in stdy_dscr.othrStdyMat:
                for rs in getattr(osm, "relStdy", []):
                    if rs.content and rs.content.strip():
                        related_studies.append(rs.content.strip())

    # Fallback to docDscr if title missing
    if title == "Untitled Study":
        doc_dscr = codebook.docDscr[0] if getattr(codebook, "docDscr", None) else None
        if doc_dscr:
            doc_cit = doc_dscr.citation if getattr(doc_dscr, "citation", None) else None
            if doc_cit and doc_cit.titlStmt and doc_cit.titlStmt.titl and doc_cit.titlStmt.titl.content:
                title = doc_cit.titlStmt.titl.content.strip()
                titles.append((doc_cit.titlStmt.titl.xml_lang or context.language, title))

    if not titles:
        titles.append((context.language, title))

    return ConvertedStudyUnit(
        id=su_id,
        agency=context.agency,
        version=context.version,
        urn=su_urn,
        title=title,
        sub_title=sub_title,
        alt_title=alt_title,
        abstract=abstract,
        creators=creators,
        publishers=publishers,
        distributors=distributors,
        contributors=contributors,
        contacts=contacts,
        depositors=depositors,
        identifiers=identifiers,
        software=software,
        series=series,
        holdings=holdings,
        copyrights=copyrights,
        prod_dates=prod_dates,
        dist_dates=dist_dates,
        keywords=keywords,
        topics=topics,
        temporal_coverage=temporal_coverage,
        collection_dates=collection_dates,
        spatial_coverage=spatial_coverage,
        geographic_units=geographic_units,
        analysis_unit=analysis_unit,
        analysis_units=analysis_units,
        universe=universe,
        universes=universes,
        data_kinds=data_kinds,
        methodology=methodology,
        sampling_procedure=sampling_procedure,
        collection_mode=collection_mode,
        data_collectors=data_collectors,
        collection_frequency=collection_frequency,
        research_instrument=research_instrument,
        collection_situation=collection_situation,
        weighting=weighting,
        related_studies=related_studies,
        titles=titles,
        sub_titles=sub_titles,
        alt_titles=alt_titles,
        abstracts=abstracts,
    )
