"""pyrefman — reference management as a Python library."""

from .api import ReferenceManager
from .core.model import Attachment, Reference
from .core.query import MatchAll, Query, Term

__all__ = ["Attachment", "MatchAll", "Query", "Reference", "ReferenceManager", "Term"]
