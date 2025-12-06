# app/core/acoustics/__init__.py

"""
Módulo de acústica: cálculos físicos de propagación de sonido.

Submódulos:
- directivity: Patrones de directividad de parlantes
- attenuation: Atenuación por distancia y aire
- intelligibility: Análisis de inteligibilidad del habla (STI/RASTI)
- early_reflections: Detección de reflexiones tempranas y problemas acústicos
"""

from app.core.acoustics.directivity import (
    orientation_to_vector,
    calculate_angle_between,
    calculate_directivity_attenuation,
    validate_position_in_bounds
)

from app.core.acoustics.attenuation import (
    calculate_spl_at_distance,
    calculate_air_absorption_coefficient,
    get_air_absorption_by_band,
    calculate_speed_of_sound,
    calculate_total_attenuation,
    apply_distance_attenuation_to_energy
)

from app.core.acoustics.intelligibility import (
    calculate_sti_from_rir,
    calculate_rasti_from_rir,
    calculate_c50_from_rir,
    STIResult,
    RIRAnalysis
)

from app.core.acoustics.early_reflections import (
    analyze_early_reflections,
    estimate_reflection_surfaces,
    EarlyReflectionsAnalysis,
    Reflection,
    FlutterEchoResult,
    CombFilteringRisk
)

__all__ = [
    # Directivity
    "orientation_to_vector",
    "calculate_angle_between", 
    "calculate_directivity_attenuation",
    "validate_position_in_bounds",
    
    # Attenuation
    "calculate_spl_at_distance",
    "calculate_air_absorption_coefficient",
    "get_air_absorption_by_band",
    "calculate_speed_of_sound",
    "calculate_total_attenuation",
    "apply_distance_attenuation_to_energy",
    
    # Intelligibility (NEW)
    "calculate_sti_from_rir",
    "calculate_rasti_from_rir",
    "calculate_c50_from_rir",
    "STIResult",
    "RIRAnalysis",
    
    # Early Reflections (NEW)
    "analyze_early_reflections",
    "estimate_reflection_surfaces",
    "EarlyReflectionsAnalysis",
    "Reflection",
    "FlutterEchoResult",
    "CombFilteringRisk"
]