"""Query subcommands for Last Arc Toolkit CLI."""

from . import class_, monster, race, skill, technick
from .class_ import classes_app
from .monster import monsters_app
from .race import races_app
from .skill import skills_app
from .technick import technicks_app

__all__ = [
    "class_",
    "classes_app",
    "monster",
    "monsters_app",
    "race",
    "races_app",
    "skill",
    "skills_app",
    "technick",
    "technicks_app",
]
