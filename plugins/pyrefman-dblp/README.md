# pyrefman-dblp

A DBLP identifier kind and resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-dblp
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
reference = manager.add(identifier="dblp:conf/nips/VaswaniSPUJGKP17")
print(reference.title, reference.year)
```

The package claims two entry-point groups. Under `pyrefman.identifiers` it owns the
`dblp` scheme: the `dblp:` prefix and the `dblp.org/rec/...` URL parse to the same
canonical key, case preserved. A bare key is not a spelling the kind claims, because any
three-segment slash string would then look like one. Under `pyrefman.resolvers` it turns
that key into CSL fields.

The resolver reads `https://dblp.org/rec/<key>.xml`, the record dblp addresses by the key
itself, and never calls the live service from a test. Mapped: title (dblp's trailing period
removed), authors as literal names, the book or journal title as `container-title`, the
year as `issued`, the publication element's name as the CSL type, and the DOI mined from an
`<ee>` or the record URL as the fallback. The key is kept in
`custom.refman.identifiers`.

**Status: alpha.** The record endpoint is fetched with the standard library only. DBLP
reports a key it does not know as a missing record, which comes back as an error naming the
identifier rather than an exception.
