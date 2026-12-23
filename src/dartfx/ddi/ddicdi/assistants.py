"""DDI-CDI Assistant Module.

Plain, statically typed classmethod utilities for creating, identifying,
linking, and serializing DDI-CDI model resources directly — with no wrapper
objects, dynamic descriptors, or monkey-patching onto model classes.

Basic Usage:
    from dartfx.ddi.ddicdi import model_1_1_0 as model
    from dartfx.ddi.ddicdi.assistants import CdiClassAssistant

    category = CdiClassAssistant.create(model.Category, name="MainCategory")
    uri = CdiClassAssistant.get_uri(category)
"""

import types
import uuid
from typing import Annotated, Any, TypeVar, Union, get_args, get_origin

from rdflib import Graph, URIRef

from . import model_1_1_0 as model

CDIResourceType = model.CDIResource
CDIClassType = model.CDIClass
CDIDataTypeType = model.CDIDataType

CDIClassT = TypeVar("CDIClassT", bound=model.CDIClass)
CDIDataTypeT = TypeVar("CDIDataTypeT", bound=model.CDIDataType)


def _model_namespace_for(_resource_or_class: Any) -> Any:
    """Resolve which CDI model namespace should be used for a resource or class."""
    return model


class CdiResourceAssistant:
    """Utility classmethods for all CDI resources (Classes and DataTypes)."""

    @classmethod
    def get_uri(cls, resource: CDIResourceType) -> str | None:
        identifier = getattr(resource, "identifier", None)
        if identifier is not None:
            uri = getattr(identifier, "uri", None)
            if uri is not None:
                return str(uri)
        elif getattr(resource, "id", None) is not None:
            return str(resource.id)
        return None

    @classmethod
    def set_uri(cls, resource: CDIResourceType, value: str) -> str:
        model_ns = _model_namespace_for(resource)
        if hasattr(resource, "identifier"):
            identifier = getattr(resource, "identifier", None)
            if identifier is None:
                identifier = model_ns.Identifier()
                target: Any = resource
                target.identifier = identifier
            identifier.uri = value

        # Sync with resource.id so RDF serialization uses the persistent URI rather than a blank node.
        resource.id = value
        return value

    @classmethod
    def add_resources(
        cls,
        resource: CDIResourceType,
        target_resources: Any,
        property_name: str,
        clear: bool = False,
        exact_match: bool = True,
    ) -> bool:
        """Attach one or more resources (model objects, URIRefs, or URI strings) to ``property_name``."""
        target_property = property_name
        if not hasattr(resource, target_property):
            if not exact_match:
                matches = [p for p in dir(resource) if p.startswith(property_name)]
                if matches:
                    target_property = matches[0]
                else:
                    return False
            else:
                return False

        if not isinstance(target_resources, list):
            target_resources = [target_resources]

        uris: list[URIRef] = []
        for r in target_resources:
            uri: str | None = None
            if isinstance(r, model.CDIResource):
                uri = cls.get_uri(r)
            elif hasattr(r, "identifier") and r.identifier:
                uri = getattr(r.identifier, "uri", None)
            elif hasattr(r, "id") and r.id:
                uri = str(r.id)
            elif isinstance(r, (str, URIRef)):
                uri = str(r)

            if uri:
                uris.append(URIRef(str(uri)))

        field = type(resource).model_fields.get(target_property)
        is_list = False
        if field:
            annotation = field.annotation
            if get_origin(annotation) is Annotated:
                annotation = get_args(annotation)[0]

            origin = get_origin(annotation)
            if origin is list:
                is_list = True
            elif origin is Union or origin is types.UnionType:
                is_list = any(get_origin(arg) is list for arg in get_args(annotation))

        current = getattr(resource, target_property)
        if is_list:
            if current is None:
                current = []
                setattr(resource, target_property, current)
            if clear:
                current.clear()
            current.extend(uris)
        elif uris:
            setattr(resource, target_property, uris[0])
        return True

    @classmethod
    def add_to_rdf_graph(cls, resource: CDIResourceType, graph: Graph) -> Any:
        """Add ``resource`` to an RDF graph."""
        return resource.to_rdf_graph(graph=graph)


class CdiClassAssistant(CdiResourceAssistant):
    """Utility classmethods for CDI Classes."""

    @classmethod
    def get_ddi_identifier_value(cls, resource: CDIClassType) -> str | None:
        identifier = getattr(resource, "identifier", None)
        if identifier is not None:
            ddi_id = getattr(identifier, "ddiIdentifier", None)
            if ddi_id is not None:
                return str(getattr(ddi_id, "dataIdentifier", ""))
        return None

    @classmethod
    def set_identifiers(
        cls,
        resource: CDIClassType,
        ddi: str | None = None,
        nonddi: str | None = None,
        uri: str | None = None,
    ) -> Any:
        model_ns = _model_namespace_for(resource)
        identifier = getattr(resource, "identifier", None)
        if identifier is None:
            identifier = model_ns.Identifier()
            if hasattr(resource, "identifier"):
                target: Any = resource
                target.identifier = identifier

        if ddi:
            ddi_id = getattr(identifier, "ddiIdentifier", None)
            if ddi_id is None:
                ddi_id = model_ns.InternationalRegistrationDataIdentifier(
                    dataIdentifier=ddi,
                    registrationAuthorityIdentifier="int.dataartifex",
                    versionIdentifier="1",
                )
                identifier.ddiIdentifier = ddi_id
            else:
                ddi_id.dataIdentifier = ddi

        if nonddi:
            nonddi_list = getattr(identifier, "nonDdiIdentifier", None)
            if nonddi_list is None:
                nonddi_list = []
                identifier.nonDdiIdentifier = nonddi_list
            nonddi_list.append(model_ns.NonDdiIdentifier(value=nonddi, type="generic"))

        if uri:
            cls.set_uri(resource, uri)

        return identifier

    @classmethod
    def set_ddi_identifier(
        cls,
        resource: CDIClassType,
        value: str,
        authority: str | None = None,
        version: str | None = None,
    ) -> Any:
        identifier = cls.set_identifiers(resource, ddi=value)
        if identifier:
            ddi_id = getattr(identifier, "ddiIdentifier", None)
            if ddi_id:
                if authority:
                    ddi_id.registrationAuthorityIdentifier = authority
                if version:
                    ddi_id.versionIdentifier = version
                return ddi_id
        return None

    @classmethod
    def add_nonddi_identifier(
        cls,
        resource: CDIClassType,
        value: str,
        id_type: str | None = None,
        clear: bool = False,
    ) -> Any:
        identifier = getattr(resource, "identifier", None)
        if clear and identifier:
            identifier.nonDdiIdentifier = None

        identifier = cls.set_identifiers(resource, nonddi=value)
        if identifier:
            nonddi_list = getattr(identifier, "nonDdiIdentifier", [])
            if nonddi_list and id_type:
                nonddi_list[-1].type = id_type
            return nonddi_list[-1] if nonddi_list else None
        return None

    @classmethod
    def set_simple_name(cls, resource: CDIClassType, value: str) -> Any:
        if hasattr(resource, "name"):
            model_ns = _model_namespace_for(resource)
            instance = model_ns.ObjectName(name=value)
            target: Any = resource
            target.name = [instance]
            return instance
        return None

    @classmethod
    def set_simple_display_label(cls, resource: CDIClassType, value: str, language: str = "en") -> Any:
        if hasattr(resource, "displayLabel") and value:
            model_ns = _model_namespace_for(resource)
            lang_string = model_ns.LanguageString(content=value, language=language)
            display_label = model_ns.LabelForDisplay(languageSpecificString=[lang_string])
            target: Any = resource
            target.displayLabel = [display_label]
            return display_label
        return None

    @classmethod
    def add_data_structure(cls, resource: CDIClassType, data_structure: Any) -> bool:
        return cls.add_resources(resource, data_structure, "has_DataStructure", exact_match=False)

    @classmethod
    def add_categories(cls, resource: CDIClassType, category: Any) -> bool:
        return cls.add_resources(resource, category, "has_Category", exact_match=False)

    @classmethod
    def set_category(cls, resource: CDIClassType, category: Any) -> bool:
        return cls.add_resources(resource, category, "denotes", exact_match=False)

    @classmethod
    def set_category_set(cls, resource: CDIClassType, category_set: Any) -> bool:
        return cls.add_resources(resource, category_set, "has_CategorySet", exact_match=False)

    @classmethod
    def add_code(cls, resource: CDIClassType, code: Any) -> bool:
        return cls.add_resources(resource, code, "has_Code", exact_match=False)

    @classmethod
    def add_dataset(cls, resource: CDIClassType, dataset: Any) -> bool:
        return cls.add_resources(resource, dataset, "has_DataSet", exact_match=False)

    @classmethod
    def add_variable(cls, resource: CDIClassType, variable: Any) -> bool:
        return cls.add_resources(resource, variable, "has_InstanceVariable", exact_match=False)

    @classmethod
    def factory(
        cls,
        target_cls: type[CDIClassT],
        id_prefix: str | None = None,
        id_suffix: str | None = None,
        base_uri: str = "urn:ddi-cdi:",
        non_ddi_id: str | None = None,
        non_ddi_id_type: str | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> CDIClassT:
        """Instantiate ``target_cls`` with generated DDI identifier and URI."""
        if id_prefix is None:
            id_prefix = str(uuid.uuid4())

        cdi_resource = target_cls(*args, **kwargs)

        cdi_resource_uid = f"{id_prefix}_{cdi_resource.__class__.__name__}"
        if id_suffix:
            cdi_resource_uid += f"_{id_suffix}"

        cls.set_ddi_identifier(cdi_resource, cdi_resource_uid)
        cls.set_uri(cdi_resource, f"{base_uri}{cdi_resource_uid}")

        if non_ddi_id:
            cls.add_nonddi_identifier(cdi_resource, non_ddi_id, id_type=non_ddi_id_type)

        return cdi_resource

    @classmethod
    def create(cls, target_cls: type[CDIClassT], name: str | None = None, **kwargs: Any) -> CDIClassT:
        """Create ``target_cls`` via :meth:`factory` and optionally set a simple ``name``."""
        resource = cls.factory(target_cls, **kwargs)
        if name:
            cls.set_simple_name(resource, name)
        return resource


class CdiDataTypeAssistant(CdiResourceAssistant):
    """Utility classmethods for CDI Data Types."""

    @classmethod
    def factory(
        cls,
        target_cls: type[CDIDataTypeT],
        id_prefix: str | None = None,
        id_suffix: str | None = None,
        base_uri: str = "urn:ddi-cdi:",
        *args: Any,
        **kwargs: Any,
    ) -> CDIDataTypeT:
        """Instantiate ``target_cls`` (data types do not receive DDI identifiers)."""
        cdi_datatype = target_cls(*args, **kwargs)

        if id_prefix:
            uid = f"{id_prefix}_{cdi_datatype.__class__.__name__}"
            if id_suffix:
                uid += f"_{id_suffix}"
            cls.set_uri(cdi_datatype, f"{base_uri}{uid}")

        return cdi_datatype

    @classmethod
    def create(cls, target_cls: type[CDIDataTypeT], **kwargs: Any) -> CDIDataTypeT:
        """Create ``target_cls`` via :meth:`factory`."""
        return cls.factory(target_cls, **kwargs)
