# app/models/requests/simulation.py

"""
Modelos de request para simulaciones con parámetros ambientales.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.models.requests.geometry import GeometryInput
from app.models.requests.materials import MaterialAssignment
from app.models.requests.sources import SoundSource, MeasurementPoint


class EnvironmentalConditions(BaseModel):
    """
    Condiciones ambientales para simulación acústica.
    
    Afectan:
    - Velocidad del sonido (temperatura)
    - Absorción atmosférica (temperatura + humedad)
    - Tiempos de llegada de reflexiones
    """
    temperature_celsius: float = Field(
        default=20.0,
        ge=-10.0,
        le=50.0,
        description="Temperatura ambiente en °C"
    )
    
    humidity_percent: float = Field(
        default=50.0,
        ge=0.0,
        le=100.0,
        description="Humedad relativa en %"
    )
    
    atmospheric_pressure_kpa: Optional[float] = Field(
        default=101.325,
        ge=80.0,
        le=120.0,
        description="Presión atmosférica en kPa (nivel del mar = 101.325)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "temperature_celsius": 20.0,
                "humidity_percent": 50.0,
                "atmospheric_pressure_kpa": 101.325
            }
        }


class SimulationParameters(BaseModel):
    """
    Parámetros generales de simulación.
    
    Incluye configuración ambiental y parámetros técnicos.
    """
    environmental: EnvironmentalConditions = Field(
        default_factory=EnvironmentalConditions,
        description="Condiciones ambientales"
    )
    
    # Ray Tracing params
    n_rays: Optional[int] = Field(
        default=1000,
        ge=100,
        le=50000,
        description="Número de rayos por fuente (Ray Tracing)"
    )
    
    max_reflections: Optional[int] = Field(
        default=10,
        ge=1,
        le=50,
        description="Máximo de reflexiones por rayo (Ray Tracing)"
    )
    
    energy_threshold: Optional[float] = Field(
        default=0.001,
        ge=0.0001,
        le=0.1,
        description="Umbral de energía mínima (Ray Tracing)"
    )
    
    receiver_radius: Optional[float] = Field(
        default=0.1,
        ge=0.05,
        le=1.0,
        description="Radio de captura del receptor en metros (Ray Tracing)"
    )
    
    # Pyroomacoustics params
    max_order: Optional[int] = Field(
        default=10,
        ge=1,
        le=30,
        description="Orden máximo de reflexiones (ISM/Pyroomacoustics)"
    )
    
    sample_rate: Optional[int] = Field(
        default=16000,
        ge=8000,
        le=48000,
        description="Frecuencia de muestreo en Hz (Pyroomacoustics/RIR)"
    )
    
    # General params
    speed_of_sound: Optional[float] = Field(
        default=None,
        ge=300.0,
        le=400.0,
        description="Velocidad del sonido (m/s) - None = auto desde temperatura"
    )
    
    include_air_absorption: bool = Field(
        default=True,
        description="Incluir absorción atmosférica"
    )
    
    frequency_bands: Optional[list[str]] = Field(
        default=["125", "250", "500", "1k", "2k", "4k"],
        description="Bandas de frecuencia a simular"
    )
    
    # Coverage params
    coverage_threshold_db: Optional[float] = Field(
        default=85.0,
        ge=60.0,
        le=110.0,
        description="Umbral mínimo de SPL para coverage (dB)"
    )
    
    grid_resolution: Optional[float] = Field(
        default=0.5,
        ge=0.1,
        le=2.0,
        description="Resolución de grilla para coverage (metros)"
    )
    
    height_levels: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Niveles de altura personalizados para coverage"
    )
    
    include_reverb_contribution: Optional[bool] = Field(
        default=True,
        description="Incluir contribución del campo reverberante en coverage"
    )
    
    # STI/Early Reflections params
    calculate_sti: Optional[bool] = Field(
        default=True,
        description="Calcular STI (Speech Transmission Index)"
    )
    
    analyze_reflections: Optional[bool] = Field(
        default=True,
        description="Analizar reflexiones tempranas"
    )
    
    rir_sample_rate: Optional[int] = Field(
        default=16000,
        ge=8000,
        le=48000,
        description="Frecuencia de muestreo para RIR (Hz)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "environmental": {
                    "temperature_celsius": 22.0,
                    "humidity_percent": 45.0
                },
                "n_rays": 5000,
                "max_reflections": 15,
                "include_air_absorption": True,
                "coverage_threshold_db": 85,
                "grid_resolution": 0.5,
                "frequency_bands": ["125", "500", "1k", "4k"],
                "calculate_sti": True,
                "analyze_reflections": True
            }
        }


class BaseSimulationRequest(BaseModel):
    """Request base para todas las simulaciones."""
    geometry: GeometryInput = Field(..., description="Geometría de la sala")
    materials: Optional[List[MaterialAssignment]] = Field(
        default=None,
        description="Asignación de materiales a superficies"
    )
    sources: Optional[List[SoundSource]] = Field(
        default=None,
        description="Fuentes de sonido (speakers)"
    )
    receivers: Optional[List[MeasurementPoint]] = Field(
        default=None,
        description="Puntos de medición (receptores)"
    )
    params: SimulationParameters = Field(
        default_factory=SimulationParameters,
        description="Parámetros de la simulación"
    )


class RT60SimulationRequest(BaseSimulationRequest):
    """Request para simulaciones RT60."""
    pass


class RayTracingSimulationRequest(BaseSimulationRequest):
    """Request para simulaciones de Ray Tracing."""
    pass


class CoverageSimulationRequest(BaseSimulationRequest):
    """Request para simulaciones de cobertura SPL."""
    pass