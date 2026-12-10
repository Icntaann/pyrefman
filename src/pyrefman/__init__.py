"""pyrefman — reference management as a Python library."""

from .api import ReferenceManager
from .core.model import Attachment, Reference
from .core.query import Field, MatchAll, Query, Term

__all__ = [
    "Attachment",
    "Field",
    "MatchAll",
    "Query",
    "Reference",
    "ReferenceManager",
    "Term",
]
