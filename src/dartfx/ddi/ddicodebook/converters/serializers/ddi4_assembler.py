from __future__ import annotations

import json
import logging
from dataclasses import asdict
from decimal import Decimal
from typing import Any, Literal

from dartfx.ddi.ddilifecycle import model_4_0_rc1 as m4
from dartfx.utils import xml as ET

from ..models import ConvertedLifecycleDocument

logger = logging.getLogger(__name__)


class Ddi4ModelAssembler:
    """Assembles DDI 4.0 RC1 Pydantic model objects from a ConvertedLifecycleDocument."""

    def __init__(self, doc: ConvertedLifecycleDocument) -> None:
        self.doc = doc
        self._assembled_study_unit: m4.StudyUnit | None = None
        self._assembled_items: list[m4.CogsItem] = []

    def _to_lang_strings(
        self,
        pairs: list[tuple[str, str]] | None,
        fallback_val: str | None = None,
    ) -> list[m4.LangString]:
        if pairs:
            return [m4.LangString(language=lang, value=val) for lang, val in pairs if val]
        if fallback_val:
            return [m4.LangString(language=self.doc.language or "en", value=fallback_val)]
        return []

    @staticmethod
    def _to_cogs_date(raw: str | None) -> m4.CogsDate | None:
        if not raw or not raw.strip():
            return None
        try:
            return m4.CogsDate.from_xml_text(raw.strip())
        except (ValueError, TypeError):
            return None

    def _to_date_type(self, start: str | None, end: str | None = None) -> m4.DateType | None:
        if not start and not end:
            return None
        if start and (not end or start == end):
            cogs_d = self._to_cogs_date(start)
            if cogs_d is not None:
                return m4.DateType(simple_date=cogs_d)
            return m4.DateType(historical_date=m4.HistoricalDateType(non_iso_date=start))
        s_cogs = self._to_cogs_date(start)
        e_cogs = self._to_cogs_date(end)
        if s_cogs is not None or e_cogs is not None:
            return m4.DateType(
                start_date=s_cogs,
                historical_start_date=m4.HistoricalDateType(non_iso_date=start) if start and s_cogs is None else None,
                end_date=e_cogs,
                historical_end_date=m4.HistoricalDateType(non_iso_date=end) if end and e_cogs is None else None,
            )
        return m4.DateType(
            historical_start_date=m4.HistoricalDateType(non_iso_date=start) if start else None,
            historical_end_date=m4.HistoricalDateType(non_iso_date=end) if end else None,
        )

    def _to_reference_date(self, start: str | None, end: str | None = None) -> m4.ReferenceDateType | None:
        dt = self._to_date_type(start, end)
        if dt is None:
            return None
        return m4.ReferenceDateType(
            simple_date=dt.simple_date,
            historical_date=dt.historical_date,
            start_date=dt.start_date,
            historical_start_date=dt.historical_start_date,
            end_date=dt.end_date,
            historical_end_date=dt.historical_end_date,
        )

    @staticmethod
    def _to_intl_code_values(
        entries: list[tuple[str, str, str | None, str | None]],
    ) -> list[m4.InternationalCodeValueType]:
        result: list[m4.InternationalCodeValueType] = []
        for lang, val, vocab, vocab_uri in entries:
            if not val:
                continue
            result.append(
                m4.InternationalCodeValueType(
                    multilingual_string_value=m4.LangString(language=lang, value=val),
                    controlled_vocabulary_name=vocab,
                    controlled_vocabulary_urn=vocab_uri,
                )
            )
        return result

    def assemble(self) -> m4.StudyUnit:
        ET.register_namespace("", m4.TARGET_NAMESPACE)
        ET.register_namespace(m4.XSI_PREFIX, m4.XSI_NAMESPACE)
        # 1. Categories
        m4_categories: dict[str, m4.Category] = {}
        for cat in self.doc.categories:
            cat_uaps = [
                m4.StandardKeyValuePairType(
                    attribute_key=m4.CodeValueType(string_value=k),
                    attribute_value=m4.CodeValueType(string_value=v),
                )
                for k, v in cat.user_attributes
            ]
            m4_cat = m4.Category(
                id=cat.id,
                agency=cat.agency,
                version=cat.version,
                urn=cat.urn,
                label=self._to_lang_strings(cat.labels, cat.label),
                description=self._to_lang_strings(cat.descriptions, cat.description),
                is_missing=True if cat.is_missing else None,
                user_attribute_pair=cat_uaps,
            )
            m4_categories[cat.id] = m4_cat

        # CategoryScheme(s)
        m4_category_schemes: dict[str, m4.CategoryScheme] = {}
        if self.doc.category_schemes:
            for cs in self.doc.category_schemes:
                cs_cats = [m4_categories[cid] for cid in cs.category_ids if cid in m4_categories]
                m4_category_schemes[cs.id] = m4.CategoryScheme(
                    id=cs.id,
                    agency=cs.agency,
                    version=cs.version,
                    urn=cs.urn,
                    category_scheme_name=self._to_lang_strings(None, cs.name),
                    category_reference=cs_cats,
                )
        if not m4_category_schemes:
            cs_id = self.doc.category_scheme_id or f"cs_{self.doc.id}"
            cs_urn = self.doc.category_scheme_urn or f"urn:ddi:{self.doc.agency}:{cs_id}:{self.doc.version}"
            m4_category_schemes[cs_id] = m4.CategoryScheme(
                id=cs_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=cs_urn,
                category_scheme_name=self._to_lang_strings(None, f"Category Scheme for {self.doc.id}"),
                category_reference=list(m4_categories.values()),
            )
        default_category_scheme = next(iter(m4_category_schemes.values()))

        # 2. CodeLists
        m4_codelists: dict[str, m4.CodeList] = {}
        for cl in self.doc.codelists:
            m4_codes: list[m4.CodeType] = []
            for c in cl.codes:
                cat_ref = m4_categories.get(c.category_id)
                code_uaps: list[m4.StandardKeyValuePairType] = []
                if c.is_missing:
                    code_uaps.append(
                        m4.StandardKeyValuePairType(
                            attribute_key=m4.CodeValueType(string_value="ddi:is_missing"),
                            attribute_value=m4.CodeValueType(string_value="true"),
                        )
                    )
                m4_code = m4.CodeType(
                    id=c.id,
                    urn=f"urn:ddi:{cl.agency}:{c.id}:{cl.version}",
                    value=m4.ValueType(string_value=c.value),
                    category_reference=cat_ref,
                    is_discrete=True,
                    user_attribute_pair=code_uaps,
                )
                m4_codes.append(m4_code)

            cl_uaps = [
                m4.StandardKeyValuePairType(
                    attribute_key=m4.CodeValueType(string_value=k),
                    attribute_value=m4.CodeValueType(string_value=v),
                )
                for k, v in cl.user_attributes
            ]
            cl_cs = (
                m4_category_schemes.get(cl.category_scheme_id, default_category_scheme)
                if cl.category_scheme_id
                else default_category_scheme
            )
            m4_cl = m4.CodeList(
                id=cl.id,
                agency=cl.agency,
                version=cl.version,
                urn=cl.urn,
                code_list_name=self._to_lang_strings(cl.names, cl.name),
                label=self._to_lang_strings(cl.labels, cl.label),
                category_scheme_reference=cl_cs,
                code=m4_codes,
                user_attribute_pair=cl_uaps,
            )
            m4_codelists[cl.id] = m4_cl

        # CodeListScheme
        cls_id = self.doc.codelist_scheme_id or f"cls_{self.doc.id}"
        cls_urn = self.doc.codelist_scheme_urn or f"urn:ddi:{self.doc.agency}:{cls_id}:{self.doc.version}"
        m4_codelist_scheme = m4.CodeListScheme(
            id=cls_id,
            agency=self.doc.agency,
            version=self.doc.version,
            urn=cls_urn,
            code_list_scheme_name=self._to_lang_strings(None, f"CodeList Scheme for {self.doc.id}"),
            code_list_reference=list(m4_codelists.values()),
        )

        # 3. Questions
        m4_questions: dict[str, m4.QuestionItem] = {}
        for q in self.doc.questions:
            q_text_elements = []
            q_lang_strings = self._to_lang_strings(q.question_texts, q.question_text)
            if q_lang_strings:
                q_text_elements.append(m4.DynamicTextType(text_content=[m4.LiteralTextType(text=q_lang_strings)]))

            q_uaps: list[m4.StandardKeyValuePairType] = []
            if q.interviewer_instructions or q.interviewer_instruction:
                instr_pairs = q.interviewer_instructions or [(self.doc.language or "en", q.interviewer_instruction)]
                q_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:interviewer_instructions"),
                        attribute_value=m4.CodeValueType(
                            string_value=json.dumps(
                                [{"language": lng, "value": val} for lng, val in instr_pairs if val],
                                ensure_ascii=False,
                            )
                        ),
                    )
                )

            for k, v in getattr(q, "user_attributes", []):
                q_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value=k),
                        attribute_value=m4.CodeValueType(string_value=v),
                    )
                )

            m4_q = m4.QuestionItem(
                id=q.id,
                agency=q.agency,
                version=q.version,
                urn=q.urn,
                question_item_name=self._to_lang_strings(q.question_names, q.question_name),
                question_text=q_text_elements,
                user_attribute_pair=q_uaps,
            )
            m4_questions[q.id] = m4_q

        # QuestionScheme, Methodology, CollectionEvent, ProcessingEvent & DataCollection
        su = self.doc.study_unit
        m4_question_scheme = None
        m4_data_collection = None
        m4_methodology = None
        m4_instruments: list[m4.Instrument] = []
        m4_collector_orgs: list[m4.Organization] = []
        m4_processing_event_scheme = None
        m4_processing_events: list[m4.ProcessingEvent] = []
        m4_weightings: list[m4.Weighting] = []

        has_dc_content = bool(
            m4_questions
            or su.methodology
            or su.sampling_procedure
            or su.collection_mode
            or su.data_collectors
            or su.collection_dates
            or su.collection_frequency
            or su.research_instrument
            or su.collection_situation
            or su.weighting
            or su.software
        )
        if has_dc_content:
            if m4_questions:
                qs_id = self.doc.question_scheme_id or f"qs_{self.doc.id}"
                qs_urn = self.doc.question_scheme_urn or f"urn:ddi:{self.doc.agency}:{qs_id}:{self.doc.version}"
                m4_question_scheme = m4.QuestionScheme(
                    id=qs_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=qs_urn,
                    question_scheme_name=self._to_lang_strings(None, f"Question Scheme for {self.doc.id}"),
                    question_item_reference=list(m4_questions.values()),
                )

            if su.methodology or su.sampling_procedure or su.software:
                meth_id = f"meth_{self.doc.id}"
                meth_urn = f"urn:ddi:{self.doc.agency}:{meth_id}:{self.doc.version}"
                sw_list = [
                    m4.SoftwareType(
                        software_name=self._to_lang_strings(None, sw_name),
                        software_version=sw_ver,
                        date=self._to_date_type(sw_date),
                    )
                    for sw_name, sw_ver, sw_date in su.software
                ]
                m4_methodology = m4.Methodology(
                    id=meth_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=meth_urn,
                    time_method=[
                        m4.TimeMethodType(
                            id=f"tm_{self.doc.id}",
                            agency=self.doc.agency,
                            description=self._to_lang_strings(None, su.methodology),
                        )
                    ]
                    if su.methodology
                    else [],
                    sampling_procedure=[
                        m4.SamplingProcedureType(
                            id=f"sp_{self.doc.id}",
                            agency=self.doc.agency,
                            description=self._to_lang_strings(None, su.sampling_procedure),
                        )
                    ]
                    if su.sampling_procedure
                    else [],
                    data_collection_software=sw_list,
                )

            if su.research_instrument:
                inst_id = f"inst_{self.doc.id}"
                inst_urn = f"urn:ddi:{self.doc.agency}:{inst_id}:{self.doc.version}"
                m4_instruments.append(
                    m4.Instrument(
                        id=inst_id,
                        agency=self.doc.agency,
                        version=self.doc.version,
                        urn=inst_urn,
                        description=self._to_lang_strings(None, su.research_instrument),
                    )
                )

            for idx, dc_org_name in enumerate(su.data_collectors, start=1):
                org_id = f"org_dc_{idx}_{self.doc.id}"
                org_urn = f"urn:ddi:{self.doc.agency}:{org_id}:{self.doc.version}"
                m4_collector_orgs.append(
                    m4.Organization(
                        id=org_id,
                        agency=self.doc.agency,
                        version=self.doc.version,
                        urn=org_urn,
                        organization_identification=m4.OrganizationIdentificationType(
                            organization_name=[
                                m4.OrganizationNameType(
                                    multilingual_string_value=self._to_lang_strings(None, dc_org_name),
                                    is_formal=True,
                                    is_preferred=True,
                                )
                            ]
                        ),
                    )
                )

            collection_events: list[m4.CollectionEventType] = []
            if (
                su.collection_mode
                or m4_collector_orgs
                or su.collection_dates
                or su.collection_frequency
                or m4_instruments
                or su.collection_situation
            ):
                ce_date = (
                    self._to_date_type(su.collection_dates[0], su.collection_dates[1]) if su.collection_dates else None
                )
                ce_freq = (
                    [
                        m4.DataCollectionFrequencyType(
                            intended_frequency=m4.CodeValueType(string_value=su.collection_frequency)
                        )
                    ]
                    if su.collection_frequency
                    else []
                )
                ce_modes = (
                    [
                        m4.ModeOfCollectionType(
                            id=f"moc_{self.doc.id}",
                            agency=self.doc.agency,
                            description=self._to_lang_strings(None, su.collection_mode),
                        )
                    ]
                    if su.collection_mode
                    else []
                )
                ce_situ = (
                    [
                        m4.CollectionSituationType(
                            id=f"csit_{self.doc.id}",
                            agency=self.doc.agency,
                            description=self._to_lang_strings(None, su.collection_situation),
                        )
                    ]
                    if su.collection_situation
                    else []
                )
                collection_events.append(
                    m4.CollectionEventType(
                        id=f"ce_{self.doc.id}",
                        agency=self.doc.agency,
                        data_collector_organization_reference=list(m4_collector_orgs),
                        data_collection_date=ce_date,
                        data_collection_frequency=ce_freq,
                        mode_of_collection=ce_modes,
                        instrument_reference=list(m4_instruments),
                        collection_situation=ce_situ,
                    )
                )

            if su.weighting:
                w_id = f"wt_{self.doc.id}"
                w_urn = f"urn:ddi:{self.doc.agency}:{w_id}:{self.doc.version}"
                m4_w = m4.Weighting(
                    id=w_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=w_urn,
                    description=self._to_lang_strings(None, su.weighting),
                )
                m4_weightings.append(m4_w)
                pe_id = f"pe_{self.doc.id}"
                pe_urn = f"urn:ddi:{self.doc.agency}:{pe_id}:{self.doc.version}"
                m4_pe = m4.ProcessingEvent(
                    id=pe_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=pe_urn,
                    weighting_reference=[m4_w],
                )
                m4_processing_events.append(m4_pe)
                pes_id = f"pes_{self.doc.id}"
                pes_urn = f"urn:ddi:{self.doc.agency}:{pes_id}:{self.doc.version}"
                m4_processing_event_scheme = m4.ProcessingEventScheme(
                    id=pes_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=pes_urn,
                    processing_event_reference=m4_processing_events,
                )

            dc_id = self.doc.data_collection_id or f"dc_{self.doc.id}"
            dc_urn = self.doc.data_collection_urn or f"urn:ddi:{self.doc.agency}:{dc_id}:{self.doc.version}"
            m4_data_collection = m4.DataCollection(
                id=dc_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=dc_urn,
                data_collection_module_name=self._to_lang_strings(None, f"Data Collection for {self.doc.id}"),
                methodology_reference=m4_methodology,
                collection_event=collection_events,
                question_scheme_reference=[m4_question_scheme] if m4_question_scheme else [],
                instrument_reference=m4_instruments,
                processing_event_scheme_reference=[m4_processing_event_scheme] if m4_processing_event_scheme else [],
            )

        # 4. Variables
        m4_variables: dict[str, m4.Variable] = {}
        for v in self.doc.variables:
            var_rep = None
            if v.representation_type == "code" and v.codelist_id and v.codelist_id in m4_codelists:
                cl_ref = m4_codelists[v.codelist_id]
                code_rep = m4.CodeRepresentationBaseType(code_list_reference=cl_ref)
                var_rep = m4.VariableRepresentationType(value_representation=code_rep)
            elif v.representation_type == "numeric":
                num_range = None
                if v.min_value is not None or v.max_value is not None:
                    num_range = [
                        m4.NumberRangeType(
                            low=m4.NumberRangeValueType(decimal_value=Decimal(str(v.min_value)))
                            if v.min_value is not None
                            else None,
                            high=m4.NumberRangeValueType(decimal_value=Decimal(str(v.max_value)))
                            if v.max_value is not None
                            else None,
                        )
                    ]
                num_rep = m4.NumericRepresentationBaseType(
                    numeric_type_code=m4.CodeValueType(string_value=v.numeric_type or "integer"),
                    decimal_positions=v.decimal_places,
                    number_range=num_range or [],
                )
                var_rep = m4.VariableRepresentationType(value_representation=num_rep)
            elif v.representation_type == "datetime":
                dt_rep = m4.DateTimeRepresentationBaseType(
                    date_field_format=m4.CodeValueType(string_value=v.date_format) if v.date_format else None
                )
                var_rep = m4.VariableRepresentationType(value_representation=dt_rep)
            else:
                txt_rep = m4.TextRepresentationBaseType(max_length=v.max_length)
                var_rep = m4.VariableRepresentationType(value_representation=txt_rep)

            q_ref_list: list[m4.Question] = []
            if v.question_id and v.question_id in m4_questions:
                q_ref_list.append(m4_questions[v.question_id])

            v_uaps: list[m4.StandardKeyValuePairType] = []
            if v.file_id:
                v_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:file_id"),
                        attribute_value=m4.CodeValueType(string_value=v.file_id),
                    )
                )
            if v.concept:
                v_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:concept"),
                        attribute_value=m4.CodeValueType(string_value=v.concept),
                    )
                )
            if v.universe:
                v_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:universe"),
                        attribute_value=m4.CodeValueType(string_value=v.universe),
                    )
                )
            if v.statistics:
                v_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:summary_statistics"),
                        attribute_value=m4.CodeValueType(
                            string_value=json.dumps([asdict(s) for s in v.statistics], ensure_ascii=False)
                        ),
                    )
                )
            if v.category_statistics:
                v_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:category_statistics"),
                        attribute_value=m4.CodeValueType(
                            string_value=json.dumps([asdict(cs) for cs in v.category_statistics], ensure_ascii=False)
                        ),
                    )
                )

            m4_v = m4.Variable(
                id=v.id,
                agency=v.agency,
                version=v.version,
                urn=v.urn,
                variable_name=self._to_lang_strings(None, v.name),
                label=self._to_lang_strings(v.labels, v.label),
                description=self._to_lang_strings(v.descriptions, v.description),
                variable_representation=var_rep,
                question_reference=q_ref_list,
                user_attribute_pair=v_uaps,
            )
            m4_variables[v.id] = m4_v

        # 5. Variable Groups
        m4_groups: list[m4.VariableGroup] = []
        for grp in self.doc.variable_groups:
            linked_vars = [m4_variables[v_id] for v_id in grp.variable_ids if v_id in m4_variables]
            m4_grp = m4.VariableGroup(
                id=grp.id,
                agency=grp.agency,
                version=grp.version,
                urn=grp.urn,
                variable_group_name=self._to_lang_strings(None, grp.name),
                label=self._to_lang_strings(grp.labels, grp.label),
                variable_reference=linked_vars,
            )
            m4_groups.append(m4_grp)

        # VariableScheme
        vs_id = self.doc.variable_scheme_id or f"vs_{self.doc.id}"
        vs_urn = self.doc.variable_scheme_urn or f"urn:ddi:{self.doc.agency}:{vs_id}:{self.doc.version}"
        m4_variable_scheme = m4.VariableScheme(
            id=vs_id,
            agency=self.doc.agency,
            version=self.doc.version,
            urn=vs_urn,
            variable_scheme_name=self._to_lang_strings(None, f"Variable Scheme for {self.doc.id}"),
            variable_reference=list(m4_variables.values()),
            variable_group_reference=m4_groups,
        )

        # LogicalProduct
        lp_id = self.doc.logical_product_id or f"lp_{self.doc.id}"
        lp_urn = self.doc.logical_product_urn or f"urn:ddi:{self.doc.agency}:{lp_id}:{self.doc.version}"
        m4_logical_product = m4.LogicalProduct(
            id=lp_id,
            agency=self.doc.agency,
            version=self.doc.version,
            urn=lp_urn,
            category_scheme_reference=list(m4_category_schemes.values()) if m4_categories else [],
            code_list_scheme_reference=[m4_codelist_scheme] if m4_codelists else [],
            variable_scheme_reference=[m4_variable_scheme],
        )

        # 6. Physical Instances & Statistical Summary
        stats_items = self.assemble_statistics()
        stats_stubs: list[m4.VariableStatistics] = [
            m4.VariableStatistics(
                id=vs.id,
                agency=vs.agency,
                version=vs.version,
                urn=vs.urn,
            )
            for vs in stats_items
        ]
        m4_stat_summary = m4.StatisticalSummaryType(variable_statistics_reference=stats_stubs) if stats_stubs else None

        m4_phys_instances: list[m4.PhysicalInstance] = []
        for pi in self.doc.physical_instances:
            valid_uri = pi.file_uri if pi.file_uri and m4._is_valid_uri_reference(pi.file_uri) else None
            data_file_id = m4.DataFileIdentificationType(
                data_file_uri=m4.URIType(any_uri_value=valid_uri) if valid_uri else None
            )
            pi_uaps: list[m4.StandardKeyValuePairType] = []
            if pi.file_id:
                pi_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:file_id"),
                        attribute_value=m4.CodeValueType(string_value=pi.file_id),
                    )
                )
            if pi.file_name:
                pi_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:file_name"),
                        attribute_value=m4.CodeValueType(string_value=pi.file_name),
                    )
                )
            if pi.file_uri and not valid_uri:
                pi_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:raw_file_uri"),
                        attribute_value=m4.CodeValueType(string_value=pi.file_uri),
                    )
                )
            if getattr(pi, "file_description", None):
                pi_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:file_description"),
                        attribute_value=m4.CodeValueType(string_value=pi.file_description),
                    )
                )
            if pi.case_count is not None:
                pi_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:case_count"),
                        attribute_value=m4.CodeValueType(string_value=str(pi.case_count)),
                    )
                )
            if pi.var_count is not None:
                pi_uaps.append(
                    m4.StandardKeyValuePairType(
                        attribute_key=m4.CodeValueType(string_value="ddi:var_count"),
                        attribute_value=m4.CodeValueType(string_value=str(pi.var_count)),
                    )
                )
            m4_pi = m4.PhysicalInstance(
                id=pi.id,
                agency=pi.agency,
                version=pi.version,
                urn=pi.urn,
                data_file_identification=[data_file_id],
                statistical_summary=m4_stat_summary,
                user_attribute_pair=pi_uaps,
            )
            m4_phys_instances.append(m4_pi)

        # 7. StudyUnit Citation, Coverage, Series, Universe, OtherMaterial
        cit_creators = [
            m4.CreatorType(creator_name=m4.BibliographicNameType(name=self._to_lang_strings(None, c)))
            for c in su.creators
        ]
        cit_publishers = [
            m4.PublisherType(
                publisher_name=m4.BibliographicNameType(name=self._to_lang_strings(None, p)),
                publisher_role=[m4.CodeValueType(string_value="Producer")],
            )
            for p in su.publishers
        ]
        cit_publishers.extend(
            m4.PublisherType(
                publisher_name=m4.BibliographicNameType(name=self._to_lang_strings(None, d)),
                publisher_role=[m4.CodeValueType(string_value="Distributor")],
            )
            for d in su.distributors
        )
        cit_contributors: list[m4.ContributorType] = [
            m4.ContributorType(
                contributor_name=m4.BibliographicNameType(name=self._to_lang_strings(None, name)),
                contributor_role=[m4.CodeValueType(string_value=role)] if role else [],
            )
            for name, role in su.contributors
        ]
        cit_contributors.extend(
            m4.ContributorType(
                contributor_name=m4.BibliographicNameType(name=self._to_lang_strings(None, dep)),
                contributor_role=[m4.CodeValueType(string_value="Depositor")],
            )
            for dep in su.depositors
        )
        for ct_name, ct_email, _ in su.contacts:
            display_name = f"{ct_name} ({ct_email})" if ct_name and ct_email else (ct_name or ct_email or "")
            if display_name:
                cit_contributors.append(
                    m4.ContributorType(
                        contributor_name=m4.BibliographicNameType(name=self._to_lang_strings(None, display_name)),
                        contributor_role=[m4.CodeValueType(string_value="Contact")],
                    )
                )

        intl_identifiers = []
        for id_agency, id_val, _ in su.identifiers:
            managing = id_agency
            if not managing and id_val.lower().startswith("doi:"):
                managing = "DOI"
            intl_identifiers.append(
                m4.InternationalIdentifierType(
                    identifier_content=id_val,
                    managing_agency=m4.CodeValueType(string_value=managing) if managing else None,
                )
            )

        pub_date_raw = su.dist_dates[0] if su.dist_dates else (su.prod_dates[0] if su.prod_dates else None)
        m4_citation = m4.CitationType(
            title=self._to_lang_strings(su.titles, su.title),
            sub_title=self._to_lang_strings(su.sub_titles, su.sub_title),
            alternate_title=self._to_lang_strings(su.alt_titles, su.alt_title),
            creator=cit_creators,
            publisher=cit_publishers,
            contributor=cit_contributors,
            publication_date=self._to_date_type(pub_date_raw),
            international_identifier=intl_identifiers,
            copyright=self._to_lang_strings(su.copyrights),
        )

        # Series Statement
        m4_series = [
            m4.SeriesStatementType(
                series_name=self._to_lang_strings(None, ser_name),
                series_description=self._to_lang_strings(None, ser_info),
                series_repository_location=[ser_uri] if ser_uri else [],
            )
            for ser_name, ser_info, ser_uri in su.series
        ]

        # Coverage (Topical, Temporal, Spatial)
        m4_topical_cov = None
        if su.keywords or su.topics:
            m4_topical_cov = m4.TopicalCoverageType(
                id=f"tc_{su.id}",
                agency=su.agency,
                keyword=self._to_intl_code_values(su.keywords),
                subject=self._to_intl_code_values(su.topics),
            )

        m4_temporal_cov = None
        if su.temporal_coverage:
            ref_date = self._to_reference_date(su.temporal_coverage[0], su.temporal_coverage[1])
            if ref_date is not None:
                m4_temporal_cov = m4.TemporalCoverageType(
                    id=f"tempc_{su.id}",
                    agency=su.agency,
                    reference_date=[ref_date],
                )

        m4_spatial_cov = None
        if su.spatial_coverage or su.geographic_units:
            spatial_descs = self._to_lang_strings([(self.doc.language or "en", s) for s in su.spatial_coverage])
            spatial_descs.extend(self._to_lang_strings(su.geographic_units))
            m4_spatial_cov = m4.GeographicCoverageType(
                id=f"sc_{su.id}",
                agency=su.agency,
                description=spatial_descs,
            )

        m4_coverage = None
        if m4_topical_cov or m4_temporal_cov or m4_spatial_cov:
            m4_coverage = m4.CoverageType(
                topical_coverage=m4_topical_cov,
                temporal_coverage=m4_temporal_cov,
                spatial_coverage=m4_spatial_cov,
            )

        # Universe & ConceptualComponent
        m4_conceptual_component = None
        m4_universe_scheme = None
        m4_universe = None
        if su.universe or su.universes:
            u_id = f"u_{self.doc.id}"
            u_urn = f"urn:ddi:{self.doc.agency}:{u_id}:{self.doc.version}"
            m4_universe = m4.Universe(
                id=u_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=u_urn,
                description=self._to_lang_strings(su.universes, su.universe),
            )
            us_id = f"us_{self.doc.id}"
            us_urn = f"urn:ddi:{self.doc.agency}:{us_id}:{self.doc.version}"
            m4_universe_scheme = m4.UniverseScheme(
                id=us_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=us_urn,
                universe_reference=[m4_universe],
            )
            cc_id = self.doc.conceptual_component_id or f"cc_{self.doc.id}"
            cc_urn = self.doc.conceptual_component_urn or f"urn:ddi:{self.doc.agency}:{cc_id}:{self.doc.version}"
            m4_conceptual_component = m4.ConceptualComponent(
                id=cc_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=cc_urn,
                conceptual_component_module_name=self._to_lang_strings(None, f"Conceptual Component for {self.doc.id}"),
                universe_scheme_reference=[m4_universe_scheme],
            )

        # OtherMaterialScheme (Related Studies & Holdings)
        m4_other_material_scheme = None
        m4_other_materials: list[m4.OtherMaterial] = []
        for idx, rs in enumerate(su.related_studies, start=1):
            om_id = f"om_rel_{idx}_{self.doc.id}"
            om_urn = f"urn:ddi:{self.doc.agency}:{om_id}:{self.doc.version}"
            m4_other_materials.append(
                m4.OtherMaterial(
                    id=om_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=om_urn,
                    type_of_material=m4.CodeValueType(string_value="RelatedStudy"),
                    description=self._to_lang_strings(None, rs),
                )
            )
        for idx, (h_uri, h_loc, h_txt) in enumerate(su.holdings, start=1):
            om_id = f"om_hold_{idx}_{self.doc.id}"
            om_urn = f"urn:ddi:{self.doc.agency}:{om_id}:{self.doc.version}"
            desc_text = " - ".join(part for part in (h_loc, h_txt) if part) or None
            m4_other_materials.append(
                m4.OtherMaterial(
                    id=om_id,
                    agency=self.doc.agency,
                    version=self.doc.version,
                    urn=om_urn,
                    type_of_material=m4.CodeValueType(string_value="Holdings"),
                    description=self._to_lang_strings(None, desc_text),
                    external_url_reference=[h_uri] if h_uri else [],
                )
            )
        if m4_other_materials:
            oms_id = f"oms_{self.doc.id}"
            oms_urn = f"urn:ddi:{self.doc.agency}:{oms_id}:{self.doc.version}"
            m4_other_material_scheme = m4.OtherMaterialScheme(
                id=oms_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=oms_urn,
                other_material_reference=m4_other_materials,
            )

        # StudyUnit
        m4_study_unit = m4.StudyUnit(
            id=su.id,
            agency=su.agency,
            version=su.version,
            urn=su.urn,
            citation=m4_citation,
            abstract=self._to_lang_strings(su.abstracts, su.abstract),
            universe_reference=m4_universe,
            series_statement=m4_series,
            coverage=m4_coverage,
            analysis_unit=[m4.CodeValueType(string_value=val) for _, val in su.analysis_units]
            if su.analysis_units
            else ([m4.CodeValueType(string_value=su.analysis_unit)] if su.analysis_unit else []),
            analysis_units_covered=self._to_lang_strings(su.analysis_units, su.analysis_unit),
            kind_of_data=[m4.KindOfDataType(string_value=val) for _, val in su.data_kinds],
            other_material_scheme_reference=[m4_other_material_scheme] if m4_other_material_scheme else [],
            conceptual_component_reference=[m4_conceptual_component] if m4_conceptual_component else [],
            data_collection_reference=[m4_data_collection] if m4_data_collection else [],
            logical_product_reference=[m4_logical_product],
            physical_instance_reference=m4_phys_instances,
        )

        # Collect ordered concrete items for ItemContainer and resource streams
        items: list[m4.CogsItem] = [m4_study_unit]
        if m4_conceptual_component and m4_universe_scheme and m4_universe:
            items.append(m4_conceptual_component)
            items.append(m4_universe_scheme)
            items.append(m4_universe)
        if m4_other_material_scheme:
            items.append(m4_other_material_scheme)
            items.extend(m4_other_materials)
        if m4_logical_product:
            items.append(m4_logical_product)
        if m4_categories:
            items.extend(m4_category_schemes.values())
            items.extend(m4_categories.values())
        if m4_codelists:
            items.append(m4_codelist_scheme)
            items.extend(m4_codelists.values())
        if m4_variables:
            items.append(m4_variable_scheme)
            items.extend(m4_variables.values())
            items.extend(m4_groups)
        if m4_data_collection:
            items.append(m4_data_collection)
            if m4_methodology:
                items.append(m4_methodology)
            items.extend(m4_collector_orgs)
            items.extend(m4_instruments)
            if m4_processing_event_scheme:
                items.append(m4_processing_event_scheme)
                items.extend(m4_processing_events)
                items.extend(m4_weightings)
            if m4_question_scheme:
                items.append(m4_question_scheme)
                items.extend(m4_questions.values())
        items.extend(m4_phys_instances)
        self._assembled_study_unit = m4_study_unit
        self._assembled_items = items

        return m4_study_unit

    def assemble_resource_package(self) -> m4.ResourcePackage:
        """Assemble a DDI 4.0 RC1 ResourcePackage holding the converted reusable modules."""
        su = self.assemble()
        rp_id = f"rp_{self.doc.id}"
        return m4.ResourcePackage(
            id=rp_id,
            agency=self.doc.agency,
            version=self.doc.version,
            urn=f"urn:ddi:{self.doc.agency}:{rp_id}:{self.doc.version}",
            citation=su.citation,
            abstract=list(su.abstract),
            coverage=su.coverage,
            conceptual_component_reference=list(su.conceptual_component_reference),
            data_collection_reference=list(su.data_collection_reference),
            logical_product_reference=list(su.logical_product_reference),
            physical_instance_reference=list(su.physical_instance_reference),
        )

    def assemble_instance(
        self,
        packaging: Literal["instance", "resource_package"] = "instance",
    ) -> m4.DDIInstance:
        """Assemble a DDI 4.0 RC1 DDIInstance containing either a StudyUnit or ResourcePackage."""
        if packaging not in ("instance", "resource_package"):
            raise ValueError(
                f"Unsupported DDI-Lifecycle packaging '{packaging}'. Use 'instance' or 'resource_package'."
            )
        inst_id = f"inst_{self.doc.id}"
        inst_urn = f"urn:ddi:{self.doc.agency}:{inst_id}:{self.doc.version}"
        if packaging == "resource_package":
            rp = self.assemble_resource_package()
            return m4.DDIInstance(
                id=inst_id,
                agency=self.doc.agency,
                version=self.doc.version,
                urn=inst_urn,
                citation=rp.citation,
                resource_package_reference=[rp],
            )
        su = self.assemble()
        return m4.DDIInstance(
            id=inst_id,
            agency=self.doc.agency,
            version=self.doc.version,
            urn=inst_urn,
            citation=su.citation,
            study_unit_reference=[su],
        )

    def assemble_container(self) -> m4.ItemContainer:
        """Assemble a complete DDI 4.0 RC1 ItemContainer with all child items."""
        study_unit = self.assemble()
        container = m4.ItemContainer()
        container.top_level_references.append(study_unit)
        container.items = list(self._assembled_items)
        return container

    def to_json(self, indent: int = 2) -> str:
        """Serialize converted lifecycle model to canonical DDI 4.0 ItemContainer JSON."""
        container = self.assemble_container()
        return container.to_json(indent=indent)

    def to_xml(self, xml_declaration: bool = True) -> str:
        """Serialize converted lifecycle model to canonical DDI 4.0 ItemContainer XML."""
        ET.register_namespace("", m4.TARGET_NAMESPACE)
        ET.register_namespace(m4.XSI_PREFIX, m4.XSI_NAMESPACE)
        container = self.assemble_container()
        return container.to_xml(xml_declaration=xml_declaration)

    def to_dict(self) -> dict[str, Any]:
        """Serialize converted lifecycle model to Python dictionary with topLevelReferences and items."""
        container = self.assemble_container()
        return container.to_dict()

    def iter_resource_dicts(self) -> list[dict[str, Any]]:
        """Yields flat DDI 4.0 RC1 resource dictionaries for line-by-line JSONL streaming."""
        container_dict = self.to_dict()
        return container_dict.get("items", [])

    def to_jsonl(self) -> str:
        """Serializes flat DDI 4.0 RC1 resources to JSON Lines (.jsonl) format."""
        lines = [json.dumps(item, ensure_ascii=False) for item in self.iter_resource_dicts()]
        return "\n".join(lines) + ("\n" if lines else "")

    def assemble_statistics(self) -> list[m4.VariableStatistics]:
        """Assemble native DDI 4.0 RC1 VariableStatistics for all variables carrying empirical stats."""
        stats_list: list[m4.VariableStatistics] = []
        for v in self.doc.variables:
            if not v.statistics and not v.category_statistics:
                continue

            sum_stats: list[m4.SummaryStatisticType] = []
            for s in v.statistics:
                try:
                    s_val = Decimal(str(s.value))
                except Exception:
                    s_val = None
                if s_val is not None:
                    sum_stats.append(
                        m4.SummaryStatisticType(
                            type_of_summary_statistic=m4.CodeValueType(string_value=s.type),
                            statistic=m4.StatisticType(
                                decimal_value=s_val,
                                is_weighted=s.is_weighted,
                            ),
                        )
                    )

            unfiltered_cat_stats: list[m4.UnfilteredCategoryStatisticsType] = []
            if v.category_statistics:
                var_cats: list[m4.VariableCategoryType] = []
                for cs in v.category_statistics:
                    try:
                        cs_val = Decimal(str(cs.value))
                    except Exception:
                        cs_val = None
                    if cs_val is not None:
                        var_cats.append(
                            m4.VariableCategoryType(
                                category_value=m4.CategoryValueType(value=m4.ValueType(string_value=cs.code_value)),
                                category_statistic=[
                                    m4.CategoryStatisticType(
                                        type_of_category_statistic=m4.CodeValueType(string_value=cs.type),
                                        statistic=m4.StatisticType(
                                            decimal_value=cs_val,
                                            is_weighted=cs.is_weighted,
                                        ),
                                    )
                                ],
                            )
                        )
                if var_cats:
                    unfiltered_cat_stats.append(m4.UnfilteredCategoryStatisticsType(variable_category=var_cats))

            total_responses: int | None = None
            for s in v.statistics:
                if s.type in ("vald", "valid"):
                    try:
                        total_responses = int(round(float(s.value)))
                    except (TypeError, ValueError) as exc:
                        logger.debug("Skipping non-numeric valid statistic value %r: %s", s.value, exc)
            if total_responses is None and v.category_statistics:
                try:
                    total_responses = int(round(sum(float(cs.value) for cs in v.category_statistics)))
                except (TypeError, ValueError) as exc:
                    logger.debug("Skipping non-numeric category statistics sum: %s", exc)

            vs_id = f"vs_{v.id}"
            vs_urn = f"urn:ddi:{v.agency}:{vs_id}:{v.version}"
            vs = m4.VariableStatistics(
                id=vs_id,
                agency=v.agency,
                version=v.version,
                urn=vs_urn,
                variable_reference=m4.Variable(
                    id=v.id,
                    agency=v.agency,
                    version=v.version,
                    urn=v.urn,
                ),
                total_responses=total_responses,
                summary_statistic=sum_stats,
                unfiltered_category_statistics=unfiltered_cat_stats,
            )
            stats_list.append(vs)

        return stats_list

    def assemble_stats_container(self) -> m4.ItemContainer:
        """Assemble a dedicated DDI 4.0 RC1 ItemContainer with all VariableStatistics."""
        stats_list = self.assemble_statistics()
        container = m4.ItemContainer()
        if self.doc.physical_instances:
            pi = self.doc.physical_instances[0]
            container.top_level_references.append(
                m4.PhysicalInstance(
                    id=pi.id,
                    agency=pi.agency,
                    version=pi.version,
                    urn=pi.urn,
                )
            )
        container.items = list(stats_list)
        return container

    def to_stats_json(self, indent: int = 2) -> str:
        """Serialize dedicated empirical statistics container to DDI 4.0 JSON."""
        container = self.assemble_stats_container()
        return container.to_json(indent=indent)

    def to_stats_dict(self) -> dict[str, Any]:
        """Serialize dedicated empirical statistics container to Python dictionary."""
        container = self.assemble_stats_container()
        return container.to_dict()
