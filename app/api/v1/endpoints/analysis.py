# app/api/v1/endpoints/analysis.py

"""
Endpoint para análisis acústico avanzado.

Proporciona análisis detallado de:
- Inteligibilidad del habla (STI/RASTI)
- Reflexiones tempranas
- Flutter echo
- Comb filtering
- Recomendaciones de mejora

Diseñado para ingenieros acústicos y consultores que necesitan
diagnóstico profesional más allá de métricas básicas.
"""

from fastapi import APIRouter, HTTPException, status
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
import numpy as np

from app.core.acoustics.intelligibility import calculate_sti_from_rir
from app.core.acoustics.early_reflections import analyze_early_reflections
from app.models.requests.geometry import GeometryInput
from app.models.requests.sources import Position3D

router = APIRouter(prefix="/analysis", tags=["Advanced Analysis"])


# ============================================================================
# MODELOS DE REQUEST
# ============================================================================

class RIRAnalysisRequest(BaseModel):
    """
    Request para análisis de respuesta impulso.
    
    La respuesta impulso puede venir de:
    - Simulación ray tracing previa
    - Medición real con sistema de audio
    - Generación sintética
    """
    rir: List[float] = Field(
        ...,
        description="Respuesta impulso de la sala (array de muestras)",
        min_length=100
    )
    
    sample_rate: int = Field(
        default=16000,
        ge=8000,
        le=96000,
        description="Frecuencia de muestreo en Hz"
    )
    
    geometry: Optional[GeometryInput] = Field(
        None,
        description="Geometría de la sala (opcional, mejora análisis de superficies)"
    )
    
    source_position: Optional[Position3D] = Field(
        None,
        description="Posición de la fuente sonora (opcional)"
    )
    
    receiver_position: Optional[Position3D] = Field(
        None,
        description="Posición del receptor (opcional)"
    )
    
    noise_level_db: float = Field(
        default=-60.0,
        ge=-100.0,
        le=-20.0,
        description="Nivel de ruido de fondo en dB (re: pico)"
    )
    
    include_sti: bool = Field(
        default=True,
        description="Incluir cálculo de STI"
    )
    
    include_early_reflections: bool = Field(
        default=True,
        description="Incluir análisis de reflexiones tempranas"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "rir": [0.0, 0.1, 0.5, 1.0, 0.8, 0.3, 0.1],
                "sample_rate": 16000,
                "noise_level_db": -60.0,
                "include_sti": True,
                "include_early_reflections": True
            }
        }


class QuickSTIRequest(BaseModel):
    """Request simplificado para cálculo rápido de STI."""
    rir: List[float] = Field(..., description="Respuesta impulso")
    sample_rate: int = Field(default=16000, description="Frecuencia de muestreo")


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.post(
    "/rir",
    summary="Análisis completo de respuesta impulso",
    description="""
    Analiza respuesta impulso de una sala y genera diagnóstico profesional.
    
    **Métricas calculadas:**
    - STI (Speech Transmission Index): Inteligibilidad del habla
    - C50: Clarity index para habla
    - %ALcons: Pérdida de articulación
    - Reflexiones tempranas significativas
    - Flutter echo detection
    - Comb filtering risk assessment
    
    **Casos de uso:**
    1. Validar simulaciones de ray tracing
    2. Analizar mediciones reales de salas
    3. Comparar antes/después de tratamiento acústico
    4. Generar reportes para clientes
    
    **Ejemplo de uso:**
```python
    # Después de ray tracing:
    rir = simulation_result.rir[receiver_idx][source_idx]
    
    analysis = await analyze_rir({
        "rir": rir.tolist(),
        "sample_rate": 16000,
        "geometry": room_geometry,
        "include_sti": True,
        "include_early_reflections": True
    })
    
    print(f"STI: {analysis['sti']['value']}")  # 0.68
    print(f"Rating: {analysis['sti']['rating']}")  # "good"
    print(f"First reflection: {analysis['reflections']['first_reflection']}")
```
    
    **Interpretación STI:**
    - 0.75-1.00: Excelente (cada palabra clara)
    - 0.60-0.75: Bueno (conversación cómoda)
    - 0.45-0.60: Aceptable (comprensible con esfuerzo)
    - 0.00-0.45: Pobre (difícil/imposible de entender)
    """,
    response_model=Dict[str, Any],
    responses={
        200: {
            "description": "Análisis exitoso",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "sti": {
                            "value": 0.68,
                            "rating": "good",
                            "alcons_percent": 8.2,
                            "c50_db": 2.5,
                            "speech_quality": {
                                "vowels": "good",
                                "consonants": "good",
                                "clarity": "good",
                                "overall": "good_for_preaching"
                            },
                            "recommendations": [
                                "🟢 STI bueno (0.68). Inteligibilidad adecuada para predicación."
                            ]
                        },
                        "early_reflections": {
                            "direct_sound": {
                                "time_ms": 0.0,
                                "level_db": 0.0
                            },
                            "first_reflection": {
                                "time_ms": 12.5,
                                "delay_from_direct_ms": 12.5,
                                "level_relative_db": -5.2,
                                "surface_name": "left_wall",
                                "order": 1
                            },
                            "flutter_echo": {
                                "detected": False
                            },
                            "comb_filtering": {
                                "risk_level": "low",
                                "recommendation": "Riesgo bajo de comb filtering."
                            },
                            "recommendations": [
                                "✅ Primera reflexión en tiempo aceptable (12.5ms, -5.2 dB)."
                            ]
                        }
                    }
                }
            }
        },
        400: {
            "description": "Error de validación"
        }
    }
)
async def analyze_rir(request: RIRAnalysisRequest) -> Dict[str, Any]:
    """
    Ejecuta análisis completo de respuesta impulso.
    
    Args:
        request: RIRAnalysisRequest con RIR y parámetros
    
    Returns:
        Dict con análisis STI, reflexiones tempranas y recomendaciones
    """
    try:
        rir_array = np.array(request.rir, dtype=np.float64)
        
        if len(rir_array) < 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="RIR debe tener al menos 100 muestras"
            )
        
        peak_value = np.max(np.abs(rir_array))
        if peak_value > 0:
            rir_array = rir_array / peak_value
        
        result = {
            "success": True,
            "sample_rate": request.sample_rate,
            "rir_length_samples": len(rir_array),
            "rir_duration_seconds": round(len(rir_array) / request.sample_rate, 3)
        }
        
        if request.include_sti:
            sti_result = calculate_sti_from_rir(
                rir_array,
                request.sample_rate,
                request.noise_level_db
            )
            
            result["sti"] = {
                "value": sti_result.sti_value,
                "rating": sti_result.sti_rating,
                "alcons_percent": sti_result.alcons_percent,
                "c50_db": sti_result.c50_db,
                "speech_quality": sti_result.speech_quality,
                "mtf_by_band": sti_result.mtf_by_band,
                "recommendations": sti_result.recommendations
            }
        
        if request.include_early_reflections:
            reflections_result = analyze_early_reflections(
                rir_array,
                request.sample_rate,
                request.geometry
            )
            
            result["early_reflections"] = {
                "direct_sound": {
                    "time_ms": reflections_result.direct_sound.time_ms,
                    "level_db": reflections_result.direct_sound.level_db
                },
                "first_reflection": {
                    "time_ms": reflections_result.first_reflection.time_ms,
                    "delay_from_direct_ms": reflections_result.first_reflection.delay_from_direct_ms,
                    "level_db": reflections_result.first_reflection.level_db,
                    "level_relative_db": reflections_result.first_reflection.level_relative_db,
                    "surface_name": reflections_result.first_reflection.surface_name,
                    "order": reflections_result.first_reflection.order
                } if reflections_result.first_reflection else None,
                "significant_reflections": [
                    {
                        "time_ms": r.time_ms,
                        "delay_from_direct_ms": r.delay_from_direct_ms,
                        "level_relative_db": r.level_relative_db,
                        "surface_name": r.surface_name,
                        "order": r.order
                    }
                    for r in reflections_result.significant_reflections
                ],
                "total_early_reflections": reflections_result.total_early_reflections,
                "energy_ratio_early_late_db": reflections_result.energy_ratio_early_late,
                "flutter_echo": {
                    "detected": reflections_result.flutter_echo.detected,
                    "dominant_frequency_hz": reflections_result.flutter_echo.dominant_frequency_hz,
                    "repetition_rate_hz": reflections_result.flutter_echo.repetition_rate_hz,
                    "amplitude": reflections_result.flutter_echo.amplitude,
                    "affected_surfaces": reflections_result.flutter_echo.affected_surfaces
                },
                "comb_filtering": {
                    "risk_level": reflections_result.comb_filtering.risk_level,
                    "problematic_frequencies_hz": reflections_result.comb_filtering.problematic_frequencies_hz,
                    "path_difference_m": reflections_result.comb_filtering.path_difference_m,
                    "recommendation": reflections_result.comb_filtering.recommendation
                },
                "recommendations": reflections_result.recommendations
            }
        
        all_recommendations = []
        if request.include_sti and "sti" in result:
            all_recommendations.extend(result["sti"]["recommendations"])
        if request.include_early_reflections and "early_reflections" in result:
            all_recommendations.extend(result["early_reflections"]["recommendations"])
        
        result["overall_recommendations"] = all_recommendations
        
        overall_rating = _calculate_overall_rating(result)
        result["overall_rating"] = overall_rating
        
        return result
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error en validación de datos: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al analizar RIR: {str(e)}"
        )


@router.post(
    "/sti/quick",
    summary="Cálculo rápido de STI",
    description="""
    Calcula solo STI desde respuesta impulso (sin análisis completo).
    
    Útil para:
    - Evaluación rápida de múltiples posiciones
    - Benchmarking de configuraciones
    - Validación de simulaciones
    
    Retorna solo el valor STI (0-1) y clasificación.
    """,
    response_model=Dict[str, Any]
)
async def calculate_sti_quick(request: QuickSTIRequest) -> Dict[str, Any]:
    """
    Cálculo rápido de STI (sin análisis completo).
    
    Args:
        request: QuickSTIRequest con RIR
    
    Returns:
        Dict con valor STI y rating
    """
    try:
        rir_array = np.array(request.rir, dtype=np.float64)
        
        peak_value = np.max(np.abs(rir_array))
        if peak_value > 0:
            rir_array = rir_array / peak_value
        
        sti_result = calculate_sti_from_rir(
            rir_array,
            request.sample_rate
        )
        
        return {
            "success": True,
            "sti_value": sti_result.sti_value,
            "sti_rating": sti_result.sti_rating,
            "alcons_percent": sti_result.alcons_percent,
            "c50_db": sti_result.c50_db
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al calcular STI: {str(e)}"
        )


@router.get(
    "/sti/classification",
    summary="Guía de clasificación STI",
    description="Retorna tabla de clasificación STI según estándar IEC 60268-16",
    response_model=Dict[str, Any]
)
async def get_sti_classification() -> Dict[str, Any]:
    """
    Retorna guía de clasificación STI.
    """
    return {
        "standard": "IEC 60268-16",
        "metric": "STI (Speech Transmission Index)",
        "range": "0.00 - 1.00",
        "classification": {
            "excellent": {
                "range": "0.75 - 1.00",
                "description": "Excelente inteligibilidad. Cada palabra es clara.",
                "use_cases": ["Salas de conferencias", "Teatros", "Estudios de grabación"]
            },
            "good": {
                "range": "0.60 - 0.75",
                "description": "Buena inteligibilidad. Conversación cómoda.",
                "use_cases": ["Iglesias", "Auditorios", "Salones de clase"]
            },
            "fair": {
                "range": "0.45 - 0.60",
                "description": "Aceptable. Comprensible con esfuerzo.",
                "use_cases": ["Espacios públicos amplios", "Estaciones"]
            },
            "poor": {
                "range": "0.30 - 0.45",
                "description": "Pobre. Difícil de entender.",
                "use_cases": ["Requiere mejoras acústicas"]
            },
            "bad": {
                "range": "0.00 - 0.30",
                "description": "Malo. Incomprensible.",
                "use_cases": ["Inaceptable para comunicación verbal"]
            }
        },
        "related_metrics": {
            "RASTI": "Versión simplificada de STI (2 bandas)",
            "ALcons": "Articulation Loss of Consonants (%)",
            "C50": "Speech Clarity Index (dB)"
        },
        "recommended_targets": {
            "churches": {
                "minimum_sti": 0.60,
                "ideal_sti": 0.70,
                "notes": "Crítico para sermones y lectura de escrituras"
            },
            "auditoriums": {
                "minimum_sti": 0.65,
                "ideal_sti": 0.75,
                "notes": "Presentaciones y conferencias"
            },
            "theaters": {
                "minimum_sti": 0.70,
                "ideal_sti": 0.80,
                "notes": "Diálogo teatral requiere alta inteligibilidad"
            }
        }
    }


# ============================================================================
# FUNCIONES HELPER
# ============================================================================

def _calculate_overall_rating(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calcula rating general basado en STI y reflexiones.
    """
    rating = {
        "overall_score": 0.0,
        "category": "unknown",
        "primary_issues": [],
        "strengths": []
    }
    
    if "sti" in result:
        sti_value = result["sti"]["value"]
        sti_rating = result["sti"]["rating"]
        
        rating["overall_score"] = sti_value * 100
        
        if sti_rating == "excellent":
            rating["category"] = "excellent"
            rating["strengths"].append("Inteligibilidad excelente")
        elif sti_rating == "good":
            rating["category"] = "good"
            rating["strengths"].append("Inteligibilidad buena")
        elif sti_rating == "fair":
            rating["category"] = "fair"
            rating["primary_issues"].append("Inteligibilidad mejorable")
        else:
            rating["category"] = "poor"
            rating["primary_issues"].append("Inteligibilidad insuficiente")
    
    if "early_reflections" in result:
        reflections = result["early_reflections"]
        
        if reflections.get("flutter_echo", {}).get("detected"):
            rating["primary_issues"].append("Flutter echo detectado")
            rating["overall_score"] *= 0.9
        
        comb = reflections.get("comb_filtering", {})
        if comb.get("risk_level") == "high":
            rating["primary_issues"].append("Alto riesgo de comb filtering")
            rating["overall_score"] *= 0.85
        
        energy_ratio = reflections.get("energy_ratio_early_late_db", 0)
        if energy_ratio < 3:
            rating["primary_issues"].append("Exceso de reverberación tardía")
        elif energy_ratio > 10:
            rating["strengths"].append("Excelente control de energía temprana")
    
    rating["overall_score"] = round(rating["overall_score"], 1)
    
    return rating