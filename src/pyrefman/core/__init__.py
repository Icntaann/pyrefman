"""Core: the domain, free of I/O except the one HTTP call every resolver shares."""

from .keys import KeyFn, default_key
from .model import Reference

__all__ = ["KeyFn", "Reference", "default_key"]
