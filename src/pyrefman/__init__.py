"""pyrefman — reference management as a Python library."""

from .api import ReferenceManager
from .core.model import Attachment, Reference
from .core.query import And, Field, MatchAll, Query, QuerySyntaxError, Term

__all__ = [
    "And",
    "Attachment",
    "Field",
    "MatchAll",
    "Query",
    "QuerySyntaxError",
    "Reference",
    "ReferenceManager",
    "Term",
]
