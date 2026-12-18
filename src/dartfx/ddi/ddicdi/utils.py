import logging
import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import pyshacl
from rdflib import Graph

from .assistants import CdiAssistant


@lru_cache(maxsize=1)
def _load_cdi_shacl_graph() -> Graph:
    """Load and cache the bundled DDI-CDI 1.0 SHACL shapes graph."""
    shacl_path = Path(__file__).parent / "model_1_0_0.shacl.ttl"
    g = Graph()
    g.parse(str(shacl_path), format="turtle")
    return g


def ddi_cdi_resources_to_graph(resources: dict[str, CdiAssistant]) -> Graph:
    """
    Helper to convert a stack of DdiCdiResources to a RDF Graph
    """
    g = Graph()
    g.bind("cdi", "http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/")
    g.bind("skos", "http://www.w3.org/2004/02/skos/core#")

    for r in resources.values():
        if hasattr(r, "add_to_rdf_graph"):
            r.add_to_rdf_graph(g)
        elif hasattr(r, "to_rdf_graph"):
            r.to_rdf_graph(graph=g)
        else:
            logging.warning(f"Resource {r} has no serialization method")

    return g


def shacl_validate_ddi_cdi(data: Graph | str | Any) -> tuple[bool, Graph, str]:
    """
    Validates a DDI-CDI graph or Assistant resources using the model_1_0_0.shacl.ttl file.

    Args:
        data: The DDI-CDI graph to validate (rdflib.Graph, path to file, or dictionary of CdiAssistant resources).

    Returns:
        A tuple containing:
        - conforms (bool): True if the graph is valid, False otherwise.
        - results_graph (rdflib.Graph): The validation report graph.
        - results_text (str): The validation report as text.
    """
    shacl_path = os.path.join(os.path.dirname(__file__), "model_1_0_0.shacl.ttl")

    if isinstance(data, str):
        g = Graph()
        g.parse(data)
    elif isinstance(data, Graph):
        g = data
    elif isinstance(data, dict):
        g = ddi_cdi_resources_to_graph(data)
    else:
        raise ValueError("Unsupported data type for validation. Expected Graph, file path, or resources dict.")

    logging.info(f"Validating DDI-CDI graph against {shacl_path}")

    conforms, results_graph, results_text = pyshacl.validate(
        data_graph=g, shacl_graph=_load_cdi_shacl_graph(), inference=None, serialize_report_graph=False
    )

    return conforms, results_graph, results_text


_CDI_REFERENTIAL_QUERIES: tuple[tuple[str, str, str], ...] = (
    (
        "ddi_cdi.orphan_instance_variable",
        """
        PREFIX cdi: <http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/>
        SELECT ?iv WHERE {
            ?iv a cdi:InstanceVariable .
            FILTER NOT EXISTS { ?s ?p ?iv . FILTER(?s != ?iv) }
        }
        """,
        "InstanceVariable is not referenced by any DataStructure or component.",
    ),
    (
        "ddi_cdi.blank_node_dataset",
        """
        PREFIX cdi: <http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/>
        SELECT ?ds WHERE {
            ?ds a cdi:PhysicalDataSet .
            FILTER(isBlank(?ds))
        }
        """,
        "PhysicalDataSet uses a blank node instead of a persistent URI.",
    ),
)


def validate_ddi_cdi(
    data: Graph | str | Path | dict[str, CdiAssistant] | Any,
    *,
    profile: str | None = "cdif",
    strict: bool = False,
    include_shacl: bool = True,
    include_profile: bool = True,
    max_issues: int = 200,
    min_severity: str = "warning",
) -> Any:
    """Validate a DDI-CDI RDF graph and return a unified ``ValidationReport``.

    Level 1 (``schema``): RDF parseability + cached pySHACL validation
    (``inference="none"``).
    Level 2 (``profile``): SPARQL referential-integrity checks and CDIF
    profile alignment checks.
    """
    from dartfx.utils.validation import (
        ValidationIssue,
        ValidationLevel,
        ValidationReport,
        ValidationSeverity,
        parse_shacl_results_graph,
    )

    t0 = time.perf_counter()
    issues: list[ValidationIssue] = []
    engines_run: list[str] = ["rdflib"]
    metadata: dict[str, Any] = {"engines_run": engines_run, "strict": strict}

    g: Graph | None = None
    try:
        if isinstance(data, Graph):
            g = data
        elif isinstance(data, dict):
            g = ddi_cdi_resources_to_graph(data)
        elif isinstance(data, Path):
            g = Graph()
            g.parse(str(data))
        elif isinstance(data, str):
            stripped = data.lstrip()
            g = Graph()
            if Path(data).is_file():
                g.parse(data)
            elif stripped.startswith("{"):
                g.parse(data=data, format="json-ld")
            elif stripped.startswith("<"):
                g.parse(data=data, format="xml")
            else:
                g.parse(data=data, format="turtle")
        else:
            raise ValueError(f"Unsupported data type for DDI-CDI validation: {type(data).__name__}")
    except Exception as exc:
        issues.append(
            ValidationIssue(
                code="rdf.parse_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                location="#",
                engine="rdflib",
            )
        )

    score: float | None = None
    if g is not None:
        metadata["triple_count"] = len(g)

        if include_shacl:
            engines_run.append("pyshacl")
            try:
                _conforms, results_graph, _text = pyshacl.validate(
                    data_graph=g,
                    shacl_graph=_load_cdi_shacl_graph(),
                    inference="none",
                    serialize_report_graph=False,
                )
                issues.extend(
                    parse_shacl_results_graph(
                        results_graph,
                        level=ValidationLevel.SCHEMA,
                        engine="pyshacl",
                        code_prefix="ddi_cdi.shacl",
                        max_issues=max_issues,
                    )
                )
            except Exception as exc:
                issues.append(
                    ValidationIssue(
                        code="ddi_cdi.shacl_exception",
                        level=ValidationLevel.SCHEMA,
                        severity=ValidationSeverity.ERROR,
                        message=str(exc),
                        engine="pyshacl",
                    )
                )

        if include_profile:
            engines_run.append("sparql-integrity")
            checks_total = len(_CDI_REFERENTIAL_QUERIES) + 1
            checks_passed = 0

            # SPARQL referential integrity checks
            for code, sparql, msg in _CDI_REFERENTIAL_QUERIES:
                try:
                    rows = list(g.query(sparql))
                except Exception:
                    rows = []
                if rows:
                    for row in rows[:20]:
                        loc = str(row[0]) if not isinstance(row, bool) and hasattr(row, "__getitem__") else "#"
                        issues.append(
                            ValidationIssue(
                                code=code,
                                level=ValidationLevel.PROFILE,
                                severity=ValidationSeverity.WARNING,
                                message=msg,
                                location=loc,
                                dimension="integrity",
                                engine="sparql-integrity",
                            )
                        )
                else:
                    checks_passed += 1

            # Ensure at least one core DDI-CDI InstanceVariable or PhysicalDataSet exists
            has_core = any(
                g.query(
                    """
                    PREFIX cdi: <http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/>
                    ASK { { ?s a cdi:InstanceVariable } UNION { ?s a cdi:PhysicalDataSet } }
                    """
                )
            )
            if not has_core:
                issues.append(
                    ValidationIssue(
                        code="ddi_cdi.missing_core_entity",
                        level=ValidationLevel.PROFILE,
                        severity=ValidationSeverity.WARNING,
                        message="Graph contains no cdi:InstanceVariable or cdi:PhysicalDataSet entities.",
                        dimension="completeness",
                        engine="profile-rule",
                    )
                )
            else:
                checks_passed += 1

            score = round((checks_passed / checks_total) * 100.0, 2)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return ValidationReport.from_issues(
        spec="ddi-cdi@1.0",
        profile=profile if include_profile else None,
        issues=issues,
        strict=strict,
        include_profile=include_profile,
        score=score,
        max_issues=max_issues,
        min_severity=min_severity,
        duration_ms=elapsed_ms,
        metadata=metadata,
    )
