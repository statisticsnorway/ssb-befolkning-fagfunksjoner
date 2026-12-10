"""Paths configuration as used in population statistics."""

from .product import BestandPaths
from .product import DataType
from .file_specs import FileSpec
from .product import HendelsePaths
from .product import PathSettings
from .file_specs import get_version_number

__all__ = [
    "BestandPaths",
    "DataType",
    "HendelsePaths",
    "PathSettings",
    "FileSpec",
    "get_version_number",
]
