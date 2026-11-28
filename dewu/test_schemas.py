"""Offline tests for /dewu/* request schemas and reference resolvers."""
import os
import sys

import pytest
from marshmallow import ValidationError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dewu import refs, schemas  # noqa: E402
from schema_fields import load_query  # noqa: E402

PRODUCT_LINK = "https://www.poizon.com/product/nike-air-force-1-low-07-triple-white-60672682"


@pytest.mark.parametrize("value", ["60672682", " 60672682 ", PRODUCT_LINK, PRODUCT_LINK + "?x=1",
                                   "https://kr.poizon.com/product/nike-air-force-1-low-07-triple-white-60672682",
                                   "www.poizon.com/product/nike-air-force-1-low-07-triple-white-60672682"])
def test_resolve_product(value):
    assert refs.resolve_product(value) == "60672682"


@pytest.mark.parametrize("value", ["", "abc", "1547881x", "https://example.com/product/x-60672682",
                                   "https://www.poizon.com/category/sneakers"])
def test_resolve_product_rejects(value):
    with pytest.raises(ValueError):
        refs.resolve_product(value)


def test_resolve_category():
    assert refs.resolve_category("500000091") == {"id": 500000091, "slug": None, "path": None}
    assert refs.resolve_category("https://www.poizon.com/category/sneakers") == {
        "id": None, "slug": "sneakers", "path": "/category/sneakers"}
    # a link that names the id is listed by the id: the page call does not know /category/<id>
    assert refs.resolve_category("https://www.poizon.com/category/500000369") == {
        "id": 500000369, "slug": None, "path": None}
    with pytest.raises(ValueError):
        refs.resolve_category("https://example.com/category/sneakers")


def test_search_defaults_and_full_params():
    assert schemas.ProductsSearchSchema().load({"query": " nike  dunk "}) == {
        "query": "nike dunk", "page": 1, "limit": 60, "sort": "recommended", "brand_id": None,
        "category_id": None, "gender": None, "color": None, "min_price": None, "max_price": None, "in_stock": None,
        "language": "en"}
    data = schemas.ProductsSearchSchema().load({
        "query": "nike", "page": "20", "limit": "100", "sort": "PRICE_ASC", "brand_id": "144",
        "category_id": "500000375", "gender": "MEN", "color": "black", "min_price": "100000",
        "max_price": "200000", "in_stock": "true"})
    assert data["page"] == 20 and data["limit"] == 100 and data["sort"] == "price_asc"
    assert data["gender"] == "2" and data["color"] == "Black" and data["in_stock"] is True


@pytest.mark.parametrize("params, field, message", [
    ({}, "query", "Missing data for required field."),
    ({"query": " "}, "query", "Must not be empty."),
    ({"query": "nike", "page": "21"}, "page", "less than or equal to 20"),
    ({"query": "nike", "limit": "101"}, "limit", "less than or equal to 100"),
    ({"query": "nike", "sort": "cheap"}, "sort", "Must be one of"),
    ({"query": "nike", "gender": "kids"}, "gender", "Must be one of"),
    ({"query": "nike", "color": "transparent"}, "color", "Must be one of"),
    ({"query": "nike", "language": "fr"}, "language", "Must be one of: en, ko."),
    ({"query": "nike", "brand_id": "0"}, "brand_id", "greater than or equal to 1"),
    ({"query": "nike", "min_price": "200", "max_price": "100"}, "max_price", "min_price must not exceed"),
    ({"query": "nike", "url": PRODUCT_LINK}, "url", "Unknown field."),
])
def test_search_rejects(params, field, message):
    with pytest.raises(ValidationError) as error:
        schemas.ProductsSearchSchema().load(params)
    assert field in error.value.messages and message in " ".join(error.value.messages[field])


def test_category_schema():
    data = schemas.CategoriesProductsSchema().load({"category": "https://www.poizon.com/category/sneakers"})
    assert data["category"]["slug"] == "sneakers" and data["limit"] == 60
    with pytest.raises(ValidationError) as error:
        schemas.CategoriesProductsSchema().load({})
    assert error.value.messages["category"] == ["Missing data for required field."]


def test_details_and_reviews_schemas():
    assert schemas.ProductsDetailsSchema().load({"product": PRODUCT_LINK}) == {"product": "60672682", "language": "en"}
    assert schemas.ProductsReviewsSchema().load({"product": "60672682"}) == {
        "product": "60672682", "page": 1, "limit": 20, "language": "en"}
    with pytest.raises(ValidationError) as error:
        schemas.ProductsReviewsSchema().load({"product": "60672682", "limit": "21"})
    assert "limit" in error.value.messages
    with pytest.raises(ValidationError) as error:
        schemas.ProductsDetailsSchema().load({})
    assert "product" in error.value.messages


def test_language_on_every_route():
    # English by default (config.DEWU_DEFAULT_LANGUAGE); Korean on request, case-insensitive
    for schema, required in ((schemas.ProductsSearchSchema, {"query": "nike"}),
                             (schemas.CategoriesProductsSchema, {"category": "500000091"}),
                             (schemas.ProductsDetailsSchema, {"product": "60672682"}),
                             (schemas.ProductsReviewsSchema, {"product": "60672682"})):
        assert schema().load(required)["language"] == "en"
        assert schema().load({**required, "language": "KO"})["language"] == "ko"
        assert schema().load({**required, "language": " "})["language"] == "en"


def test_error_body_names_field():
    data, error = load_query(schemas.ProductsSearchSchema, {"query": "nike", "page": "21"})
    assert data is None and "page" in error["error"] and "20" in error["error"]


def test_every_field_is_documented():
    for name in dir(schemas):
        schema = getattr(schemas, name)
        if isinstance(schema, type) and issubclass(schema, schemas.BaseSchema) and name.endswith("Schema") \
                and not name.startswith("_") and schema is not schemas.BaseSchema:
            for field_name, field in schema().fields.items():
                assert field.metadata.get("description"), f"{name}.{field_name} has no description"


def test_an_optional_param_sent_empty_is_the_absent_param():
    # a form or an automation that sends every field, the unset ones empty
    empty = {name: "" for name in ("page", "limit", "sort", "brand_id", "category_id", "gender", "color",
                                   "min_price", "max_price", "in_stock", "language")}
    assert schemas.ProductsSearchSchema().load({"query": "nike", **empty}) \
        == schemas.ProductsSearchSchema().load({"query": "nike"})
    assert schemas.CategoriesProductsSchema().load({"category": "500000091", **empty}) \
        == schemas.CategoriesProductsSchema().load({"category": "500000091"})
    assert schemas.ProductsReviewsSchema().load({"product": "60672682", "page": " ", "limit": ""}) == {
        "product": "60672682", "page": 1, "limit": 20, "language": "en"}
    with pytest.raises(ValidationError) as error:                # a required param sent empty is still refused
        schemas.ProductsDetailsSchema().load({"product": ""})
    assert "product" in error.value.messages
