# app/simulators/__init__.py
"""
Módulo de Simuladores Acústicos.

Contiene implementaciones de diferentes métodos de simulación acústica:

**RT60 (Tiempo de Reverberación):**
- Sabine: Fórmula clásica
- Eyring: Corrección logarítmica
- Millington-Sette: Distribución no uniforme
- Pyroomacoustics: Simulación física ISM

**Ray Tracing:**
- Basic: Implementación propia
- Pyroomacoustics: Híbrido ISM + Ray Tracing

Uso rápido:
    from app.simulators import SabineSimulator
    from app.core.simulation.factory import SimulatorFactory
    
    # Opción 1: Instanciar directamente
    simulator = SabineSimulator(geometry, materials)
    result = simulator.run()
    
    # Opción 2: Usar Factory
    simulator = SimulatorFactory.create(
        simulation_type=SimulationType.RT60_SABINE,
        geometry=geometry,
        materials=materials
    )
    result = simulator.run()
"""

# RT60 Simulators
from app.simulators.rt60 import (
    SabineSimulator,
    EyringSimulator,
    MillingtonSetteSimulator,
    PyroomacousticsRT60Simulator
)

# Ray Tracing Simulators
from app.simulators.ray_tracing import (
    BasicRayTracingSimulator,
    PyroomacousticsRayTracingSimulator
)

from app.simulators.coverage.coverage_simulator import CoverageSimulator
__all__ = [
    # RT60
    "SabineSimulator",
    "EyringSimulator",
    "MillingtonSetteSimulator",
    "PyroomacousticsRT60Simulator",
    # Ray Tracing
    "BasicRayTracingSimulator",
    "PyroomacousticsRayTracingSimulator",
    CoverageSimulator,
]