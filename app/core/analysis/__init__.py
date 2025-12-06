# app/core/analysis/__init__.py

"""
Módulo de análisis acústico y recomendaciones.

Contiene:
- Motor de recomendaciones basado en reglas expertas
- Análisis de cobertura y uniformidad
- Validación de diseños acústicos
- Recomendaciones accionables priorizadas
"""

from app.core.analysis.recommendation_engine import (
    RecommendationEngine,
    Recommendation,
    Priority,
    Category,
    format_recommendations_for_api,
    get_detailed_recommendations
)

__all__ = [
    "RecommendationEngine",
    "Recommendation",
    "Priority",
    "Category",
    "format_recommendations_for_api",
    "get_detailed_recommendations"
]