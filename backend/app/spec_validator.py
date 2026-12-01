"""
Backward compatibility shim for SpecValidator.

The real implementation now lives in services.py.
"""

from .services import SpecValidator

__all__ = ["SpecValidator"]
