"""
API package.

Exports principales de la API.

# app/api/__init__.py
"""

from app.api.v1 import api_router

__all__ = ["api_router"]