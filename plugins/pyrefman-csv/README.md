# pyrefman-csv

Writes a [pyrefman](https://github.com/Icntaann/pyrefman) library as a CSV table anyone can
open in a spreadsheet: one `pyrefman.exporters` entry point, named `csv`.

```sh
pip install pyrefman pyrefman-csv
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
manager.export_to("library.csv", fmt="csv")
```

## What it reads

Nothing. Reading a spreadsheet back needs a column mapping, which is a feature of its own, so
this distribution is an exporter only.

## What it writes

One row per reference under exactly these columns, in this order:

`citation-key`, `type`, `title`, `author`, `year`, `container-title`, `publisher`, `volume`,
`issue`, `page`, `DOI`, `URL`, `id`

Authors share one cell, joined with `; `; each is written `family, given`, and a corporate
author contributes its `literal`. A missing field is an empty cell. `year` is the year of the
record's `issued` date and `id` is the record's identity.

The file is UTF-8 with one header line. Quoting follows RFC 4180 through the standard `csv`
module, so a comma, a quote or a newline inside a cell cannot break the table.

**Status: alpha.**
