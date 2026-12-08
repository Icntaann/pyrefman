DOI resolution is our own client, with Crossref asked first
===========================================================

The library already resolves DOIs, but only through ``pyrefman-crossref``, which speaks
Crossref's API. A DataCite DOI such as ``10.5281/zenodo.…`` is not in Crossref and comes back
as a clean failure; that is why the resolver roadmap carried a separate Zenodo plugin. The
alternative was ``python-doi``, the only maintained DOI package, but it is GPL-3.0, while
pyrefman is MIT, and its whole surface is five functions — find a DOI in text, clean one,
validate a handle, resolve a URL, find a DOI in a PDF — with no metadata call at all.

**Decision: a new ``pyrefman-doi`` resolver speaks ``doi.org``'s content negotiation
directly, and the Resolver port gains a ``priority``.** A request to
``https://doi.org/<doi>`` with ``Accept: application/vnd.citationstyles.csl+json`` returns CSL
fields for every registration agency, Crossref and DataCite alike, so the response needs
almost no mapping. The client is written against the standard library, as the Crossref plugin
already is, and no GPL code enters the tree. ``priority`` is the same tie-breaker importers
use: lower wins, and Crossref keeps the lower number because its API returns fields the
CSL-JSON view omits, such as the abstract and the container. The resolve loop already tries the
next candidate when one fails, so a Crossref miss is what hands a DataCite DOI to the generic
resolver; ``priority`` only decides the cases where both could answer.

*Considered options.* Depending on ``python-doi`` would have forced GPL-3.0 on the core and
all seventeen plugins to import five functions, one of which — first regex match in the whole
binary file — contradicts the PDF importer's own rule. A Zenodo-only resolver would close the
one gap #37 named while leaving every other DataCite agency broken. Extending the Crossref
plugin to fall back to ``doi.org`` would make its name a lie and put two sources behind one
plugin that reports one provenance.

*Consequences.* The Zenodo package in #37 loses its reason to exist and drops out of the
plan. ``priority`` becomes part of the Resolver contract, so a plugin that omits it is still
valid and ties fall to registration order as before. The generic resolver reports
``doi.org`` as its provenance, which is honest but less specific than ``crossref``; a record
built from a DataCite DOI therefore says where the fields came from, not which agency
registered the DOI. Identifying the agency from the handle response is a possible refinement,
not part of this decision.
