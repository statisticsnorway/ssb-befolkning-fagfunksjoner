"""Functions to create variables used in population statistics."""

from .labour_market import sfp_status
from .labour_market import status
from .population import alderh
from .population import alderu

__all__ = ["alderh", "alderu", "sfp_status", "status"]
