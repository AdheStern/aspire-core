# app/simulators/ray_tracing/__init__.py

"""
Simuladores de Ray Tracing acústico.

Este paquete contiene implementaciones de ray tracing para
simulación acústica detallada con modelado de reflexiones.

Simuladores disponibles:
- BasicRayTracingSimulator: Implementación propia con directividad
- PyroomacousticsRayTracingSimulator: Motor pyroomacoustics optimizado
"""

from app.simulators.ray_tracing.basic_ray_tracing import BasicRayTracingSimulator
from app.simulators.ray_tracing.pyroomacoustics_raytracing import PyroomacousticsRayTracingSimulator

__all__ = [
    "BasicRayTracingSimulator",
    "PyroomacousticsRayTracingSimulator"
]