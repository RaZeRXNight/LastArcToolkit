"""Command sub-applications for :mod:`lastarctoolkit.cli`."""

from . import database, query, web
from .database import database_app
from .query import query_command
from .web import web_app

__all__ = ["database", "database_app", "query", "query_command", "web", "web_app"]
