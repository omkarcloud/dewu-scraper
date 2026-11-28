"""Reference resolvers, link builders and public choice tables for /dewu/*.

The production surface is Poizon's signed-out Korean storefront. Product
ids are the international SPU ids at the end of /product/...-<id> links;
category ids are the numeric frontCategoryIds returned by the site.
"""
import re
from urllib.parse import quote, urlparse

SITE = "https://www.poizon.com"
HOSTS = ("poizon.com", "dewu.com")
PRODUCT_ID_RE = re.compile(r"^[0-9]{1,20}$")
CATEGORY_ID_RE = re.compile(r"^[0-9]{1,12}$")

PRODUCT_HELP = "Must be an international Poizon SPU id or a poizon.com /product/...-<id> link."
CATEGORY_HELP = "Must be a numeric Poizon category id or a poizon.com /category/<slug> link."

SORTS = {
    "recommended": (0, 1),
    "best_selling": (1, 1),
    "newest": (3, 1),
    "price_asc": (4, 0),
    "price_desc": (4, 1),
}
GENDERS = {"unisex": "1", "men": "2", "women": "3"}
LANGUAGES = ("en", "ko")   # the store's `language` header: titles and labels in English or Korean (both 200, 2026-11-28)
COLORS = ("Beige", "Black", "Blue", "Brown", "Cyan", "Gold", "Gray", "Green",
          "Orange", "Pink", "Purple", "Red", "Silver", "White", "Yellow")


def _path(value):
    if value.startswith("/") and not value.startswith("//"):
        return value.split("?", 1)[0].split("#", 1)[0]
    if not value.startswith(("http://", "https://", "//")) and not any(
            value.lower().startswith(host + "/") or value.lower().startswith("www." + host + "/")
            for host in HOSTS):
        return None
    url = value if value.startswith(("http://", "https://")) else "https:" + value if value.startswith("//") else "https://" + value
    host = (urlparse(url).hostname or "").lower()
    if not any(host == h or host.endswith("." + h) for h in HOSTS):
        raise ValueError("Must be a poizon.com or dewu.com link.")
    return urlparse(url).path


def resolve_product(value):
    """International SPU id or product link -> the numeric SPU id."""
    value = (value or "").strip()
    path = _path(value)
    if path is not None:
        match = re.search(r"/product/(?:[^/]*-)?([0-9]{1,20})/?$", path)
        if match:
            return match.group(1)
        raise ValueError(PRODUCT_HELP)
    if PRODUCT_ID_RE.match(value):
        return value
    raise ValueError(PRODUCT_HELP)


def resolve_category(value):
    """Numeric category id or category link -> {id, slug, path}."""
    value = (value or "").strip()
    path = _path(value)
    if path is not None:
        match = re.search(r"/category/([^/]+)/?$", path)
        if not match or not match.group(1):
            raise ValueError(CATEGORY_HELP)
        slug = match.group(1)
        if slug.isdigit() and CATEGORY_ID_RE.match(slug):     # /category/500000091: the id, listed as one
            return {"id": int(slug), "slug": None, "path": None}
        return {"id": None, "slug": slug, "path": "/category/" + slug}
    if CATEGORY_ID_RE.match(value):
        return {"id": int(value), "slug": None, "path": None}
    raise ValueError(CATEGORY_HELP)


def absolute_link(href):
    """A site-relative path or absolute asset URL -> an absolute link."""
    if not isinstance(href, str) or not href.strip():
        return None
    href = href.strip()
    if href.startswith("//"):
        return "https:" + href
    if href.startswith(("http://", "https://")):
        return href
    return SITE + quote("/" + href.lstrip("/"), safe="/:?&=%#+,;@()!*'~$-._")


def product_link(product):
    return absolute_link(product.get("url")) if isinstance(product, dict) else None
