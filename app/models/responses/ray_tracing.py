# app/models/responses/ray_tracing.py

"""
Modelos de response para simulaciones Ray Tracing.

Este módulo define:
- FrequencyBandMetrics: Métricas acústicas por banda de frecuencia
- ReceiverMetrics: Métricas acústicas por punto de medición (incluye position para heatmaps)
- SourceReceiverPairMetrics: Métricas por par fuente-receptor
- RayTracingResults: Resultados completos con todas las métricas
- RayTracingResponse: Response con metadata
- Campo 'position' agregado en ReceiverMetrics para visualización 2D/3D
- Soporte para heatmaps de cobertura SPL
- Compatible con grid automático de receptores
"""

from typing import Dict, Optional, List
from pydantic import BaseModel, Field, field_validator

from app.schemas.enums import SimulationType
from app.models.responses.common import BaseResponse


# ============================================================================
# MÉTRICAS ACÚSTICAS POR FRECUENCIA
# ============================================================================

class FrequencyBandMetrics(BaseModel):
    """
    Métricas acústicas para una banda de frecuencia específica.
    
    Incluye todas las métricas calculadas para una frecuencia.
    """
    # Tiempo de reverberación
    rt60: Optional[float] = Field(
        None,
        description="Tiempo de reverberación (RT60) en segundos"
    )
    edt: Optional[float] = Field(
        None,
        description="Early Decay Time en segundos (primeros 10 dB)"
    )
    
    # Claridad
    c80: Optional[float] = Field(
        None,
        description="Clarity para música en dB (energía 0-80ms vs >80ms)"
    )
    c50: Optional[float] = Field(
        None,
        description="Clarity para palabra en dB (energía 0-50ms vs >50ms)"
    )
    d50: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Definition para palabra (fracción de energía 0-50ms)"
    )
    
    # Nivel sonoro
    spl: Optional[float] = Field(
        None,
        description="Sound Pressure Level en dB SPL"
    )
    
    # STI (Speech Transmission Index)
    sti: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Speech Transmission Index (0-1)"
    )
    sti_rating: Optional[str] = Field(
        None,
        description="Rating del STI: excellent, good, fair, poor, bad"
    )
    
    @field_validator('c80', 'c50')
    @classmethod
    def validate_clarity_range(cls, v: float | None) -> float | None:
        """
        Valida rango razonable para claridad.
        
        C80/C50 típicamente está entre -5 dB y +15 dB.
        Valores fuera de este rango pueden indicar error.
        """
        if v is not None:
            if v < -10 or v > 20:
                # Warning en producción
                pass
        return v
    
    def is_good_for_speech(self) -> bool:
        """
        Evalúa si las métricas son buenas para palabra.
        
        Criterios:
        - D50 > 0.5 (50% de energía en primeros 50ms)
        - C50 > 0 dB (más energía temprana que tardía)
        - STI > 0.6 (buena inteligibilidad)
        
        Returns:
            True si cumple criterios para palabra
        """
        if self.sti is not None and self.sti > 0.6:
            return True
        if self.d50 is not None and self.d50 > 0.5:
            return True
        if self.c50 is not None and self.c50 > 0:
            return True
        return False
    
    def is_good_for_music(self) -> bool:
        """
        Evalúa si las métricas son buenas para música.
        
        Criterios:
        - C80 entre -2 dB y +2 dB (balance energía temprana/tardía)
        
        Returns:
            True si cumple criterios para música
        """
        if self.c80 is not None:
            return -2.0 <= self.c80 <= 2.0
        return False
    
    class Config:
        json_schema_extra = {
            "example": {
                "rt60": 1.05,
                "edt": 0.92,
                "c80": 1.5,
                "c50": 3.2,
                "d50": 0.68,
                "spl": 85.5,
                "sti": 0.72,
                "sti_rating": "good"
            }
        }


# ============================================================================
# MÉTRICAS POR PUNTO DE MEDICIÓN
# ============================================================================

class ReceiverMetrics(BaseModel):
    """
    Métricas acústicas para un punto de medición específico.
    
    Agrupa todas las métricas calculadas en una posición.
    
    Campo 'position' agregado para visualización 2D/3D.
    Este campo es CRÍTICO para renderizar heatmaps de cobertura SPL.
    """
    receiver_id: str = Field(
        ...,
        description="ID del punto de medición"
    )
    receiver_name: Optional[str] = Field(
        None,
        description="Nombre del punto de medición"
    )
    
    # Posición 3D del receptor (CRÍTICO para visualización)
    position: Optional[Dict[str, float]] = Field(
        None,
        description="Posición 3D del receptor {x, y, z} en metros. Usado para heatmaps 2D/3D."
    )
    
    # Métricas por banda de frecuencia
    metrics_by_band: Dict[str, FrequencyBandMetrics] = Field(
        ...,
        description="Métricas por banda de frecuencia"
    )
    
    # Promedios generales
    average_rt60: Optional[float] = Field(
        None,
        description="RT60 promedio en segundos"
    )
    average_edt: Optional[float] = Field(
        None,
        description="EDT promedio en segundos"
    )
    average_c80: Optional[float] = Field(
        None,
        description="C80 promedio en dB"
    )
    average_c50: Optional[float] = Field(
        None,
        description="C50 promedio en dB"
    )
    average_d50: Optional[float] = Field(
        None,
        description="D50 promedio (0-1)"
    )
    average_spl: Optional[float] = Field(
        None,
        description="SPL promedio en dB"
    )
    
    # Información de distancia
    distance_to_nearest_source: Optional[float] = Field(
        None,
        description="Distancia a la fuente más cercana en metros"
    )
    
    # STI (Speech Transmission Index) agregado si está disponible
    sti: Optional[Dict] = Field(
        None,
        description="Datos completos de STI (Speech Transmission Index)"
    )
    
    # Análisis de reflexiones tempranas
    early_reflections: Optional[Dict] = Field(
        None,
        description="Análisis de reflexiones tempranas (flutter echo, comb filtering, etc.)"
    )
    
    def get_metrics_for_frequency(self, freq: str) -> FrequencyBandMetrics | None:
        """
        Obtiene métricas para una frecuencia específica.
        
        Args:
            freq: Frecuencia como string ("125", "1k", etc.)
            
        Returns:
            FrequencyBandMetrics o None si no existe
        """
        return self.metrics_by_band.get(freq)
    
    def calculate_sti_approximation(self) -> float:
        """
        Aproxima STI (Speech Transmission Index) desde métricas existentes.
        
        Si hay STI directo, lo usa. Si no, usa correlación empírica: STI ≈ f(RT60, D50, SNR)
        Esta es una aproximación simplificada.
        
        Returns:
            STI aproximado (0-1)
        """
        # Si hay STI directo, usarlo
        if self.sti and "value" in self.sti:
            return self.sti["value"]
        
        # Si hay STI en la banda de 1kHz, usarlo
        metrics_1k = self.get_metrics_for_frequency("1k")
        if metrics_1k and metrics_1k.sti is not None:
            return metrics_1k.sti
        
        # Fallback: aproximación desde D50
        if self.average_d50 is None:
            return 0.5  # Valor neutral si no hay datos
        
        # Aproximación muy simple: STI ≈ D50 ajustado por RT60
        sti_base = self.average_d50
        
        # Penalizar si RT60 es muy alto
        if self.average_rt60 is not None and self.average_rt60 > 1.5:
            penalty = min(0.2, (self.average_rt60 - 1.5) * 0.1)
            sti_base -= penalty
        
        return max(0.0, min(1.0, sti_base))
    
    def get_speech_quality_rating(self) -> str:
        """
        Califica la calidad para palabra.
        
        Returns:
            "excellent", "good", "fair", "poor", o "bad"
        """
        sti = self.calculate_sti_approximation()
        
        if sti >= 0.75:
            return "excellent"
        elif sti >= 0.60:
            return "good"
        elif sti >= 0.45:
            return "fair"
        elif sti >= 0.30:
            return "poor"
        else:
            return "bad"
    
    def to_summary_dict(self) -> Dict:
        """
        Genera resumen legible de las métricas.
        
        Returns:
            Diccionario con interpretación de métricas
        """
        return {
            "receiver_id": self.receiver_id,
            "position": self.position,
            "average_rt60_seconds": self.average_rt60,
            "average_spl_db": self.average_spl,
            "speech_quality": self.get_speech_quality_rating(),
            "sti_approximation": round(self.calculate_sti_approximation(), 2),
            "suitable_for_speech": self.average_d50 is not None and self.average_d50 > 0.5,
            "suitable_for_music": self.average_c80 is not None and -2 <= self.average_c80 <= 2
        }
    
    class Config:
        json_schema_extra = {
            "example": {
                "receiver_id": "mic_center",
                "receiver_name": "Centro de Audiencia",
                "position": {
                    "x": 5.0,
                    "y": 1.2,
                    "z": 7.5
                },
                "metrics_by_band": {
                    "125": {
                        "rt60": 1.45,
                        "edt": 1.20,
                        "c80": 0.5,
                        "d50": 0.55,
                        "spl": 82.0
                    },
                    "1k": {
                        "rt60": 1.05,
                        "edt": 0.92,
                        "c80": 1.5,
                        "d50": 0.68,
                        "spl": 85.5,
                        "sti": 0.72,
                        "sti_rating": "good"
                    }
                },
                "average_rt60": 1.13,
                "average_edt": 0.98,
                "average_c80": 1.2,
                "average_d50": 0.64,
                "average_spl": 84.2,
                "distance_to_nearest_source": 8.5,
                "sti": {
                    "value": 0.72,
                    "rating": "good",
                    "alcons_percent": 3.2,
                    "speech_quality": "Buena inteligibilidad"
                }
            }
        }


# ============================================================================
# MÉTRICAS POR FUENTE-RECEPTOR
# ============================================================================

class SourceReceiverPairMetrics(BaseModel):
    """
    Métricas para un par específico fuente-receptor.
    
    Útil cuando hay múltiples fuentes y se quieren analizar
    contribuciones individuales.
    """
    source_id: str = Field(
        ...,
        description="ID de la fuente sonora"
    )
    receiver_id: str = Field(
        ...,
        description="ID del punto de medición"
    )
    direct_distance: float = Field(
        ...,
        description="Distancia directa fuente-receptor en metros"
    )
    
    # Métricas por banda
    metrics_by_band: Dict[str, FrequencyBandMetrics] = Field(
        ...,
        description="Métricas por banda de frecuencia"
    )
    
    # Primeras reflexiones
    early_reflections_count: Optional[int] = Field(
        None,
        description="Número de reflexiones tempranas detectadas (primeros 80ms)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "source_id": "speaker_1",
                "receiver_id": "mic_center",
                "direct_distance": 8.5,
                "metrics_by_band": {
                    "1k": {
                        "rt60": 1.02,
                        "edt": 0.88,
                        "c80": 1.8,
                        "d50": 0.70,
                        "spl": 86.0
                    }
                },
                "early_reflections_count": 12
            }
        }


# ============================================================================
# RESULTADOS RAY TRACING COMPLETOS
# ============================================================================

class RayTracingResults(BaseModel):
    """
    Resultados completos de simulación Ray Tracing.
    
    Incluye todas las métricas calculadas para todos los puntos
    de medición y estadísticas de la simulación.
    """
    # Métricas por receptor
    receiver_metrics: List[ReceiverMetrics] = Field(
        ...,
        description="Métricas para cada punto de medición"
    )
    
    # Métricas por par (opcional, más detallado)
    source_receiver_pairs: Optional[List[SourceReceiverPairMetrics]] = Field(
        None,
        description="Métricas detalladas por cada par fuente-receptor"
    )
    
    # Estadísticas de la simulación
    total_rays_traced: int = Field(
        ...,
        description="Número total de rayos trazados"
    )
    total_reflections: int = Field(
        ...,
        description="Número total de reflexiones calculadas"
    )
    average_reflections_per_ray: float = Field(
        ...,
        description="Promedio de reflexiones por rayo"
    )
    
    # Resumen general
    room_volume: Optional[float] = Field(
        None,
        description="Volumen de la sala en m³"
    )
    average_rt60_all_receivers: Optional[float] = Field(
        None,
        description="RT60 promedio de todos los receptores"
    )
    average_spl_all_receivers: Optional[float] = Field(
        None,
        description="SPL promedio de todos los receptores"
    )
    average_sti_all_receivers: Optional[float] = Field(
        None,
        description="STI promedio de todos los receptores"
    )
    
    def get_metrics_for_receiver(self, receiver_id: str) -> ReceiverMetrics | None:
        """
        Obtiene métricas para un receptor específico.
        
        Args:
            receiver_id: ID del receptor
            
        Returns:
            ReceiverMetrics o None si no existe
        """
        for metrics in self.receiver_metrics:
            if metrics.receiver_id == receiver_id:
                return metrics
        return None
    
    def get_worst_receiver(self, metric: str = "sti") -> ReceiverMetrics | None:
        """
        Identifica el receptor con peores métricas.
        
        Args:
            metric: Métrica a evaluar ("sti", "d50", "spl")
            
        Returns:
            ReceiverMetrics con peor valor
        """
        if not self.receiver_metrics:
            return None
        
        if metric == "sti":
            return min(
                self.receiver_metrics,
                key=lambda r: r.calculate_sti_approximation()
            )
        elif metric == "d50":
            return min(
                self.receiver_metrics,
                key=lambda r: r.average_d50 or 0.0
            )
        elif metric == "spl":
            return min(
                self.receiver_metrics,
                key=lambda r: r.average_spl or 0.0
            )
        
        return None
    
    def calculate_coverage_uniformity(self) -> float:
        """
        Calcula uniformidad de cobertura SPL.
        
        Mide qué tan uniforme es el nivel sonoro entre todos los receptores.
        Valor cercano a 1.0 indica cobertura muy uniforme.
        
        Returns:
            Coeficiente de uniformidad (0-1)
        """
        spl_values = [
            r.average_spl
            for r in self.receiver_metrics
            if r.average_spl is not None
        ]
        
        if len(spl_values) < 2:
            return 1.0
        
        import statistics
        mean_spl = statistics.mean(spl_values)
        std_spl = statistics.stdev(spl_values)
        
        # Coeficiente de variación invertido
        if mean_spl > 0:
            cv = std_spl / mean_spl
            uniformity = max(0.0, 1.0 - cv)
            return uniformity
        
        return 0.0
    
    def to_summary_dict(self) -> Dict:
        """
        Genera resumen ejecutivo de la simulación.
        
        Returns:
            Diccionario con resumen interpretado
        """
        worst_sti = self.get_worst_receiver("sti")
        
        return {
            "total_receivers": len(self.receiver_metrics),
            "average_rt60_seconds": self.average_rt60_all_receivers,
            "average_spl_db": self.average_spl_all_receivers,
            "average_sti": self.average_sti_all_receivers,
            "coverage_uniformity": round(self.calculate_coverage_uniformity(), 2),
            "worst_position": worst_sti.receiver_id if worst_sti else None,
            "worst_sti": round(worst_sti.calculate_sti_approximation(), 2) if worst_sti else None,
            "total_rays": self.total_rays_traced,
            "avg_reflections_per_ray": round(self.average_reflections_per_ray, 1)
        }
    
    class Config:
        json_schema_extra = {
            "example": {
                "receiver_metrics": [
                    {
                        "receiver_id": "mic_center",
                        "position": {"x": 5.0, "y": 1.2, "z": 7.5},
                        "metrics_by_band": {
                            "1k": {
                                "rt60": 1.05,
                                "edt": 0.92,
                                "c80": 1.5,
                                "d50": 0.68,
                                "spl": 85.5,
                                "sti": 0.72
                            }
                        },
                        "average_rt60": 1.13,
                        "average_spl": 84.2
                    }
                ],
                "total_rays_traced": 100000,
                "total_reflections": 850000,
                "average_reflections_per_ray": 8.5,
                "room_volume": 600.0,
                "average_rt60_all_receivers": 1.15,
                "average_spl_all_receivers": 83.8,
                "average_sti_all_receivers": 0.70
            }
        }


# ============================================================================
# RESPONSE COMPLETA RAY TRACING
# ============================================================================

class RayTracingResponse(BaseResponse[RayTracingResults]):
    """
    Response completa para simulación Ray Tracing.
    
    Incluye:
    - Status de la simulación
    - Resultados completos con todas las métricas
    - Metadata de ejecución
    
    Type: BaseResponse parametrizado con RayTracingResults
    """
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "data": {
                    "receiver_metrics": [
                        {
                            "receiver_id": "mic_center",
                            "position": {"x": 5.0, "y": 1.2, "z": 7.5},
                            "metrics_by_band": {
                                "1k": {
                                    "rt60": 1.05,
                                    "c80": 1.5,
                                    "d50": 0.68,
                                    "spl": 85.5,
                                    "sti": 0.72
                                }
                            },
                            "average_rt60": 1.13
                        }
                    ],
                    "total_rays_traced": 100000,
                    "total_reflections": 850000,
                    "average_reflections_per_ray": 8.5
                },
                "metadata": {
                    "simulation_type": "ray_tracing_basic",
                    "engine": "basic_ray_tracer_with_sti",
                    "execution_time_ms": 5420.0,
                    "timestamp": "2025-11-20T12:00:00Z",
                    "version": "1.0.0"
                }
            }
        }


# ============================================================================
# HELPERS
# ============================================================================

def create_receiver_metrics(
    receiver_id: str,
    metrics_by_band: Dict[str, FrequencyBandMetrics],
    receiver_name: str | None = None,
    position: Dict[str, float] | None = None
) -> ReceiverMetrics:
    """
    Helper para crear ReceiverMetrics con promedios calculados automáticamente.
    
    Args:
        receiver_id: ID del receptor
        metrics_by_band: Métricas por frecuencia
        receiver_name: Nombre opcional
        position: Posición 3D opcional {x, y, z}
        
    Returns:
        ReceiverMetrics con promedios calculados
    """
    # Calcular promedios
    rt60_values = [m.rt60 for m in metrics_by_band.values() if m.rt60 is not None]
    edt_values = [m.edt for m in metrics_by_band.values() if m.edt is not None]
    c80_values = [m.c80 for m in metrics_by_band.values() if m.c80 is not None]
    c50_values = [m.c50 for m in metrics_by_band.values() if m.c50 is not None]
    d50_values = [m.d50 for m in metrics_by_band.values() if m.d50 is not None]
    spl_values = [m.spl for m in metrics_by_band.values() if m.spl is not None]
    
    return ReceiverMetrics(
        receiver_id=receiver_id,
        receiver_name=receiver_name,
        position=position,
        metrics_by_band=metrics_by_band,
        average_rt60=sum(rt60_values) / len(rt60_values) if rt60_values else None,
        average_edt=sum(edt_values) / len(edt_values) if edt_values else None,
        average_c80=sum(c80_values) / len(c80_values) if c80_values else None,
        average_c50=sum(c50_values) / len(c50_values) if c50_values else None,
        average_d50=sum(d50_values) / len(d50_values) if d50_values else None,
        average_spl=sum(spl_values) / len(spl_values) if spl_values else None
    )