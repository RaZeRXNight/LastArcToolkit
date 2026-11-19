"""API routers for the Last Arc Toolkit web backend."""

from . import compendium
from .compendium import compendium_router, router

__all__ = ["compendium", "compendium_router", "router"]
