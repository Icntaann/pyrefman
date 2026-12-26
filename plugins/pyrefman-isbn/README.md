# pyrefman-isbn

The ISBN identifier kind for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-isbn
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
print(manager.find("isbn:9780262033848"))
```

The package owns the `isbn` scheme and nothing else. It registers the kind through
`pyrefman.identifiers`, so `Identifier.parse` and `find_identifiers` recognise an ISBN as
soon as this package is installed: ten or thirteen digits, `978`/`979` for the
thirteen-digit form, the check digit verified, and `ISBN:` labels, spaces and hyphens
normalised. A valid ten-digit ISBN is converted locally to its thirteen-digit form, so a
resolver always receives the same value; a bad check digit is refused before any source is
asked (ADR-0012).

## Resolving an ISBN

The services that can answer an ISBN are distributions of their own, each owning one
source and depending on this package:

| package | provenance |
| --- | --- |
| [`pyrefman-openlibrary`](https://pypi.org/project/pyrefman-openlibrary/) | `isbn-openl` |
| [`pyrefman-googlebooks`](https://pypi.org/project/pyrefman-googlebooks/) | `isbn-google` |
| [`pyrefman-wikipedia`](https://pypi.org/project/pyrefman-wikipedia/) | `isbn-wikipedia` |

Install the ones you want beside this package. Their entry points register themselves, and
among the resolvers that claim `isbn` the lowest `priority` is asked first, so installing
more than one chains them in a stated order rather than in installation order; no
configuration file and no constructor argument decides it (ADR-0014). A source that does
not know the ISBN says so, and the next one is asked.

The mapping, the `User-Agent` and what each source supplies are documented by the source
package; this one carries no transport and no mapping.

## What the package exports

```python
from pyrefman_isbn import canonical_isbn, isbn10_from_13, isbn_kind
```

`isbn_kind()` is the `IdentifierKind` the entry point registers. `canonical_isbn(value)`
is its validator: the thirteen-digit form of any accepted spelling, or `None` when the
length, prefix or check digit says the value is not an ISBN. `isbn10_from_13(value)` is the
ten-digit twin of a `978` ISBN and `None` otherwise, because the ten-digit scheme is
defined only for that prefix. A source package needs both, and they are public here so it
does not have to re-derive the arithmetic.

**Status: alpha.** The kind is arithmetic and needs no network; every source package tests
its mapping from recorded responses, never the live service.
