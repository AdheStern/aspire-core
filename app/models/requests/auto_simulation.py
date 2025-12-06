# app/models/requests/auto_simulation.py

"""
Modelos de request para simulación automática.

El usuario especifica intención (fast/balanced/precise) y el backend
decide automáticamente qué simulador ejecutar.
"""

from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from app.models.requests.geometry import GeometryInput
from app.models.requests.materials import MaterialAssignment
from app.models.requests.sources import SoundSource, MeasurementPoint


class AutoSimulationParams(BaseModel):
    """
    Parámetros para simulación automática.
    
    El usuario solo especifica intención, no implementación.
    """
    
    priority: str = Field(
        default="balanced",
        description="fast | balanced | precise - Nivel de prioridad de la simulación"
    )
    
    requested_analyses: Optional[List[str]] = Field(
        default=["rt60", "spl", "coverage", "sti"],
        description="Análisis deseados: rt60, spl, coverage, sti, reflections"
    )
    
    environmental: Optional[Dict] = Field(
        default={"temperature_celsius": 20.0, "humidity_percent": 50.0},
        description="Condiciones ambientales"
    )
    
    # Usuario NO especifica:
    # - simulation_type (backend decide)
    # - n_rays, max_order, etc (backend optimiza)
    
    class Config:
        json_schema_extra = {
            "example": {
                "priority": "balanced",
                "requested_analyses": ["rt60", "spl", "sti"],
                "environmental": {
                    "temperature_celsius": 20.0,
                    "humidity_percent": 50.0
                }
            }
        }


class AutoSimulationRequest(BaseModel):
    """Request para endpoint /auto - Simulación automática."""
    
    geometry: GeometryInput = Field(
        ...,
        description="Geometría de la sala"
    )
    
    materials: List[MaterialAssignment] = Field(
        ...,
        description="Materiales asignados a superficies"
    )
    
    sources: List[SoundSource] = Field(
        default=[],
        description="Fuentes sonoras (opcional)"
    )
    
    receivers: List[MeasurementPoint] = Field(
        default=[],
        description="Puntos de medición (opcional)"
    )
    
    params: AutoSimulationParams = Field(
        default_factory=AutoSimulationParams,
        description="Parámetros de simulación automática"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "geometry": {
                    "type": "box",
                    "dimensions": {
                        "length": 15.0,
                        "width": 10.0,
                        "height": 4.5
                    }
                },
                "materials": [
                    {
                        "face_id": {
                            "element_type": "room",
                            "element_id": "main",
                            "face_name": "floor"
                        },
                        "material_id": "concrete-floor"
                    }
                ],
                "sources": [
                    {
                        "id": "main_speaker",
                        "catalog_id": "jbl-prx915",
                        "position": {"x": 5.0, "y": 3.0, "z": 2.0},
                        "orientation": {"yaw": 0, "pitch": -10, "roll": 0}
                    }
                ],
                "receivers": [
                    {
                        "id": "audience_center",
                        "position": {"x": 5.0, "y": 1.2, "z": 10.0}
                    }
                ],
                "params": {
                    "priority": "balanced",
                    "requested_analyses": ["rt60", "spl", "sti"]
                }
            }
        }