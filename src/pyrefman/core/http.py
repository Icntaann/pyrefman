"""One HTTP request, shared by the resolver plugins.

Seven resolver packages in seven distributions used to build the same request by hand: a
User-Agent, an Accept header, a timeout, and the same handful of ways for it to fail. The
core is where they already agree on everything else, so the one transport lives here and
each resolver keeps only its field mapping and its wording.

What the network does — a status that is not a success, a media type the caller cannot parse,
a redirect ``urllib`` will not follow, a timeout, an unreachable host — comes back as an
error sentence, never as an exception. A resolver turns that sentence into its own message,
so nothing below the API layer raises for the network.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from typing import Any

#: The User-Agent every request carries. The sources that ask for contact details accept a
#: project URL, and the version is left out so this string cannot drift from the package.
USER_AGENT = "pyrefman (+https://github.com/Icntaann/pyrefman)"

#: The media types :func:`fetch_json` accepts: JSON itself and the ``+json`` vendor types,
#: which is what doi.org answers with for CSL.
JSON_TYPES = ("application/json", "*+json")

#: The media types :func:`fetch_xml` accepts.
XML_TYPES = ("application/xml", "text/xml")


@dataclass(frozen=True)
class Fetched:
    """What one request answered, as a value the caller inspects instead of a raised error.

    Attributes
    ----------
    body : bytes
        The response body, also for a status the caller will treat as a failure: a source
        puts its explanation there, and PubMed shows it as it is.
    status : int
        The HTTP status, or ``0`` when the request produced no response at all.
    media_type : str
        The response's media type, lowercased and without parameters, or ``""`` when there
        was no response.
    error : str | None
        The failure as a sentence a resolver can embed in its own message, or ``None`` when
        the request succeeded.
    kind : str
        Which part of the contract failed: ``"ok"``, ``"status"``, ``"media-type"``,
        ``"redirect"``, ``"timeout"``, ``"network"`` or ``"decode"``. A resolver that words
        a timeout differently from an unreachable host branches on this.
    """

    body: bytes = b""
    status: int = 0
    media_type: str = ""
    error: str | None = None
    kind: str = "ok"


def fetch(
    url: str,
    *,
    accept: str,
    timeout: float,
    media_types: tuple[str, ...],
    user_agent: str = USER_AGENT,
) -> Fetched:
    """Request one URL and report what came back.

    Parameters
    ----------
    url : str
        The absolute URL to request.
    accept : str
        The value of the ``Accept`` header, so a source is asked only for an answer the
        caller can parse.
    timeout : float
        How many seconds to wait for the response.
    media_types : tuple[str, ...]
        The media types the caller can handle. A ``"*+suffix"`` entry matches every media
        type with that suffix; an empty tuple accepts anything.
    user_agent : str
        The value of the ``User-Agent`` header, defaulting to :data:`USER_AGENT`. A resolver
        names its own package so a source can tell the callers apart.

    Returns
    -------
    Fetched
        The body, the status and the media type, plus an error sentence and the failure kind
        when the request produced no usable answer. Nothing the network does raises.
    """
    try:
        request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": accept})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            status = response.status
            media_type = response.headers.get_content_type()
            reason = response.reason or ""
    except urllib.error.HTTPError as failure:
        return _http_error(failure)
    except TimeoutError:
        return _timed_out(timeout)
    except urllib.error.URLError as failure:
        return _unreachable(failure.reason)
    except ValueError as failure:
        return Fetched(kind="network", error=f"invalid URL: {failure}")
    except (OSError, http.client.HTTPException) as failure:
        return _unreachable(failure)

    return _checked(body, status, media_type, reason, media_types)


def fetch_json(
    url: str,
    *,
    accept: str = "application/json",
    timeout: float,
    media_types: tuple[str, ...] = JSON_TYPES,
    user_agent: str = USER_AGENT,
) -> tuple[Fetched, dict[str, Any]]:
    """Request a URL and read the JSON object out of the answer.

    Parameters
    ----------
    url : str
        The absolute URL to request.
    accept : str
        The value of the ``Accept`` header. It defaults to plain JSON; a source that answers
        a vendor type is asked for that type instead.
    timeout : float
        How many seconds to wait for the response.
    media_types : tuple[str, ...]
        The media types the caller can parse. :data:`JSON_TYPES`, the default, accepts JSON
        and every ``+json`` type.
    user_agent : str
        The value of the ``User-Agent`` header, passed to :func:`fetch`.

    Returns
    -------
    answer : Fetched
        The request as :func:`fetch` reports it, with ``kind="decode"`` when the body did not
        parse into an object.
    document : dict[str, Any]
        The JSON object, or an empty mapping when ``answer.error`` is set.
    """
    answer = fetch(
        url, accept=accept, timeout=timeout, media_types=media_types, user_agent=user_agent
    )
    if answer.error is not None:
        return answer, {}
    try:
        document = json.loads(answer.body)
    except ValueError as failure:  # also a body that is not valid UTF-8 or UTF-16
        return replace(answer, error=f"not valid JSON: {failure}", kind="decode"), {}
    if not isinstance(document, dict):
        return replace(answer, error="not a JSON object", kind="decode"), {}
    return answer, document


def fetch_xml(
    url: str,
    *,
    accept: str = "application/xml",
    timeout: float,
    media_types: tuple[str, ...] = XML_TYPES,
    user_agent: str = USER_AGENT,
) -> tuple[Fetched, str]:
    """Request a URL and read the XML answer as text.

    The body is decoded as UTF-8, which is what the sources that answer XML send. A caller
    whose document declares another encoding requests it with :func:`fetch` and parses the
    bytes, so no guess is made here.

    Parameters
    ----------
    url : str
        The absolute URL to request.
    accept : str
        The value of the ``Accept`` header; XML and ``text/xml`` are both accepted by
        default.
    timeout : float
        How many seconds to wait for the response.
    media_types : tuple[str, ...]
        The media types the caller can parse. :data:`XML_TYPES` is the default.
    user_agent : str
        The value of the ``User-Agent`` header, passed to :func:`fetch`.

    Returns
    -------
    answer : Fetched
        The request as :func:`fetch` reports it, with ``kind="decode"`` when the body is not
        valid UTF-8.
    text : str
        The decoded body, or ``""`` when ``answer.error`` is set.
    """
    answer = fetch(
        url, accept=accept, timeout=timeout, media_types=media_types, user_agent=user_agent
    )
    if answer.error is not None:
        return answer, ""
    try:
        return answer, answer.body.decode("utf-8")
    except UnicodeDecodeError as failure:
        return replace(answer, error=f"not valid UTF-8: {failure}", kind="decode"), ""


def _checked(
    body: bytes,
    status: int,
    media_type: str,
    reason: str,
    media_types: tuple[str, ...],
) -> Fetched:
    """Judge a response that arrived without an exception."""
    if not 200 <= status < 300:
        return Fetched(
            body=body,
            status=status,
            media_type=media_type,
            error=_status_text(status, reason),
            kind="status",
        )
    if not _accepted(media_type, media_types):
        return Fetched(
            body=body,
            status=status,
            media_type=media_type,
            error=f"answered {media_type or 'no media type'}, not {' or '.join(media_types)}",
            kind="media-type",
        )
    return Fetched(body=body, status=status, media_type=media_type)


def _accepted(media_type: str, media_types: tuple[str, ...]) -> bool:
    """Say whether the response media type is one the caller named."""
    if not media_types:
        return True
    return any(
        media_type.endswith(allowed[1:]) if allowed.startswith("*+") else media_type == allowed
        for allowed in media_types
    )


def _http_error(failure: urllib.error.HTTPError) -> Fetched:
    """Turn the status ``urlopen`` raises for into an answer.

    A 3xx reaching this point is a redirect ``urllib`` could not follow — no usable
    ``Location``, a loop, or too many hops — because it follows the ones it can.
    """
    status = failure.code
    headers = getattr(failure, "headers", None)
    media_type = headers.get_content_type() if headers is not None else ""
    if 300 <= status < 400:
        error = f"could not follow the redirect (HTTP {status})"
        kind = "redirect"
    else:
        error = _status_text(status, failure.reason)
        kind = "status"
    return Fetched(
        body=_error_body(failure),
        status=status,
        media_type=media_type,
        error=error,
        kind=kind,
    )


def _error_body(failure: urllib.error.HTTPError) -> bytes:
    """Read the body of a failed status, which is where a source explains itself."""
    try:
        return failure.read()
    except Exception:  # noqa: BLE001 - the status is reported even when its body is not
        return b""


def _status_text(status: int, reason: object) -> str:
    """Name a status the way a caller would read it aloud."""
    text = str(reason or "").strip()
    return f"HTTP {status} {text}".rstrip()


def _timed_out(timeout: float) -> Fetched:
    """Name the timeout without repeating the ``timed out`` a resolver may write."""
    return Fetched(kind="timeout", error=f"timed out after {timeout:g} seconds")


def _unreachable(reason: object) -> Fetched:
    """Name a network failure by its own reason, as the resolver's ``unreachable`` needs."""
    text = str(reason)
    return Fetched(kind="network", error=text or "the request failed")
