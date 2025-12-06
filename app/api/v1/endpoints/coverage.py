# app/api/v1/endpoints/coverage.py

"""
Endpoints para análisis de cobertura acústica y mapas SPL.

Proporciona funcionalidades para:
- Generación automática de grid de receptores
- Cálculo de mapas de cobertura SPL en plano horizontal
- Análisis de uniformidad espacial
- Clasificación de zonas (good/acceptable/poor/no_coverage)
- Recomendaciones automáticas basadas en reglas expertas
- Estadísticas de cobertura completas

Endpoints:
- POST /coverage/spl-grid: Análisis completo con grid personalizable
- POST /coverage/quick-check: Preview rápido con menos puntos
"""

from typing import List, Dict, Optional, Union
import numpy as np
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.schemas.enums import SimulationType
from app.models.requests.geometry import GeometryInput
from app.models.requests.materials import MaterialAssignment, BoxFaceMaterials
from app.models.requests.sources import SoundSource, MeasurementPoint, Position3D
from app.core.simulation.factory import SimulatorFactory
from app.core.analysis.recommendation_engine import (
    RecommendationEngine,
    format_recommendations_for_api,
    get_detailed_recommendations
)

router = APIRouter(prefix="/coverage", tags=["Coverage Analysis"])


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class CoverageGridRequest(BaseModel):
    """
    Request para análisis de cobertura con grid automático.
    
    El sistema genera automáticamente un grid de puntos de medición
    en un plano horizontal (típicamente a altura de orejas de audiencia sentada).
    """
    geometry: GeometryInput
    materials: Union[List[MaterialAssignment], BoxFaceMaterials]
    sources: List[SoundSource]
    
    # Parámetros del grid
    grid_height: float = Field(
        default=1.2,
        description="Altura del plano de medición (m) - típicamente 1.2m (orejas sentado)",
        ge=0.5,
        le=3.0
    )
    grid_spacing: float = Field(
        default=1.0,
        description="Espaciado entre puntos del grid (m) - menor = más preciso pero más lento",
        ge=0.5,
        le=5.0
    )
    margin: float = Field(
        default=0.5,
        description="Margen desde las paredes (m) - evita puntos muy cerca de paredes",
        ge=0.0,
        le=2.0
    )
    
    # Parámetros de simulación
    simulation_type: SimulationType = Field(
        default=SimulationType.RAY_TRACING_BASIC,
        description="Tipo de simulación (se recomienda ray tracing para SPL)"
    )
    params: Optional[Dict] = Field(
        default=None,
        description="Parámetros adicionales para el simulador"
    )
    
    # Análisis
    room_type: str = Field(
        default="worship",
        description="Tipo de sala para recomendaciones (worship/speech/music)",
        pattern="^(worship|speech|music)$"
    )
    analysis_depth: str = Field(
        default="standard",
        description="Profundidad del análisis (quick/standard/comprehensive)",
        pattern="^(quick|standard|comprehensive)$"
    )


class CoveragePoint(BaseModel):
    """
    Punto del grid con métricas acústicas.
    
    Cada punto representa una posición en el espacio con su clasificación de cobertura.
    """
    x: float = Field(..., description="Coordenada X (ancho) en metros")
    y: float = Field(..., description="Coordenada Y (altura) en metros")
    z: float = Field(..., description="Coordenada Z (largo) en metros")
    spl: Optional[float] = Field(None, description="SPL medido en dB (puede ser null si no hay cobertura)")
    coverage_status: str = Field(
        ...,
        description="Estado de cobertura",
        pattern="^(good|acceptable|poor|no_coverage)$"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "x": 5.0,
                "y": 1.2,
                "z": 8.0,
                "spl": 78.5,
                "coverage_status": "good"
            }
        }


class CoverageStatistics(BaseModel):
    """Estadísticas globales de cobertura."""
    avg_spl: Optional[float] = Field(None, description="SPL promedio en dB")
    min_spl: Optional[float] = Field(None, description="SPL mínimo en dB")
    max_spl: Optional[float] = Field(None, description="SPL máximo en dB")
    std_spl: Optional[float] = Field(None, description="Desviación estándar en dB")
    uniformity: Optional[float] = Field(None, description="Score de uniformidad (0-1, 1=perfecto)")
    total_points: int = Field(..., description="Total de puntos en el grid")
    points_with_data: int = Field(..., description="Puntos con datos válidos (no null)")


class CoverageMap(BaseModel):
    """
    Mapa de clasificación de cobertura.
    
    Clasifica cada punto del grid según umbrales de SPL:
    - good: SPL ≥ 75 dB (óptimo)
    - acceptable: 65 dB ≤ SPL < 75 dB (funcional)
    - poor: SPL < 65 dB (deficiente)
    - no_coverage: Sin datos (punto ciego)
    """
    good: int = Field(..., description="Número de puntos con cobertura buena")
    good_percent: float = Field(..., description="Porcentaje de cobertura buena")
    acceptable: int = Field(..., description="Número de puntos con cobertura aceptable")
    acceptable_percent: float = Field(..., description="Porcentaje de cobertura aceptable")
    poor: int = Field(..., description="Número de puntos con cobertura pobre")
    poor_percent: float = Field(..., description="Porcentaje de cobertura pobre")
    no_coverage: int = Field(..., description="Número de puntos sin cobertura")


class CoverageAnalysis(BaseModel):
    """
    Análisis de cobertura completo.
    
    Respuesta completa del análisis incluyendo grid de puntos,
    estadísticas, clasificación y recomendaciones accionables.
    """
    grid_points: List[CoveragePoint] = Field(
        ...,
        description="Lista completa de puntos del grid con sus métricas"
    )
    statistics: CoverageStatistics = Field(
        ...,
        description="Estadísticas globales de cobertura"
    )
    coverage_map: CoverageMap = Field(
        ...,
        description="Clasificación de puntos por nivel de cobertura"
    )
    recommendations: List[str] = Field(
        ...,
        description="Recomendaciones accionables en formato simple"
    )
    metadata: Dict = Field(
        ...,
        description="Metadatos de la simulación (configuración, tiempos, etc.)"
    )


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.post(
    "/spl-grid",
    response_model=CoverageAnalysis,
    summary="Generar mapa de cobertura SPL completo",
    description="""
    Genera un grid automático de receptores y calcula el SPL en cada punto.
    
    **Proceso:**
    1. Genera grid de puntos según geometría, altura y spacing configurados
    2. Ejecuta simulación ray tracing con todos los puntos del grid
    3. Clasifica cada punto según umbrales (good/acceptable/poor/no_coverage)
    4. Calcula estadísticas globales (avg, min, max, std, uniformity)
    5. Genera recomendaciones automáticas basadas en reglas expertas
    
    **Umbrales de clasificación:**
    - **Bueno**: SPL ≥ 75 dB (óptimo para música + palabra)
    - **Aceptable**: 65 dB ≤ SPL < 75 dB (funcional)
    - **Pobre**: SPL < 65 dB (deficiente)
    - **Sin cobertura**: No hay datos (punto ciego total)
    
    **Parámetros recomendados:**
    - `grid_spacing`: 1.0m para análisis detallado, 2.0m para preview rápido
    - `grid_height`: 1.2m para audiencia sentada, 1.7m para audiencia de pie
    - `simulation_type`: `ray_tracing_basic` para rapidez, `ray_tracing_pyroomacoustics` para precisión
    
    **Tiempo de ejecución:**
    - Grid pequeño (50-100 puntos): 5-15 segundos
    - Grid mediano (100-200 puntos): 15-40 segundos
    - Grid grande (200+ puntos): 40-120 segundos
    """,
    response_description="Análisis completo de cobertura con grid de puntos, estadísticas y recomendaciones"
)
async def generate_spl_coverage(request: CoverageGridRequest) -> CoverageAnalysis:
    """
    Genera mapa de cobertura SPL con análisis completo y recomendaciones.
    """
    try:
        # 1. Generar grid de receptores
        receivers = _generate_receiver_grid(
            geometry=request.geometry,
            height=request.grid_height,
            spacing=request.grid_spacing,
            margin=request.margin
        )
        
        if not receivers:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudieron generar puntos de medición. Verifique las dimensiones de la sala."
            )
        
        # 2. Convertir materiales si es necesario
        materials_list = (
            request.materials.to_material_assignments()
            if isinstance(request.materials, BoxFaceMaterials)
            else request.materials
        )
        
        # 3. Configurar parámetros de simulación
        sim_params = request.params or {}
        sim_params.setdefault("n_rays", 5000)  # Suficientes rayos para buena cobertura
        sim_params.setdefault("max_reflections", 10)
        sim_params.setdefault("receiver_radius", 0.3)  # Radio de captura generoso
        sim_params.setdefault("energy_threshold", 0.001)
        
        # 4. Ejecutar simulación
        simulator = SimulatorFactory.create(
            simulation_type=request.simulation_type,
            geometry=request.geometry,
            materials=materials_list,
            sources=request.sources,
            receivers=receivers,
            params=sim_params
        )
        
        result = simulator.run()
        
        if not result.success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Simulación falló: {', '.join(result.errors)}"
            )
        
        # 5. Procesar resultados de cobertura
        grid_points = _process_coverage_data(
            receivers=receivers,
            receiver_metrics=result.data.get("receiver_metrics", [])
        )
        
        # 6. Calcular estadísticas
        statistics = _calculate_coverage_statistics(grid_points)
        
        # 7. Clasificar cobertura
        coverage_map = _classify_coverage(grid_points)
        
        # 8. Generar recomendaciones con motor avanzado
        engine = RecommendationEngine()
        analysis_data = {
            "average_rt60": result.data.get("average_rt60_all_receivers"),
            "coverage_map": coverage_map.model_dump(),
            "statistics": statistics.model_dump(),
            "grid_points": [p.model_dump() for p in grid_points],
            "sources": request.sources,
            "geometry": request.geometry.model_dump(),
            "simulation_type": request.simulation_type.value
        }
        
        recommendations_objects = engine.analyze(
            simulation_results=analysis_data,
            room_type=request.room_type,
            analysis_depth=request.analysis_depth
        )
        
        # Formatear recomendaciones para API
        recommendations = format_recommendations_for_api(recommendations_objects)
        
        # 9. Preparar metadata
        metadata = {
            "simulation_type": request.simulation_type.value,
            "grid_config": {
                "height": request.grid_height,
                "spacing": request.grid_spacing,
                "margin": request.margin,
                "total_points": len(receivers)
            },
            "simulation_params": sim_params,
            "execution_time_ms": result.metadata.get("execution_time_ms", 0),
            "room_type": request.room_type,
            "analysis_depth": request.analysis_depth
        }
        
        return CoverageAnalysis(
            grid_points=grid_points,
            statistics=statistics,
            coverage_map=coverage_map,
            recommendations=recommendations,
            metadata=metadata
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error de validación: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error inesperado: {str(e)}"
        )


@router.post(
    "/quick-check",
    summary="Verificación rápida de cobertura (preview)",
    description="""
    Análisis rápido con grid más grueso para preview.
    
    **Diferencias con /spl-grid:**
    - Grid más espaciado (mínimo 2.0m entre puntos)
    - Menos rayos en simulación (máximo 1000)
    - Tiempo de ejecución reducido (5-15 segundos típico)
    - Útil para iteración rápida de diseño
    
    **Uso recomendado:**
    - Preview durante diseño inicial
    - Verificación rápida de cambios
    - Tests de configuración
    
    Usar `/spl-grid` para análisis final detallado.
    """
)
async def quick_coverage_check(request: CoverageGridRequest) -> Dict:
    """
    Versión rápida con grid más grueso para preview.
    
    Ajusta automáticamente parámetros para ejecución rápida.
    """
    # Forzar spacing más grande para menos puntos
    request.grid_spacing = max(request.grid_spacing, 2.0)
    
    # Limitar número de rayos
    request.params = request.params or {}
    request.params["n_rays"] = min(request.params.get("n_rays", 1000), 1000)
    request.params["max_reflections"] = min(request.params.get("max_reflections", 5), 5)
    
    # Análisis rápido
    request.analysis_depth = "quick"
    
    # Ejecutar análisis completo con parámetros ajustados
    result = await generate_spl_coverage(request)
    
    # Retornar versión resumida
    return {
        "preview": True,
        "total_points": len(result.grid_points),
        "coverage_summary": result.coverage_map.model_dump(),
        "statistics": {
            "avg_spl": result.statistics.avg_spl,
            "min_spl": result.statistics.min_spl,
            "max_spl": result.statistics.max_spl,
            "uniformity": result.statistics.uniformity
        },
        "top_recommendations": result.recommendations[:3],  # Solo las 3 más importantes
        "metadata": {
            "execution_time_ms": result.metadata.get("execution_time_ms"),
            "grid_spacing": request.grid_spacing,
            "n_rays": request.params["n_rays"]
        }
    }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _generate_receiver_grid(
    geometry: GeometryInput,
    height: float,
    spacing: float,
    margin: float
) -> List[MeasurementPoint]:
    """
    Genera grid de receptores en plano horizontal.
    
    Args:
        geometry: Geometría de la sala
        height: Altura del plano de medición (m)
        spacing: Espaciado entre puntos (m)
        margin: Margen desde las paredes (m)
        
    Returns:
        Lista de puntos de medición distribuidos uniformemente
    """
    receivers = []
    
    if geometry.type == "box":
        dims = geometry.dimensions
        
        # Validar y ajustar altura si es necesario
        if height >= dims.height:
            height = dims.height * 0.5  # Fallback a mitad de altura
            print(f"⚠️  Altura ajustada a {height:.1f}m (mitad de sala)")
        
        # Calcular límites del grid con margen
        x_start = margin
        x_end = dims.width - margin
        z_start = margin
        z_end = dims.length - margin
        
        # Validar que hay espacio suficiente
        if x_end - x_start < spacing:
            x_start = dims.width * 0.25
            x_end = dims.width * 0.75
        if z_end - z_start < spacing:
            z_start = dims.length * 0.25
            z_end = dims.length * 0.75
        
        # Generar grid
        x = x_start
        idx = 0
        while x <= x_end + 0.01:  # +0.01 para compensar errores de punto flotante
            z = z_start
            z_idx = 0
            while z <= z_end + 0.01:
                receivers.append(
                    MeasurementPoint(
                        id=f"grid_{idx}_{z_idx}",
                        position=Position3D(x=x, y=height, z=z),
                        name=f"P({x:.1f},{z:.1f})"
                    )
                )
                
                z += spacing
                # Asegurar que último punto esté en el borde
                if z > z_end and z_idx == 0:
                    z = z_end
                z_idx += 1
            
            x += spacing
            # Asegurar que último punto esté en el borde
            if x > x_end and idx == 0:
                x = x_end
            idx += 1
    
    elif geometry.type == "room_2d":
        # TODO: Implementar para geometría 2D arbitraria
        raise NotImplementedError(
            "Generación de grid para geometría 2D no implementado aún. "
            "Use geometría 'box' por ahora."
        )
    
    return receivers


def _process_coverage_data(
    receivers: List[MeasurementPoint],
    receiver_metrics: List[Dict]
) -> List[CoveragePoint]:
    """
    Procesa datos de cobertura y clasifica cada punto.
    
    Clasifica según umbrales:
    - good: SPL ≥ 75 dB
    - acceptable: 65 dB ≤ SPL < 75 dB
    - poor: SPL < 65 dB
    - no_coverage: SPL = None
    
    Args:
        receivers: Lista de receptores generados
        receiver_metrics: Métricas calculadas para cada receptor
        
    Returns:
        Lista de puntos con clasificación de cobertura
    """
    points = []
    
    # Crear mapping por ID para manejar orden inconsistente
    metrics_by_id = {m["receiver_id"]: m for m in receiver_metrics}
    
    for receiver in receivers:
        metrics = metrics_by_id.get(receiver.id, {})
        spl = metrics.get("average_spl")
        
        # Clasificar cobertura según SPL
        if spl is None:
            status = "no_coverage"
        elif spl >= 75:
            status = "good"
        elif spl >= 65:
            status = "acceptable"
        else:
            status = "poor"
        
        points.append(
            CoveragePoint(
                x=receiver.position.x,
                y=receiver.position.y,
                z=receiver.position.z,
                spl=round(spl, 2) if spl is not None else None,
                coverage_status=status
            )
        )
    
    return points


def _calculate_coverage_statistics(
    points: List[CoveragePoint]
) -> CoverageStatistics:
    """
    Calcula estadísticas globales de cobertura.
    
    Args:
        points: Lista de puntos con SPL
        
    Returns:
        Estadísticas completas (avg, min, max, std, uniformity)
    """
    spl_values = [p.spl for p in points if p.spl is not None]
    
    if not spl_values:
        return CoverageStatistics(
            avg_spl=None,
            min_spl=None,
            max_spl=None,
            std_spl=None,
            uniformity=None,
            total_points=len(points),
            points_with_data=0
        )
    
    std = np.std(spl_values)
    
    # Score de uniformidad: 1.0 = perfecto, 0.0 = muy desigual
    # Asume que std de 10 dB o más es muy desigual
    uniformity = 1.0 - min(std / 10.0, 1.0)
    
    return CoverageStatistics(
        avg_spl=round(float(np.mean(spl_values)), 2),
        min_spl=round(float(np.min(spl_values)), 2),
        max_spl=round(float(np.max(spl_values)), 2),
        std_spl=round(float(std), 2),
        uniformity=round(float(uniformity), 3),
        total_points=len(points),
        points_with_data=len(spl_values)
    )


def _classify_coverage(points: List[CoveragePoint]) -> CoverageMap:
    """
    Clasifica puntos por nivel de cobertura.
    
    Args:
        points: Lista de puntos clasificados
        
    Returns:
        Mapa con conteos y porcentajes por categoría
    """
    coverage_counts = {
        "good": 0,
        "acceptable": 0,
        "poor": 0,
        "no_coverage": 0
    }
    
    for point in points:
        coverage_counts[point.coverage_status] += 1
    
    total = len(points)
    
    return CoverageMap(
        good=coverage_counts["good"],
        good_percent=round((coverage_counts["good"] / total) * 100, 1) if total > 0 else 0.0,
        acceptable=coverage_counts["acceptable"],
        acceptable_percent=round((coverage_counts["acceptable"] / total) * 100, 1) if total > 0 else 0.0,
        poor=coverage_counts["poor"],
        poor_percent=round((coverage_counts["poor"] / total) * 100, 1) if total > 0 else 0.0,
        no_coverage=coverage_counts["no_coverage"]
    )