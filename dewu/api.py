"""The /dewu/* endpoint functions called by route_glue."""
from cache import cached_call
from dewu import cache_config as ttl
from dewu import parsers, refs
from dewu.fetch import DewuNotFound, fetch_category, fetch_details, fetch_reviews, fetch_search


def _filters(data):
    filters = []
    for key, value in (("brandIds", data.get("brand_id")), ("frontCategoryIds", data.get("category_id")),
                       ("fitIds", data.get("gender")), ("mainColor", data.get("color"))):
        if value is not None:
            filters.append({"key": key, "values": [str(value)]})
    if data.get("in_stock"):
        filters.append({"key": "filterHavePrice", "values": ["1"]})
    if data.get("min_price") is not None or data.get("max_price") is not None:
        low = data.get("min_price")
        high = data.get("max_price")
        filters.append({"key": "priceRange", "values": [str(int(low or 0)), str(int(high)) if high is not None else ""]})
    return filters


def _sort(data):
    return refs.SORTS[data["sort"]]


def _products_search(**data):
    payload = fetch_search(data["query"], data["page"], data["limit"], _sort(data), _filters(data),
                           data.get("language"))
    return {"query": data["query"], "sort": data["sort"], **parsers.parse_search(payload, data["page"], data["limit"])}


def products_search(**data):
    return cached_call("dewu.search", data, _products_search, ttl.LISTING_CACHE)


def _categories_products(**data):
    category = data["category"]
    if category["id"] and not category["path"]:
        probe = fetch_search("nike", 1, 1, (0, 1), [{"key": "frontCategoryIds", "values": [str(category["id"])]}],
                             data.get("language"))
        probe_data = (probe.get("data") or {})
        if not probe_data.get("spuList") and not probe_data.get("searchTracer") and category["id"] != 500000091:
            raise DewuNotFound(f"category {category['id']} not found")
    payload = fetch_category(category, data["page"], data["limit"], _sort(data), _filters(data),
                             data.get("language"))
    parsed = parsers.parse_category(payload, data["page"], data["limit"])
    if data["page"] == 1 and not parsed["results"] and not parsed["category"]["id"]:
        raise DewuNotFound(f"category {category['id'] or category['slug']} not found")
    return {"sort": data["sort"], **parsed}


def categories_products(**data):
    return cached_call("dewu.category_products", data, _categories_products, ttl.LISTING_CACHE)


def _products_details(product, language=None):
    return parsers.parse_product(fetch_details(product, language))


def products_details(**data):
    return cached_call("dewu.details", data, _products_details, ttl.PRODUCT_CACHE)


def _products_reviews(product, page, limit, language=None):
    parsed = parsers.parse_reviews(fetch_reviews(product, page, limit, language), page, limit)
    return {"product_id": int(product), **parsed}


def products_reviews(**data):
    return cached_call("dewu.reviews", data, _products_reviews, ttl.REVIEWS_CACHE)
