"""Focused transport taxonomy tests for Dewu's HTTP-200 error answers."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dewu import fetch  # noqa: E402


class _Response:
    status_code = 200
    text = "{}"

    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


class _Session:
    def __init__(self, payload):
        self.payload = payload
        self.headers = None

    def post(self, *args, **kwargs):
        self.headers = kwargs.get("headers")
        return _Response(self.payload)


@pytest.fixture(autouse=True)
def _device():
    fetch._local.device = "test-device"
    fetch._local.list_calls = 0


def test_product_not_found_is_final(monkeypatch):
    monkeypatch.setattr(fetch, "_session", lambda: _Session({"code": 20801001, "msg": "No item information found"}))
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    with pytest.raises(fetch.DewuNotFound):
        fetch.fetch_details("999999999999")


def test_bad_page_size_is_not_retried(monkeypatch):
    monkeypatch.setattr(fetch, "_session", lambda: _Session({"code": 10002001, "msg": "pageSize too large"}))
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    with pytest.raises(fetch.DewuBadRequest):
        fetch.fetch_search("nike", 1, 200, (0, 1), [])


def test_captcha_is_retryable(monkeypatch):
    monkeypatch.setattr(fetch, "_session", lambda: _Session({"code": 485, "msg": "captcha"}))
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    with pytest.raises(fetch.DewuBlocked):
        fetch.fetch_search("nike", 1, 60, (0, 1), [])


@pytest.mark.parametrize("code", [10001001, 10002001, 30100009])
def test_a_refused_param_is_not_retried(monkeypatch, code):
    monkeypatch.setattr(fetch, "_session", lambda: _Session({"code": code, "msg": "param is illegal"}))
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    with pytest.raises(fetch.DewuBadRequest):
        fetch.fetch_details("60672682")


@pytest.mark.parametrize("payload", [{"code": 200, "data": None}, {"code": 200, "data": {}},
                                     {"code": 200, "data": {"buyDialogModel": None}}])
def test_details_without_the_product_block_are_retryable(monkeypatch, payload):
    # parsed as it is, the answer would be an all-null product, cached for 30 minutes
    monkeypatch.setattr(fetch, "_session", lambda: _Session(payload))
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    with pytest.raises(fetch.DewuUpstreamError):
        fetch.fetch_details("60672682")


def test_details_with_the_product_block_pass(monkeypatch):
    payload = {"code": 200, "data": {"buyDialogModel": {"detail": {"spuId": 60672682}}}}
    monkeypatch.setattr(fetch, "_session", lambda: _Session(payload))
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    assert fetch.fetch_details("60672682") is payload
    # the lists and the reviews carry no such block and are not asked for one
    assert fetch.fetch_reviews("60672682", 1, 20) is payload


class _Recorder(_Session):
    def __init__(self, payload):
        super().__init__(payload)
        self.url = self.body = None

    def post(self, *args, **kwargs):
        self.url, self.body = args[0], json.loads(kwargs["data"])
        return super().post(*args, **kwargs)


def test_category_by_id_is_the_list_call_and_by_link_the_page_call(monkeypatch):
    # the page call keys a category by its path only: an id sent there answers Sneakers (2026-11-28)
    session = _Recorder({"code": 200, "data": {}})
    monkeypatch.setattr(fetch, "_session", lambda: session)
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    fetch.fetch_category({"id": 500000369, "slug": None, "path": None}, 1, 60, (0, 1), [])
    assert session.url == fetch.SEARCH_API
    assert session.body["scene"] == 2 and session.body["frontCategoryIds"] == [500000369] and "url" not in session.body
    fetch.fetch_category({"id": None, "slug": "basketball", "path": "/category/basketball"}, 1, 60, (0, 1), [])
    assert session.url == fetch.CATEGORY_API
    assert session.body["url"] == "/category/basketball" and session.body["frontCategoryIds"] == []


def test_language_header_per_call(monkeypatch):
    session = _Session({"code": 200, "data": {"buyDialogModel": {"detail": {"spuId": 60672682}}}})
    monkeypatch.setattr(fetch, "_session", lambda: session)
    monkeypatch.setattr(fetch, "_retrying", lambda fn: fn())
    fetch.fetch_details("60672682")
    assert session.headers["language"] == "en" and session.headers["deviceid"] == "test-device"
    fetch.fetch_details("60672682", "ko")
    assert session.headers["language"] == "ko"
    fetch.fetch_reviews("60672682", 1, 20, "ko")
    assert session.headers["language"] == "ko"
    fetch.fetch_search("nike", 1, 60, (0, 1), [], "en")
    assert session.headers["language"] == "en" and "language" not in fetch.SEARCH_HEADERS
