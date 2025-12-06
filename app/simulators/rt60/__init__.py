# app/simulators/rt60/__init__.py

"""
Simuladores de RT60 (Tiempo de Reverberación).

Este paquete contiene implementaciones de diferentes métodos
para calcular tiempo de reverberación:

Métodos analíticos:
- SabineSimulator: Fórmula clásica (α < 0.3)
- EyringSimulator: Corrección logarítmica (α > 0.3)
- MillingtonSetteSimulator: Absorción no uniforme

Métodos físicos:
- PyroomacousticsRT60Simulator: Image Source Method (preciso)
"""

from app.simulators.rt60.sabine_simulator import SabineSimulator
from app.simulators.rt60.eyring_simulator import EyringSimulator
from app.simulators.rt60.millington_sette_simulator import MillingtonSetteSimulator
from app.simulators.rt60.pyroomacoustics_simulator import PyroomacousticsRT60Simulator

__all__ = [
    "SabineSimulator",
    "EyringSimulator",
    "MillingtonSetteSimulator",
    "PyroomacousticsRT60Simulator"
]