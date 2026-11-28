"""Marshmallow request schemas for /dewu/*.

`product` accepts an international SPU id or product link; `category` a
numeric front-category id or category link; `language` (en, ko; default
config.DEWU_DEFAULT_LANGUAGE) the language of titles and labels. Listing
limits and page caps are the values measured on the Korean storefront on
2026-11-27.
"""
from marshmallow import ValidationError, fields, pre_load, validate, validates_schema

import config
from dewu import refs
from schema_fields import BaseSchema as _SharedBaseSchema
from schema_fields import ChoiceField, Flag, LimitField, PageField, Price, QueryField, RefField, StrippedString

MAX_LIMIT = 100
MAX_PAGE = 20
MAX_REVIEW_LIMIT = 20


class BaseSchema(_SharedBaseSchema):
    """The base of every /dewu/* schema."""

    @pre_load
    def empty_is_absent(self, data, **kwargs):
        """An optional param sent empty (`page=`, `min_price=`: a form or an
        automation that sends every field) is the absent param, so it takes
        its default. A required param sent empty is still refused."""
        required = {field.data_key or name for name, field in self.fields.items() if field.required}
        return {key: value for key, value in data.items()
                if key in required or not (isinstance(value, str) and not value.strip())}


class ProductRefField(RefField):
    resolver = staticmethod(refs.resolve_product)


class CategoryRefField(RefField):
    resolver = staticmethod(refs.resolve_category)


class DefaultedChoice(ChoiceField):
    def _deserialize(self, value, attr, data, **kwargs):
        value = super()._deserialize(value, attr, data, **kwargs)
        return self.load_default if value is None and isinstance(self.load_default, str) else value


class ColorField(StrippedString):
    def _deserialize(self, value, attr, data, **kwargs):
        value = super()._deserialize(value, attr, data, **kwargs)
        if value is None:
            return None
        for color in refs.COLORS:
            if color.casefold() == value.casefold():
                return color
        raise ValidationError("Must be one of: " + ", ".join(refs.COLORS) + ".")


def _sort():
    return DefaultedChoice(list(refs.SORTS), load_default="recommended",
                           metadata={"description": "recommended, best_selling, newest, price_asc or price_desc"})


def _page():
    return PageField(max_page=MAX_PAGE, metadata={"description": "page number, 1-20 (the site's 1,200-product window)"})


def _limit():
    return LimitField(default=60, max_size=MAX_LIMIT, metadata={"description": "products per page, up to 100"})


def _language():
    return ChoiceField(list(refs.LANGUAGES), load_default=config.DEWU_DEFAULT_LANGUAGE,
                       metadata={"description": "language of titles and labels: en (default) or ko; "
                                                "review text is Korean in both"})


class _ListingSchema(BaseSchema):
    page = _page()
    limit = _limit()
    sort = _sort()
    brand_id = fields.Integer(load_default=None, validate=validate.Range(min=1),
                              metadata={"description": "numeric brand id from the search facets"})
    category_id = fields.Integer(load_default=None, validate=validate.Range(min=1),
                                 metadata={"description": "numeric front-category id from the search facets"})
    gender = ChoiceField(refs.GENDERS, load_default=None,
                         metadata={"description": "unisex, men or women"})
    color = ColorField(load_default=None, metadata={"description": "color named by the search facets"})
    min_price = Price(load_default=None, metadata={"description": "minimum price in KRW"})
    max_price = Price(load_default=None, metadata={"description": "maximum price in KRW"})
    in_stock = Flag(load_default=None, metadata={"description": "true keeps only products with a published price"})
    language = _language()

    @validates_schema
    def _price_order(self, data, **kwargs):
        if data.get("min_price") is not None and data.get("max_price") is not None \
                and data["min_price"] > data["max_price"]:
            raise ValidationError("min_price must not exceed max_price.", "max_price")


class ProductsSearchSchema(_ListingSchema):
    query = QueryField(metadata={"description": "keywords, product name or style code"})


class CategoriesProductsSchema(_ListingSchema):
    category = CategoryRefField(metadata={"description": "numeric category id or poizon.com category link"})


class ProductsDetailsSchema(BaseSchema):
    product = ProductRefField(metadata={"description": "international SPU id or poizon.com product link"})
    language = _language()


class ProductsReviewsSchema(BaseSchema):
    product = ProductRefField(metadata={"description": "international SPU id or poizon.com product link"})
    page = PageField(max_page=1000, metadata={"description": "review page number, from 1"})
    limit = LimitField(default=20, max_size=MAX_REVIEW_LIMIT,
                       metadata={"description": "reviews per page, up to the site's 20"})
    language = _language()
