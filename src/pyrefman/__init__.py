"""pyrefman — reference management as a Python library."""

from .api import ReferenceManager
from .core.model import Attachment, Reference

__all__ = ["Attachment", "Reference", "ReferenceManager"]
