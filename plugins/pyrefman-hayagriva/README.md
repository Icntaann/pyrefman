# pyrefman-hayagriva

Reads and writes [Hayagriva](https://github.com/typst/hayagriva) bibliographies for
[pyrefman](https://github.com/Icntaann/pyrefman): a `pyrefman.importers` entry point and a
`pyrefman.exporters` entry point, both named `hayagriva`. This is the bibliography format
[Typst](https://typst.app) reads.

```sh
pip install pyrefman pyrefman-hayagriva
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("references.yml")
print(report.added, report.warnings)
manager.export_to("references.yml", fmt="hayagriva")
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

A generic `Article` is refined by its parent's `type`, case-insensitively: `Periodical`
becomes `article-journal`, `Newspaper` `article-newspaper`, and `Proceedings` or
`Conference` `paper-conference`. With no parent it stays `article`. The exporter writes a
matching parent kind, so those specific types round-trip.

## What it writes

`export_to(path, fmt="hayagriva")` writes the library back as a Hayagriva mapping: one
top-level entry per record, keyed by its citation key, in library order. The file is UTF-8,
the entry keys have a fixed order, and a title with a colon, a hash, a quote or non-ASCII
text is quoted by the YAML writer so the file stays valid without losing a character.

The CSL type becomes the Hayagriva type of the same name:

| CSL | Hayagriva | CSL | Hayagriva |
|---|---|---|---|
| `article`, `article-journal`, `paper-conference` | `Article` | `report` | `Report` |
| `book`, `collection` | `Book` | `thesis` | `Thesis` |
| `chapter`, `entry` | `Chapter` | `software` | `Software` |
| `webpage`, `post` | `Web` | anything else | `Misc` |

The fields it writes are the inverse of the import table: `title`, `author` and `editor` as
`"Family, Given"` strings (a corporate name as its literal text), `date`, `page-range`,
`serial-number` for DOI, ISBN and ISSN, `url`, `note`, `location`, `edition`, `volume` and
`issue`. A page range takes Hayagriva's double hyphen, so CSL's `2309-2327` is written
`2309--2327`. A date keeps the record's precision: a year is an integer, a year and month an
`YYYY-MM` string, and a full date a YAML date. A `number` with no DOI, ISBN or ISSN is
written as the bare `serial-number` the importer reads back.

A record with a `container-title` writes a `parent` block: the container becomes its
title, the record's publisher moves into it, and its type follows the work (`Periodical`
for `article-journal` and `article-magazine`, `Newspaper` for `article-newspaper`,
`Proceedings` for `paper-conference`, `Book` for a chapter, and `Misc` for a generic
`article`, so the record's own type survives the round trip). A record without a container
keeps its publisher at the top level.

## What it deliberately does not do

CSL types that share one Hayagriva name can still collapse when the parent does not
distinguish them: `article-magazine` and `review` write `Article` with a `Periodical`
parent and read back as `article-journal`. `article-journal`, `article-newspaper` and
`paper-conference` round-trip through their parent kinds, and a generic `article` writes a
`Misc` parent, so it stays `article`. A type outside the table writes `Misc`, which the
importer reports as unknown and keeps as `article`. If a record's exact type has to
survive, use one of `article`, `article-journal`, `article-newspaper`, `paper-conference`,
`book`, `chapter`, `webpage`, `report`, `thesis` and `software`.

Hayagriva's `affiliated` roles, `organization`, `runtime`, `genre`, totals and other
presentation fields are not mapped — they are named in the report rather than guessed into
a CSL field. A `serial-number` part other than `doi`, `isbn` and `issn` is named too. An
abstract, a keyword list and the library's own bookkeeping are not written: the table
above is the whole mapping.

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
