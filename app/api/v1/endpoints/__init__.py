# app/api/v1/endpoints/__init__.py

"""
Endpoints package.

Exports de todos los endpoints de la API v1.
"""

from app.api.v1.endpoints import simulate
from app.api.v1.endpoints import analysis 

__all__ = ["simulate", "analysis"]