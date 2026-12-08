"""One HTTP call, checked without a socket.

The helper's whole promise is "an error string, never an exception", so each test asserts the
sentence that comes back. ``urlopen`` is stubbed and ``socket.socket`` refuses to open, which
is what proves the suite needs no network.
"""

from __future__ import annotations

import email.message
import io
import socket
import urllib.error
import urllib.request
from typing import Any, Self

import pytest

from pyrefman.core.http import JSON_TYPES, USER_AGENT, Fetched, fetch, fetch_json, fetch_xml

URL = "https://example.test/record"
CSL_JSON = "application/vnd.citationstyles.csl+json"


class FakeResponse:
    """The part of ``http.client.HTTPResponse`` the helper reads."""

    def __init__(
        self,
        body: bytes,
        *,
        status: int = 200,
        content_type: str | None = "application/json",
        reason: str = "OK",
    ) -> None:
        self.body = body
        self.status = status
        self.reason = reason
        self.headers = email.message.Message()
        if content_type is not None:
            self.headers["Content-Type"] = content_type

    def read(self) -> bytes:
        return self.body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exception: object) -> None:
        return None


def install(
    monkeypatch: pytest.MonkeyPatch, answer: BaseException | FakeResponse
) -> list[dict[str, Any]]:
    """Stub ``urlopen`` with one answer and return the calls it received."""
    calls: list[dict[str, Any]] = []

    def urlopen(request: urllib.request.Request, *, timeout: float) -> FakeResponse:
        calls.append({"request": request, "timeout": timeout})
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return calls


@pytest.fixture(autouse=True)
def no_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    """A real connection attempt fails the test instead of leaving the suite."""

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the helper opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)


def test_a_successful_fetch_returns_the_body_status_and_media_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(monkeypatch, FakeResponse(b'{"message": 1}'))

    answer = fetch(URL, accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert answer == Fetched(
        body=b'{"message": 1}',
        status=200,
        media_type="application/json",
        error=None,
        kind="ok",
    )


def test_the_request_carries_the_user_agent_and_the_callers_accept_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = install(monkeypatch, FakeResponse(b"{}"))

    fetch(URL, accept=CSL_JSON, timeout=2.5, media_types=(CSL_JSON,))

    request = calls[0]["request"]
    assert request.full_url == URL
    assert request.get_header("User-agent") == USER_AGENT
    assert request.get_header("Accept") == CSL_JSON
    assert calls[0]["timeout"] == 2.5


@pytest.mark.parametrize(("status", "reason"), [(404, "Not Found"), (500, "Internal Server Error")])
def test_a_non_success_status_becomes_an_error_string(
    monkeypatch: pytest.MonkeyPatch, status: int, reason: str
) -> None:
    install(
        monkeypatch,
        urllib.error.HTTPError(
            URL, status, reason, email.message.Message(), io.BytesIO(b"the source explains")
        ),
    )

    answer = fetch(URL, accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert (answer.status, answer.kind, answer.error) == (
        status,
        "status",
        f"HTTP {status} {reason}",
    )


def test_the_body_of_a_failing_status_stays_with_the_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(
        monkeypatch,
        urllib.error.HTTPError(
            URL,
            400,
            "Bad Request",
            email.message.Message(),
            io.BytesIO(b"<eFetchResult><ERROR>Invalid uid</ERROR></eFetchResult>"),
        ),
    )

    answer = fetch(URL, accept="application/xml", timeout=5.0, media_types=("application/xml",))

    assert answer.body == b"<eFetchResult><ERROR>Invalid uid</ERROR></eFetchResult>"


def test_a_non_success_status_returned_instead_of_raised_becomes_an_error_string(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(
        monkeypatch,
        FakeResponse(b"[]", status=429, reason="Too Many Requests"),
    )

    answer = fetch(URL, accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert (answer.status, answer.kind, answer.error) == (
        429,
        "status",
        "HTTP 429 Too Many Requests",
    )


def test_an_unexpected_media_type_becomes_an_error_string(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, FakeResponse(b"<html>maintenance</html>", content_type="text/html"))

    answer = fetch(URL, accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert (answer.kind, answer.error) == (
        "media-type",
        "answered text/html, not application/json or *+json",
    )
    assert answer.body == b"<html>maintenance</html>"


def test_a_redirect_that_cannot_be_followed_becomes_an_error_string(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(
        monkeypatch,
        urllib.error.HTTPError(URL, 302, "Found", email.message.Message(), io.BytesIO(b"")),
    )

    answer = fetch(URL, accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert (answer.status, answer.kind, answer.error) == (
        302,
        "redirect",
        "could not follow the redirect (HTTP 302)",
    )


def test_a_timeout_becomes_an_error_string(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, TimeoutError("timed out"))

    answer = fetch(URL, accept="application/json", timeout=2.5, media_types=JSON_TYPES)

    assert (answer.kind, answer.error) == ("timeout", "timed out after 2.5 seconds")


def test_an_unreachable_host_becomes_an_error_string(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, urllib.error.URLError("Name or service not known"))

    answer = fetch(URL, accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert (answer.kind, answer.error) == ("network", "Name or service not known")


def test_a_malformed_url_becomes_an_error_string(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = install(monkeypatch, FakeResponse(b"{}"))

    answer = fetch("not a url", accept="application/json", timeout=5.0, media_types=JSON_TYPES)

    assert (answer.kind, answer.error) == ("network", "invalid URL: unknown url type: 'not a url'")
    assert calls == []


def test_an_empty_media_types_tuple_accepts_any_media_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(monkeypatch, FakeResponse(b"\x00\x01", content_type="application/octet-stream"))

    answer = fetch(URL, accept="*/*", timeout=5.0, media_types=())

    assert (answer.error, answer.media_type) == (None, "application/octet-stream")


def test_fetch_json_returns_the_document(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, FakeResponse(b'{"message": {"DOI": "10.1000/x"}}'))

    answer, document = fetch_json(URL, timeout=5.0)

    assert (answer.error, document) == (None, {"message": {"DOI": "10.1000/x"}})


def test_fetch_json_accepts_a_json_suffix_media_type(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, FakeResponse(b'{"DOI": "10.1000/x"}', content_type=CSL_JSON))

    answer, document = fetch_json(URL, accept=CSL_JSON, timeout=5.0)

    assert (answer.error, document) == (None, {"DOI": "10.1000/x"})


def test_fetch_json_reports_a_body_that_is_not_json(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, FakeResponse(b"<html>gone</html>"))

    answer, document = fetch_json(URL, timeout=5.0)

    assert (answer.kind, document) == ("decode", {})
    assert answer.error is not None
    assert answer.error.startswith("not valid JSON: ")


def test_fetch_json_reports_a_document_that_is_not_an_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(monkeypatch, FakeResponse(b'[{"DOI": "10.1000/x"}]'))

    answer, document = fetch_json(URL, timeout=5.0)

    assert (answer.kind, answer.error, document) == ("decode", "not a JSON object", {})


def test_fetch_json_carries_a_status_failure_without_parsing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(
        monkeypatch,
        urllib.error.HTTPError(
            URL, 404, "Not Found", email.message.Message(), io.BytesIO(b'{"error": "unknown"}')
        ),
    )

    answer, document = fetch_json(URL, timeout=5.0)

    assert (answer.status, answer.kind, document) == (404, "status", {})


def test_fetch_xml_returns_the_body_as_text(monkeypatch: pytest.MonkeyPatch) -> None:
    install(
        monkeypatch, FakeResponse(b'<?xml version="1.0"?><dblp></dblp>', content_type="text/xml")
    )

    answer, text = fetch_xml(URL, timeout=5.0)

    assert (answer.error, text) == (None, '<?xml version="1.0"?><dblp></dblp>')


def test_fetch_xml_reports_a_body_that_is_not_utf8(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, FakeResponse(b"<\xff\xfe>", content_type="application/xml"))

    answer, text = fetch_xml(URL, timeout=5.0)

    assert (answer.kind, text) == ("decode", "")
    assert answer.error is not None
    assert answer.error.startswith("not valid UTF-8: ")
