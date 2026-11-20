"""API routers for the Last Arc Toolkit web backend."""

from . import auth, campaigns, characters, compendium, encounters
from .auth import auth_router
from .campaigns import campaigns_router
from .characters import characters_router
from .compendium import compendium_router, router
from .encounters import encounters_router

__all__ = [
    "auth",
    "auth_router",
    "campaigns",
    "campaigns_router",
    "characters",
    "characters_router",
    "compendium",
    "compendium_router",
    "encounters",
    "encounters_router",
    "router",
]
