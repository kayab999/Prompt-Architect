"""
Backward compatibility shim for MaskService.

The real implementation now lives in services.py.
"""

from .services import MaskService

__all__ = ["MaskService"]
