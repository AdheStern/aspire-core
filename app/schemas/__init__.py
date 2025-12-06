# app/schemas/__init__.py
"""
Schemas y enumeraciones para el sistema de simulación.
"""

from app.schemas.enums import (
    # Enums principales
    GeometryType,
    SimulationType,
    SimulationStatus,
    SourceType,
    DirectivityType,
    AcousticMetric,
    FrequencyBand,
    RayTracingMethod,
    AbsorptionModel,
    
    # Constantes
    DEFAULT_FREQUENCY_BANDS,
    DEFAULT_TEMPERATURE,
    DEFAULT_HUMIDITY,
    DEFAULT_SAMPLE_RATE,
    
    # Funciones helper
    get_simulation_type_category,
    is_rt60_type,
    is_ray_tracing_type,
    frequency_string_to_hz,
    frequency_hz_to_string,
    get_frequency_bands_as_hz,
    
    # Mapeos
    SIMULATION_TYPE_NAMES,
    ACOUSTIC_METRIC_NAMES,
)

__all__ = [
    # Enums
    "GeometryType",
    "SimulationType",
    "SimulationStatus",
    "SourceType",
    "DirectivityType",
    "AcousticMetric",
    "FrequencyBand",
    "RayTracingMethod",
    "AbsorptionModel",
    
    # Constantes
    "DEFAULT_FREQUENCY_BANDS",
    "DEFAULT_TEMPERATURE",
    "DEFAULT_HUMIDITY",
    "DEFAULT_SAMPLE_RATE",
    
    # Funciones
    "get_simulation_type_category",
    "is_rt60_type",
    "is_ray_tracing_type",
    "frequency_string_to_hz",
    "frequency_hz_to_string",
    "get_frequency_bands_as_hz",
    
    # Mapeos
    "SIMULATION_TYPE_NAMES",
    "ACOUSTIC_METRIC_NAMES",
]