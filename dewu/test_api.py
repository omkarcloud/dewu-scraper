"""When /dewu/categories/products answers 404: an unknown link or id, never
the site's default list (2026-11-28: unknown paths came back as Sneakers)."""
import copy
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dewu import api, refs  # noqa: E402
from dewu.fetch import DewuNotFound  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def load(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return json.load(handle)


def params(category, **extra):
    return {"category": category, "page": 1, "limit": 60, "sort": "recommended", "brand_id": None,
            "category_id": None, "gender": None, "color": None, "min_price": None, "max_price": None,
            "in_stock": None, "language": "en", **extra}


def test_a_known_link_lists_its_category(monkeypatch):
    monkeypatch.setattr(api, "fetch_category", lambda *args: load("category_sneakers.json"))
    result = api._categories_products(**params(refs.resolve_category("https://www.poizon.com/category/sneakers")))
    assert result["category"]["id"] == 500000091 and len(result["results"]) == 60


def test_an_unknown_link_is_not_found(monkeypatch):
    # the site's answer to a path it does not know: its default list, with no category
    payload = copy.deepcopy(load("category_sneakers.json"))
    for key in ("categoryId", "appBreadcrumbsResp", "linkUrlInfo"):
        payload["data"].pop(key, None)
    monkeypatch.setattr(api, "fetch_category", lambda *args: payload)
    with pytest.raises(DewuNotFound):
        api._categories_products(**params(refs.resolve_category("https://www.poizon.com/category/no-such-thing")))


def test_an_id_lists_its_category(monkeypatch):
    monkeypatch.setattr(api, "fetch_category", lambda *args: load("search_nike.json"))
    result = api._categories_products(**params(refs.resolve_category("500000369")))
    assert result["category"]["id"] == 500000369 and len(result["results"]) == 60


def test_an_unknown_id_is_not_found(monkeypatch):
    monkeypatch.setattr(api, "fetch_category", lambda *args: load("search_past_end.json"))
    with pytest.raises(DewuNotFound):
        api._categories_products(**params(refs.resolve_category("999999999")))


def test_a_filtered_empty_page_of_a_real_category_is_empty(monkeypatch):
    # empty with a filter, products without it: an empty answer, not a 404
    def fake(category, page, limit, sort, filters, language):
        return load("search_past_end.json") if filters else load("search_nike.json")
    monkeypatch.setattr(api, "fetch_category", fake)
    result = api._categories_products(**params(refs.resolve_category("500000369"), color="Cyan"))
    assert result["results"] == [] and result["category"]["id"] == 500000369
