# app/models/responses/rt60.py
"""
Modelos de response para simulaciones RT60.

Este módulo define:
- RT60Results: Resultados por banda de frecuencia
- RT60Response: Response completa con metadata
"""

from typing import Dict, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.enums import SimulationType
from app.models.responses.common import BaseResponse, SimulationMetadata


# ============================================================================
# RESULTADOS RT60
# ============================================================================

class RT60Results(BaseModel):
    """
    Resultados de simulación RT60.
    
    Contiene tiempos de reverberación por banda de frecuencia
    y el promedio general.
    
    RT60: Tiempo que tarda el sonido en decaer 60 dB desde
    el nivel inicial hasta el ruido de fondo.
    
    Interpretación:
    - RT60 < 0.5s: Sala muy seca (poco reverberante)
    - RT60 = 0.5-1.0s: Bueno para palabra (iglesias)
    - RT60 = 1.0-2.0s: Bueno para música clásica
    - RT60 > 2.0s: Muy reverberante (catedrales)
    """
    rt60_by_band: Dict[str, float] = Field(
        ...,
        description="RT60 por banda de frecuencia en segundos"
    )
    average_rt60: float = Field(
        ...,
        ge=0.0,
        description="RT60 promedio en segundos"
    )
    
    # Información adicional opcional
    volume: Optional[float] = Field(
        None,
        description="Volumen de la sala en m³"
    )
    surface_area: Optional[float] = Field(
        None,
        description="Área superficial total en m²"
    )
    absorption_average: Optional[float] = Field(
        None,
        description="Coeficiente de absorción promedio ponderado"
    )
    
    @field_validator('rt60_by_band')
    @classmethod
    def validate_rt60_values(cls, v: Dict[str, float]) -> Dict[str, float]:
        """
        Valida que los valores de RT60 sean razonables.
        
        - Todos deben ser >= 0
        - Ninguno debe ser infinito
        - Warning si alguno es muy alto (> 10s)
        """
        for freq, rt60 in v.items():
            if rt60 < 0:
                raise ValueError(f"RT60 at {freq} Hz cannot be negative: {rt60}")
            
            if rt60 == float('inf'):
                raise ValueError(f"RT60 at {freq} Hz is infinite (zero absorption)")
            
            # No lanzar error, pero podría loguear warning
            if rt60 > 10.0:
                # En producción: logger.warning(f"Very high RT60 at {freq}: {rt60}s")
                pass
        
        return v
    
    def get_rt60_for_frequency(self, freq: str) -> float | None:
        """
        Obtiene RT60 para una frecuencia específica.
        
        Args:
            freq: Frecuencia como string ("125", "1k", etc.)
            
        Returns:
            RT60 en segundos o None si no existe
        """
        # Normalizar "1000" → "1k", "2000" → "2k", etc.
        normalized_freq = freq
        if freq == "1000":
            normalized_freq = "1k"
        elif freq == "2000":
            normalized_freq = "2k"
        elif freq == "4000":
            normalized_freq = "4k"
        elif freq == "8000":
            normalized_freq = "8k"
        
        return self.rt60_by_band.get(normalized_freq)
    
    def is_suitable_for_speech(self) -> bool:
        """
        Evalúa si el RT60 es adecuado para inteligibilidad de palabra.
        
        Criterio: RT60 promedio entre 0.5 y 1.2 segundos.
        
        Returns:
            True si es adecuado para palabra
        """
        return 0.5 <= self.average_rt60 <= 1.2
    
    def is_suitable_for_music(self) -> bool:
        """
        Evalúa si el RT60 es adecuado para música.
        
        Criterio: RT60 promedio entre 1.0 y 2.0 segundos.
        
        Returns:
            True si es adecuado para música
        """
        return 1.0 <= self.average_rt60 <= 2.0
    
    def get_frequency_balance(self) -> str:
        """
        Analiza el balance tonal basado en RT60 por frecuencias.
        
        Compara RT60 en bajas (125-500 Hz) vs altas (2k-4k Hz).
        
        Returns:
            "balanced", "bass_heavy", "bright", o "unknown"
        """
        low_freqs = ["125", "250", "500"]
        high_freqs = ["2k", "4k"]
        
        # Calcular promedios
        low_rt60s = [self.rt60_by_band.get(f) for f in low_freqs if f in self.rt60_by_band]
        high_rt60s = [self.rt60_by_band.get(f) for f in high_freqs if f in self.rt60_by_band]
        
        if not low_rt60s or not high_rt60s:
            return "unknown"
        
        low_avg = sum(low_rt60s) / len(low_rt60s)
        high_avg = sum(high_rt60s) / len(high_rt60s)
        
        ratio = low_avg / high_avg if high_avg > 0 else 1.0
        
        if ratio > 1.2:
            return "bass_heavy"  # Más reverberación en bajas
        elif ratio < 0.8:
            return "bright"  # Más reverberación en altas
        else:
            return "balanced"
    
    def to_summary_dict(self) -> Dict[str, str | float]:
        """
        Genera un resumen legible de los resultados.
        
        Returns:
            Diccionario con resumen interpretado
        """
        return {
            "average_rt60_seconds": round(self.average_rt60, 2),
            "suitable_for_speech": self.is_suitable_for_speech(),
            "suitable_for_music": self.is_suitable_for_music(),
            "frequency_balance": self.get_frequency_balance(),
            "recommendation": self._get_recommendation()
        }
    
    def _get_recommendation(self) -> str:
        """Genera recomendación basada en RT60"""
        if self.average_rt60 < 0.5:
            return "Sala muy seca. Considere reducir absorción o agregar difusión."
        elif self.average_rt60 < 0.8:
            return "Excelente para palabra. Buena inteligibilidad."
        elif self.average_rt60 < 1.2:
            return "Bueno para palabra y música amplificada."
        elif self.average_rt60 < 2.0:
            return "Ideal para música clásica. Puede requerir refuerzo de palabra."
        else:
            return "Muy reverberante. Recomendable agregar absorción."
    
    class Config:
        json_schema_extra = {
            "example": {
                "rt60_by_band": {
                    "125": 1.45,
                    "250": 1.32,
                    "500": 1.18,
                    "1k": 1.05,
                    "2k": 0.92,
                    "4k": 0.85
                },
                "average_rt60": 1.13,
                "volume": 600.0,
                "surface_area": 520.0,
                "absorption_average": 0.18
            }
        }


# ============================================================================
# RESULTADOS RT60 POR PAR FUENTE-RECEPTOR (ISM)
# ============================================================================

class SourceReceiverRT60(BaseModel):
    """
    Resultados RT60 para un par específico fuente-receptor.
    
    Usado en simulaciones ISM donde se mide RT60 para
    cada combinación de speaker y micrófono.
    """
    source_id: str = Field(
        ...,
        description="ID de la fuente sonora"
    )
    receiver_id: str = Field(
        ...,
        description="ID del punto de medición"
    )
    rt60_by_band: Dict[str, float] = Field(
        ...,
        description="RT60 por banda de frecuencia en segundos"
    )
    average_rt60: float = Field(
        ...,
        description="RT60 promedio en segundos"
    )
    distance: Optional[float] = Field(
        None,
        description="Distancia directa fuente-receptor en metros"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "source_id": "speaker_1",
                "receiver_id": "mic_center",
                "rt60_by_band": {
                    "125": 1.42,
                    "250": 1.28,
                    "500": 1.15,
                    "1k": 1.02,
                    "2k": 0.89,
                    "4k": 0.82
                },
                "average_rt60": 1.10,
                "distance": 8.5
            }
        }


class DetailedRT60Results(RT60Results):
    """
    Resultados RT60 detallados con información por par fuente-receptor.
    
    Extiende RT60Results para incluir mediciones individuales.
    Usado cuando hay múltiples sources y receivers (ISM).
    """
    source_receiver_pairs: list[SourceReceiverRT60] = Field(
        default_factory=list,
        description="RT60 por cada par fuente-receptor"
    )
    
    def get_rt60_for_pair(
        self,
        source_id: str,
        receiver_id: str
    ) -> SourceReceiverRT60 | None:
        """
        Obtiene RT60 para un par específico.
        
        Args:
            source_id: ID de la fuente
            receiver_id: ID del receptor
            
        Returns:
            SourceReceiverRT60 o None si no existe
        """
        for pair in self.source_receiver_pairs:
            if pair.source_id == source_id and pair.receiver_id == receiver_id:
                return pair
        return None
    
    class Config:
        json_schema_extra = {
            "example": {
                "rt60_by_band": {
                    "125": 1.45,
                    "250": 1.32,
                    "1k": 1.05,
                    "2k": 0.92,
                    "4k": 0.85
                },
                "average_rt60": 1.13,
                "source_receiver_pairs": [
                    {
                        "source_id": "speaker_1",
                        "receiver_id": "mic_center",
                        "rt60_by_band": {"125": 1.42, "1k": 1.02},
                        "average_rt60": 1.10,
                        "distance": 8.5
                    }
                ]
            }
        }


# ============================================================================
# RESPONSE COMPLETA RT60
# ============================================================================

class RT60Response(BaseResponse[RT60Results]):
    """
    Response completa para simulación RT60.
    
    Incluye:
    - Status de la simulación
    - Resultados RT60
    - Metadata de ejecución
    
    Type: BaseResponse parametrizado con RT60Results
    """
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "data": {
                    "rt60_by_band": {
                        "125": 1.45,
                        "250": 1.32,
                        "500": 1.18,
                        "1k": 1.05,
                        "2k": 0.92,
                        "4k": 0.85
                    },
                    "average_rt60": 1.13,
                    "volume": 600.0,
                    "surface_area": 520.0,
                    "absorption_average": 0.18
                },
                "metadata": {
                    "simulation_type": "rt60_sabine",
                    "engine": "sabine_formula",
                    "execution_time_ms": 42.5,
                    "timestamp": "2025-11-05T12:00:00Z",
                    "version": "1.0.0",
                    "warnings": []
                },
                "message": None
            }
        }


class DetailedRT60Response(BaseResponse[DetailedRT60Results]):
    """
    Response completa para simulación RT60 con detalles por pares.
    
    Usado cuando se simulan múltiples sources/receivers con ISM.
    """
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "data": {
                    "rt60_by_band": {
                        "125": 1.45,
                        "1k": 1.05,
                        "4k": 0.85
                    },
                    "average_rt60": 1.13,
                    "source_receiver_pairs": [
                        {
                            "source_id": "speaker_1",
                            "receiver_id": "mic_center",
                            "rt60_by_band": {"125": 1.42, "1k": 1.02},
                            "average_rt60": 1.10
                        }
                    ]
                },
                "metadata": {
                    "simulation_type": "rt60_ism",
                    "engine": "pyroomacoustics_ism",
                    "execution_time_ms": 1250.0,
                    "timestamp": "2025-11-05T12:00:00Z",
                    "version": "1.0.0"
                }
            }
        }


# ============================================================================
# HELPERS
# ============================================================================

def create_rt60_response(
    rt60_by_band: Dict[str, float],
    simulation_type: SimulationType,
    engine: str,
    execution_time_ms: float,
    volume: float | None = None,
    surface_area: float | None = None,
    absorption_average: float | None = None
) -> RT60Response:
    """
    Helper para crear RT60Response rápidamente.
    
    Args:
        rt60_by_band: RT60 por frecuencia
        simulation_type: Tipo de simulación
        engine: Motor usado
        execution_time_ms: Tiempo de ejecución
        volume: Volumen de la sala (opcional)
        surface_area: Área superficial (opcional)
        absorption_average: Absorción promedio (opcional)
        
    Returns:
        RT60Response completa
    """
    from app.models.responses.common import create_success_response
    
    # Calcular RT60 promedio
    average_rt60 = sum(rt60_by_band.values()) / len(rt60_by_band)
    
    results = RT60Results(
        rt60_by_band=rt60_by_band,
        average_rt60=average_rt60,
        volume=volume,
        surface_area=surface_area,
        absorption_average=absorption_average
    )
    
    return create_success_response(
        data=results,
        simulation_type=simulation_type,
        engine=engine,
        execution_time_ms=execution_time_ms
    )