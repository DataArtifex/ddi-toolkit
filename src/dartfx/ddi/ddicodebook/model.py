"""Classes to read and process a DDI-Codebook XML document.

This package is at this time not intended to be used for validation
or quality assurance purpose, just as a quick and easy way to load and
process existing DDI-C documents in Python.

It is also not designed to create DDI from scratch.

Author:
     Pascal Heus (pascal.heus@postman.com)

Contributors:
      <be_the_first!>

Version: 0.5.0

How to use::
     from dartfx.ddi import codebook
     my_codebook = codebook.loadxml(filename)

Implementation notes:
     - Based on the version 2.6 of the schema
     - The name of the classes match the complex types defined in DDI-C
     - The name of the classes properties must match the DDI-C element names
     - Type annotations are used to determine the type of the DDI properties
     - The bulk of the work is done in the baseElementType class, from which all other classes inherit
     - An 'options' parameter is passed to all class constructors, but is for future use

Roadmap:
     - Extensive testing
     - Add element specific helper methods to facilite processing

Pending DDI 2.6 issues/bugs:
     - dataCollType/sources is not repeatable which seems to be a bug
     - dataFingerprintType (used in filedscr) does not derive from baseElementType
       and uses xs:string instead of stringType
     - codeListSchemeURN in controlledVocabUsedType has no type (should be stringType)
     - usageType does not derive from baseElementType, and neither do the underlying elements.

References:
     - https://docs.python.org/3/howto/annotations.html


"""

from __future__ import annotations

import inspect
import logging
import os
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from dartfx.utils import xml as ET


def get_xml_base_name(tag):
    """
    Extracts the base name of an XML element, removing the namespace.
    """
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def loadxml(file) -> codeBookType:
    """Loads a DDI codebook from an XML file."""
    tree = ET.parse(file)
    root = tree.getroot()
    if root is None:
        raise ValueError(f"XML file has no root element: {file}")
    ddicodebook = codeBookType()  # type: ignore
    ddicodebook.from_xml_element(root)
    return ddicodebook


def loadxmlstring(xmlstring) -> codeBookType:
    """Loads a DDI codebook from an XML string."""
    root = ET.fromstring(xmlstring)
    ddicodebook = codeBookType()  # type: ignore
    ddicodebook.from_xml_element(root)
    return ddicodebook


def _resolve_codebook_namespace(version: str | None) -> str:
    if version and version.strip().startswith("2.5"):
        return "ddi:codebook:2_5"
    return "ddi:codebook:2_6"


def _resolve_codebook_schema_version(version: str | None, default_namespace: str) -> str:
    if (version and version.strip().startswith("2.5")) or default_namespace == "ddi:codebook:2_5":
        return "2.5"
    return "2.6"


def savexml(
    codebook: codeBookType,
    file: str | Path,
    pretty: bool = True,
    encoding: str = "utf-8",
    xml_declaration: bool = True,
    default_namespace: str | None = None,
) -> None:
    """Saves a DDI codebook to an XML file."""
    codebook.savexml(
        file=file,
        pretty=pretty,
        encoding=encoding,
        xml_declaration=xml_declaration,
        default_namespace=default_namespace,
    )


_MIXED_CONTENT_INLINE_TAGS = {
    # PHRASE group
    "ExtLink",
    "Link",
    # FORM group
    "p",
    "div",
    "emph",
    "head",
    "hi",
    "list",
    "itm",
    "label",
    # blkNoForm.mix / inline xhtml
    "a",
    "abbr",
    "acronym",
    "address",
    "b",
    "big",
    "blockquote",
    "br",
    "caption",
    "cite",
    "code",
    "dd",
    "dfn",
    "dl",
    "dt",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "kbd",
    "li",
    "ol",
    "pre",
    "q",
    "samp",
    "small",
    "span",
    "strong",
    "sub",
    "sup",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "tt",
    "ul",
    "var",
}


def get_mixed_content(element, exclude_tags: set[str] | None = None) -> str:
    """Returns the mixed content of an XML element as a concatenated and potentially multiline string.

    This captures text formatting options supported by DDI-C such as XHTML or forms,
    while optionally excluding structured DDI child elements (e.g. citation).
    """
    content = ""
    if element.text:
        stripped = element.text.strip()
        if stripped:
            content += stripped
            if element.text.endswith((" ", "\t", "\n")):
                content += " "
    for child in element:
        tag_base = get_xml_base_name(child.tag)
        if exclude_tags and tag_base in exclude_tags:
            if child.tail and child.tail.strip():
                if content and not content.endswith(" "):
                    content += " "
                content += child.tail.strip()
            continue

        attrs: list[str] = []
        for k, v in child.attrib.items():
            if k == "{http://www.w3.org/XML/1998/namespace}lang":
                attrs.append(f'xml:lang="{v}"')
            else:
                attr_name = get_xml_base_name(k)
                attrs.append(f'{attr_name}="{v}"')
        attr_str = (" " + " ".join(attrs)) if attrs else ""

        child_content = get_mixed_content(child, exclude_tags=exclude_tags)
        content += f"<{tag_base}{attr_str}>{child_content}</{tag_base}>"

        if child.tail:
            t_stripped = child.tail.strip()
            if t_stripped:
                if child.tail[:1].isspace() and content and not content.endswith(" "):
                    content += " "
                content += t_stripped
                if child.tail[-1:].isspace():
                    content += " "
    return content.strip()


class XmlAttribute:
    """A simple structure to hold the name, value, and potentially other characteristics of an attribute."""

    def __init__(self, name, value=None, datatype=str, options=None):
        self.name = name
        self.value = value
        self.datatype = datatype
        self._options = options

    def __str__(self):
        return str(self.value)


_MODEL_REGISTRY: dict[str, type[baseElementType]] = {}


class baseElementType(BaseModel):
    """The base class all DDI elements are based on.

    All the parsing and processing is done in this base class.
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        _MODEL_REGISTRY[cls.__name__] = cls

    model_config = ConfigDict(extra="allow", populate_by_name=True, arbitrary_types_allowed=True)

    # Common attributes
    id: str | None = Field(None, alias="ID")
    xml_lang: str | None = Field(None, alias="xml:lang")
    elementVersion: str | None = None
    elementVersionDate: str | None = None
    ddiLifecycleUrn: str | None = None
    ddiCodebookUrn: str | None = None

    content: str | None = None

    def __init__(self, options=None, **data):
        super().__init__(**data)
        self._options = options

    @property
    def _attributes(self) -> dict[str, XmlAttribute]:
        """
        Backward compatibility property to mimic the old _attributes dictionary.
        Only returns attributes that have values.
        """
        attrs = {}
        # Iterate over model fields
        for field_name, field_info in self.model_fields.items():
            value = getattr(self, field_name)
            if value is not None and field_name != "content":
                alias = field_info.alias or field_name
                # Skip list/model fields that are children, only primitive attributes
                # This is a heuristic - strict mapping would need metadata
                if isinstance(value, (str, int, bool, float)):
                    attrs[alias] = XmlAttribute(alias, value)
        return attrs

    @property
    def attributes(self) -> dict[str, XmlAttribute]:
        return self._attributes

    @property
    def _content(self) -> str | None:
        return self.content

    def dump(self, name="codeBook", level=0, max_level=99, indent=3):
        """Dumps the content to the console.

        Useful for debugging/development purposes.

        Uses ANSI escape code for coloring
        See https://www.lihaoyi.com/post/BuildyourownCommandLinewithANSIescapecodes.html
        """

        if level > max_level:
            return
        print("\u001b[0m\u001b[34m", end="")
        print(f"{' ' * level * indent}{name} ({self.__class__.__name__})")
        # attributes
        print("\u001b[0m\u001b[32m", end="")
        for attrib, value in self.attributes.items():
            print(f"{' ' * (level * indent + indent)}@{attrib}: {value.value}")
        # content
        if self.content:
            lines = self.content.splitlines()
            print("\u001b[0m\u001b[30m", end="")
            for line in lines:
                print(f"{' ' * (level * indent)}{line}")
        # children
        for attr in self.__dict__:
            if attr in ["_options", "content"] or attr in self.model_fields:
                continue  # handled above or internal

            value = getattr(self, attr)
            if isinstance(value, list):
                for child in value:
                    if hasattr(child, "dump"):
                        child.dump(attr, level + 1, max_level, indent)
            elif hasattr(value, "dump"):
                value.dump(attr, level + 1, max_level, indent)
        print("\u001b[0m", end="")

    def from_xml_element(self, element: ET.Element):
        """Initializes the object from an XML element."""
        cls_annotations = self.get_annotations()

        # Add attributes
        for attrib, value in element.attrib.items():
            attrib_norm = attrib
            if attrib.startswith("{http://www.w3.org/XML/1998/namespace}"):
                attrib_norm = f"xml:{attrib.split('}', 1)[1]}"
            elif attrib == "xml-lang":
                attrib_norm = "xml:lang"
            elif attrib == "vocabURI":
                attrib_norm = "vocabUri"
            elif "}" in attrib:
                attrib_norm = attrib.split("}", 1)[1]

            field_found = False
            for field_name, field_info in type(self).model_fields.items():
                if (
                    field_info.alias == attrib
                    or field_info.alias == attrib_norm
                    or field_name == attrib
                    or field_name == attrib_norm
                ):
                    setattr(self, field_name, value)
                    field_found = True
                    break

            if not field_found and attrib != "xsi:schemaLocation":  # ignore schema location
                pass

        # Add children
        for child in element:
            base_name = get_xml_base_name(child.tag)
            # check if the property exists as a child DDI element
            if base_name in cls_annotations:
                # get the annotated type
                property_annotation = cls_annotations[base_name]
                if property_annotation:
                    if property_annotation["is_ddi_element"]:
                        # create the object instance based on the type/class
                        instance_cls = _MODEL_REGISTRY[property_annotation["type"]]
                        instance = instance_cls()

                        # parse the XML element
                        instance.from_xml_element(child)
                        if property_annotation["is_list"]:
                            # if this is a list, make sure it is initialized as an array
                            if not hasattr(self, base_name) or getattr(self, base_name) is None:
                                setattr(self, base_name, [])
                            # add element to the list
                            getattr(self, base_name).append(instance)
                        else:
                            # set the non-repeatable element value
                            setattr(self, base_name, instance)
                    else:
                        logging.warning(f"No DDI class found for element {base_name} in {self.__class__.__name__}")
                else:
                    logging.warning(
                        f"No type annotation found for child element {base_name} in {self.__class__.__name__}"
                    )
            else:
                abstract_cls = _MODEL_REGISTRY.get("abstractTextType")
                if (
                    abstract_cls
                    and isinstance(self, abstract_cls)
                    and (
                        base_name in _MIXED_CONTENT_INLINE_TAGS
                        or child.tag.startswith("{http://www.w3.org/1999/xhtml}")
                    )
                ):
                    continue
                logging.warning(f"Child element {base_name} ignored on {self.__class__.__name__}")

        # Parse text content - special handling for abstractTextType etc
        if not list(element):  # if no children, take text
            if element.text and element.text.strip():
                self.content = element.text.strip()

    def to_xml_element(
        self,
        tag_name: str | None = None,
        default_namespace: str | None = None,
    ) -> ET.Element:
        """Serializes the model instance to an xml.etree.ElementTree.Element."""
        cls = type(self)
        if tag_name:
            tag = tag_name
        elif cls.__name__.endswith("Type"):
            tag = cls.__name__[:-4]
        else:
            tag = cls.__name__

        qtag = f"{{{default_namespace}}}{tag}" if default_namespace and not tag.startswith("{") else tag
        element = ET.Element(qtag)

        cls_annotations = self.get_annotations()

        # 1. Attributes
        for field_name, field_info in cls.model_fields.items():
            if field_name in ["content", "model_config"]:
                continue
            prop_ann = cls_annotations.get(field_name)
            if prop_ann and prop_ann.get("is_ddi_element"):
                continue

            val = getattr(self, field_name, None)
            if val is not None:
                alias = field_info.alias or field_name
                if alias == "xml:lang" or field_name == "xml_lang":
                    element.set("{http://www.w3.org/XML/1998/namespace}lang", str(val))
                elif alias == "ID" or field_name == "id":
                    element.set("ID", str(val))
                elif not alias.startswith("_"):
                    element.set(alias, str(val))

        # Root element attributes for codeBook
        if cls.__name__ == "codeBookType":
            schema_ver = _resolve_codebook_schema_version(getattr(self, "version", None), default_namespace or "")
            if not getattr(self, "version", None):
                element.set("version", schema_ver)
            if default_namespace:
                element.set(
                    "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation",
                    f"{default_namespace} https://ddialliance.org/Specification/DDI-Codebook/{schema_ver}/XMLSchema/codebook.xsd",
                )

        # 2. Text content
        if self.content is not None and str(self.content).strip():
            text_str = str(self.content).strip()
            # Clean any legacy Clark notation or escaped Clark notation in mixed content tags
            if "{" in text_str and "}" in text_str:
                text_str = re.sub(r"<(/)?\{[^}]+\}([^>]+)>", r"<\1\2>", text_str)
                text_str = re.sub(r"&lt;(/)?\{[^}]+\}([^&]+)&gt;", r"<\1\2>", text_str)

            if "<" in text_str and ">" in text_str:
                try:
                    wrapped = f"<wrapper>{text_str}</wrapper>"
                    wrapper_elem = ET.fromstring(wrapped)
                    element.text = wrapper_elem.text
                    for child in wrapper_elem:
                        element.append(child)
                except Exception:
                    element.text = text_str
            else:
                element.text = text_str

        # 3. Children elements (in schema / model_fields sequence order)
        for field_name in cls.model_fields:
            prop_ann = cls_annotations.get(field_name)
            if not prop_ann or not prop_ann.get("is_ddi_element"):
                continue

            child_val = getattr(self, field_name, None)
            if child_val is None:
                continue

            if isinstance(child_val, list):
                for item in child_val:
                    if isinstance(item, baseElementType):
                        child_elem = item.to_xml_element(tag_name=field_name, default_namespace=default_namespace)
                        element.append(child_elem)
            elif isinstance(child_val, baseElementType):
                child_elem = child_val.to_xml_element(tag_name=field_name, default_namespace=default_namespace)
                element.append(child_elem)

        return element

    def get_annotations(self):
        """Helper function to parse annotated class properties.
        REIMPLEMENTED for Pydantic fields
        """
        annotations_info: dict[str, Any] = {}
        all_annotations: dict[str, Any] = {}
        for base_cls in reversed(self.__class__.__mro__):
            if base_cls in (object, BaseModel):
                continue
            try:
                ann = inspect.get_annotations(base_cls)
                all_annotations.update(ann)
            except (TypeError, ValueError, AttributeError) as exc:
                logging.debug("Could not inspect annotations on %s: %s", base_cls, exc)

        for prop_name, annotation in all_annotations.items():
            # Ignore internal pydantic fields/methods
            if prop_name.startswith("_") or prop_name in ["model_config", "model_fields"]:
                continue

            annotation_str = str(annotation)
            # Handle Union types like 'Type | None' or 'Optional[Type]'
            annotation_str = re.sub(r"\s*\|\s*None", "", annotation_str)
            annotation_str = re.sub(r"Optional\[(.*?)\]", r"\1", annotation_str)
            if "Union[" in annotation_str:
                annotation_str = annotation_str.replace("Union[", "").rstrip("]").split(",")[0].strip()

            # detect if this is a List (repeatable property)
            is_list = "List[" in annotation_str or "list[" in annotation_str

            # extract inner type
            # This determines the target class
            if "[" in annotation_str:
                inner = annotation_str.split("[", 1)[1].rsplit("]", 1)[0]
                # handle forward refs string
                if "ForwardRef" in inner:
                    match = re.search(r"ForwardRef\(\'(.*?)\'\)", inner)
                    property_type = match.group(1) if match else inner
                elif "'" in inner:
                    property_type = inner.replace("'", "").replace('"', "")
                else:
                    property_type = inner
            else:
                property_type = annotation_str.replace("'", "").replace('"', "")

            # cleanup type name
            if "codebook." in property_type:
                property_type = property_type.split("codebook.")[1]

            # check if this inherits from baseElementType (now BaseModel)
            # We use string lookup
            cls = _MODEL_REGISTRY.get(property_type)
            is_ddi_element = False
            if cls and issubclass(cls, BaseModel):
                is_ddi_element = True

            # initialize info to return for this property
            annotation_info = {
                "name": prop_name,
                "type": property_type,
                "is_list": is_list,
                "is_ddi_element": is_ddi_element,
            }

            annotations_info[prop_name] = annotation_info
        return annotations_info


#
# THIS SECTION CONTAINS THE REUSABLE TEXT TYPES
# BASED ON abstractTextType
#


class abstractTextType(baseElementType):
    # DDI 2.6: Translation attributes
    isTranslatable: str | None = None
    isTranslated: str | None = None
    translationDate: str | None = None
    translationSourceLanguage: str | None = None

    def from_xml_element(self, element: ET.Element):
        """Override method to parse attributes, DDI children, and capture mixed content."""
        super().from_xml_element(element)  # process attributes and recognized DDI children
        # capture mixed content excluding child tags that are mapped as DDI element fields
        cls_annotations = self.get_annotations()
        exclude_tags = {prop for prop, info in cls_annotations.items() if info.get("is_ddi_element")}
        mixed = get_mixed_content(element, exclude_tags=exclude_tags if exclude_tags else None)
        if mixed.strip():
            self.content = mixed.strip()
        elif not list(element) and element.text and element.text.strip():
            self.content = element.text.strip()


class dateType(abstractTextType):
    pass


class stringType(abstractTextType):
    varRef: str | None = None


class simpleTextType(abstractTextType):
    pass


class simpleTextAndDateType(simpleTextType):
    date: str | None = None


class phraseType(simpleTextType):
    varRef: str | None = None


class tableType(baseElementType):
    frame: str | None = None
    colsep: str | None = None
    rowsep: str | None = None
    pgwide: str | None = None


class tableAndTextType(abstractTextType):
    table: tableType | None = None


class txtType(tableAndTextType):
    level: str | None = None
    sdatrefs: str | None = None


class conceptType(simpleTextType):
    vocab: str | None = None
    vocabUri: str | None = None
    # DDI 2.6: Controlled vocabulary attributes
    otherValue: str | None = None
    vocabAgencyName: str | None = None
    vocabID: str | None = None
    vocabInstanceCodeTerm: str | None = None
    vocabInstanceURI: str | None = None
    vocabSchemeURN: str | None = None
    vocabVersionID: str | None = None


class conceptualTextType(abstractTextType):
    concept: conceptType | None = None
    txt: txtType | None = None


#
# THIS SECTION CONTAINS ALL THE DDI ELEMENT TYPES
#


class abstractType(simpleTextAndDateType):
    contentType: str | None = None


# DDI 2.6: New complex types


class fileDerivationVarsType(baseElementType):
    """Tracks which variables were kept, dropped, or added during file derivation."""

    keep: str | None = None
    drop: str | None = None
    add: str | None = None


class languageType(simpleTextType):
    """Documents the language(s) of a study product."""

    typeOfLanguageCode: str | None = None
    languageCode: str | None = None


class licenseType(simpleTextType):
    """Documents the license under which data or metadata is distributed."""

    URI: str | None = None
    type: str | None = None
    scope: str | None = None


class origArchType(simpleTextType):
    """Documents the originating archive for a dataset."""

    affiliation: str | None = None
    abbr: str | None = None
    URI: str | None = None
    # Agent identification
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class varRangeType(baseElementType):
    """Identifies a range of variables by referencing the first and last variable IDs."""

    start: str | None = None
    end: str | None = None


class accsPlacType(simpleTextType):
    URI: str | None = None


class anlyInfoType(baseElementType):
    respRate: list[simpleTextType] = Field(default_factory=list)
    EstSmpErr: list[simpleTextType] = Field(default_factory=list)
    dataAppr: list[dataApprType] = Field(default_factory=list)


class anlyUnitType(conceptualTextType):
    unit: str | None = None


class attributeType(stringType):
    # note: this is a xs:string in the schema (on usageType)
    pass


class AuthEntyType(simpleTextType):
    affiliation: str | None = None
    # DDI 2.6
    abbr: str | None = None
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class authorizingAgencyType(stringType):
    affiliation: str | None = None
    abbr: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class backwardType(simpleTextType):
    qstn: str | None = None


class biblCitType(simpleTextType):
    format: str | None = None


class boundPolyType(baseElementType):
    polygon: list[polygonType] = Field(default_factory=list)


class catgryGrpType(baseElementType):
    labl: list[lablType] = Field(default_factory=list)
    catStat: list[catStatType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)

    missing: str | None = None
    missType: str | None = None
    catgry: str | None = None
    catGrp: str | None = None
    levelno: str | None = None
    levelnm: str | None = None
    compl: str | None = None
    excls: str | None = None


class catgryType(baseElementType):
    catValu: simpleTextType | None = None  # Optional because it can be missing
    labl: list[lablType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    catStat: list[catStatType] = Field(default_factory=list)
    mrow: mrowType | None = None

    missing: str | None = None
    missType: str | None = None
    country: str | None = None
    sdatrefs: str | None = None
    excls: str | None = None
    catgry: str | None = None
    level: str | None = None
    access: str | None = None  # DDI 2.6

    @property
    def is_missing(self):
        return str(self.missing) == "Y"


class catLevelType(baseElementType):
    levelnm: str | None = None
    geoMap: str | None = None


class catStatType(simpleTextType):
    type: str | None = None
    otherType: str | None = None
    URI: str | None = None
    methrefs: str | None = None
    wgtd: str | None = None
    wgt_var: str | None = Field(None, alias="wgt-var")
    weight: str | None = None
    sdatrefs: str | None = None
    access: str | None = None  # DDI 2.6


class citationType(baseElementType):
    titlStmt: titlStmtType | None = None
    rspStmt: rspStmtType | None = None
    prodStmt: prodStmtType | None = None
    distStmt: distStmtType | None = None
    serStmt: list[serStmtType] = Field(default_factory=list)
    verStmt: list[verStmtType] = Field(default_factory=list)
    biblCit: list[biblCitType] = Field(default_factory=list)
    holdings: list[holdingsType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    MARCURI: str | None = None


class confDecType(simpleTextType):
    required: str | None = None
    formNo: str | None = None
    URI: str | None = None


class cleanOpsType(simpleTextType):
    agency: str | None = None


class ConOpsType(simpleTextType):
    agency: str | None = None


class contactType(simpleTextType):
    affiliation: str | None = None
    URI: str | None = None
    email: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class codeBookType(baseElementType):
    docDscr: list[docDscrType] = Field(default_factory=list)
    stdyDscr: list[stdyDscrType] = Field(default_factory=list)
    fileDscr: list[fileDscrType] = Field(default_factory=list)
    dataDscr: list[dataDscrType] = Field(default_factory=list)
    otherMat: list[otherMatType] = Field(default_factory=list)

    version: str | None = None
    codeBookAgency: str | None = None
    access: str | None = None  # DDI 2.6

    def to_xml_string(
        self,
        pretty: bool = True,
        encoding: str = "utf-8",
        xml_declaration: bool = True,
        default_namespace: str | None = None,
    ) -> str:
        """Serializes the codebook to a formatted XML string."""
        ns = default_namespace if default_namespace is not None else _resolve_codebook_namespace(self.version)
        if ns:
            ET.register_namespace("", ns)
        ET.register_namespace("xml", "http://www.w3.org/XML/1998/namespace")
        ET.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")

        elem = self.to_xml_element(tag_name="codeBook", default_namespace=ns)
        if pretty:
            ET.indent(elem, space="  ")
        raw_bytes = ET.tostring(elem, encoding=encoding, xml_declaration=xml_declaration)
        return raw_bytes.decode(encoding)

    def savexml(
        self,
        file: str | Path,
        pretty: bool = True,
        encoding: str = "utf-8",
        xml_declaration: bool = True,
        default_namespace: str | None = None,
    ) -> None:
        """Saves the codebook to an XML file."""
        xml_str = self.to_xml_string(
            pretty=pretty,
            encoding=encoding,
            xml_declaration=xml_declaration,
            default_namespace=default_namespace,
        )
        Path(file).write_text(xml_str, encoding=encoding)

    # HELPERS
    def get_id(self) -> str | None:
        """Returns the codebook @ID or the first study IDNo if @ID is missing."""
        if self.id and str(self.id).strip():
            return str(self.id).strip()
        if self.stdyDscr and self.stdyDscr[0].citation:
            cit = self.stdyDscr[0].citation[0]
            if cit.titlStmt and cit.titlStmt.IDNo:
                for idno in cit.titlStmt.IDNo:
                    if idno.content and str(idno.content).strip():
                        return str(idno.content).strip()
        return None

    def extract_metadata(self) -> Any:
        """Extracts a canonical, version-neutral ``CodebookMetadata`` summary."""
        from .extract import extract_codebook_metadata

        return extract_codebook_metadata(self)

    def get_abstract(self) -> str | None:
        """Returns the abstract from the study description if it exists."""
        value = None
        if self.stdyDscr:
            stdyDscr = self.stdyDscr[0]
            if stdyDscr.stdyInfo:
                stdyInfo = stdyDscr.stdyInfo[0]
                if stdyInfo.abstract:
                    abstract = stdyInfo.abstract[0]
                    value = str(abstract.content) if abstract.content is not None else None
        return value

    def get_alternate_title(self) -> str | None:
        """Returns the alternate title from the study description if it exists."""
        value = None
        if self.stdyDscr:
            stdyDscr = self.stdyDscr[0]
            if stdyDscr.citation:
                citation = stdyDscr.citation[0]
                if hasattr(citation, "titlStmt") and citation.titlStmt:
                    titlStmt = citation.titlStmt
                    if titlStmt.altTitl:
                        altTitle = titlStmt.altTitl[0]
                        value = str(altTitle.content) if altTitle.content is not None else None
        return value

    def get_data_dictionary(
        self,
        file_id: str | None = None,
        name_regex: str | None = None,
        label_regex: str | None = None,
        categories: bool = False,
        questions: bool = False,
    ) -> dict[str, dict]:
        """Generates a all-in-one data dictionary from the variable descriptions.

        Supports various filtering and rendering options.

        Args:
             file_id: filter to a specific file identifier (`var/@files` attribute matching `fileDscr/@ID`)
             name_regex: a regular expression to match variable names
             label_regex: a regular expression to match variable names
             categories: whether to include categories in the data dictionary
             questions: whether to include questions in the data dictionary
        """
        value = {}
        for dataDscr in self.dataDscr:
            for var in dataDscr.var:
                if not file_id or (var.files and file_id in var.files):
                    var_info: dict[str, Any] = {"id": var.id}
                    # name
                    if var.name:
                        var_name = var.name
                        if name_regex and not re.match(name_regex, str(var_name), re.IGNORECASE):
                            continue
                        var_info["name"] = var_name
                    elif name_regex:
                        continue
                    # label
                    if var.labl:
                        var_label = var.labl[0].content
                        if label_regex and not re.match(label_regex, str(var_label), re.IGNORECASE):
                            continue
                        var_info["label"] = var_label
                    elif label_regex:
                        continue
                    # categories
                    if var.catgry:
                        var_info["n_categories"] = len(var.catgry)
                        if categories:
                            cats = []
                            for catgry in var.catgry:
                                cat = {}
                                if catgry.catValu:
                                    cat["value"] = catgry.catValu.content
                                if catgry.labl:
                                    cat["label"] = catgry.labl[0].content
                                if cat:
                                    cats.append(cat)
                            var_info["categories"] = cats
                    else:
                        var_info["n_categories"] = 0
                    # question
                    var_info["has_question"] = bool(var.qstn)
                    if var_info["has_question"] and questions:
                        var_qstn = var.qstn[0]
                        qstn_info = {}
                        if var_qstn.preQTxt:
                            first_pre = var_qstn.preQTxt[0] if isinstance(var_qstn.preQTxt, list) else var_qstn.preQTxt
                            qstn_info["pre"] = first_pre.content
                        if var_qstn.qstnLit:
                            first_lit = var_qstn.qstnLit[0] if isinstance(var_qstn.qstnLit, list) else var_qstn.qstnLit
                            qstn_info["literal"] = first_lit.content
                        if var_qstn.postQTxt:
                            first_post = (
                                var_qstn.postQTxt[0] if isinstance(var_qstn.postQTxt, list) else var_qstn.postQTxt
                            )
                            qstn_info["post"] = first_post.content
                        if var_qstn.forward:
                            qstn_info["forward"] = var_qstn.forward.content
                        if var_qstn.backward:
                            qstn_info["backward"] = var_qstn.backward.content
                        if var_qstn.ivuInstr:
                            first_ivu = (
                                var_qstn.ivuInstr[0] if isinstance(var_qstn.ivuInstr, list) else var_qstn.ivuInstr
                            )
                            qstn_info["instructions"] = first_ivu.content
                        var_info["question"] = qstn_info
                    # add to dictionary
                    value[var.id] = var_info
        return value  # type: ignore

    def get_files(self) -> dict[str, dict]:
        """Returns the files and their documented infornation."""
        value = {}
        for fileDscr in self.fileDscr:
            file = {}
            file["id"] = fileDscr.id
            if fileDscr.fileTxt:
                fileTxt = fileDscr.fileTxt[0]
                if fileTxt.fileName:
                    fileName = fileTxt.fileName[0]
                    file["name"] = str(fileName.content)
                    file["basename"] = os.path.splitext(str(file.get("name", "")))[0]
                if hasattr(fileTxt, "fileCont") and fileTxt.fileCont:
                    file["content"] = str(fileTxt.fileCont[0].content)
                if hasattr(fileTxt, "dimensns") and fileTxt.dimensns:
                    if fileTxt.dimensns.caseQnty:
                        file["n_records"] = fileTxt.dimensns.caseQnty[0].content
                    if fileTxt.dimensns.varQnty:
                        file["n_variables"] = fileTxt.dimensns.varQnty[0].content
            value[file["id"]] = file
        return value  # type: ignore

    def get_title(self) -> str | None:
        """Returns the title of the study."""
        value = None
        if self.stdyDscr:
            stdyDscr = self.stdyDscr[0]
            if stdyDscr.citation:
                citation = stdyDscr.citation[0]
                if hasattr(citation, "titlStmt") and citation.titlStmt:
                    titlStmt = citation.titlStmt
                    if hasattr(titlStmt, "titl") and titlStmt.titl:
                        titl = titlStmt.titl
                        value = str(titl.content) if titl.content is not None else None
        return value

    def get_subtitle(self) -> str | None:
        """Returns the subtitle of the study."""
        value = None
        if self.stdyDscr:
            stdyDscr = self.stdyDscr[0]
            if stdyDscr.citation:
                citation = stdyDscr.citation[0]
                if citation.titlStmt:
                    titlStmt = citation.titlStmt
                    if titlStmt.subTitl:
                        subtitl = titlStmt.subTitl[0]
                        value = str(subtitl.content) if subtitl.content is not None else None
        return value

    def search_variables(
        self,
        file_id: str | None = None,
        name: str | None = None,
        label: str | None = None,
        has_catgry: bool | None = None,
        has_qstn: bool | None = None,
        *,
        _file_id: str | None = None,
        _name: str | None = None,
        _label: str | None = None,
        _has_catgry: bool | None = None,
        _has_qstn: bool | None = None,
    ) -> list[varType]:
        """Search variables in the codebook with optional filtering."""
        eff_file_id = file_id if file_id is not None else _file_id
        eff_name = name if name is not None else _name
        eff_label = label if label is not None else _label
        eff_has_catgry = has_catgry if has_catgry is not None else _has_catgry
        eff_has_qstn = has_qstn if has_qstn is not None else _has_qstn

        vars_out: list[varType] = []
        for dataDscr in self.dataDscr:
            for var in dataDscr.var:
                if eff_file_id:
                    var_files = var.files.split() if var.files else []
                    if eff_file_id not in var_files:
                        continue
                if eff_name and (not var.name or eff_name.lower() not in var.name.lower()):
                    continue
                if eff_label:
                    lbl = var.get_label() or ""
                    if eff_label.lower() not in lbl.lower():
                        continue
                if eff_has_catgry is not None and bool(var.catgry) != eff_has_catgry:
                    continue
                if eff_has_qstn is not None and bool(var.qstn) != eff_has_qstn:
                    continue
                vars_out.append(var)
        return vars_out


class codingInstructionsType(baseElementType):
    txt: list[txtType] = Field(default_factory=list)
    command: list[commandType] = Field(default_factory=list)
    typeOfCodingInstruction: list[conceptType] = Field(default_factory=list)  # DDI 2.6

    type: str | None = None
    relatedProcesses: str | None = None


class cohortType(baseElementType):
    range: list[rangeType] = Field(default_factory=list)

    catRef: str | None = None
    value: str | None = None


class collDateType(simpleTextAndDateType):
    event: str | None = None
    cycle: str | None = None


class collectorTrainingType(conceptualTextType):  # DDI 2.6: was simpleTextType
    type: str | None = None


class commandType(stringType):
    formalLanguage: str | None = None


class controlledVocabUsedType(baseElementType):
    codeListID: stringType | None = None
    codeListName: stringType | None = None
    codeListAgencyName: stringType | None = None
    codeListVersionID: stringType | None = None
    codeListURN: stringType | None = None
    codeListSchemeURN: stringType | None = None
    usage: list[usageType] = Field(default_factory=list)


class CubeCoordType(baseElementType):
    coordNo: str | None = None
    coordVal: str | None = None
    coordValRef: str | None = None


class custodianType(stringType):
    affiliation: str | None = None
    abbr: str | None = None
    # DDI 2.6
    role: str | None = None
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class dataAccsType(baseElementType):
    setAvail: list[setAvailType] = Field(default_factory=list)
    useStmt: list[useStmtType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
    # DDI 2.6
    license: list[licenseType] = Field(default_factory=list)
    typeOfAccess: list[conceptType] = Field(default_factory=list)


class dataApprType(conceptualTextType):  # DDI 2.6: was simpleTextType
    type: str | None = None


class dataCollectorType(conceptualTextType):
    abbr: str | None = None
    affiliation: str | None = None
    role: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class dataDscrType(baseElementType):
    varGrp: list[varGrpType] = Field(default_factory=list)
    nCubeGrp: list[nCubeGrpType] = Field(default_factory=list)
    var: list[varType] = Field(default_factory=list)
    nCube: list[nCubeType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    access: str | None = None  # DDI 2.6


class dataKindType(conceptualTextType):
    type: str | None = None


class dataProcessingType(conceptualTextType):  # DDI 2.6: was simpleTextType
    type: str | None = None


class depositrType(simpleTextType):
    abbr: str | None = None
    affiliation: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class distrbtrType(simpleTextType):
    abbr: str | None = None
    affiliation: str | None = None
    URI: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class distStmtType(baseElementType):
    distrbtr: list[distrbtrType] = Field(default_factory=list)
    contact: list[contactType] = Field(default_factory=list)
    depositr: list[depositrType] = Field(default_factory=list)
    depDate: list[simpleTextAndDateType] = Field(default_factory=list)
    distDate: list[simpleTextAndDateType] = Field(default_factory=list)


class dataCollType(baseElementType):
    timeMeth: list[timeMethType] = Field(default_factory=list)
    dataCollector: list[dataCollectorType] = Field(default_factory=list)
    collectorTraining: list[collectorTrainingType] = Field(default_factory=list)
    frequenc: list[frequencType] = Field(default_factory=list)
    sampProc: list[conceptualTextType] = Field(default_factory=list)
    sampleFrame: list[sampleFrameType] = Field(default_factory=list)
    targetSampleSize: list[conceptualTextType] = Field(default_factory=list)
    deviat: list[simpleTextType] = Field(default_factory=list)
    collMode: list[conceptualTextType] = Field(default_factory=list)
    resInstru: list[resInstruType] = Field(default_factory=list)
    instrumentDevelopment: list[instrumentDevelopmentType] = Field(default_factory=list)
    sources: list[sourcesType] = Field(default_factory=list)
    collSitu: list[simpleTextType] = Field(default_factory=list)
    actMin: list[simpleTextType] = Field(default_factory=list)
    ConOps: list[ConOpsType] = Field(default_factory=list)
    weight: list[simpleTextType] = Field(default_factory=list)
    cleanOps: list[cleanOpsType] = Field(default_factory=list)


class dataFingerprintType(baseElementType):
    # Note that this type does no derive from baseElementType in the schema
    # It also uses xs:string instead of stringType
    digitalFingerprintValue: stringType | None = None
    algorithmSpecification: stringType | None = None
    algorithmversion: stringType | None = None


class dataItemType(baseElementType):
    CubeCoord: list[CubeCoordType] = Field(default_factory=list)
    physLoc: list[physLocType] = Field(default_factory=list)

    varRef: str | None = None
    nCubeRef: str | None = None
    access: str | None = None  # DDI 2.6


class derivationType(baseElementType):
    drvdesc: list[simpleTextType] = Field(default_factory=list)
    drvcmd: list[drvcmdType] = Field(default_factory=list)
    varRange: list[varRangeType] = Field(default_factory=list)  # DDI 2.6

    var: str | None = None


class developmentActivityType(baseElementType):
    description: list[simpleTextType] = Field(default_factory=list)
    participant: list[participantType] = Field(default_factory=list)
    resource: list[resourceType] = Field(default_factory=list)
    outcome: list[simpleTextType] = Field(default_factory=list)
    typeOfDevelopmentActivity: list[conceptType] = Field(default_factory=list)  # DDI 2.6

    type: str | None = None


class dimensnsType(baseElementType):
    caseQnty: list[simpleTextType] = Field(default_factory=list)
    varQnty: list[simpleTextType] = Field(default_factory=list)
    logRecL: list[simpleTextType] = Field(default_factory=list)
    recPrCase: list[simpleTextType] = Field(default_factory=list)
    recNumTot: list[simpleTextType] = Field(default_factory=list)


class dmnsType(baseElementType):
    cohort: list[cohortType] = Field(default_factory=list)

    rank: str | None = None
    varRef: str | None = None


class docDscrType(baseElementType):
    citation: citationType | None = None
    guide: list[simpleTextType] = Field(default_factory=list)
    docStatus: list[simpleTextType] = Field(default_factory=list)
    docSrc: list[docSrcType] = Field(default_factory=list)
    controlledVocabUsed: list[controlledVocabUsedType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    access: str | None = None  # DDI 2.6


class docSrcType(baseElementType):
    titlStmt: titlStmtType | None = None
    rspStmt: rspStmtType | None = None
    prodStmt: prodStmtType | None = None
    distStmt: distStmtType | None = None
    serStmt: list[serStmtType] = Field(default_factory=list)
    verStmt: list[verStmtType] = Field(default_factory=list)
    biblCit: list[biblCitType] = Field(default_factory=list)
    holdngs: list[holdingsType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    MARCURI: str | None = None


class drvcmdType(simpleTextType):
    syntax: str | None = None


class embargoType(simpleTextAndDateType):
    event: str | None = None
    format: str | None = None


class evaluatorType(stringType):
    affiliation: str | None = None
    abbr: str | None = None
    role: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class eventDateType(dateType):
    event: str | None = None


class exPostEvaluationType(baseElementType):
    evaluator: list[evaluatorType] = Field(default_factory=list)
    evaluationProcess: list[simpleTextType] = Field(default_factory=list)
    outcomes: list[simpleTextType] = Field(default_factory=list)
    typeOfExPostEvaluation: list[conceptType] = Field(default_factory=list)  # DDI 2.6

    completionDate: str | None = None
    type: str | None = None


class fileCommandType(baseElementType):
    """Documents a command used to derive a file from source files."""

    drvdesc: list[simpleTextType] = Field(default_factory=list)
    drvcmd: list[drvcmdType] = Field(default_factory=list)
    fileDerivationVars: fileDerivationVarsType | None = None

    fileDerivationCasesAction: str | None = None


class fileDerivationType(baseElementType):
    """Groups file-level derivation commands, linking a derived file to its sources."""

    fileCommand: list[fileCommandType] = Field(default_factory=list)

    sourceFiles: str | None = None


class fileDscrType(baseElementType):
    fileTxt: list[fileTxtType] = Field(default_factory=list)
    locMap: locMapType | None = None
    notes: list[notesType] = Field(default_factory=list)
    fileDerivation: fileDerivationType | None = None  # DDI 2.6

    URI: str | None = None
    sdatrefs: str | None = None
    methrefs: str | None = None
    pubrefs: str | None = None
    access: str | None = None


class fileStrcType(baseElementType):
    recGrp: list[recGrpType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    type: str | None = None
    otherType: str | None = None
    fileStrcRef: str | None = None


class fileTxtType(baseElementType):
    fileName: list[simpleTextType] = Field(default_factory=list)
    fileCitation: citationType | None = None
    dataFingerprint: list[dataFingerprintType] = Field(default_factory=list)
    fileCont: list[simpleTextType] = Field(default_factory=list)  # DDI 2.6: was singular
    fileStr: fileStrcType | None = None
    dimensns: dimensnsType | None = None
    fileType: list[fileTypeType] = Field(default_factory=list)
    format: list[simpleTextType] = Field(default_factory=list)
    filePlac: list[simpleTextType] = Field(default_factory=list)
    dataChck: list[simpleTextType] = Field(default_factory=list)
    ProcStat: list[simpleTextType] = Field(default_factory=list)
    dataMsng: list[simpleTextType] = Field(default_factory=list)
    software: list[softwareType] = Field(default_factory=list)
    verStmt: list[verStmtType] = Field(default_factory=list)

    mimeType: str | None = None  # DDI 2.6


class fileTypeType(simpleTextType):
    charset: str | None = None


class frequencType(conceptualTextType):  # DDI 2.6: was simpleTextType
    freq: str | None = None


class forwardType(simpleTextType):
    qstn: str | None = None


class frameUnitType(baseElementType):
    unitType: unitTypeType | None = None
    txt: list[txtType] = Field(default_factory=list)

    isPrimary: str | None = None


class fundAgType(simpleTextType):
    abbr: str | None = None
    role: str | None = None
    # DDI 2.6
    affiliation: str | None = None
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class geoBndBoxType(baseElementType):
    westBL: phraseType | None = None
    eastBL: phraseType | None = None
    northBL: phraseType | None = None
    southBL: phraseType | None = None


class geoMapType(baseElementType):
    URI: str | None = None
    mapFormat: str | None = None
    levelno: str | None = None


class grantNoType(simpleTextType):
    agency: str | None = None
    role: str | None = None
    # DDI 2.6
    URI: str | None = None
    fundingProgram: str | None = None
    grantName: str | None = None


class holdingsType(simpleTextType):
    location: str | None = None
    callno: str | None = None
    URI: str | None = None
    media: str | None = None


class IDNoType(simpleTextType):
    agency: str | None = None
    level: str | None = None
    isPersistentIdentifier: str | None = None  # DDI 2.6


class instrumentDevelopmentType(conceptualTextType):  # DDI 2.6: was simpleTextType
    type: str | None = None


class invalrngType(baseElementType):
    item: list[itemType] = Field(default_factory=list)
    range: list[rangeType] = Field(default_factory=list)
    key: list[tableAndTextType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    access: str | None = None  # DDI 2.6


class itemType(baseElementType):
    UNITS: str | None = None
    VALUE: str | None = None


class keywordType(conceptType):  # DDI 2.6: was simpleTextType, now uses conceptType
    pass  # vocab/vocabURI inherited from conceptType


class lablType(simpleTextType):
    level: str | None = None
    vendor: str | None = None
    country: str | None = None
    sdatrefs: str | None = None


class locationType(baseElementType):
    StartPos: str | None = None
    EndPos: str | None = None
    width: str | None = None
    RecSegNo: str | None = None
    field: str | None = None
    locMap: str | None = None


class locMapType(baseElementType):
    dataItem: list[dataItemType] = Field(default_factory=list)


class materialReferenceType(abstractTextType):
    citation: list[citationType] = Field(default_factory=list)


class othRefsType(materialReferenceType):
    """Corresponds to DDI 2.6 schema othRefsType (identical structure to materialReferenceType)."""

    pass


class measureType(baseElementType):
    varRef: str | None = None
    aggrMeth: str | None = None
    otherAggrMeth: str | None = None
    measUnit: str | None = None
    scale: str | None = None
    origin: str | None = None
    additivity: str | None = None


class methodType(baseElementType):
    dataColl: list[dataCollType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
    anlyInfo: list[anlyInfoType] = Field(default_factory=list)
    stdyClas: list[stdyClasType] = Field(default_factory=list)
    dataProcessing: list[dataProcessingType] = Field(default_factory=list)
    codingInstructions: list[codingInstructionsType] = Field(default_factory=list)


class miType(phraseType):
    pass


class mrowType(baseElementType):
    mi: list[miType] = Field(default_factory=list)


class nationType(conceptualTextType):
    abbr: str | None = None
    # DDI 2.6: Controlled vocabulary attributes
    vocab: str | None = None
    vocabURI: str | None = None
    otherValue: str | None = None
    vocabAgencyName: str | None = None
    vocabID: str | None = None
    vocabInstanceCodeTerm: str | None = None
    vocabInstanceURI: str | None = None
    vocabSchemeURN: str | None = None
    vocabVersionID: str | None = None


class nCubeType(baseElementType):
    location: list[locationType] = Field(default_factory=list)
    labl: list[lablType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    universe: list[universeType] = Field(default_factory=list)
    imputation: list[simpleTextType] = Field(default_factory=list)
    security: list[simpleTextAndDateType] = Field(default_factory=list)
    embargo: list[embargoType] = Field(default_factory=list)
    respUnit: list[simpleTextType] = Field(default_factory=list)
    anlysUnit: list[simpleTextType] = Field(default_factory=list)
    verStmt: list[verStmtType] = Field(default_factory=list)
    purpose: list[purposeType] = Field(default_factory=list)
    dmns: list[dmnsType] = Field(default_factory=list)
    measure: list[measureType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    name: str | None = None
    sdatrefs: str | None = None
    methrefs: str | None = None
    pubrefs: str | None = None
    access: str | None = None
    dmnsQnty: str | None = None
    cellQnty: str | None = None


class nCubeGrpType(baseElementType):
    labl: list[lablType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    concept: list[conceptType] = Field(default_factory=list)
    defntn: list[simpleTextType] = Field(default_factory=list)
    universe: list[universeType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    type: str | None = None
    otherType: str | None = None
    nCube: str | None = None
    nCubeGrp: str | None = None
    name: str | None = None
    sdatrefs: str | None = None
    methrefs: str | None = None
    pubrefs: str | None = None
    access: str | None = None


class notesType(tableAndTextType):
    type: str | None = None
    subject: str | None = None
    level: str | None = None
    resp: str | None = None
    sdatrefs: str | None = None
    parent: str | None = None
    sameNote: str | None = None


class otherMatType(baseElementType):
    labl: list[lablType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
    table: list[tableType] = Field(default_factory=list)
    citation: citationType | None = None
    otherMat: list[otherMatType] = Field(default_factory=list)
    typeOfOtherMaterial: list[conceptType] = Field(default_factory=list)  # DDI 2.6

    type: str | None = None
    level: str | None = None
    URI: str | None = None


class othrStdyMatType(baseElementType):
    relMat: list[relMatType] = Field(default_factory=list)
    relStdy: list[materialReferenceType] = Field(default_factory=list)
    relPubl: list[materialReferenceType] = Field(default_factory=list)
    othRefs: list[othRefsType] = Field(default_factory=list)


class othIdType(simpleTextType):
    type: str | None = None
    role: str | None = None
    affiliation: str | None = None
    # DDI 2.6
    abbr: str | None = None
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class participantType(stringType):
    affiliation: str | None = None
    abbr: str | None = None
    role: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class physLocType(baseElementType):
    type: str | None = None
    recRef: str | None = None
    startPos: str | None = None
    width: str | None = None
    endPos: str | None = None


class pointType(baseElementType):
    gringLat: phraseType | None = None
    gringLon: phraseType | None = None


class polygonType(baseElementType):
    point: list[pointType] = Field(default_factory=list)


class prodStmtType(baseElementType):
    producer: list[producerType] = Field(default_factory=list)
    copyright: list[simpleTextType] = Field(default_factory=list)
    prodDate: list[simpleTextAndDateType] = Field(default_factory=list)
    prodPlac: list[simpleTextType] = Field(default_factory=list)
    software: list[softwareType] = Field(default_factory=list)
    fundAg: list[fundAgType] = Field(default_factory=list)
    grantNo: list[grantNoType] = Field(default_factory=list)
    # DDI 2.6
    language: list[languageType] = Field(default_factory=list)
    license: list[licenseType] = Field(default_factory=list)


class producerType(simpleTextType):
    abbr: str | None = None
    affiliation: str | None = None
    role: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


class purposeType(simpleTextType):
    sdatrefs: str | None = None
    methrefs: str | None = None
    pubrefs: str | None = None
    URI: str | None = None


class qualityStatementType(baseElementType):
    standardsCompliance: list[standardsComplianceType] = Field(default_factory=list)
    otherQualityStatement: list[simpleTextType] = Field(default_factory=list)


class qstnType(baseElementType):
    preQTxt: list[simpleTextType] = Field(default_factory=list)
    qstnLit: list[qstnLitType] = Field(default_factory=list)
    postQTxt: list[simpleTextType] = Field(default_factory=list)
    forward: forwardType | None = None
    backward: backwardType | None = None
    ivuInstr: list[simpleTextType] = Field(default_factory=list)

    qstn: str | None = None
    var: str | None = None
    seqNo: str | None = None
    sdatrefs: str | None = None
    responseDomainType: str | None = None
    otherResponseDomainType: str | None = None
    access: str | None = None  # DDI 2.6


class qstnLitType(simpleTextType):
    callno: str | None = None
    label: str | None = None
    media: str | None = None
    type: str | None = None


class rangeType(baseElementType):
    UNITS: str | None = None
    min: str | None = None
    minExclusive: str | None = None
    max: str | None = None
    maxExclusive: str | None = None


class recDimnsnType(baseElementType):
    varQnty: simpleTextType | None = None
    caseQnty: simpleTextType | None = None
    logRecL: simpleTextType | None = None

    level: str | None = None


class recGrpType(baseElementType):
    labl: list[lablType] = Field(default_factory=list)
    recDimnsn: recDimnsnType | None = None

    recGrp: str | None = None
    rectype: str | None = None
    keyvar: str | None = None
    rtypeloc: str | None = None
    type: str | None = None


class relMatType(materialReferenceType):
    callno: str | None = None
    label: str | None = None
    media: str | None = None
    type: str | None = None
    sdatrefs: str | None = None


class resInstruType(conceptualTextType):
    type: str | None = None


class resourceType(baseElementType):
    dataSrc: list[simpleTextType] = Field(default_factory=list)
    srgOrig: list[conceptualTextType] = Field(default_factory=list)
    srcChar: list[simpleTextType] = Field(default_factory=list)
    srcDocu: list[simpleTextType] = Field(default_factory=list)
    typeOfDataSrc: list[conceptType] = Field(default_factory=list)  # DDI 2.6


class rspStmtType(baseElementType):
    AuthEnty: list[AuthEntyType] = Field(default_factory=list)
    othId: list[othIdType] = Field(default_factory=list)


class sampleFrameType(baseElementType):
    sampleFrameName: list[stringType] = Field(default_factory=list)
    labl: list[lablType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    validPeriod: list[eventDateType] = Field(default_factory=list)
    custodian: list[custodianType] = Field(default_factory=list)
    useStmt: list[useStmtType] = Field(default_factory=list)
    universe: list[universeType] = Field(default_factory=list)
    frameUnit: list[frameUnitType] = Field(default_factory=list)
    referencePeriod: list[eventDateType] = Field(default_factory=list)
    updateProcedure: list[simpleTextType] = Field(default_factory=list)


class selectorType(stringType):
    # note: this is a xs:string in the schema  (on usageType)
    pass


class serNameType(simpleTextType):
    abbr: str | None = None


class serStmtType(baseElementType):
    serName: list[serNameType] = Field(default_factory=list)
    serInfo: list[simpleTextType] = Field(default_factory=list)

    URI: str | None = None


class setAvailType(baseElementType):
    accsPlac: list[accsPlacType] = Field(default_factory=list)
    origArch: list[origArchType] = Field(default_factory=list)  # DDI 2.6: was simpleTextType
    avlStatus: list[simpleTextType] = Field(default_factory=list)
    collSize: list[simpleTextType] = Field(default_factory=list)
    complete: list[simpleTextType] = Field(default_factory=list)
    fileQnty: list[simpleTextType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
    typeOfSetAvailability: list[conceptType] = Field(default_factory=list)  # DDI 2.6


class softwareType(conceptType):  # DDI 2.6: was simpleTextAndDateType
    date: str | None = None
    version: str | None = None


class sourcesType(baseElementType):
    dataSrc: list[simpleTextType] = Field(default_factory=list)
    sourceCitation: list[citationType] = Field(default_factory=list)
    srcOrig: list[conceptualTextType] = Field(default_factory=list)
    srcChar: list[simpleTextType] = Field(default_factory=list)
    srcDocu: list[simpleTextType] = Field(default_factory=list)
    sources: list[sourcesType] = Field(default_factory=list)
    typeOfDataSrc: list[conceptType] = Field(default_factory=list)  # DDI 2.6


class specificElementsType(baseElementType):
    refs: str | None = None
    authorizedCodeValue: str | None = None


class specPermType(simpleTextType):
    required: str | None = None
    formNo: str | None = None
    URI: str | None = None


class standardType(baseElementType):
    standardName: list[standardNameType] = Field(default_factory=list)
    producer: list[producerType] = Field(default_factory=list)


class standardsComplianceType(baseElementType):
    standard: standardType | None = None
    complianceDescription: list[simpleTextType] = Field(default_factory=list)


class standardNameType(stringType):
    date: str | None = None
    version: str | None = None
    URI: str | None = None


class stdCatgryType(simpleTextAndDateType):
    URI: str | None = None
    access: str | None = None  # DDI 2.6


class stdyClasType(conceptualTextType):  # DDI 2.6: was simpleTextType
    type: str | None = None


class stdyDscrType(baseElementType):
    citation: list[citationType] = Field(default_factory=list)
    studyAuthorization: list[studyAuthorizationType] = Field(default_factory=list)
    stdyInfo: list[stdyInfoType] = Field(default_factory=list)
    studyDevelopment: list[studyDevelopmentType] = Field(default_factory=list)
    method: list[methodType] = Field(default_factory=list)
    dataAccs: list[dataAccsType] = Field(default_factory=list)
    othrStdyMat: list[othrStdyMatType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
    metadataAccs: list[metadataAccsType] = Field(default_factory=list)  # DDI 2.6

    access: str | None = None


class stdyInfoType(baseElementType):
    studyBudget: list[simpleTextType] = Field(default_factory=list)
    subject: list[subjectType] = Field(default_factory=list)
    abstract: list[abstractType] = Field(default_factory=list)
    sumDscr: list[sumDscrType] = Field(default_factory=list)
    qualityStatement: list[qualityStatementType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
    exPostEvaluation: list[exPostEvaluationType] = Field(default_factory=list)


class studyAuthorizationType(baseElementType):
    authorizingAgency: list[authorizingAgencyType] = Field(default_factory=list)
    authorzingStatement: list[simpleTextType] = Field(default_factory=list)

    date: str | None = None


class studyDevelopmentType(baseElementType):
    developmentActivity: list[developmentActivityType] = Field(default_factory=list)


class subjectType(baseElementType):
    keyword: list[keywordType] = Field(default_factory=list)
    topcClas: list[topcClasType] = Field(default_factory=list)


class sumDscrType(baseElementType):
    timePrd: list[timePrdType] = Field(default_factory=list)
    collDate: list[collDateType] = Field(default_factory=list)
    nation: list[nationType] = Field(default_factory=list)
    geogCover: list[conceptualTextType] = Field(default_factory=list)
    geogUnit: list[conceptualTextType] = Field(default_factory=list)
    geoBndBox: list[geoBndBoxType] = Field(default_factory=list)
    boundPoly: list[boundPolyType] = Field(default_factory=list)
    anlyUnit: list[anlyUnitType] = Field(default_factory=list)
    universe: list[universeType] = Field(default_factory=list)
    dataKind: list[dataKindType] = Field(default_factory=list)
    generalDataFormat: list[conceptType] = Field(default_factory=list)  # DDI 2.6


class sumStatType(simpleTextType):
    wgtd: str | None = None
    wgt_var: str | None = Field(None, alias="wgt-var")
    weight: str | None = None
    type: str | None = None
    otherType: str | None = None
    access: str | None = None  # DDI 2.6


class titlStmtType(baseElementType):
    titl: simpleTextType | None = None
    subTitl: list[simpleTextType] = Field(default_factory=list)
    altTitl: list[simpleTextType] = Field(default_factory=list)
    parTitl: list[simpleTextType] = Field(default_factory=list)
    IDNo: list[IDNoType] = Field(default_factory=list)


class timeMethType(conceptualTextType):
    method: str | None = None


class timePrdType(simpleTextAndDateType):
    event: str | None = None
    cycle: str | None = None


class topcClasType(conceptType):  # DDI 2.6: was simpleTextType, now uses conceptType
    pass  # vocab/vocabURI inherited from conceptType


class universeType(conceptualTextType):
    level: str | None = None
    clusion: str | None = None


class unitTypeType(conceptualTextType):  # DDI 2.6: was stringType
    numberOfUnits: str | None = None


class usageType(baseElementType):
    # In DDI 2.6 schema, usageType is a sequence with a choice between
    # selector and specificElements, followed by optional attribute.
    # Note: usageType does not derive from baseElementType in the XML schema.
    selector: selectorType | None = None
    specificElements: specificElementsType | None = None
    attribute: attributeType | None = None


class useStmtType(baseElementType):
    confDec: list[confDecType] = Field(default_factory=list)
    specPerm: list[specPermType] = Field(default_factory=list)
    restrctn: list[simpleTextType] = Field(default_factory=list)
    contact: list[contactType] = Field(default_factory=list)
    citReq: list[simpleTextType] = Field(default_factory=list)
    deposReq: list[simpleTextType] = Field(default_factory=list)
    conditions: list[simpleTextType] = Field(default_factory=list)
    disclaimer: list[simpleTextType] = Field(default_factory=list)


class valrngType(baseElementType):
    item: list[itemType] = Field(default_factory=list)
    range: list[rangeType] = Field(default_factory=list)
    key: list[tableAndTextType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    access: str | None = None  # DDI 2.6


class varType(baseElementType):
    location: list[locationType] = Field(default_factory=list)
    labl: list[lablType] = Field(default_factory=list)
    imputation: list[simpleTextType] = Field(default_factory=list)
    security: list[simpleTextAndDateType] = Field(default_factory=list)
    embargo: list[embargoType] = Field(default_factory=list)
    respUnit: list[simpleTextType] = Field(default_factory=list)
    anlysUnit: list[conceptualTextType] = Field(default_factory=list)
    qstn: list[qstnType] = Field(default_factory=list)
    valrng: list[valrngType] = Field(default_factory=list)
    invalrng: list[invalrngType] = Field(default_factory=list)
    undocCod: list[simpleTextType] = Field(default_factory=list)
    universe: list[universeType] = Field(default_factory=list)
    totlresp: list[simpleTextType] = Field(default_factory=list)
    sumStat: list[sumStatType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    stdCatgry: list[stdCatgryType] = Field(default_factory=list)
    catgryGrp: list[catgryGrpType] = Field(default_factory=list)
    catgry: list[catgryType] = Field(default_factory=list)
    codInstr: list[simpleTextType] = Field(default_factory=list)
    verStmt: list[verStmtType] = Field(default_factory=list)
    concept: list[conceptType] = Field(default_factory=list)
    derivation: derivationType | None = None
    varFormat: varFormatType | None = None
    geoMap: list[geoMapType] = Field(default_factory=list)
    catLevel: list[catLevelType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    name: str | None = None
    wgt: str | None = None
    wgt_var: str | None = Field(None, alias="wgt-var")
    weight: str | None = None
    var_qstn: str | None = Field(None, alias="qstn")  # qstn attribute vs qstn element
    files: str | None = None
    vendor: str | None = None
    dcml: str | None = None
    intrvl: str | None = None
    rectype: str | None = None
    sdatrefs: str | None = None
    methrefs: str | None = None
    pubrefs: str | None = None
    access: str | None = None
    aggrMeth: str | None = None
    othAggrMeth: str | None = None
    scale: str | None = None
    origin: str | None = None
    nature: str | None = None
    additivity: str | None = None
    otherAdditivity: str | None = None
    temporal: str | None = None
    geog: str | None = None
    geoVocab: str | None = None
    catQnty: str | None = None
    representationType: str | None = None
    otherRepresentationType: str | None = None
    otherNature: str | None = None  # DDI 2.6

    @property
    def n_catgry(self) -> int:
        if hasattr(self, "catgry") and self.catgry:
            return len(self.catgry)
        return 0

    @property
    def n_missing_catgry(self) -> int:
        if self.n_catgry > 0:
            n_missing = 0
            for catgry in self.catgry:
                if catgry.is_missing:
                    n_missing += 1
            return n_missing
        return 0

    @property
    def n_non_missing_catgry(self) -> int:
        return self.n_catgry - self.n_missing_catgry

    def get_catgry_checksum(
        self, _include_code: bool = True, _include_label: bool = True, _method: Any | None = None
    ) -> str:
        # TODO: compute checksum for catgry
        return ""

    def get_label(self) -> str | None:
        if self.labl:
            labl = self.labl[0]
            if labl.content is not None:
                return str(labl.content)
        return None

    def get_name(self) -> str | None:
        return self.name

    def get_summary_stats(self) -> dict[str, int | float]:
        """Return non-empty numeric summary statistics keyed by stat type."""
        from .extract import _clean_text, _content, _parse_number

        stats: dict[str, int | float] = {}
        for st in self.sumStat or []:
            st_type = _clean_text(getattr(st, "otherType", None) if st.type == "other" else st.type) or "stat"
            num_val = _parse_number(_content(st))
            if num_val is not None:
                stats[st_type] = num_val
        return stats

    def get_categories(self, include_missing: bool = True) -> list[dict[str, Any]]:
        """Return normalized category dictionaries for this variable."""
        from .extract import _content, _first_content, _parse_number

        cats: list[dict[str, Any]] = []
        for cat in self.catgry or []:
            if not include_missing and cat.is_missing:
                continue
            val = _content(cat.catValu)
            if val is None:
                continue
            lbl = _first_content(cat.labl)
            freq: int | float | None = None
            for cs in cat.catStat or []:
                if cs.type in (None, "freq", "vald"):
                    parsed = _parse_number(_content(cs))
                    if parsed is not None:
                        freq = parsed
                        break
            cats.append(
                {
                    "value": val,
                    "label": lbl,
                    "frequency": freq,
                    "is_missing": bool(cat.is_missing),
                }
            )
        return cats

    def get_question_text(self) -> str | None:
        """Return combined question literal text (pre/literal/post) if present."""
        from .extract import _first_content

        parts: list[str] = []
        for q in self.qstn or []:
            for attr in ("preQTxt", "qstnLit", "postQTxt"):
                val = _first_content(getattr(q, attr, None))
                if val:
                    parts.append(val)
        return " ".join(parts) if parts else None

    def get_data_type(self) -> str:
        """Return canonical data type inferred from ``varFormat``, ``intrvl``, and ``dcml``."""
        from .extract import _infer_ddi_var_data_type

        return _infer_ddi_var_data_type(self)


class varFormatType(simpleTextType):
    type: str | None = None
    formatname: str | None = None
    schema_: str | None = Field(None, alias="schema")
    otherSchema: str | None = None


class varGrpType(baseElementType):
    labl: list[lablType] = Field(default_factory=list)
    txt: list[txtType] = Field(default_factory=list)
    concept: list[conceptType] = Field(default_factory=list)
    defntn: list[simpleTextType] = Field(default_factory=list)
    universe: list[universeType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)

    type: str | None = None
    otherType: str | None = None
    var: str | None = None
    varGrp: str | None = None
    name: str | None = None
    sdatrefs: str | None = None
    methrefs: str | None = None
    pubrefs: str | None = None
    access: str | None = None
    nCube: str | None = None


class verStmtType(baseElementType):
    version: list[versionType] = Field(default_factory=list)
    verResp: list[verRespType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)


class versionType(simpleTextAndDateType):
    type: str | None = None


class verRespType(simpleTextType):
    affiliation: str | None = None
    # DDI 2.6
    agentIdentifier: str | None = None
    typeOfAgentIdentifier: str | None = None
    isPersistentIdentifier: str | None = None
    agentType: str | None = None


# DDI 2.6: metadataAccsType (placed here due to forward reference to useStmtType)
class metadataAccsType(baseElementType):
    """Documents access conditions specific to the metadata."""

    typeOfAccess: list[conceptType] = Field(default_factory=list)
    license: list[licenseType] = Field(default_factory=list)
    useStmt: list[useStmtType] = Field(default_factory=list)
    notes: list[notesType] = Field(default_factory=list)
