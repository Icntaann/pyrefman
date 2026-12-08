PDF identifiers come from the first pages, and only when they are unique
========================================================================

The PDF importer reads what a file says about itself: XMP, then the document information
dictionary. Some files carry the DOI only in the visible text, so the importer is being
extended to look there — but a PDF's text also contains the DOI of every work it cites, and a
record that adopts a cited DOI is worse than a record with no DOI at all.

**Decision: text is read only when the metadata carried neither a DOI nor an arXiv id, and
only the first pages are read.** Page 1 is searched first; only when it yields nothing are
pages 2 and 3 searched. A hit on a later page is discarded when that page carries a
references heading (``References``, ``Bibliography``, ``Literaturverzeichnis`` and the like),
because a DOI under that heading belongs to a cited work. Identical hits are one hit: a
publisher that prints the same DOI in every page footer has still named one identifier.
Several *different* identifiers mean the file does not say which work it is; nothing is
adopted, and the report names every candidate. A found identifier lands in the record as a
DOI or, for an arXiv id, under ``custom.identifiers.arxiv``. The import step that resolves
identifiers asks about every identifier the importer supplied — the DOI, the arXiv id and the
ISBN alike — because the importer is what found it; it resolves nothing the record merely
carried in from elsewhere.

*Considered options.* JabRef samples five percent of the pages at each end and lets the
earliest DOI match win; its page sampling deliberately reaches the last pages, where the
reference list sits, and the earliest-match rule only works because the text order happens to
put the title page first. Papis reads the first two hundred lines and takes the first match;
lines are not a stable unit across PDFs and can end inside a reference list on a two-column
first page. Zotero extracts locally but sends the text to its own server, which is not a
local import. Reading the whole document and verifying the hit against a resolver would
catch a cited DOI only when the resolved title differs from a title we may not have.

*Consequences.* The importer needs a text layer, which pypdf already provides; it still does
not guess a title, an author or a year from the first page. The page bound makes a miss
visible: a file whose DOI sits on page 4 is reported as "no identifier in the text" rather
than silently skipped. The references heading is the one heuristic in the rule and is
language-dependent; when it is absent the page bound alone decides, and the rule prefers
silence to a guess. Searching further pages, or accepting several candidates, is a new
decision, not a configuration knob. Because enrichment now asks about an ISBN as well, an
import whose metadata carries one calls the book source; the text scan itself still looks
only for a DOI or an arXiv id.
