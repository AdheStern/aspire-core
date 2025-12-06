# app/core/__init__.py
"""
Core Package.

Contiene la infraestructura central del sistema de simulación acústica.

Módulos:
- simulation: Sistema de simuladores (factory, base, types)
"""

from app.core.simulation import (
    SimulatorFactory,
    SimulationType,
    SimulationStatus,
    BaseSimulator,
    SimulationResult,
    register_simulator
)

__all__ = [
    "SimulatorFactory",
    "SimulationType",
    "SimulationStatus",
    "BaseSimulator",
    "SimulationResult",
    "register_simulator"
]