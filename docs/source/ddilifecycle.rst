DDI-Lifecycle & DDI 4.0 Processing
====================================

The ``ddilifecycle`` subpackage provides high-performance streaming XML parsing, schema crosswalks, and an advanced **Resource Profile & Topology Analysis** engine for **DDI-Lifecycle 3.3** XML documents.

It enables:

1. **Direct DDI-Lifecycle 3.3 Virtual Model & Bidirectional XML Codec**: Working directly with DDI-Lifecycle 3.3 via ``ddilifecycle.model_3_3`` (an XSD-derived virtual overlay over ``model_4_0_rc1`` that preserves 3.3-only fields, aliases renamed fields, and rejects 4.0-only types/fields), alongside ``from_ddi33_xml()``, ``to_ddi33_xml()``, ``validate_ddi33_compatibility()``, and lossless ``model_3_3.to_ddi40()`` / ``from_ddi40()`` conversion.
2. **Fragment Streaming & Crosswalks**: Transforming DDI 3.3 or 4.0 XML fragments into **DDI 3.3** (``model_version="3.3"``) or **DDI 4.0 RC1** (``model_version="4.0"``) Pydantic models via ``stream_ddil()``.
3. **Resource Profile & Topology Analysis**: Indexing all declared resources and references in a dual-pass streaming pipeline, profiling referencing mechanisms, classifying topology and multiplicity metrics, discovering multi-hop connecting paths, and exporting to interactive HTML, Markdown, JSON, Mermaid, Graphviz DOT, Turtle RDF, and NetworkX formats.

DDI-Lifecycle 3.3 Virtual Model & Codec
---------------------------------------

``dartfx.ddi.ddilifecycle.model_3_3`` provides direct DDI-Lifecycle 3.3 support without duplicating the 1,000+ shared classes from ``model_4_0_rc1``:

- **Zero-duplication aliases** for unchanged classes (e.g. ``model_3_3.Category is model.Category``).
- **Delta subclasses** for 3.3-specific attributes (e.g. ``CodeValueType.controlled_vocabulary_id``) and renamed field aliases (e.g. ``Variable.measurement_reference``, ``RepresentationType.classification_level``).
- **Strict 4.0-only exclusion** for types and fields introduced in DDI 4.0 (e.g. ``Population``, ``PopulationScheme``, ``ManagedCodeRepresentation``, ``Concept.broader_reference``).
- **Bidirectional multi-namespace 3.3 XML codec**:

.. code-block:: python

   from dartfx.ddi.ddilifecycle import (
       from_ddi33_xml,
       model_3_3,
       to_ddi33_xml,
       validate_ddi33_compatibility,
   )

   var = model_3_3.Variable(
       agency="org.example",
       id="V100",
       version="1.0.0",
       urn="urn:ddi:org.example:V100:1.0.0",
       is_weight=True,
   )
   xml_str = to_ddi33_xml(var, pretty=True, wrap_fragment=True, strict=True)
   parsed_33 = from_ddi33_xml(xml_str, target_model="3.3")
   parsed_40 = model_3_3.to_ddi40(parsed_33)
   issues = validate_ddi33_compatibility(parsed_40)

Overview & Architecture
-----------------------

DDI-Lifecycle documents are often large XML instances containing structured metadata fragments (such as ``QuestionItem``, ``Variable``, ``Category``, ``CodeList``, ``Universe``, etc.).

Streaming XML Deserialization
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``ddilifecycle`` subpackage uses XML element-by-element streaming (via ``xml.etree.ElementTree.iterparse``) to convert fragments on-the-fly without loading an entire multi-gigabyte XML DOM into memory.

DDI 3.3 to 4.0 Crosswalk & Adjustment Reference
-----------------------------------------------

Under the hood, ``stream_ddil`` normalizes differences between DDI-Lifecycle 3.3 and DDI 4.0 RC1 / COGS models before deserializing into Pydantic model instances. The adjustments include:

.. list-table::
   :widths: 22 28 50
   :header-rows: 1

   * - Category
     - DDI 3.3 Pattern
     - DDI 4.0 / Toolkit Adjustment
   * - **Namespace Unification**
     - Modular versioned namespaces (``ddi:instance:3_3``, ``ddi:reusable:3_3``, ``ddi:datacollection:3_3``, etc.)
     - Recursively mapped to the unified DDI 4.0 namespace: ``https://ddialliance.org/ddi``.
   * - **Container Children Flattening**
     - Hierarchical nested child definitions inside container schemes or instances (e.g. ``<Category>`` in ``<CategoryScheme>``, ``<Variable>`` in ``<VariableScheme>``, ``<StudyUnit>`` in ``<DDIInstance>``)
     - Streams each child as an independent top-level resource and synthesizes corresponding typed item references on the parent container (``CategoryReference``, ``VariableReference``, etc.) to comply with DDI 4.0 RC1 schemas.
   * - **Interviewer Instructions**
     - ``<InterviewerInstructionReference>`` placed directly inside ``<QuestionItem>``, ``<QuestionGrid>``, ``<QuestionBlock>``, or ``<QuestionConstruct>``
     - Automatically wrapped inside a parent ``<InterviewerInstructionAttachment>`` element with child ``interviewer_instruction_reference``.
   * - **Bibliographic Names**
     - ``<CreatorName>``, ``<ContributorName>``, ``<PublisherName>`` containing ``<r:String xml:lang="...">``
     - Child ``<String>`` is remapped to ``<Name>`` on ``BibliographicNameType`` models (populating ``name: list[LangString]``).
   * - **Substitution Groups**
     - Explicit substitution heads (e.g. ``<CodeDomain>``, ``<NumericRepresentation>``, ``<LiteralText>``)
     - Remapped to the abstract base element (e.g. ``<ResponseDomain>``, ``<ValueRepresentation>``, ``<TextContent>``) annotated with ``xsi:type="ddi:TypeName"``.
   * - **Multilingual & Dynamic Text**
     - Nested ``<r:String>`` or ``<d:Content>`` wrappers with ``xml:lang``
     - Converted directly to ``LangString`` or ``MultilingualStringValue`` models, preserving and propagating language tags.
   * - **Primitive Value Wrapping**
     - Simple text directly inside complex types (e.g. ``<StatisticDouble>794</StatisticDouble>``, ``<UserID>...``)
     - Element text wrapped into the corresponding typed sub-element (e.g. ``<DoubleValue>794</DoubleValue>`` or ``<StringValue>``).
   * - **Attribute-to-Element Promotion**
     - Schema flags expressed as XML attributes (e.g. ``@isCharacteristic``, ``@isOrdered``, ``@isUniversallyUnique``)
     - Matching attributes are converted to child XML elements matching Pydantic class fields.
   * - **Reference URN & Agency/ID Synchronization**
     - Elements or references with canonical URNs missing `<Agency>`, `<ID>`, `<Version>` (or vice versa)
     - Decomposes URN into agency, id, version, and synthesizes missing canonical URNs bidirectionally to ensure full model validity.
   * - **Strict Attribute Cleanup**
     - Non-schema XML attributes (e.g. schemaLocations, unused prefixes)
     - Stripped during element normalization to prevent Pydantic extra-attribute errors.

Resource Streaming & Transformation API
---------------------------------------

Transform an entire DDI-Lifecycle 3.x document to DDI 4.0 (JSON or XML) programmatically::

   from dartfx.ddi import ddilifecycle

   # Transform to DDI 4.0 JSON with pretty-printing
   stats = ddilifecycle.ddil324("my_study.ddi33.xml", format="json", pretty=True)
   print(f"Transformed {stats['total_resources']} resources in {stats['elapsed_seconds']:.2f}s")

   # Transform to DDI 4.0 XML (wrapped in ItemContainer)
   stats_xml = ddilifecycle.ddil324("my_study.ddi33.xml", "my_study.ddi40.xml", format="xml", pretty=True)

Stream resources in memory from a DDI 3.x XML file (supporting FragmentInstance and DDIInstance)::

   for resource in ddilifecycle.stream_ddil("my_study.ddi33.xml"):
       print(f"Resource type: {type(resource).__name__}, ID: {resource.id}")

Filter by specific resource types::

   for resource in ddilifecycle.stream_ddil(
       "my_study.ddi33.xml",
       resource_types=["QuestionItem", "Variable"]
   ):
       print(f"Question/Variable ID: {resource.id}")

Handle parsing errors cleanly with a custom error callback::

   def log_error(tag_name: str, exc: Exception):
       print(f"Failed to parse {tag_name}: {exc}")

   for resource in ddilifecycle.stream_ddil(
       "my_study.ddi33.xml",
       on_error=log_error
   ):
       pass

CLI Transformation (`dartfx-ddi ddil324`)
-----------------------------------------

The toolkit provides the ``ddil324`` command to convert DDI-Lifecycle 3.x XML documents (FragmentInstance or DDIInstance) to DDI 4.0 JSON or XML output directly from the terminal.

Convert to a default `.ddi40.json` file in the same directory:

.. code-block:: bash

   dartfx-ddi ddil324 my_study.ddi33.xml

Filter by resource type and pretty-print JSON:

.. code-block:: bash

   dartfx-ddi ddil324 my_study.ddi33.xml --filter "QuestionItem, Variable" --pretty

Convert to formatted DDI 4.0 XML (wrapped in ItemContainer):

.. code-block:: bash

   dartfx-ddi ddil324 my_study.ddi33.xml --format xml --pretty

Limit fragment count for quick inspection (default: 0 / unlimited):

.. code-block:: bash

   dartfx-ddi ddil324 my_study.ddi33.xml --limit 10

-------------------------------------------------------------------------------

Resource Profile & Topology Analysis Engine
-------------------------------------------

DDI-Lifecycle datasets are rich relational networks where resources reference each other across logical domains (e.g., ``QuestionConstruct`` → ``QuestionItem`` → ``Concept``, ``Variable`` → ``CodeList`` → ``Category``).

The **Resource Profile Engine** provides automated structural analysis, dependency mapping, referencing mechanism profiling, multi-hop path discovery, multiplicity classification, and rich interactive visualizations across entire DDI-L XML files.

.. seealso::
   For the complete end-to-end user guide with full CLI reference, interactive Vis.js HTML tabbed dashboard documentation, user attributes, language profiling, and reporting workflows, see the dedicated :doc:`ddilifecycle_profile` guide.

Standard & Version Identification
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

All profile models and summaries explicitly identify their target DDI specification family and version:

* ``ddi_standard``: ``"DDI-Lifecycle"`` (ready for future extension to ``"DDI-CDI"`` and ``"DDI-Codebook"``).
* ``standard_version``: ``"3.3"``.
* ``schema_version``: ``"1.0.0"`` (profile output format version).
* ``metadata``: Extensible key-value store (``dict[str, Any]``) available on ``DdiLifecycleProfile``, ``DdiLifecycleProfileSummary``, ``ClassNode``, and ``ClassProfileEdge`` for custom annotations.

Referencing Mechanism Intelligence
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

DDI-Lifecycle allows resources to be referenced through several distinct mechanisms in XML:

* ``urn``: By direct URN (``<r:URN>``) without explicit agency/ID.
* ``canonical_id``: By canonical identifier components (``<r:Agency>``, ``<r:ID>``, and optional ``<r:Version>``) without an explicit URN.
* ``both``: By both explicit URN and canonical agency/ID components.
* ``typeofobject_only``: By type annotation (``<r:TypeOfObject>``) without identifier payload.

The profiling engine catalogs and calculates counts (``referencing_mechanisms``) and percentages (``referencing_mechanisms_pct``) overall across the entire study and on each individual class-to-class edge.

Child Element Usage Statistics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For each resource type (class), the profiling engine inventories all child XML elements utilized across instances and computes granular usage metrics:

* ``element_name``: Local XML tag name (e.g. ``QuestionText``, ``ConceptReference``, ``CodeDomain``).
* ``count``: Total occurrences of the child element across all instances of the resource class.
* ``instance_count``: Number of distinct resource instances containing at least one occurrence.
* ``usage_pct``: Percentage of parent instances that contain this child element (``(instance_count / resource_count) * 100.0``).
* ``min_per_instance`` / ``max_per_instance``: Minimum and maximum occurrences in a single instance.
* ``avg_per_instance``: Average occurrences per instance containing this element.

These metrics are available on ``ClassNode.child_elements`` (keyed by element tag name), summarized in Markdown and JSON exports, and rendered interactively with progress bars and multiplicity badges in the HTML explorer.

Architecture: Dual-Pass Streaming
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To analyze large files without exceeding memory limits, ``analyze_ddil_profile`` executes a two-pass streaming process:

1. **Pass 1 (Resource Indexing & Child Element Statistics)**: Fast SAX / ``iterparse`` pass that scans every element, catalogs all declared resources, indexes their local ``<ID>``, ``<Agency>``, ``<Version>``, synthesizes canonical URNs, records the resource's class name, and computes per-instance child element frequencies.
2. **Pass 2 (Reference Resolution & Edge Synthesis)**: Streams all XML elements and examines all reference tags (e.g., ``<r:QuestionItemReference>``, ``<d:UniverseReference>``, ``<r:ConceptReference>``). It extracts target IDs or URNs, resolves them against the Pass 1 index, associates the source resource's class with the target's class, classifies the referencing mechanism, and records the exact XML element and containment path.

This dual-pass architecture ensures 100% accurate edge counts and multiplicity metrics even when referencing elements appear earlier in the XML document than their target definitions.

Topology & Multiplicity Metrics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The graph engine computes comprehensive structural metrics for nodes, edges, and the whole graph:

.. list-table::
   :widths: 25 75
   :header-rows: 1

   * - Metric
     - Description & Formula
   * - **Cardinality**
     - Multiplicity classification between source and target classes:

       * ``1:1``: Exactly 1 target per source, and targets are never reused (``distinct_sources == count == distinct_targets``).
       * ``1:N``: Sources reference multiple targets, but targets are unique to a single source.
       * ``N:1``: Multiple sources reference the same shared target instances (common in reusable items like ``Category`` or ``Concept``).
       * ``N:N``: Multiple sources reference multiple shared targets.
   * - **Target Reuse Multiplier**
     - Measures how heavily target resources are reused by source classes (``count / distinct_targets``). A high reuse factor (e.g., ``4.5x``) identifies shared conceptual anchors.
   * - **Average References / Source**
     - Average number of target references made per source instance (``count / distinct_sources``).
   * - **Node Role**
     - Functional position of the resource class in the dependency hierarchy:

       * **Root**: Only makes outgoing references; has 0 incoming references from other classes.
       * **Bridge**: Intermediary class with both incoming and outgoing references across distinct classes.
       * **Leaf**: Terminal class with incoming references but no outgoing references to other classes.
       * **Isolated**: Class with no incoming or outgoing references to any other resource class.
   * - **Functional Domain**
     - Automated taxonomy grouping based on DDI standard packages: ``study_unit``, ``data_collection``, ``logical_variable``, ``conceptual``, ``representation``, ``archive``, ``comparison``, ``reusable``, or ``generic``.
   * - **Graph Density**
     - Ratio of actual unique edge types to all possible directed pairs among active classes: :math:`\frac{|E|}{|V|(|V|-1)}`.
   * - **Resolution Rate**
     - Percentage of reference tags that resolved to internal resources declared within the file: :math:`\frac{\text{Internal Refs}}{\text{Total Refs}} \times 100\%`.
   * - **Max Dependency Depth**
     - Length of the longest acyclic directed reference path through the class graph.
   * - **Connected Components**
     - Number of isolated subgraphs / clusters in the undirected graph.
   * - **Central Hubs**
     - Top resource classes ranked by total degree (incoming + outgoing connections).

Python API Usage
~~~~~~~~~~~~~~~~

Analyzing a DDI-L XML File
^^^^^^^^^^^^^^^^^^^^^^^^^^

Analyze a file and obtain a ``DdiLifecycleProfile`` model instance:

.. code-block:: python

   from dartfx.ddi.ddilifecycle import analyze_ddil_profile

   # Analyze resource profile
   profile = analyze_ddil_profile("my_study.ddi33.xml", title="Survey Profile Graph")

   # Inspect summary metrics
   print(f"Standard: {profile.summary.ddi_standard} {profile.summary.standard_version}")
   print(f"Classes: {profile.summary.total_classes}")
   print(f"Reference instances: {profile.summary.total_reference_instances}")
   print(f"Graph density: {profile.summary.graph_density:.4f}")
   print(f"Resolution rate: {profile.summary.resolution_rate:.1f}%")
   print(f"Longest dependency path: {' -> '.join(profile.summary.longest_path)}")
   print(f"Referencing mechanisms: {profile.summary.referencing_mechanisms}")
   print(f"Mechanisms (%): {profile.summary.referencing_mechanisms_pct}")

Inspecting Nodes and Edges
^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

   # Inspect specific node and its child elements
   if "QuestionItem" in profile.nodes:
       node = profile.nodes["QuestionItem"]
       print(f"QuestionItem count: {node.resource_count}, Role: {node.role}, Domain: {node.functional_domain}")
       print(f"  Referenced by: {node.referrers}")
       print(f"  References to: {node.references}")
       for el_tag, cp in node.child_elements.items():
           print(f"  Child <{el_tag}>: {cp.count} total, {cp.instance_count} instances ({cp.usage_pct}%)")

   # Inspect edges
   for edge in profile.edges:
       print(
           f"{edge.source_class} -[{edge.reference_element}]-> {edge.target_class} "
           f"({edge.count} refs, {edge.cardinality}, reuse: {edge.target_reuse_factor}x, "
           f"mechanisms: {edge.referencing_mechanisms})"
       )

Multi-Hop Path Discovery & Subgraph Extraction
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Find all connecting paths between two classes or extract a focused subgraph:

.. code-block:: python

   # Find all paths between QuestionItem and OutParameter
   paths = profile.find_paths_between("QuestionItem", "OutParameter", max_hops=5, directed=False)
   for p in paths:
       print(f"Path ({p.hops} hops): {p.path_description} (Bottleneck count: {p.min_bottleneck_count})")

   # Extract focused connecting subgraph
   subgraph = profile.connecting_subgraph(between=["QuestionItem,OutParameter", "Variable,Category"])

   # Filter by class inclusions, exclusions, or threshold
   filtered = profile.filter(
       include_classes=["QuestionItem", "QuestionConstruct", "Variable", "Category"],
       min_count=5
   )

Interactive Vis.js HTML Network Explorer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The toolkit generates a standalone, self-contained interactive HTML explorer with rich dashboard controls:

.. code-block:: python

   html_content = profile.to_html(title="Interactive Profile Explorer")
   with open("survey_profile.html", "w", encoding="utf-8") as f:
       f.write(html_content)

Interactive HTML Features
^^^^^^^^^^^^^^^^^^^^^^^^^

* **Graph Summary Landing State**: When no node is selected, the sidebar displays an overview dashboard with key metrics (total resources, classes, density, resolution rate, max depth, referencing mechanisms breakdown), clickable longest dependency chain pills, central hub pills, and functional domain distribution bars.
* **Metric Tooltips**: Hover over summary metrics (Resolution Rate, Density, Max Depth, References Ratio, Cardinality, Target Reuse) to view concise explanatory definitions and formulas.
* **Dynamic Physics & Layout Controls**:
  * Toggle live force-directed physics on or off.
  * Switch to **Hierarchical Left → Right** (``LR``) horizontal tree or **Top → Down** (``UD``) vertical tree layouts.
* **Node & Edge Inspection**: Click any node or edge to inspect instance counts, incoming referrers, outgoing references, containment XML paths, cardinality, target reuse factors, and referencing mechanism distributions.
* **Live Search & Filtering**: Real-time fuzzy search box to instantly zoom into matching classes.
* **Display Toggles**:
  * **Labels Toggle**: Show/hide node labels to declutter large, dense networks.
  * **Isolated Nodes Toggle**: Show or hide unlinked resources.
* **High-Contrast Dark-Themed PNG Export**: One-click PNG capture with offscreen canvas rendering over a rich dark radial gradient (``#111827`` → ``#090d16``), ensuring crisp contrast for white labels and colored nodes.
* **Fullscreen Support**: Expand the explorer to full viewport for presentations and analysis.

Multi-Format Serialization & Exports
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The profile graph can be rendered into multiple formats directly via Python methods or CLI flags:

.. list-table::
   :widths: 18 20 62
   :header-rows: 1

   * - Format
     - Python Method
     - Description
   * - **Markdown**
     - ``profile.to_markdown()``
     - Structured Markdown report containing node summaries, referencing mechanisms breakdown, edge cardinality tables, paths, and topology insights.
   * - **Canonical JSON**
     - ``profile.to_json()``
     - Full JSON serialization of nodes, edges, summary metrics, referencing mechanisms, metadata, and connecting paths. Used for caching and API integration.
   * - **Mermaid**
     - ``profile.to_mermaid()``
     - Standalone Mermaid flowchart diagram code block with styled node classes and cardinality labels.
   * - **Interactive HTML**
     - ``profile.to_html()``
     - Standalone interactive Vis.js web application with dark dashboard, search, controls, and PNG export.
   * - **Graphviz DOT**
     - ``profile.to_dot()``
     - Graphviz DOT language representation with node styling and edge weights suitable for ``dot`` / ``neato`` rendering.
   * - **Turtle RDF**
     - ``profile.to_turtle()``
     - Semantic Web RDF graph serialized in Turtle format using W3C PROV-O, DCTERMS, and SKOS ontologies.
   * - **NetworkX**
     - ``profile.to_networkx()``
     - Converts to a ``networkx.DiGraph`` with node and edge attributes for complex graph algorithms and centrality calculations.

Canonical JSON Caching
~~~~~~~~~~~~~~~~~~~~~~

To eliminate repetitive XML parsing overhead on large files, the toolkit automatically saves a canonical JSON cache file (``<stem>.profile.json``) alongside the XML or in the specified output directory.

When running subsequent queries or format conversions:

1. The profile engine checks for an existing ``<stem>.profile.json``.
2. If found, it loads the cached profile **instantly** without touching the XML.
3. Use the ``--refresh`` / ``-r`` flag in CLI or parse directly with ``analyze_ddil_profile`` to force re-parsing.

CLI Usage (`dartfx-ddi ddil-profile`)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``ddil-profile`` command provides terminal access to profile graph generation and filtering:

Generate Markdown report to stdout:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml

Generate all output formats (Markdown, JSON, Mermaid, HTML, DOT, Turtle) in one pass:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml --format all --output-dir ./reports/

Generate interactive HTML explorer and Turtle RDF:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml --format html,ttl --output-dir ./reports/

Find multi-hop connecting paths between class pairs:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml --between QuestionItem,OutParameter --format md,html

Discover paths originating from a specific class:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml --from QuestionItem --max-hops 4

Filter by minimum reference threshold and include specific classes:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml --include QuestionItem,Variable,Category --min-count 5

Force re-parsing XML and refresh cached JSON:

.. code-block:: bash

   dartfx-ddi ddil-profile my_study.ddi33.xml --refresh --format html

CLI Options Reference
^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :widths: 25 20 55
   :header-rows: 1

   * - Option
     - Short Flag
     - Description
   * - ``--format``
     - ``-f``
     - Output formats: ``md``, ``json``, ``mermaid``, ``html``, ``dot``, ``ttl``, or ``all`` (comma-separated). Default: ``md``.
   * - ``--between``
     - ``-b``
     - Find connecting paths between class pairs (e.g., ``-b QuestionItem,OutParameter``). Repeatable.
   * - ``--from``
     - ``--from-class``
     - Discover paths originating from specified class(es).
   * - ``--to``
     - ``--to-class``
     - Discover paths leading into specified class(es).
   * - ``--max-hops``
     -
     - Maximum path length/hops for connecting paths (default: 5).
   * - ``--directed / --undirected``
     -
     - Enforce directed or undirected path traversal.
   * - ``--target-class``
     - ``-t``
     - Filter edges ending at this target class.
   * - ``--source-class``
     - ``-s``
     - Filter edges originating from this source class.
   * - ``--include``
     - ``-inc``
     - Include only specific resource classes.
   * - ``--exclude``
     - ``-exc``
     - Exclude specific resource classes.
   * - ``--min-count``
     - ``-m``
     - Minimum reference count threshold.
   * - ``--output``
     - ``-o``
     - Explicit output file path or base name.
   * - ``--output-dir``
     - ``-od``
     - Directory where reports will be saved.
   * - ``--mermaid / --no-mermaid``
     -
     - Include Mermaid diagram in Markdown report (default: False).
   * - ``--title``
     -
     - Custom title for reports and visualizations.
   * - ``--refresh``
     - ``-r``
     - Force re-parsing XML and refresh cached JSON.
   * - ``--progress / --no-progress``
     - ``-pgr / -npgr``
     - Display live progress bar while streaming.
   * - ``--loglevel``
     -
     - Log level: ``DEBUG``, ``INFO``, ``WARNING``, ``ERROR``, ``CRITICAL``.

API Reference
-------------

.. automodule:: dartfx.ddi.ddilifecycle.utils
    :members:
    :undoc-members:
    :show-inheritance:

Unified Validation Report
-------------------------

Use ``dartfx.ddi.ddilifecycle.validate_lifecycle(data, version="4.0", profile="recommended")``
to obtain a unified ``dartfx.utils.validation.ValidationReport`` using Pydantic model validation,
agency/ID/version integrity checks, and ``validate_ddi33_compatibility()`` (no XSD validation).
