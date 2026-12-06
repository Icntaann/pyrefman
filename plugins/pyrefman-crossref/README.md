# pyrefman-crossref

A Crossref resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-crossref
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
reference = manager.add(identifier="10.1038/nphys1170", type="article-journal")
print(reference.title)  # Measured measurement
```

The plugin registers itself through the `pyrefman.resolvers` entry-point group, so nothing
in your code names it. If Crossref does not know the DOI, `add()` returns `None` and
`manager.last_resolution.error` says why.

**Status: alpha.** The translation covers the fields that matter for citation — title,
authors, container, year, volume, issue, pages, DOI, ISSN, type. Crossref carries much more
(relations, licences, funders, abstracts as JATS XML); none of it is mapped yet.

## License

MIT. See [LICENSE](LICENSE).
