"""Core: the domain, free of I/O."""

from .keys import KeyFn, default_key
from .model import Reference

__all__ = ["KeyFn", "Reference", "default_key"]
