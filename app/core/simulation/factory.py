# app/core/simulation/factory.py

"""
Factory Pattern para crear simuladores acústicos.
"""

from typing import Dict, Type, Optional, List

from app.models.requests.geometry import GeometryInput
from app.models.requests.materials import MaterialAssignment
from app.models.requests.sources import SoundSource, MeasurementPoint
from app.core.simulation.base import BaseSimulator
from app.schemas.enums import SimulationType


class SimulatorFactory:
    """
    Factory para crear instancias de simuladores.
    """
    
    _registry: Dict[SimulationType, Type[BaseSimulator]] = {}
    
    @classmethod
    def register(
        cls,
        simulation_type: SimulationType,
        simulator_class: Type[BaseSimulator]
    ) -> None:
        """Registra un simulador en el factory."""
        if simulation_type in cls._registry:
            existing = cls._registry[simulation_type].__name__
            new = simulator_class.__name__
            raise ValueError(
                f"SimulationType '{simulation_type.value}' ya está registrado "
                f"con {existing}. Intentando registrar {new}."
            )
        
        cls._registry[simulation_type] = simulator_class
        print(f"✓ Registrado: {simulation_type.value} -> {simulator_class.__name__}")
    
    @classmethod
    def create(
        cls,
        simulation_type: SimulationType,
        geometry: GeometryInput,
        materials: Optional[List[MaterialAssignment]] = None,
        params: Optional[Dict] = None,
        sources: Optional[List[SoundSource]] = None,
        receivers: Optional[List[MeasurementPoint]] = None
    ) -> BaseSimulator:
        """Crea una instancia de simulador."""
        if simulation_type not in cls._registry:
            supported = [t.value for t in cls._registry.keys()]
            raise ValueError(
                f"SimulationType '{simulation_type.value}' no está soportado. "
                f"Tipos soportados: {supported}"
            )
        
        simulator_class = cls._registry[simulation_type]
        
        simulator = simulator_class(
            geometry=geometry,
            materials=materials,
            params=params,
            sources=sources,
            receivers=receivers
        )
        
        return simulator
    
    @classmethod
    def is_supported(cls, simulation_type: SimulationType) -> bool:
        """Verifica si un tipo de simulación está soportado."""
        return simulation_type in cls._registry
    
    @classmethod
    def get_supported_types(cls) -> List[SimulationType]:
        """Obtiene lista de todos los tipos soportados."""
        return list(cls._registry.keys())
    
    @classmethod
    def get_simulator_class(cls, simulation_type: SimulationType) -> Type[BaseSimulator]:
        """Obtiene la clase de simulador para un tipo dado."""
        if simulation_type not in cls._registry:
            raise ValueError(f"SimulationType '{simulation_type.value}' no soportado")
        
        return cls._registry[simulation_type]
    
    @classmethod
    def get_simulator_info(cls, simulation_type: SimulationType) -> Dict:
        """Obtiene información sobre un simulador."""
        if simulation_type not in cls._registry:
            raise ValueError(f"SimulationType '{simulation_type.value}' no soportado")
        
        simulator_class = cls._registry[simulation_type]
        
        return {
            "type": simulation_type.value,
            "name": simulator_class.__name__,
            "description": simulator_class.__doc__.strip() if simulator_class.__doc__ else "",
            "class": simulator_class.__name__,
            "module": simulator_class.__module__
        }
    
    @classmethod
    def get_rt60_types(cls) -> List[SimulationType]:
        """Obtiene todos los tipos de simulación RT60 soportados."""
        return [
            t for t in cls._registry.keys()
            if SimulationType.is_rt60(t)
        ]
    
    @classmethod
    def get_ray_tracing_types(cls) -> List[SimulationType]:
        """Obtiene todos los tipos de ray tracing soportados."""
        return [
            t for t in cls._registry.keys()
            if SimulationType.is_ray_tracing(t)
        ]
    
    @classmethod
    def get_coverage_types(cls) -> List[SimulationType]:
        """Obtiene todos los tipos de simulación de cobertura soportados."""
        return [
            t for t in cls._registry.keys()
            if SimulationType.is_coverage(t)
        ]
    
    @classmethod
    def clear_registry(cls) -> None:
        """Limpia el registro (útil para testing)."""
        cls._registry.clear()
    
    @classmethod
    def get_registry_status(cls) -> Dict:
        """Obtiene estado del registro."""
        rt60_count = len(cls.get_rt60_types())
        ray_tracing_count = len(cls.get_ray_tracing_types())
        coverage_count = len(cls.get_coverage_types())
        
        return {
            "total_simulators": len(cls._registry),
            "rt60_simulators": rt60_count,
            "ray_tracing_simulators": ray_tracing_count,
            "coverage_simulators": coverage_count,
            "registered_types": [t.value for t in cls._registry.keys()]
        }


def register_simulator(simulation_type: SimulationType):
    """Decorador para auto-registrar un simulador."""
    def decorator(cls: Type[BaseSimulator]) -> Type[BaseSimulator]:
        SimulatorFactory.register(simulation_type, cls)
        return cls
    return decorator


def create_simulator_from_request(
    simulation_type: SimulationType,
    request_data: Dict
) -> BaseSimulator:
    """Crea un simulador desde datos de request (dict)."""
    return SimulatorFactory.create(
        simulation_type=simulation_type,
        geometry=request_data["geometry"],
        materials=request_data.get("materials", []),
        params=request_data.get("params", {}),
        sources=request_data.get("sources"),
        receivers=request_data.get("receivers")
    )


def get_available_simulators_info() -> Dict[str, List[Dict]]:
    """Obtiene información de todos los simuladores disponibles."""
    rt60_types = SimulatorFactory.get_rt60_types()
    ray_tracing_types = SimulatorFactory.get_ray_tracing_types()
    coverage_types = SimulatorFactory.get_coverage_types()
    
    return {
        "rt60": [
            SimulatorFactory.get_simulator_info(sim_type)
            for sim_type in rt60_types
        ],
        "ray_tracing": [
            SimulatorFactory.get_simulator_info(sim_type)
            for sim_type in ray_tracing_types
        ],
        "coverage": [
            SimulatorFactory.get_simulator_info(sim_type)
            for sim_type in coverage_types
        ],
        "total_simulators": len(SimulatorFactory.get_supported_types()),
        "registry_status": SimulatorFactory.get_registry_status()
    }