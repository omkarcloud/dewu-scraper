"""Offline parser tests against the raw Korean Poizon fixtures (2026-11-27)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dewu import fetch, parsers  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def load(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return json.load(handle)


def test_search_page_and_product_rows():
    result = parsers.parse_search(load("search_nike.json"), 1, 60)
    assert result["pagination"] == {"page": 1, "items_per_page": 60, "total_pages": 20, "total_count": 1200}
    assert result["aggregate_total"] == 1500 and len(result["results"]) == 60
    row = result["results"][0]
    assert row["id"] == 59035926 and row["article_number"] == "AQ1774-102"
    assert row["name"] == "Nike EBERNON Synthetic Leather Low top Skateboard Shoes Men's Black White"
    assert row["link"] == "https://www.poizon.com/product/nike-ebernon-low-prm-white-black-wolf-grey-59035926"
    assert row["brand"] == {"id": 144, "name": "Nike"}
    assert row["category"]["level_2_name"] == "Trendy Sneakers & Casual Shoes"
    assert row["price"] == {"amount": 59400, "currency": "KRW"}
    assert row["sales_count"] == 286000 and row["release_date"] == "2021-05-01"
    assert "acm" not in row and "skuId" not in row
    assert any(facet["key"] == "fitIds" for facet in result["facets"])


def test_facets_are_listed_once():
    # the site sends facetPanel and then facetList, a subset of it
    for result in (parsers.parse_search(load("search_nike.json"), 1, 60),
                   parsers.parse_category(load("category_sneakers.json"), 1, 60)):
        markers = [(facet["key"], facet["module"]) for facet in result["facets"]]
        assert len(markers) == len(set(markers))
    search = parsers.parse_search(load("search_nike.json"), 1, 60)
    assert [facet["module"] for facet in search["facets"]] == [
        "filter_have_price", "size", "fit_type", "category", "series", "main_color", "price_range", "brand"]


def test_search_second_page_has_other_products():
    first = parsers.parse_search(load("search_nike.json"), 1, 60)
    second = parsers.parse_search(load("search_page_2.json"), 2, 60)
    assert second["pagination"]["page"] == 2 and len(second["results"]) == 60
    assert {row["id"] for row in first["results"]}.isdisjoint(row["id"] for row in second["results"])


def test_search_past_end_is_empty():
    result = parsers.parse_search(load("search_past_end.json"), 21, 60)
    assert result["results"] == []
    assert result["pagination"] == {"page": 21, "items_per_page": 60, "total_pages": 20, "total_count": 1200}


def test_price_filter_and_sort_values():
    filtered = parsers.parse_search(load("search_price_filter.json"), 1, 60)
    prices = [row["price"]["amount"] for row in filtered["results"]]
    assert all(100000 <= price <= 200000 for price in prices)
    ascending = parsers.parse_search(load("search_price_asc.json"), 1, 60)
    prices = [row["price"]["amount"] for row in ascending["results"]]
    assert prices == sorted(prices) and prices[0] == 15170


def test_style_code_search():
    result = parsers.parse_search(load("search_style_code.json"), 1, 60)
    assert result["pagination"]["total_count"] == 12 and result["results"][0]["id"] == 60672682


def test_category_page_and_past_end():
    result = parsers.parse_category(load("category_sneakers.json"), 1, 60)
    assert result["category"]["id"] == 500000091 and result["category"]["name"] == "Sneakers"
    assert result["category"]["link"] == "https://www.poizon.com/category/sneakers"
    assert len(result["results"]) == 60 and result["pagination"]["total_pages"] == 20
    assert any(facet["key"] == "brandIds" for facet in result["facets"])
    past = parsers.parse_category(load("category_past_end.json"), 21, 60)
    assert past["results"] == [] and past["pagination"]["total_count"] == 1200


def test_product_shoes_full_details():
    product = parsers.parse_product(load("product_shoes.json"))
    assert product["id"] == 60672682 and product["source_id"] == 1237506 and product["global_id"] == 10001237506
    assert product["article_number"] == "CW2288-111" and product["brand"]["name"] == "Nike"
    assert product["price"] == {"amount": 108900, "currency": "KRW"}
    assert product["release_date"] == "2021-02-15" and product["release_month"] == "2021.02"
    assert product["gender"] == "unisex" and product["age_range"] == "adult" and product["size_system"] == "KR"
    assert len(product["images"]) == 6 and len(product["variants"]) == 25
    assert product["default_variant_id"] == 879447851
    variant = product["variants"][0]
    assert variant["id"] == 879447846 and variant["price"]["amount"] == 166830
    assert variant["properties"][0]["name"] == "Color" and variant["properties"][0]["value"] == "White"
    assert variant["delivery_options"][0]["min_days"] == 9 and variant["delivery_options"][0]["max_days"] == 12
    assert "saleInventoryNo" not in json.dumps(variant)
    assert product["reviews"]["average_rating"] == 5.0 and product["reviews"]["count"] == 22
    assert product["reviews"]["size_feedback"] == [] and len(product["reviews"]["featured_reviews"]) == 2
    assert len(product["reviews"]["community_posts"]) == 6
    assert "userId" not in json.dumps(product["reviews"])
    assert product["media"]["has_3d"] is True and product["media"]["has_ar"] is True
    assert product["media"]["model_3d"]["link"].startswith("https://3d-media.poizon.com/")
    assert product["favorite_count"] == 4200000 and product["authentication"]["steps"] == 5
    assert product["delivery"]["easy_return"] == "7-Day Returns"
    assert "<span" not in product["delivery"]["estimate"]


def test_category_by_id_has_the_keys_of_a_category_page():
    # the list call (scene 2) answers in the search shape and names no category
    result = parsers.parse_category_by_id(load("search_nike.json"), 500000369, 1, 60)
    assert result["category"] == {"id": 500000369, "name": None, "link": None, "title": None, "description": None}
    assert len(result["results"]) == 60 and result["pagination"]["total_pages"] == 20
    assert set(result) == set(parsers.parse_category(load("category_sneakers.json"), 1, 60))
    markers = [(facet["key"], facet["module"]) for facet in result["facets"]]
    assert len(markers) == len(set(markers))


def test_size_guide_images_are_read_from_their_groups():
    # the site sends groups of images, each with a title (65693982, 2026-11-28); the links were null before
    payload = load("product_shoes.json")
    payload["data"]["sizeImageList"] = [{"title": "DIMENSIONS & CAPACITY", "images": [
        {"url": "https://cdn.poizon.com/algo/commodity-image-synthesis/81b1d3ac_cm.png", "width": 938, "height": 533}]}]
    assert parsers.parse_product(payload)["size_guide_images"] == [{
        "link": "https://cdn.poizon.com/algo/commodity-image-synthesis/81b1d3ac_cm.png", "width": 938, "height": 533,
        "color_style": None, "is_model_wear": None}]


def test_no_date_placeholder_is_null():
    # 628264730 and 8300069701390891 answer -28800000 / "1970.01.01": 1970-01-01 in China time, no release date
    payload = load("product_shoes.json")
    detail = payload["data"]["buyDialogModel"]["detail"]
    detail["sellDateTimestamp"], detail["sellDate"] = -28800000, "1970.01.01"
    product = parsers.parse_product(payload)
    assert product["release_date"] is None and product["release_month"] is None


def test_product_jewelry_sparse_media_and_rating():
    product = parsers.parse_product(load("product_jewelry.json"))
    assert product["id"] == 60900979 and product["brand"]["name"] == "Swarovski"
    assert product["article_number"] == "5204134"       # no 3D / AR model: the ARTICLE_NUMBER base property
    assert len(product["variants"]) == 7 and len(product["attributes"]) >= 7
    assert product["reviews"]["average_rating"] is None and product["reviews"]["count"] == 58
    assert product["media"]["has_3d"] is False and product["media"]["model_3d"] is None
    assert product["media"]["has_ar"] is False and product["media"]["model_ar"] is None


def test_reviews_pages_and_empty_answer():
    first = parsers.parse_reviews(load("reviews_page_1.json"), 1, 20)
    assert first["pagination"] == {"page": 1, "items_per_page": 20, "total_pages": 2, "total_count": 22}
    assert first["summary"]["average_rating"] == 5.0 and len(first["reviews"]) == 20
    review = first["reviews"][0]
    assert review["id"] == "233755_3" and review["rating"] == 5.0 and review["published_at"] == "2025-08-12"
    assert review["author"]["name"] == "X***e" and "userId" not in review["author"]
    assert review["attributes"][0]["value"] == "KR 270" and review["is_translated"] is True
    second = parsers.parse_reviews(load("reviews_page_2.json"), 2, 20)
    assert len(second["reviews"]) == 2 and second["pagination"]["total_pages"] == 2
    empty = parsers.parse_reviews(load("reviews_empty.json"), 1, 20)
    assert empty["reviews"] == [] and empty["pagination"]["total_count"] == 0


def test_parsers_tolerate_partial_payloads():
    assert parsers.parse_product_row({})["id"] is None
    assert parsers.parse_search({}, 1, 20)["results"] == []
    assert parsers.parse_category({}, 1, 20)["category"]["id"] is None
    assert parsers.parse_product({})["variants"] == []
    assert parsers.parse_reviews({}, 1, 20)["reviews"] == []


def test_signature_matches_browser_and_changes_with_body():
    body = {"scene": 1, "keywords": "nike", "recSpuIds": [],
            "communitySearchId": "38e8b35d1fb6b1a93a1318561884cd4c",
            "searchSessionId": "2020d391e3fbb2864a6681f53535a0f2", "pageNum": 1, "pageSize": 60,
            "sortType": 0, "url": "/search", "os": "macos", "brand": "unknown",
            "screen_width": 1366, "screen_height": 900, "model": "Macintosh", "sortMode": 1}
    assert fetch.sign(body) == "80605f73786866144f6b9d48de19ff2d"
    assert fetch.sign(body) != fetch.sign({**body, "pageNum": 2})
    assert fetch.sign({"flag": True, "rows": [2, 1], "obj": {"x": "y"}}) == fetch.sign(
        {"obj": {"x": "y"}, "rows": [1, 2], "flag": True})


def test_product_link_does_not_need_the_category_link():
    payload = load("product_shoes.json")
    assert parsers.parse_product(payload)["link"] == "https://www.poizon.com/product/60672682"
    del payload["data"]["buyDialogModel"]["detail"]["frontCategoryUrl"]
    product = parsers.parse_product(payload)
    assert product["link"] == "https://www.poizon.com/product/60672682" and product["category"]["link"] is None
