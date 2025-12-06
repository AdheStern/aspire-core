# app/core/simulation/__init__.py
"""
Core Simulation Module.
Módulo central que contiene la infraestructura base para todos los
simuladores acústicos.

Componentes:
- base: Clase base abstracta BaseSimulator
- factory: Factory Pattern para crear simuladores

Uso:
    from app.core.simulation import SimulatorFactory
    from app.schemas.enums import SimulationType
    
    simulator = SimulatorFactory.create(
        simulation_type=SimulationType.RT60_SABINE,
        geometry=geometry,
        materials=materials
    )
    
    result = simulator.run()
"""

# Importar desde schemas.enums (fuente de verdad)
from app.schemas.enums import (
    SimulationType,
    SimulationStatus,
    RoomType
)

from app.core.simulation.base import (
    BaseSimulator,
    SimulationResult,
    AnalyticSimulator
)

from app.core.simulation.factory import (
    SimulatorFactory,
    register_simulator,
    create_simulator_from_request,
    get_available_simulators_info
)

__all__ = [
    # Types (desde schemas.enums)
    "SimulationType",
    "SimulationStatus",
    "RoomType",
    
    # Base
    "BaseSimulator",
    "SimulationResult",
    "AnalyticSimulator",
    
    # Factory
    "SimulatorFactory",
    "register_simulator",
    "create_simulator_from_request",
    "get_available_simulators_info"
]

__version__ = "1.0.0"