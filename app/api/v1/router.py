# app/api/v1/router.py

"""
Router principal para API v1.

Agrega todos los endpoints de la versión 1 de la API.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import simulate
from app.api.v1.endpoints import analysis


# ============================================================================
# ROUTER PRINCIPAL V1
# ============================================================================

api_router = APIRouter(prefix="/v1")

# Incluir routers de endpoints
api_router.include_router(simulate.router)
api_router.include_router(analysis.router)


# ============================================================================
# ROOT ENDPOINT
# ============================================================================

@api_router.get("/", tags=["Info"])
async def api_info():
    """
    Información de la API v1.
    
    Returns:
        Info básica de la API
    """
    return {
        "version": "1.0.0",
        "title": "Aspire Acoustic Simulation API",
        "description": "API REST para simulaciones acústicas RT60, Ray Tracing y análisis avanzado",
        "endpoints": {
            "simulation": {
                "rt60": "/v1/simulate/rt60",
                "ray_tracing": "/v1/simulate/ray-tracing",
                "types": "/v1/simulate/types",
                "info": "/v1/simulate/info/{type}",
                "health": "/v1/simulate/health"
            },
            "analysis": {
                "rir_analysis": "/v1/analysis/rir",
                "sti_quick": "/v1/analysis/sti/quick",
                "sti_classification": "/v1/analysis/sti/classification"
            },
            "validation": {
                "rt60": "/v1/simulate/validate/rt60",
                "ray_tracing": "/v1/simulate/validate/ray-tracing"
            }
        },
        "docs": {
            "swagger": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json"
        }
    }