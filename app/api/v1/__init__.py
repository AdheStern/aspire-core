"""
API v1 package.

Exports del router principal de la API v1.

# app/api/v1/__init__.py
"""

from app.api.v1.router import api_router

__all__ = ["api_router"]