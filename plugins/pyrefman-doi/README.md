# pyrefman-doi

A DOI resolver for [pyrefman](https://github.com/Icntaann/pyrefman), and the package that
owns the `doi` identifier kind.

```sh
pip install pyrefman pyrefman-doi
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
reference = manager.add(identifier="10.5281/zenodo.24969117")
print(reference.title)
```

The plugin registers itself through two entry-point groups, so nothing in your code names
it:

- `pyrefman.identifiers` — the `doi` kind, which recognises a bare DOI, a `doi:` prefix,
  `https://doi.org/…` and `http://dx.doi.org/…`.
- `pyrefman.resolvers` — a resolver for the `doi` scheme.

It asks `https://doi.org/<doi>` for `application/vnd.citationstyles.csl+json`. doi.org
redirects to whichever registration agency holds the DOI — Crossref, DataCite and the
rest — so a Zenodo DOI and a Nature DOI both resolve through the same call. The
provenance origin is recorded as `doi`: the service is doi.org, not the agency that
answered. The resolver declares `priority = 10`, so a resolver with richer fields for one
agency can answer first; this one is the fallback.

A DOI that is unregistered (404), malformed (400) or unreachable is reported through
`manager.last_resolution.error`, never raised. No approval or API key is needed; doi.org
content negotiation is free and rate-limited.

**Status: alpha.** The translation keeps the CSL-JSON fields both agencies agree on —
title, authors, container, publisher, year, volume, issue, page, language, ISSN, DOI,
URL and type — plus a type map for Crossref's vocabulary. Abstract, licence and
relation data are not mapped.

## License

MIT. See [LICENSE](LICENSE).
