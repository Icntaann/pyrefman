# pyrefman-arxiv

An arXiv resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-arxiv
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
reference = manager.add(identifier="arXiv:2101.00001")
print(reference.title, reference.year)
```

The plugin registers the arXiv identifier kind through the `pyrefman.identifiers` entry-point
group, so installing it is enough for `Identifier.parse` and `find_identifiers` — and therefore
`manager.add(identifier=...)` — to recognise one. The `arxiv:` prefix, an `arxiv.org/abs/…` or
`arxiv.org/pdf/…` link and the bare id all reach the resolver as the same bare id, without any
`vN` version suffix; the pre-2007 `hep-th/9901001` form is accepted too. The resolver itself is
registered through `pyrefman.resolvers`. The arXiv identifier has no CSL field, so it is stored
in the record's own `custom.refman.identifiers` — which is what lets two preprints, one from
arXiv and one from a DOI, be recognised as the same work.

**Status: alpha.** Mapped: title, authors, publication date, journal reference, DOI, URL,
and the identifier itself. Authors arrive as literal names rather than split into family
and given — arXiv writes them as one string, and guessing the split would break names like
*van der Waals*. Abstracts are not mapped: they belong to an enricher, not a resolver.
