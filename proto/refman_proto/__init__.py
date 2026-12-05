"""PROTOTYPE — pyrefman, an architecture sketch. Not for production use."""

from .api import ReferenceManager
from .model import Attachment, Reference

__all__ = ["ReferenceManager", "Reference", "Attachment"]
