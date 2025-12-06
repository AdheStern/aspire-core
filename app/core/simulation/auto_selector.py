# app/core/simulation/auto_selector.py

"""
Selector automático de simuladores.

Analiza características del proyecto y elige el simulador óptimo
basado en prioridad del usuario y contexto técnico.
"""

from typing import Dict, List, Tuple
from dataclasses import dataclass

from app.schemas.enums import SimulationType


@dataclass
class SelectionCriteria:
    """Criterios para selección de simulador."""
    room_volume: float
    room_ratio: float  # max_dim / min_dim
    n_sources: int
    n_receivers: int
    has_sources: bool
    has_receivers: bool
    has_materials: bool
    priority: str  # fast | balanced | precise
    requested_analyses: List[str]


class AutoSimulatorSelector:
    """
    Selecciona automáticamente el mejor simulador basado en contexto.
    
    FILOSOFÍA:
    - Backend tiene el conocimiento técnico
    - Frontend provee intención del usuario
    - Sistema elige el balance óptimo
    """
    
    def __init__(self):
        self.selection_reason = ""
        self.alternatives = []
    
    def select_optimal_simulator(
        self,
        geometry,
        materials: List,
        sources: List,
        receivers: List,
        priority: str = "balanced",
        requested_analyses: List[str] = None
    ) -> SimulationType:
        """
        Lógica de selección automática.
        
        Args:
            geometry: Geometría de la sala
            materials: Lista de materiales
            sources: Lista de fuentes
            receivers: Lista de receptores
            priority: fast | balanced | precise
            requested_analyses: Análisis solicitados
            
        Returns:
            SimulationType seleccionado
        """
        
        criteria = self._analyze_project(
            geometry, materials, sources, receivers, priority, requested_analyses
        )
        
        # DECISIÓN PRINCIPAL
        
        # CASO 1: Solo geometría, sin equipos
        if not criteria.has_sources and not criteria.has_receivers:
            return self._select_for_geometry_only(criteria)
        
        # CASO 2: Usuario quiere velocidad
        if criteria.priority == "fast":
            return self._select_for_speed(criteria)
        
        # CASO 3: Usuario quiere máxima precisión
        if criteria.priority == "precise":
            return self._select_for_precision(criteria)
        
        # CASO 4: Balance (DEFAULT)
        return self._select_balanced(criteria)
    
    def _select_for_geometry_only(self, criteria: SelectionCriteria) -> SimulationType:
        """Solo geometría y materiales → RT60 rápido."""
        
        if criteria.room_volume < 500:
            self.selection_reason = "Sala pequeña sin equipos → Eyring (más preciso que Sabine)"
            return SimulationType.RT60_EYRING
        else:
            self.selection_reason = "Sala grande sin equipos → Millington-Sette (absorción no uniforme)"
            return SimulationType.RT60_MILLINGTON_SETTE
    
    def _select_for_speed(self, criteria: SelectionCriteria) -> SimulationType:
        """Prioridad: Velocidad."""
        
        if not criteria.has_sources:
            self.selection_reason = "Velocidad + sin equipos → Sabine (50ms)"
            return SimulationType.RT60_SABINE
        
        if "coverage" in criteria.requested_analyses:
            self.selection_reason = "Velocidad + cobertura → Coverage simulator"
            return SimulationType.COVERAGE
        
        self.selection_reason = "Velocidad + análisis básico → RT60 Eyring"
        return SimulationType.RT60_EYRING
    
    def _select_for_precision(self, criteria: SelectionCriteria) -> SimulationType:
        """Prioridad: Máxima precisión."""
        
        # Modo experto: ejecutar múltiples simuladores
        if criteria.n_receivers > 0:
            self.selection_reason = (
                "Precisión máxima + receptores → Ray Tracing Pyroomacoustics "
                "(RT60 preciso + STI + análisis completo)"
            )
            return SimulationType.RAY_TRACING_PYROOMACOUSTICS
        
        self.selection_reason = "Precisión máxima → Pyroomacoustics RT60 (ISM)"
        return SimulationType.RT60_PYROOMACOUSTICS
    
    def _select_balanced(self, criteria: SelectionCriteria) -> SimulationType:
        """
        Balance entre velocidad y precisión (DEFAULT).
        
        Este es el modo más común (90% de usuarios).
        """
        
        # Sin equipos → RT60 básico pero preciso
        if not criteria.has_sources:
            if criteria.room_volume < 1000:
                self.selection_reason = (
                    "Balance + sala mediana → Pyroomacoustics RT60 "
                    "(2s, muy preciso)"
                )
                return SimulationType.RT60_PYROOMACOUSTICS
            else:
                self.selection_reason = (
                    "Balance + sala grande → Millington-Sette "
                    "(70ms, suficientemente preciso)"
                )
                return SimulationType.RT60_MILLINGTON_SETTE
        
        # Con equipos pero sin receptores → Coverage
        if criteria.has_sources and not criteria.has_receivers:
            self.selection_reason = (
                "Balance + speakers sin receptores → Coverage "
                "(mapa de calor SPL, 5s)"
            )
            return SimulationType.COVERAGE
        
        # Con equipos Y receptores → Análisis completo
        if criteria.has_sources and criteria.has_receivers:
            
            # Sala pequeña/mediana → Ray Pyroom (mejor balance)
            if criteria.room_volume < 1000 and criteria.n_sources <= 4:
                self.selection_reason = (
                    "Balance + sala mediana + equipos → Ray Tracing Pyroomacoustics "
                    "(RT60 + SPL + STI en 3-5s)"
                )
                self.alternatives = [
                    ("Ray Basic", "Si necesitas directividad avanzada"),
                    ("Coverage", "Si prefieres mapa de calor completo")
                ]
                return SimulationType.RAY_TRACING_PYROOMACOUSTICS
            
            # Sala grande → Coverage + RT60
            else:
                self.selection_reason = (
                    "Balance + sala grande → Coverage "
                    "(cobertura completa en 5-10s)"
                )
                self.alternatives = [
                    ("Ray Pyroom", "Para análisis más detallado (más lento)")
                ]
                return SimulationType.COVERAGE
        
        # Fallback
        self.selection_reason = "Default → Ray Tracing Pyroomacoustics"
        return SimulationType.RAY_TRACING_PYROOMACOUSTICS
    
    def _analyze_project(
        self, geometry, materials, sources, receivers, priority, analyses
    ) -> SelectionCriteria:
        """Extrae características del proyecto."""
        
        volume = geometry.dimensions.volume()
        dims = geometry.dimensions
        ratio = max(dims.length, dims.width, dims.height) / \
                min(dims.length, dims.width, dims.height)
        
        return SelectionCriteria(
            room_volume=volume,
            room_ratio=ratio,
            n_sources=len(sources),
            n_receivers=len(receivers),
            has_sources=len(sources) > 0,
            has_receivers=len(receivers) > 0,
            has_materials=len(materials) > 0,
            priority=priority,
            requested_analyses=analyses or []
        )
    
    def get_selection_reason(self) -> str:
        """Retorna explicación de por qué se eligió este simulador."""
        return self.selection_reason
    
    def get_alternatives(self) -> List[Tuple[str, str]]:
        """Retorna simuladores alternativos sugeridos."""
        return self.alternatives