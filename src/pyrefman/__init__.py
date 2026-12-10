"""pyrefman — reference management as a Python library."""

from .api import ReferenceManager
from .core.model import Attachment, Reference
from .core.query import And, Field, MatchAll, Not, Or, Query, QuerySyntaxError, Term

__all__ = [
    "And",
    "Attachment",
    "Field",
    "MatchAll",
    "Not",
    "Or",
    "Query",
    "QuerySyntaxError",
    "Reference",
    "ReferenceManager",
    "Term",
]
