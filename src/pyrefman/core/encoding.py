"""Decoding a file in whatever encoding wrote it.

Selection matches signatures against the decoded head, so an old UTF-16 export and a modern
UTF-8 file must decode to the same characters. The same policy decodes a whole file for an
importer: one decoder owns the guess, and parsing stays with the plugin.
"""

from __future__ import annotations

import codecs
from pathlib import Path

_UTF8_MARK = codecs.BOM_UTF8
_UTF16_LE_MARK = codecs.BOM_UTF16_LE
_UTF16_BE_MARK = codecs.BOM_UTF16_BE

#: How many leading bytes make a head. Never the whole file: a signature lives at the start.
HEAD_BYTES = 8192

#: How many leading bytes the NULL-byte parity check looks at.
_PARITY_SAMPLE = 4096


def decode_head(data: bytes) -> str:
    """Decode the first bytes of a file, guessing the encoding from the bytes.

    A byte-order mark decides UTF-8 or UTF-16 (LE/BE) first and is not part of the text. A
    NULL-byte parity pattern recognises UTF-16 without a mark — an ASCII character in UTF-16
    leaves a NULL in every other byte. UTF-8 is tried next, and Windows-1252 with replacement
    is the fallback, so arbitrary bytes always produce a string.

    Parameters
    ----------
    data : bytes
        The head of a file, as read from disk. It may end inside a multi-byte character.

    Returns
    -------
    str
        The decoded text, with a leading byte-order mark removed. Invalid or truncated
        bytes become ``\ufffd``; this function never raises.
    """
    if data.startswith(_UTF8_MARK):
        return data[len(_UTF8_MARK) :].decode("utf-8", errors="replace")
    if data.startswith(_UTF16_LE_MARK):
        return data[len(_UTF16_LE_MARK) :].decode("utf-16-le", errors="replace")
    if data.startswith(_UTF16_BE_MARK):
        return data[len(_UTF16_BE_MARK) :].decode("utf-16-be", errors="replace")

    order = _utf16_order(data)
    if order is not None:
        return data.decode(order, errors="replace")

    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def read_head(path: Path) -> str:
    """Read and decode at most :data:`HEAD_BYTES` from the start of a file.

    Parameters
    ----------
    path : pathlib.Path
        The file to read. It is opened in binary mode and only its first
        :data:`HEAD_BYTES` are consumed.

    Returns
    -------
    str
        The decoded head. An empty file yields an empty string; arbitrary bytes never
        raise — see :func:`decode_head`.
    """
    with Path(path).open("rb") as handle:
        return decode_head(handle.read(HEAD_BYTES))


def read_text(path: Path) -> str:
    """Read a whole file and decode it with the same tolerance as :func:`read_head`.

    A byte-order mark selects UTF-8 or UTF-16 and is not part of the text; NULL-byte parity
    recognises UTF-16 without a mark; UTF-8 is tried next and Windows-1252 with replacement
    is the fallback. An importer reads a file people already own through this function
    instead of carrying its own guess, so every format treats those files alike.

    Parameters
    ----------
    path : pathlib.Path
        The file to read. It is opened in binary mode and read to the end.

    Returns
    -------
    str
        The decoded file, with a leading byte-order mark removed. Invalid or truncated
        bytes become ``\ufffd``; this function never raises for the bytes it reads.
    """
    return decode_head(Path(path).read_bytes())


def _utf16_order(data: bytes) -> str | None:
    """Guess whether unmarked UTF-16 is little- or big-endian from NULL-byte parity.

    Parameters
    ----------
    data : bytes
        The bytes to inspect. Only the first :data:`_PARITY_SAMPLE` are considered.

    Returns
    -------
    str or None
        ``"utf-16-le"`` or ``"utf-16-be"`` when one parity is mostly NULL and the other
        mostly is not; ``None`` when the bytes do not look like unmarked UTF-16.
    """
    sample = data[:_PARITY_SAMPLE]
    if len(sample) < 2:
        return None
    even = sample[0::2]
    odd = sample[1::2]
    even_share = even.count(0) / len(even)
    odd_share = odd.count(0) / len(odd)
    if odd_share >= 0.6 and odd_share > 2 * even_share:
        return "utf-16-le"
    if even_share >= 0.6 and even_share > 2 * odd_share:
        return "utf-16-be"
    return None
