from dartfx.ddi.ddicdi import model_1_1_0 as model
from dartfx.ddi.ddicdi.assistants import CdiClassAssistant, CdiDataTypeAssistant


def test_create_instance_variable():
    name = "GENDER"
    var = CdiClassAssistant.create(model.InstanceVariable, name=name)

    assert isinstance(var, model.InstanceVariable)
    assert var.name is not None
    assert len(var.name) == 1
    assert var.name[0].name == name

    assert var.identifier is not None
    assert var.identifier.ddiIdentifier is not None

    ddi_id = CdiClassAssistant.get_ddi_identifier_value(var)
    assert ddi_id is not None
    assert "_InstanceVariable" in ddi_id

    uri = CdiClassAssistant.get_uri(var)
    assert uri is not None
    assert uri.startswith("urn:ddi-cdi:")


def test_factory_with_custom_ids():
    id_prefix = "prefix"
    id_suffix = "suffix"
    var = CdiClassAssistant.factory(model.InstanceVariable, id_prefix=id_prefix, id_suffix=id_suffix)

    assert isinstance(var, model.InstanceVariable)
    ddi_id = CdiClassAssistant.get_ddi_identifier_value(var)
    assert ddi_id == f"{id_prefix}_InstanceVariable_{id_suffix}"

    uri = CdiClassAssistant.get_uri(var)
    assert uri == f"urn:ddi-cdi:{ddi_id}"


def test_create_instance_variable_with_kwargs():
    var = CdiClassAssistant.create(
        model.InstanceVariable,
        name="VAR1",
        id_prefix="p",
        id_suffix="s",
        non_ddi_id="sid",
    )

    assert var.name is not None
    assert var.name[0].name == "VAR1"
    assert CdiClassAssistant.get_ddi_identifier_value(var) == "p_InstanceVariable_s"
    assert var.identifier is not None
    assert var.identifier.nonDdiIdentifier is not None
    assert var.identifier.nonDdiIdentifier[0].value == "sid"


def test_identifier_and_label_helpers():
    var = CdiClassAssistant.create(model.InstanceVariable, name="TEST_VAR")

    CdiClassAssistant.set_ddi_identifier(var, "NEW_ID")
    assert CdiClassAssistant.get_ddi_identifier_value(var) == "NEW_ID"

    CdiClassAssistant.set_simple_name(var, "UPDATED_NAME")
    assert var.name is not None
    assert var.name[0].name == "UPDATED_NAME"

    CdiClassAssistant.set_simple_display_label(var, "Test Label", language="en")
    assert var.displayLabel is not None
    assert var.displayLabel[0].languageSpecificString is not None
    assert var.displayLabel[0].languageSpecificString[0].content == "Test Label"


def test_relationship_helpers():
    from rdflib import URIRef

    cl = CdiClassAssistant.create(model.CodeList, id_prefix="cl")
    cs = CdiClassAssistant.create(model.CategorySet, id_prefix="cs")
    cat = CdiClassAssistant.create(model.Category, id_prefix="ca")
    notation = CdiDataTypeAssistant.create(model.Notation, id_prefix="nt")
    cat_uri = CdiClassAssistant.get_uri(cat)
    nt_uri = CdiDataTypeAssistant.get_uri(notation)
    assert cat_uri is not None
    assert nt_uri is not None
    code = CdiClassAssistant.create(
        model.Code,
        id_prefix="co",
        denotes=URIRef(cat_uri),
        uses_Notation=URIRef(nt_uri),
    )
    lr = CdiClassAssistant.create(model.LogicalRecord, id_prefix="lr")
    var = CdiClassAssistant.create(model.InstanceVariable, id_prefix="v", name="AGE")

    assert CdiClassAssistant.add_code(cl, code)
    assert cl.has_Code is not None
    assert len(cl.has_Code) == 1

    assert CdiClassAssistant.add_categories(cs, cat)
    assert cs.has_Category is not None
    assert len(cs.has_Category) == 1

    assert CdiClassAssistant.add_variable(lr, var)
    assert lr.has_InstanceVariable is not None
    assert len(lr.has_InstanceVariable) == 1


def test_generic_create_category():
    category = CdiClassAssistant.create(model.Category, name="Category1")

    assert isinstance(category, model.Category)
    assert category.name is not None
    assert category.name[0].name == "Category1"
    assert CdiClassAssistant.get_ddi_identifier_value(category) is not None


def test_datatype_create_without_ddi_identifier():
    notation = CdiDataTypeAssistant.create(model.Notation, id_prefix="nt")
    assert isinstance(notation, model.Notation)
    uri = CdiDataTypeAssistant.get_uri(notation)
    assert uri is not None
    assert uri.startswith("urn:ddi-cdi:nt_Notation")
