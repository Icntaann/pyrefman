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
in your code names it. It depends on `pyrefman-doi`, which owns the `doi` identifier kind
and the resolver that speaks `doi.org` for every registration agency, so installing this
package is enough for a DOI to be recognised.

`CrossrefResolver` declares `priority = 5`, ahead of the generic DOI resolver's `10`, and
the lower number answers first: Crossref carries fields the CSL-JSON view leaves out. When
Crossref does not know a DOI — a DataCite handle such as `10.5281/zenodo.…` — the same
`add()` call falls through to `doi.org`, and the record's provenance says `doi` instead of
`crossref`. When neither resolver has it, `add()` returns `None` and
`manager.last_resolution.error` says why.

**Status: alpha.** The translation covers the fields that matter for citation — title,
authors, container, year, volume, issue, pages, DOI, ISSN, type. Crossref carries much more
(relations, licences, funders, abstracts as JATS XML); none of it is mapped yet.

## License

MIT. See [LICENSE](LICENSE).
