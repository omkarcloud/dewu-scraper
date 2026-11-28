"""Dewu/Poizon transport: signed JSON POSTs with plain curl_cffi.

The Korean storefront's own web API needs no login, cookie or browser. The
request signature is the MD5 construction in its saved page script: sorted
parameters, JavaScript-like scalar/list/object serialization, then the
public script salt. One chrome-impersonated session per request thread uses
config.DEWU_EXIT (direct passed every surface in the 2026-11-27 pod probe;
datacenter:isp is the default because the same upstream's list call was
measured captcha-limited per address on 2026-11-26). A session keeps one
device id and is replaced after 50 list calls or any retryable failure.
The `language` header (en, ko) is set per call: titles and labels follow
it, review text is Korean in both.
"""
import hashlib
import json
import threading
import uuid

import config
import egress
from scraper_errors import BadRequest, Blocked, NotFound, UpstreamError
from scraper_utils import retry, sessions

IMPERSONATE = "chrome"
API_TIMEOUT = 35
SALT = "048a9c4943398714b356a696503d2d36"
SEARCH_API = "https://kr.poizon.com/api/v1/h5/bigger/intl/spu-search/h5/spu/list"
CATEGORY_API = "https://kr.poizon.com/api/v1/h5/bigger/intl/spu-search/h5/v2/spu/list"
DETAILS_API = "https://kr.poizon.com/api/v1/h5/goods-detail/intl/commodity/v2/get-index-spu-detail"
REVIEWS_API = "https://kr.poizon.com/api/v1/h5/oversea/intl/reviews/queryAllReviewsFeeds"

# The browser's own request, minus cookies and headers curl_cffi owns;
# `language` and `deviceid` are added per call (_post).
SEARCH_HEADERS = {
    "accept": "application/json, text/plain, */*",
    "content-type": "application/json",
    "currencycode": "KRW",
    "devicetype": "pc",
    "duappid": "poizon",
    "origin": "https://kr.poizon.com",
    "platform": "pc",
    "referer": "https://kr.poizon.com/",
    "region": "KR",
    "timezone": "GMT+09:00",
}
REVIEWS_HEADERS = {**SEARCH_HEADERS, "origin": "https://kr.poizon.com", "referer": "https://kr.poizon.com/"}

# "param is illegal", a field message ("pageSize must be less than or equal to 100"), "param is illegal":
# the codes the same upstream answers a refused parameter with (poizon/fetch.py, 2026-11-26)
BAD_PARAM_CODES = {10001001, 10002001, 30100009}


class DewuUpstreamError(UpstreamError):
    """Transport failure, 5xx or an unexpected payload — retryable."""


class DewuBlocked(DewuUpstreamError, Blocked):
    """401 / 403 / 429 or a non-JSON challenge — retryable."""


class DewuBadRequest(BadRequest):
    """The site rejected the request parameters — never retried."""


class DewuNotFound(NotFound):
    """The product does not exist in the international catalog."""


_local = threading.local()


def _new_session():
    _local.device = str(uuid.uuid4())
    _local.list_calls = 0
    return egress.exit_session(config.DEWU_EXIT, impersonate=IMPERSONATE)


def _session():
    return sessions.thread_session(_local, _new_session)


def _drop_session():
    sessions.drop(_local)


def _retrying(fn):
    return retry.run(fn, config, DewuUpstreamError, lambda e: _drop_session())


def _js(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _stringify(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def sign(params):
    """The page script's deterministic signature for one JSON body."""
    text = ""
    for key in sorted(params):
        value = params[key]
        if value is None:
            continue
        if isinstance(value, list):
            if not value:
                text += key
                continue
            parts = [_stringify(v) if isinstance(v, (dict, list)) else _js(v) for v in value]
            if not any(isinstance(v, (dict, list)) for v in value):
                parts = sorted(parts)
            text += key + ",".join(parts)
        elif isinstance(value, dict):
            text += key + _stringify(value)
        else:
            text += key + _js(value)
    return hashlib.md5((text + SALT).encode("utf-8")).hexdigest()


def _post(url, body, label, language=None, headers=SEARCH_HEADERS, listing=False, has=None):
    """One signed call -> its payload, titles and labels in `language`
    (None = config.DEWU_DEFAULT_LANGUAGE). With `has`, an answer whose
    `data` lacks that object is an upstream error and is tried again like one."""
    def once():
        sess = _session()
        if listing and _local.list_calls >= config.DEWU_LIST_CALLS_PER_SESSION:
            _drop_session()
            sess = _session()
        if listing:
            _local.list_calls += 1
        headers_with_device = {**headers, "language": language or config.DEWU_DEFAULT_LANGUAGE,
                               "deviceid": _local.device}
        try:
            resp = sess.post(url, params={"sign": sign(body)}, data=_stringify(body).encode("utf-8"),
                             headers=headers_with_device, timeout=API_TIMEOUT)
        except Exception as e:
            raise DewuUpstreamError(f"request failed for {label}: {type(e).__name__}: {e}")
        if resp.status_code in (401, 403, 429, 485):
            raise DewuBlocked(f"HTTP {resp.status_code} for {label}")
        if resp.status_code == 400:
            raise DewuBadRequest(f"the site rejected {label}: {resp.text[:160]}")
        if resp.status_code != 200:
            raise DewuUpstreamError(f"HTTP {resp.status_code} for {label}")
        try:
            payload = resp.json()
        except Exception:
            raise DewuBlocked(f"non-JSON answer for {label}: {resp.text[:120]!r}")
        if not isinstance(payload, dict):
            raise DewuUpstreamError(f"unexpected payload for {label}")
        code = payload.get("code")
        if code == 20801001:
            raise DewuNotFound(f"product not found: {label}")
        if code in (401, 403, 485, 7999):
            raise DewuBlocked(f"upstream code {code} for {label}: {payload.get('msg')}")
        if code in BAD_PARAM_CODES:
            raise DewuBadRequest(f"the site rejected {label}: {payload.get('msg')}")
        if code != 200:
            raise DewuUpstreamError(f"upstream code {code} for {label}: {payload.get('msg')}")
        data = payload.get("data")
        if has and not (isinstance(data, dict) and isinstance(data.get(has), dict)):
            raise DewuUpstreamError(f"{label} answered no {has}")
        return payload
    return _retrying(once)


def _listing_body(page, limit, sort, filters):
    sort_type, sort_mode = sort
    return {
        "scene": 1,
        "recSpuIds": [],
        "communitySearchId": uuid.uuid4().hex,
        "searchSessionId": uuid.uuid4().hex,
        "pageNum": page,
        "pageSize": limit,
        "sortType": sort_type,
        "sortMode": sort_mode,
        "filterFacets": filters or [],
        "os": "macos",
        "brand": "unknown",
        "screen_width": 1366,
        "screen_height": 900,
        "model": "Macintosh",
    }


def fetch_search(query, page, limit, sort, filters, language=None):
    body = {**_listing_body(page, limit, sort, filters), "keywords": query, "url": "/search"}
    return _post(SEARCH_API, body, f"search {query!r}", language, listing=True)


def fetch_category(category, page, limit, sort, filters, language=None):
    """One page of a category. By id: the list call with the category as its
    filter (scene 2), as the site's category tabs send it. By link: the call
    of the category's own page (the v2 list), which also names the category.
    The v2 list keys a category by its page path only: an id sent there, or a
    path it does not know, answers its default list (Sneakers) with no
    category (2026-11-28: 500000369 Basketball came back as Sneakers)."""
    body = _listing_body(page, limit, sort, filters)
    if category["id"]:
        body.update({"scene": 2, "frontCategoryIds": [category["id"]]})
        return _post(SEARCH_API, body, f"category {category['id']}", language, listing=True)
    body.update({"frontCategoryIds": [], "url": category["path"]})
    return _post(CATEGORY_API, body, f"category {category['slug']}", language, listing=True)


def fetch_details(product, language=None):
    # a code-200 answer without the product block would be parsed (and cached) as an empty product
    return _post(DETAILS_API, {"spuId": int(product)}, f"details {product}", language, has="buyDialogModel")


def fetch_reviews(product, page, limit, language=None):
    body = {"intlSpuId": int(product), "pageNum": page, "pageSize": limit}
    return _post(REVIEWS_API, body, f"reviews {product}", language, headers=REVIEWS_HEADERS)
