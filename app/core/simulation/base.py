# app/core/simulation/base.py

"""
Clases base abstractas para todos los simuladores acústicos.

Define la interfaz común y el flujo de trabajo estándar que deben
seguir todos los simuladores.

SISTEMA DE COORDENADAS:
======================
Frontend/Backend (App):
- X = ancho (left/right, width)
- Y = altura (up/down, height)
- Z = largo/profundidad (forward/back, length)

Pyroomacoustics (Librería):
- X = largo (room length)
- Y = ancho (room width)
- Z = altura (room height)

Traducción necesaria:
App(x, y, z) -> PRA(z, x, y)
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime

from app.models.requests.geometry import GeometryInput
from app.models.requests.materials import MaterialAssignment
from app.models.requests.sources import SoundSource, MeasurementPoint
from app.models.responses.rt60 import RT60Results
from app.schemas.enums import SimulationType, SimulationStatus


@dataclass
class SimulationResult:
    """
    Resultado de una simulación acústica.
    
    Este es un objeto de datos interno que los simuladores usan
    para pasar resultados al endpoint.
    """
    simulation_type: SimulationType
    success: bool
    data: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)
    status: SimulationStatus = SimulationStatus.SUCCESS
    timestamp: datetime = field(default_factory=datetime.utcnow)
    errors: List[str] = field(default_factory=list)


class BaseSimulator(ABC):
    """
    Clase base abstracta para todos los simuladores.
    
    Implementa el patrón Template Method para el flujo de simulación:
    1. Validación
    2. Ejecución
    3. Procesamiento de resultados
    """
    
    def __init__(
        self,
        geometry: GeometryInput,
        materials: Optional[List[MaterialAssignment]] = None,
        params: Optional[Dict] = None,
        sources: Optional[List[SoundSource]] = None,
        receivers: Optional[List[MeasurementPoint]] = None
    ):
        """
        Inicializa simulador con datos de entrada.
        
        Args:
            geometry: Geometría de la sala (box o room_2d)
            materials: Materiales asignados a superficies
            params: Parámetros adicionales de simulación
            sources: Fuentes sonoras (speakers)
            receivers: Puntos de medición (micrófonos virtuales)
        """
        self.geometry = geometry
        self.materials = materials or []
        self.params = params or {}
        self.sources = sources or []
        self.receivers = receivers or []
        self._validated = False
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None
    
    def run(self) -> SimulationResult:
        """
        Ejecuta la simulación completa (Template Method).
        
        Flujo:
        1. Validar datos de entrada
        2. Ejecutar simulación específica
        3. Procesar resultados
        4. Capturar errores
        
        Returns:
            SimulationResult con datos y metadata
        """
        self._start_time = datetime.utcnow()
        try:
            if not self._validated:
                self.validate()
            
            raw_results = self._run_simulation()
            result = self._process_results(raw_results)
            
            self._end_time = datetime.utcnow()
            execution_time = (self._end_time - self._start_time).total_seconds() * 1000
            
            if not hasattr(result, 'metadata') or result.metadata is None:
                result.metadata = {}
            result.metadata['execution_time_ms'] = round(execution_time, 2)
            
            return result
            
        except Exception as e:
            self._end_time = datetime.utcnow()
            execution_time = (self._end_time - self._start_time).total_seconds() * 1000 if self._start_time else 0
            
            error_metadata = {
                "simulation_type": self.get_simulation_type(),
                "engine": "unknown",
                "execution_time_ms": round(execution_time, 2),
                "warnings": ["Simulation failed before metadata could be fully generated."]
            }
            
            return SimulationResult(
                simulation_type=self.get_simulation_type(),
                success=False,
                data={},
                status=SimulationStatus.ERROR,
                metadata=error_metadata,
                errors=[str(e)]
            )
    
    def validate(self) -> None:
        """
        Valida datos de entrada.
        
        Ejecuta validaciones comunes + validaciones específicas del simulador.
        """
        self._validate_common()
        self._validate_specific()
        self._validated = True
    
    def _validate_common(self) -> None:
        """
        Validaciones comunes a todos los simuladores.
        
        Valida:
        - Geometría válida
        - Dimensiones positivas
        - Materiales con coeficientes válidos
        - Posiciones dentro de límites
        """
        # Validar geometría
        if not self.geometry:
            raise ValueError("Geometría es requerida")
        
        if self.geometry.type not in ["box", "room_2d"]:
            raise ValueError(f"Tipo de geometría '{self.geometry.type}' no soportado")
        
        # Validar dimensiones para box
        if self.geometry.type == "box":
            dims = self.geometry.dimensions
            if dims.length <= 0 or dims.width <= 0 or dims.height <= 0:
                raise ValueError(
                    f"Dimensiones inválidas: "
                    f"length={dims.length}, width={dims.width}, height={dims.height}"
                )
        
        # Validar materiales
        if self.materials:
            for material in self.materials:
                self._validate_material(material)
        
        # Validar posiciones dentro de límites
        self._validate_positions_in_bounds()
    
    def _validate_material(self, material: MaterialAssignment) -> None:
        """
        Valida un material individual.
        
        Args:
            material: MaterialAssignment a validar
        
        Raises:
            ValueError: Si el material no tiene coeficientes de absorción
        """
        if hasattr(material, 'absorption'):
            if material.absorption is None:
                raise ValueError("Material must have absorption coefficients")
    
    def _validate_positions_in_bounds(self) -> None:
        """
        Valida que fuentes y receptores estén dentro de los límites de la sala.
        
        Raises:
            ValueError: Si alguna posición está fuera de límites
        """
        from app.core.acoustics import validate_position_in_bounds
        
        if self.geometry.type == "box":
            dims = self.geometry.dimensions
            bounds = (
                (0, dims.width),   # X: ancho (0 a width)
                (0, dims.height),  # Y: altura (0 a height)
                (0, dims.length)   # Z: largo (0 a length)
            )
            
            # Validar fuentes
            for source in self.sources:
                pos = source.position
                validate_position_in_bounds(
                    (pos.x, pos.y, pos.z),
                    bounds,
                    f"Source '{source.id}'"
                )
            
            # Validar receptores
            for receiver in self.receivers:
                pos = receiver.position
                validate_position_in_bounds(
                    (pos.x, pos.y, pos.z),
                    bounds,
                    f"Receiver '{receiver.id}'"
                )
        
        elif self.geometry.type == "room_2d":
            if self.sources or self.receivers:
                print("⚠️  Advertencia: Validación de bounds para Room2D no implementada aún")
    
    @abstractmethod
    def _validate_specific(self) -> None:
        """
        Validaciones específicas del simulador concreto.
        
        Debe ser implementado por cada simulador para validar
        sus requerimientos particulares.
        """
        pass
    
    @abstractmethod
    def _run_simulation(self) -> Dict:
        """
        Ejecuta la simulación específica.
        
        Debe ser implementado por cada simulador.
        
        Returns:
            Diccionario con resultados crudos
        """
        pass
    
    @abstractmethod
    def _process_results(self, raw_results: Dict) -> SimulationResult:
        """
        Procesa resultados crudos y los empaqueta en SimulationResult.
        
        Debe ser implementado por cada simulador.
        
        Args:
            raw_results: Diccionario con datos crudos de simulación
        
        Returns:
            SimulationResult con estructura estándar
        """
        pass
    
    @abstractmethod
    def get_simulation_type(self) -> SimulationType:
        """
        Retorna el tipo de simulación de este simulador.
        
        Returns:
            SimulationType enum
        """
        pass
    
    def get_info(self) -> Dict:
        """
        Obtiene información descriptiva del simulador.
        
        Returns:
            Dict con metadata del simulador
        """
        return {
            "type": self.get_simulation_type().value,
            "name": self.__class__.__name__,
            "description": self.__class__.__doc__.strip() if self.__class__.__doc__ else "",
            "requires_sources": bool(self.sources),
            "requires_receivers": bool(self.receivers),
            "validated": self._validated
        }
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(type={self.get_simulation_type().value})"


# ============================================================================
# CLASE BASE PARA SIMULADORES ANALÍTICOS (RT60)
# ============================================================================

class AnalyticSimulator(BaseSimulator):
    """
    Clase base para simuladores analíticos (RT60).
    
    Proporciona métodos helper comunes para cálculos RT60:
    - Cálculo de volumen según geometría
    - Cálculo de absorción total por frecuencia
    - Obtención de bandas de frecuencia
    - Validación de requests
    
    Los simuladores concretos (Sabine, Eyring, M-S) heredan de esta clase
    e implementan el método `simulate()`.
    """
    
    @property
    @abstractmethod
    def engine_name(self) -> str:
        """Nombre del motor de simulación (ej: 'sabine_formula')"""
        pass
    
    @property
    @abstractmethod
    def simulation_type(self) -> SimulationType:
        """Tipo de simulación (ej: SimulationType.RT60_SABINE)"""
        pass
    
    @abstractmethod
    def simulate(self) -> RT60Results:
        """
        Método principal de simulación.
        
        Debe ser implementado por cada simulador concreto.
        
        Returns:
            RT60Results con tiempos de reverberación
        """
        pass
    
    def _validate_specific(self) -> None:
        """
        Validaciones específicas para simuladores analíticos.
        
        Los analíticos NO requieren sources ni receivers.
        """
        volume = self.get_room_volume()
        if volume <= 0:
            raise ValueError(f"Volumen inválido: {volume} m³")
    
    def _run_simulation(self) -> Dict:
        """
        Ejecuta la simulación y retorna diccionario crudo.
        
        Llama al método `simulate()` y convierte RT60Results a dict.
        """
        result = self.simulate()
        return result.model_dump()
    
    def _process_results(self, raw_results: Dict) -> SimulationResult:
        """
        Procesa resultados crudos y empaqueta en SimulationResult.
        """
        return SimulationResult(
            simulation_type=self.simulation_type,
            success=True,
            status=SimulationStatus.SUCCESS,
            data=raw_results,
            metadata={
                "simulation_type": self.simulation_type,
                "engine": self.engine_name,
                "warnings": self._generate_recommendations(raw_results)
            }
        )
    
    def get_simulation_type(self) -> SimulationType:
        """Retorna el tipo de simulación."""
        return self.simulation_type
    
    def validate_request(self) -> None:
        """Alias de validate() para claridad."""
        if not self._validated:
            self.validate()
    
    # ========================================================================
    # MÉTODOS HELPER PARA CÁLCULOS
    # ========================================================================
    
    def get_room_volume(self) -> float:
        """
        Calcula el volumen de la sala según tipo de geometría.
        
        Returns:
            Volumen en m³
        """
        geom = self.geometry
        
        if geom.type == "box":
            dims = geom.dimensions
            return dims.length * dims.width * dims.height
        
        elif geom.type == "room_2d":
            floor_area = geom.estimate_floor_area()
            return floor_area * geom.room_height
        
        raise NotImplementedError(f"Geometría '{geom.type}' no soportada")
    
    def get_room_surface_area(self) -> float:
        """
        Calcula el área superficial total de la sala.
        
        Returns:
            Área en m²
        """
        geom = self.geometry
        
        if geom.type == "box":
            dims = geom.dimensions
            return 2 * (
                dims.length * dims.width +   # Piso + Techo
                dims.length * dims.height +  # Paredes largas
                dims.width * dims.height     # Paredes cortas
            )
        
        elif geom.type == "room_2d":
            walls_area = geom.total_wall_area()
            floor_area = geom.estimate_floor_area()
            return walls_area + (2 * floor_area)
        
        raise NotImplementedError(f"Geometría '{geom.type}' no soportada")
    
    def calculate_total_absorption(
        self,
        frequency: str
    ) -> Tuple[float, float]:
        """
        Calcula absorción total para una frecuencia.
        
        Absorción Total (Sabins) = Σ(Área_i × α_i)
        
        Args:
            frequency: Frecuencia como string ("125", "1k", etc.)
            
        Returns:
            Tupla (absorción_total, área_total)
        """
        if not self.materials:
            total_area = self.get_room_surface_area()
            default_alpha = 0.1
            return (total_area * default_alpha, total_area)
        
        total_absorption = 0.0
        total_area = 0.0
        
        for material in self.materials:
            alpha = self._get_absorption_coefficient(material, frequency)
            area = self._calculate_material_area(material)
            
            total_absorption += area * alpha
            total_area += area
        
        return (total_absorption, total_area)
    
    def _get_absorption_coefficient(
        self,
        material: MaterialAssignment,
        frequency: str
    ) -> float:
        """
        Obtiene coeficiente de absorción para una frecuencia.
        
        Args:
            material: MaterialAssignment con coeficientes
            frequency: Frecuencia como string
            
        Returns:
            Coeficiente de absorción (0-1)
        """
        if not hasattr(material, 'absorption'):
            return 0.1
        
        absorption = material.absorption
        
        freq_map = {
            "125": "hz_125",
            "250": "hz_250",
            "500": "hz_500",
            "1k": "hz_1k",
            "1000": "hz_1k",
            "2k": "hz_2k",
            "2000": "hz_2k",
            "4k": "hz_4k",
            "4000": "hz_4k",
            "8k": "hz_8k" if hasattr(absorption, 'hz_8k') else "hz_4k"
        }
        
        attr_name = freq_map.get(frequency)
        if attr_name and hasattr(absorption, attr_name):
            return getattr(absorption, attr_name)
        
        return 0.1
    
    def _calculate_material_area(self, material: MaterialAssignment) -> float:
        """
        Calcula el área de una superficie con material asignado.
        
        CORREGIDO: Mapeo completo para todas las combinaciones posibles.
        
        Args:
            material: MaterialAssignment con face_id
            
        Returns:
            Área en m²
        """
        if not hasattr(material, 'face_id') or not material.face_id:
            return 0.0
        
        face_id = material.face_id
        geom = self.geometry
        
        if geom.type == "box":
            dims = geom.dimensions
            l, w, h = dims.length, dims.width, dims.height
            
            # Mapeo por element_type y element_id/face_name
            if face_id.element_type == "room":
                if face_id.face_name in ["floor"]:
                    return l * w
                elif face_id.face_name in ["ceiling"]:
                    return l * w
            
            elif face_id.element_type == "wall":
                # Paredes norte/sur (perpendiculares al eje Z, paralelas a X)
                if face_id.element_id in ["north", "south"]:
                    return w * h
                # Paredes este/oeste (perpendiculares al eje X, paralelas a Z)
                elif face_id.element_id in ["east", "west"]:
                    return l * h
                # Fallback: usar face_name si element_id no coincide
                elif face_id.face_name in ["front", "back", "front_wall", "back_wall"]:
                    return w * h
                elif face_id.face_name in ["left", "right", "left_wall", "right_wall"]:
                    return l * h
            
            # Fallback genérico por face_name (compatibilidad legacy)
            face_name_areas = {
                "floor": l * w,
                "ceiling": l * w,
                "front": w * h,
                "back": w * h,
                "left": l * h,
                "right": l * h,
                "front_wall": w * h,
                "back_wall": w * h,
                "left_wall": l * h,
                "right_wall": l * h,
                "north": w * h,
                "south": w * h,
                "east": l * h,
                "west": l * h,
                "walls": 2 * (l * h + w * h)
            }
            
            return face_name_areas.get(face_id.face_name, 0.0)
        
        elif geom.type == "room_2d":
            if face_id.element_type == "room":
                if face_id.face_name in ["floor", "ceiling"]:
                    return geom.estimate_floor_area()
            
            elif face_id.element_type == "wall":
                wall = geom.get_wall_by_id(face_id.element_id)
                if wall:
                    return wall.area()
            
            return 0.0
        
        return 0.0
    
    def get_frequency_bands(self) -> List[str]:
        """
        Obtiene las bandas de frecuencia a simular.
        
        Returns:
            Lista de frecuencias como strings
        """
        return self.params.get(
            "frequency_bands",
            ["125", "250", "500", "1k", "2k", "4k"]
        )
    
    def _generate_recommendations(self, results: Dict) -> List[str]:
        """
        Genera recomendaciones basadas en RT60.
        
        Args:
            results: Diccionario con resultados
            
        Returns:
            Lista de recomendaciones textuales
        """
        recommendations = []
        avg_rt60 = results.get("average_rt60", 0)
        
        if avg_rt60 < 0.3:
            recommendations.append(
                "⚠️ RT60 muy bajo (<0.3s). Sala muy absorbente, "
                "ideal para grabación de voz pero puede sonar 'muerta'."
            )
        elif 0.3 <= avg_rt60 < 0.6:
            recommendations.append(
                "✅ RT60 óptimo (0.3-0.6s) para estudio de grabación/mezcla profesional."
            )
        elif 0.6 <= avg_rt60 < 1.0:
            recommendations.append(
                "⚠️ RT60 moderado-alto (0.6-1.0s). "
                "Adecuado para música pero considere tratamiento adicional para grabación."
            )
        else:
            recommendations.append(
                "❌ RT60 muy alto (>1.0s). Sala muy reverberante, "
                "requiere tratamiento acústico significativo."
            )
        
        rt60_by_band = results.get("rt60_by_band", {})
        if rt60_by_band:
            low_freq = rt60_by_band.get("125", 0)
            high_freq = rt60_by_band.get("4k", 0)
            
            if low_freq > high_freq * 1.5:
                recommendations.append(
                    "📊 Bajas frecuencias con RT60 mayor que altas. "
                    "Considere agregar trampas de graves en esquinas."
                )
            elif high_freq > low_freq * 1.5:
                recommendations.append(
                    "📊 Altas frecuencias con RT60 mayor que bajas. "
                    "Sala con exceso de reflexión en agudos."
                )
        
        return recommendations