"""pyrefman — reference management as a Python library."""

from .api import ReferenceManager
from .core.model import Attachment, Reference
from .core.query import And, FieldQuery, MatchAll, Not, Or, Query, QuerySyntaxError, Term

__all__ = [
    "And",
    "Attachment",
    "FieldQuery",
    "MatchAll",
    "Not",
    "Or",
    "Query",
    "QuerySyntaxError",
    "Reference",
    "ReferenceManager",
    "Term",
]
