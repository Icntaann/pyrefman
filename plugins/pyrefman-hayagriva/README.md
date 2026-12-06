# pyrefman-hayagriva

Reads [Hayagriva](https://github.com/typst/hayagriva) bibliographies for
[pyrefman](https://github.com/Icntaann/pyrefman): one `pyrefman.importers` entry point named
`hayagriva`. This is the bibliography format [Typst](https://typst.app) reads.

```sh
pip install pyrefman pyrefman-hayagriva
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("references.yml")
print(report.added, report.warnings)
```

## What it reads

A YAML mapping from citation key to entry, which is how Hayagriva files are written:

```yaml
zygos:
    type: Article
    author:
        - Prekas, George
        - Kogias, Marios
    title: ZygOS: Achieving Low Tail Latency
    date: 2017
    page-range: 325-341
    serial-number:
        doi: 10.1145/3132747.3132780
    parent:
        type: Proceedings
        title: Proceedings of the 26th Symposium on Operating Systems Principles
        publisher: Association for Computing Machinery
```

A single unwrapped entry — `type:` at column zero, as Papis writes it — is read too; it has
no citation key of its own, so the manager derives one.

The entry type is matched case-insensitively:

| Hayagriva | CSL | Hayagriva | CSL |
|---|---|---|---|
| `Article` | `article` | `Report` | `report` |
| `Book` | `book` | `Thesis` | `thesis` |
| `Chapter` | `chapter` | `Software` | `software` |
| `Web` | `webpage` | anything else | `article`, and named in the report |

The fields it maps:

| Hayagriva | CSL | Hayagriva | CSL |
|---|---|---|---|
| `title` | `title` | `note` | `note` |
| `author`, `editor` | `author`, `editor` | `location` | `publisher-place` |
| `date` | `issued` | `edition` | `edition` |
| `url` | `URL` | `volume` | `volume` |
| `serial-number.doi` | `DOI` | `issue` | `issue` |
| `serial-number.isbn` | `ISBN` | `page-range` | `page` |
| `serial-number.issn` | `ISSN` | `publisher` | `publisher` |
| a bare `serial-number` | `number` | `parent.title` | `container-title` |
| | | `parent.publisher` | `publisher` |

`title` and `url` may be plain strings or Hayagriva's formatted-text mappings, where the
`value` is taken. A name is `"Family, Given"`, a bare name (kept as a CSL literal, which is
what a corporate author needs), or a `{given-name, name}` mapping. A `date` may be a year,
an ISO-ish string, or a YAML date; Hayagriva's `~` approximate marker is accepted and its
parts are kept. `page-range`'s double hyphen becomes CSL's single one, `230--265` as
`230-265`.

A `parent` block is what the work is contained in: its `title` becomes `container-title`
and its `publisher` fills `publisher` when the entry has none of its own. The first parent
that carries each value wins; parent `volume`, `issue` and `date` are not mapped, because
the entry's own fields describe the work. A field outside the table is named in the report
and not guessed into a CSL field, so a file with `affiliated` or `organization` still
imports its bibliographic data.

## What it deliberately does not do

No exporter: `export_to(..., fmt="hayagriva")` needs a plugin that is not this one.
Hayagriva's `affiliated` roles, `organization`, `runtime`, `genre`, totals and other
presentation fields are not mapped — they are named in the report rather than guessed into
a CSL field. A `serial-number` part other than `doi`, `isbn` and `issn` is named too.

## Detection

Hayagriva and CSL YAML share the `.yaml` suffix, so the file's content selects the importer.
The signature is a column-zero citation key followed by an indented `type:` line — the shape
a real export has — and it does not match a CSL YAML export's `references:` root. The
importer's `priority` is `-1`, below CSL YAML's `0`, so a contested file never ends in a tie.

With this plugin installed alone, a CSL YAML file is recognised inside `load()`, named as
such in the report and yields no records. A `.yaml` that is neither dialect is reported by
naming both, never raised over.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader every importer
of this tier uses: UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252
all import the same way, and bad bytes never raise.

**Status: alpha.**
