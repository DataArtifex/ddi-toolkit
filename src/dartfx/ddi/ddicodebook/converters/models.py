from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ConvertedStatistic:
    type: str  # mean, median, mode, stdev, min, max, valid, invalid, other
    value: float
    is_weighted: bool = False


@dataclass
class ConvertedCategoryStatistic:
    code_value: str
    type: str = "freq"
    value: float = 0.0
    is_weighted: bool = False
    weight_var: str | None = None


@dataclass
class ConvertedCode:
    id: str
    value: str
    category_id: str
    category_urn: str
    label: str
    is_missing: bool = False
    labels: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedCategory:
    id: str
    agency: str
    version: str
    urn: str
    label: str
    description: str | None = None
    is_missing: bool = False
    category_scheme_id: str | None = None
    category_scheme_urn: str | None = None
    labels: list[tuple[str, str]] = field(default_factory=list)
    descriptions: list[tuple[str, str]] = field(default_factory=list)
    user_attributes: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedCategoryScheme:
    id: str
    agency: str
    version: str
    urn: str
    name: str
    category_ids: list[str] = field(default_factory=list)
    codelist_id: str | None = None


@dataclass
class ConvertedCodeList:
    id: str
    agency: str
    version: str
    urn: str
    name: str
    label: str
    category_scheme_id: str | None = None
    category_scheme_urn: str | None = None
    codes: list[ConvertedCode] = field(default_factory=list)
    labels: list[tuple[str, str]] = field(default_factory=list)
    names: list[tuple[str, str]] = field(default_factory=list)
    user_attributes: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedQuestionItem:
    id: str
    agency: str
    version: str
    urn: str
    question_name: str
    question_text: str
    interviewer_instruction: str | None = None
    question_names: list[tuple[str, str]] = field(default_factory=list)
    question_texts: list[tuple[str, str]] = field(default_factory=list)
    interviewer_instructions: list[tuple[str, str]] = field(default_factory=list)
    user_attributes: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedVariable:
    id: str
    agency: str
    version: str
    urn: str
    name: str
    label: str
    description: str | None = None
    representation_type: str = "text"  # code, numeric, text, datetime
    codelist_id: str | None = None
    codelist_urn: str | None = None
    numeric_type: str | None = None  # integer, decimal, float
    decimal_places: int | None = None
    min_value: float | None = None
    max_value: float | None = None
    max_length: int | None = None
    date_format: str | None = None
    question_id: str | None = None
    question_urn: str | None = None
    universe: str | None = None
    concept: str | None = None
    statistics: list[ConvertedStatistic] = field(default_factory=list)
    category_statistics: list[ConvertedCategoryStatistic] = field(default_factory=list)
    file_id: str | None = None
    start_pos: int | None = None
    end_pos: int | None = None
    width: int | None = None
    rec_seg_no: int | None = None
    labels: list[tuple[str, str]] = field(default_factory=list)
    descriptions: list[tuple[str, str]] = field(default_factory=list)
    concepts: list[tuple[str, str]] = field(default_factory=list)
    universes: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedVariableGroup:
    id: str
    agency: str
    version: str
    urn: str
    name: str
    label: str
    group_type: str | None = None
    variable_ids: list[str] = field(default_factory=list)
    labels: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedPhysicalInstance:
    id: str
    agency: str
    version: str
    urn: str
    file_id: str
    file_name: str
    file_uri: str | None = None
    file_description: str | None = None
    case_count: int | None = None
    var_count: int | None = None
    fingerprint: str | None = None
    fingerprint_type: str | None = None


@dataclass
class ConvertedStudyUnit:
    id: str
    agency: str
    version: str
    urn: str
    title: str
    sub_title: str | None = None
    alt_title: str | None = None
    abstract: str | None = None
    creators: list[str] = field(default_factory=list)
    publishers: list[str] = field(default_factory=list)
    distributors: list[str] = field(default_factory=list)
    contributors: list[tuple[str, str | None]] = field(default_factory=list)
    contacts: list[tuple[str, str | None, str | None]] = field(default_factory=list)
    depositors: list[str] = field(default_factory=list)
    identifiers: list[tuple[str | None, str, str | None]] = field(default_factory=list)
    software: list[tuple[str, str | None, str | None]] = field(default_factory=list)
    series: list[tuple[str | None, str | None, str | None]] = field(default_factory=list)
    holdings: list[tuple[str | None, str | None, str | None]] = field(default_factory=list)
    copyrights: list[tuple[str, str]] = field(default_factory=list)
    prod_dates: list[str] = field(default_factory=list)
    dist_dates: list[str] = field(default_factory=list)
    keywords: list[tuple[str, str, str | None, str | None]] = field(default_factory=list)
    topics: list[tuple[str, str, str | None, str | None]] = field(default_factory=list)
    temporal_coverage: tuple[str, str] | None = None
    collection_dates: tuple[str, str] | None = None
    spatial_coverage: list[str] = field(default_factory=list)
    geographic_units: list[tuple[str, str]] = field(default_factory=list)
    analysis_unit: str | None = None
    analysis_units: list[tuple[str, str]] = field(default_factory=list)
    universe: str | None = None
    universes: list[tuple[str, str]] = field(default_factory=list)
    data_kinds: list[tuple[str, str]] = field(default_factory=list)
    methodology: str | None = None
    sampling_procedure: str | None = None
    collection_mode: str | None = None
    data_collectors: list[str] = field(default_factory=list)
    collection_frequency: str | None = None
    research_instrument: str | None = None
    collection_situation: str | None = None
    weighting: str | None = None
    related_studies: list[str] = field(default_factory=list)
    titles: list[tuple[str, str]] = field(default_factory=list)
    sub_titles: list[tuple[str, str]] = field(default_factory=list)
    alt_titles: list[tuple[str, str]] = field(default_factory=list)
    abstracts: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConvertedLifecycleDocument:
    id: str
    agency: str
    version: str
    urn: str
    study_unit: ConvertedStudyUnit
    language: str = "en"
    questions: list[ConvertedQuestionItem] = field(default_factory=list)
    categories: list[ConvertedCategory] = field(default_factory=list)
    category_schemes: list[ConvertedCategoryScheme] = field(default_factory=list)
    category_scheme_mode: str = "single"
    codelists: list[ConvertedCodeList] = field(default_factory=list)
    variables: list[ConvertedVariable] = field(default_factory=list)
    variable_groups: list[ConvertedVariableGroup] = field(default_factory=list)
    physical_instances: list[ConvertedPhysicalInstance] = field(default_factory=list)
    diagnostics: list[dict[str, str]] = field(default_factory=list)
    raw_codelist_count: int = 0
    raw_category_count: int = 0
    raw_question_count: int = 0
    codelist_duplicates_removed: int = 0
    category_duplicates_removed: int = 0
    question_duplicates_removed: int = 0
    codelist_reduction_pct: float = 0.0
    category_reduction_pct: float = 0.0
    question_reduction_pct: float = 0.0
    logical_product_id: str = ""
    logical_product_urn: str = ""
    category_scheme_id: str = ""
    category_scheme_urn: str = ""
    codelist_scheme_id: str = ""
    codelist_scheme_urn: str = ""
    variable_scheme_id: str = ""
    variable_scheme_urn: str = ""
    data_collection_id: str = ""
    data_collection_urn: str = ""
    question_scheme_id: str = ""
    question_scheme_urn: str = ""
    conceptual_component_id: str = ""
    conceptual_component_urn: str = ""
    universe_scheme_id: str = ""
    universe_scheme_urn: str = ""
