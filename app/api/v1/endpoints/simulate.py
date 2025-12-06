# app/api/v1/endpoints/simulate.py

"""
Endpoints para ejecución de simulaciones acústicas.

Proporciona funcionalidades para:
- Ejecución de simulaciones RT60 (Sabine, Eyring, Millington-Sette, Pyroomacoustics)
- Ejecución de simulaciones Ray Tracing (Basic, Pyroomacoustics)
- Ejecución automática con selección inteligente de simulador
- Configuración de parámetros ambientales (temperatura, humedad)
- Validación de inputs y manejo de errores
- Respuestas detalladas con métricas y recomendaciones
"""

from typing import List, Dict, Optional, Union
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.schemas.enums import SimulationType
from app.models.requests.geometry import GeometryInput
from app.models.requests.materials import MaterialAssignment, BoxFaceMaterials
from app.models.requests.sources import SoundSource, MeasurementPoint
from app.models.requests.simulation import SimulationParameters, EnvironmentalConditions
from app.core.simulation.factory import SimulatorFactory
from app.models.requests.auto_simulation import AutoSimulationRequest
from app.core.simulation.auto_selector import AutoSimulatorSelector

router = APIRouter(prefix="/simulate", tags=["Simulation"])


# ============================================================================
# REQUEST MODELS
# ============================================================================

class SimulationRequest(BaseModel):
    """
    Request completo para simulación acústica con parámetros ambientales.
    
    Incluye geometría, materiales, fuentes, receptores y configuración
    ambiental (temperatura, humedad).
    """
    simulation_type: SimulationType = Field(
        ...,
        description="Tipo de simulación a ejecutar"
    )
    
    geometry: GeometryInput = Field(
        ...,
        description="Geometría de la sala (box o room_2d)"
    )
    
    materials: Union[List[MaterialAssignment], BoxFaceMaterials] = Field(
        ...,
        description="Materiales asignados a superficies"
    )
    
    sources: Optional[List[SoundSource]] = Field(
        default=None,
        description="Fuentes sonoras (opcional para RT60, requerido para Ray Tracing)"
    )
    
    receivers: Optional[List[MeasurementPoint]] = Field(
        default=None,
        description="Puntos de medición (opcional - se genera grid automático si vacío en Ray Tracing)"
    )
    
    params: Optional[SimulationParameters] = Field(
        default_factory=SimulationParameters,
        description="Parámetros de simulación incluyendo condiciones ambientales"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "simulation_type": "ray_tracing_basic",
                "geometry": {
                    "type": "box",
                    "dimensions": {
                        "length": 20.0,
                        "width": 15.0,
                        "height": 6.0
                    }
                },
                "materials": {
                    "floor": {"material_id": "carpet_heavy"},
                    "ceiling": {"material_id": "acoustic_tile"},
                    "walls": {"material_id": "concrete_painted"}
                },
                "sources": [
                    {
                        "id": "main_left",
                        "catalog_id": "jbl-prx915",
                        "position": {"x": 5.0, "y": 4.0, "z": 2.0},
                        "orientation": {"yaw": 0, "pitch": -10, "roll": 0}
                    }
                ],
                "receivers": [
                    {
                        "id": "audience_center",
                        "position": {"x": 7.5, "y": 1.2, "z": 10.0}
                    }
                ],
                "params": {
                    "environmental": {
                        "temperature_celsius": 22.0,
                        "humidity_percent": 45.0
                    },
                    "n_rays": 5000,
                    "max_reflections": 15,
                    "include_air_absorption": True
                }
            }
        }


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.post(
    "/run",
    summary="Ejecutar simulación acústica",
    description="""
    Ejecuta una simulación acústica con el tipo y parámetros especificados.
    
    **GRID AUTOMÁTICO**
    
    Para simulaciones Ray Tracing, si `receivers` está vacío o es `null`,
    el sistema genera automáticamente un grid de receptores en el área de público.
    
    Configurar grid con `params.grid_config`:
    ```json
    {
      "audience_area": {
        "x_start": 2.0,
        "x_end": 12.0,
        "z_start": 5.0,
        "z_end": 18.0,
        "height": 1.2
      },
      "resolution": 1.5,
      "margin": 0.5
    }
    ```
    
    **Tipos de simulación disponibles:**
    
    📊 **RT60 (Tiempo de Reverberación):**
    - `rt60_sabine`: Método analítico clásico (rápido, α < 0.3)
    - `rt60_eyring`: Método analítico mejorado (α > 0.3)
    - `rt60_millington_sette`: Absorción no uniforme (más preciso)
    - `rt60_pyroomacoustics`: Image Source Method (requiere sources + receivers)
    
    🔊 **Ray Tracing (Cobertura SPL):**
    - `ray_tracing_basic`: Implementación propia con directividad
    - `ray_tracing_pyroomacoustics`: Motor C++ optimizado (más preciso)
    
    **Parámetros ambientales**
    - `temperature_celsius`: Temperatura ambiente (default: 20°C, rango: -10 a 50°C)
    - `humidity_percent`: Humedad relativa (default: 50%, rango: 0 a 100%)
    - `include_air_absorption`: Incluir absorción atmosférica (default: true)
    
    **Efectos de temperatura:**
    - Velocidad del sonido: c = 331.3 + 0.606*T m/s
    - Absorción del aire aumenta con frecuencia y temperatura extrema
    - RT60 disminuye ~0.3% por cada °C de aumento
    - SPL se ajusta por distancia con velocidad correcta
    
    **Ejemplos de configuración ambiental:**
    - Iglesia con AC: 20-22°C, 40-50% humedad
    - Iglesia sin AC (verano): 28-32°C, 60-70% humedad
    - Iglesia sin AC (invierno): 12-16°C, 30-40% humedad
    
    **Tiempo de ejecución estimado:**
    - RT60 analíticos: <1 segundo
    - RT60 pyroomacoustics: 2-5 segundos
    - Ray Tracing básico (5000 rayos): 10-30 segundos
    - Ray Tracing pyroomacoustics: 20-60 segundos
    """,
    response_description="Resultados de simulación con métricas, análisis y condiciones ambientales"
)
async def run_simulation(request: SimulationRequest) -> Dict:
    """
    Ejecuta simulación acústica con configuración ambiental.
    
    IMPORTANTE: La validación de receivers se hace DESPUÉS de crear el simulador
    para permitir generación automática de grid en Ray Tracing.
    
    Returns:
        Dict con estructura:
        {
            "success": bool,
            "simulation_type": str,
            "data": { ... },  # Métricas específicas del tipo de simulación
            "metadata": {
                "execution_time_ms": float,
                "environmental_conditions": {
                    "temperature_celsius": float,
                    "humidity_percent": float,
                    "speed_of_sound_ms": float
                },
                ...
            }
        }
    """
    try:
        # 1. SOLO validar sources (receivers se validan después en el simulador)
        _validate_sources_only(
            request.simulation_type,
            request.sources
        )
        
        # 2. Convertir materiales si es BoxFaceMaterials
        materials_list = (
            request.materials.to_material_assignments()
            if isinstance(request.materials, BoxFaceMaterials)
            else request.materials
        )
        
        # 3. Preparar parámetros con defaults
        params = request.params or SimulationParameters()
        
        # Asegurar que environmental esté presente
        if not hasattr(params, 'environmental') or params.environmental is None:
            params.environmental = EnvironmentalConditions()
        
        # Convertir SimulationParameters a dict para el simulador
        params_dict = params.model_dump()
        
        # 4. Crear simulador (puede generar grid automático)
        simulator = SimulatorFactory.create(
            simulation_type=request.simulation_type,
            geometry=request.geometry,
            materials=materials_list,
            sources=request.sources or [],
            receivers=request.receivers or [],  # ← Puede estar vacío
            params=params_dict
        )
        
        # 5. Log de condiciones ambientales
        env = params.environmental
        print(f"🌡️  Simulación con temperatura: {env.temperature_celsius}°C | Humedad: {env.humidity_percent}%")
        
        # 6. Ejecutar simulación (incluye validación + grid si es necesario)
        result = simulator.run()
        
        # 7. Verificar éxito
        if not result.success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={
                    "error": "Simulación falló",
                    "errors": result.errors,
                    "warnings": result.metadata.get("warnings", [])
                }
            )
        
        # 8. Preparar respuesta con condiciones ambientales en metadata
        response = {
            "success": True,
            "simulation_type": request.simulation_type.value,
            "data": result.data,
            "metadata": {
                **result.metadata,
                "environmental_conditions": {
                    "temperature_celsius": env.temperature_celsius,
                    "humidity_percent": env.humidity_percent,
                    "atmospheric_pressure_kpa": env.atmospheric_pressure_kpa,
                    "speed_of_sound_ms": _calculate_speed_of_sound(
                        env.temperature_celsius,
                        env.humidity_percent
                    ),
                    "air_absorption_enabled": params_dict.get("include_air_absorption", True)
                },
                "simulation_params": {
                    "n_rays": params_dict.get("n_rays"),
                    "max_reflections": params_dict.get("max_reflections"),
                    "max_order": params_dict.get("max_order"),
                    "sample_rate": params_dict.get("sample_rate"),
                    "frequency_bands": params_dict.get("frequency_bands")
                }
            }
        }
        
        return response
        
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
    "/auto",
    summary="Ejecutar simulación automática (inteligente)",
    description="""
    Endpoint inteligente que elige automáticamente el mejor simulador.
    
    **El backend decide qué simulador ejecutar basado en:**
    - Prioridad del usuario (fast/balanced/precise)
    - Características del proyecto (tamaño, complejidad)
    - Disponibilidad de datos (sources, receivers)
    - Análisis solicitados (RT60, STI, coverage)
    
    **Niveles de prioridad:**
    - `fast`: Velocidad máxima (< 1 seg) - Métodos analíticos
    - `balanced`: Balance óptimo (3-10 seg) - Ray tracing eficiente
    - `precise`: Máxima precisión (10-30 seg) - Múltiples motores
    
    **El sistema retorna:**
    - Resultados de simulación
    - Explicación de qué simulador se usó y por qué
    - Alternativas sugeridas
    - Tiempo de ejecución
    """,
    response_description="Resultados con metadata de decisión automática"
)
async def run_auto_simulation(request: AutoSimulationRequest) -> Dict:
    """
    Ejecuta simulación con selección automática de simulador.
    
    Returns:
        Dict con estructura igual a /run pero con metadata adicional:
        {
            "success": bool,
            "simulation_type": str,  # El que se eligió
            "data": { ... },
            "metadata": {
                "auto_selection": {
                    "selected_simulator": str,
                    "reason": str,
                    "alternatives": List[Dict],
                    "estimated_time_ms": float
                },
                ...
            }
        }
    """
    try:
        # 1. Selector automático
        selector = AutoSimulatorSelector()
        
        # 2. Decidir qué simulador usar
        selected_simulator = selector.select_optimal_simulator(
            geometry=request.geometry,
            materials=request.materials,
            sources=request.sources,
            receivers=request.receivers,
            priority=request.params.priority,
            requested_analyses=request.params.requested_analyses
        )
        
        print(f"🤖 Auto-selector: {selected_simulator.value}")
        print(f"   Razón: {selector.get_selection_reason()}")
        
        # 3. Preparar parámetros con environmental conditions
        env_conditions = EnvironmentalConditions(
            temperature_celsius=request.params.environmental.get("temperature_celsius", 20.0),
            humidity_percent=request.params.environmental.get("humidity_percent", 50.0)
        )
        
        sim_params = SimulationParameters(
            environmental=env_conditions
        )
        
        standard_request = SimulationRequest(
            simulation_type=selected_simulator,
            geometry=request.geometry,
            materials=request.materials,
            sources=request.sources,
            receivers=request.receivers,
            params=sim_params
        )
        
        # 4. Ejecutar simulación usando el endpoint existente
        result = await run_simulation(standard_request)
        
        # 5. Agregar metadata de auto-selección
        result["metadata"]["auto_selection"] = {
            "selected_simulator": selected_simulator.value,
            "reason": selector.get_selection_reason(),
            "alternatives": [
                {"simulator": alt[0], "reason": alt[1]}
                for alt in selector.get_alternatives()
            ],
            "priority_requested": request.params.priority,
            "analyses_requested": request.params.requested_analyses
        }
        
        return result
        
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


@router.get(
    "/types",
    summary="Listar tipos de simulación disponibles",
    description="""
    Retorna lista de todos los tipos de simulación soportados con descripción.
    
    Útil para interfaces que necesitan mostrar opciones disponibles al usuario.
    """
)
async def list_simulation_types() -> Dict:
    """
    Lista tipos de simulación con descripciones y requerimientos.
    """
    return {
        "simulation_types": [
            {
                "id": "rt60_sabine",
                "name": "RT60 - Sabine",
                "category": "rt60",
                "description": "Método analítico clásico para tiempo de reverberación",
                "best_for": "Salas con absorción baja (α < 0.3), cálculo rápido",
                "requires_sources": False,
                "requires_receivers": False,
                "supports_auto_grid": False,
                "execution_time": "< 1 segundo",
                "precision": "Media",
                "temperature_affects": True
            },
            {
                "id": "rt60_eyring",
                "name": "RT60 - Eyring",
                "category": "rt60",
                "description": "Método analítico mejorado con corrección logarítmica",
                "best_for": "Salas con absorción media-alta (α > 0.3)",
                "requires_sources": False,
                "requires_receivers": False,
                "supports_auto_grid": False,
                "execution_time": "< 1 segundo",
                "precision": "Media-Alta",
                "temperature_affects": True
            },
            {
                "id": "rt60_millington_sette",
                "name": "RT60 - Millington-Sette",
                "category": "rt60",
                "description": "Método analítico para absorción no uniforme",
                "best_for": "Salas con distribución desigual de materiales",
                "requires_sources": False,
                "requires_receivers": False,
                "supports_auto_grid": False,
                "execution_time": "< 1 segundo",
                "precision": "Alta",
                "temperature_affects": True
            },
            {
                "id": "rt60_pyroomacoustics",
                "name": "RT60 - Pyroomacoustics ISM",
                "category": "rt60",
                "description": "Image Source Method para RT60 preciso",
                "best_for": "Análisis detallado por posición específica",
                "requires_sources": True,
                "requires_receivers": True,
                "supports_auto_grid": False,
                "execution_time": "2-5 segundos",
                "precision": "Muy Alta",
                "temperature_affects": True
            },
            {
                "id": "ray_tracing_basic",
                "name": "Ray Tracing - Básico",
                "category": "ray_tracing",
                "description": "Ray tracing con directividad implementada",
                "best_for": "Análisis de cobertura SPL con directividad real",
                "requires_sources": True,
                "requires_receivers": False,
                "supports_auto_grid": True,
                "execution_time": "10-30 segundos (5000 rayos)",
                "precision": "Alta",
                "temperature_affects": True
            },
            {
                "id": "ray_tracing_pyroomacoustics",
                "name": "Ray Tracing - Pyroomacoustics",
                "category": "ray_tracing",
                "description": "Motor C++ optimizado para ray tracing",
                "best_for": "Máxima precisión en análisis de cobertura",
                "requires_sources": True,
                "requires_receivers": False,
                "supports_auto_grid": True,
                "execution_time": "20-60 segundos",
                "precision": "Muy Alta",
                "temperature_affects": True
            }
        ],
        "environmental_parameters": {
            "temperature_celsius": {
                "default": 20.0,
                "range": [-10.0, 50.0],
                "unit": "°C",
                "affects": [
                    "Velocidad del sonido",
                    "RT60 (constante de Sabine)",
                    "Absorción atmosférica",
                    "Distancia de propagación"
                ]
            },
            "humidity_percent": {
                "default": 50.0,
                "range": [0.0, 100.0],
                "unit": "%",
                "affects": [
                    "Absorción atmosférica",
                    "Velocidad del sonido (efecto menor)"
                ]
            },
            "atmospheric_pressure_kpa": {
                "default": 101.325,
                "range": [80.0, 120.0],
                "unit": "kPa",
                "affects": [
                    "Densidad del aire",
                    "Absorción atmosférica (efecto menor)"
                ]
            }
        }
    }


@router.post(
    "/validate",
    summary="Validar configuración sin ejecutar",
    description="""
    Valida una configuración de simulación sin ejecutarla.
    
    Útil para validar inputs del usuario antes de simulación costosa.
    Verifica:
    - Geometría válida (dimensiones > 0)
    - Materiales asignados correctamente
    - Sources dentro de bounds (si aplica)
    - Receivers dentro de bounds (si aplica)
    - Parámetros ambientales en rango válido
    - Requerimientos de sources/receivers según tipo
    """
)
async def validate_simulation(request: SimulationRequest) -> Dict:
    """
    Valida configuración sin ejecutar simulación.
    
    Returns:
        {
            "valid": bool,
            "errors": List[str],
            "warnings": List[str]
        }
    """
    errors = []
    warnings = []
    
    try:
        # 1. Validar sources (receivers se validan en el simulador)
        _validate_sources_only(
            request.simulation_type,
            request.sources
        )
        
        # 2. Convertir materiales
        materials_list = (
            request.materials.to_material_assignments()
            if isinstance(request.materials, BoxFaceMaterials)
            else request.materials
        )
        
        # 3. Preparar parámetros
        params = request.params or SimulationParameters()
        if not hasattr(params, 'environmental') or params.environmental is None:
            params.environmental = EnvironmentalConditions()
        
        params_dict = params.model_dump()
        
        # 4. Crear simulador (solo validación)
        simulator = SimulatorFactory.create(
            simulation_type=request.simulation_type,
            geometry=request.geometry,
            materials=materials_list,
            sources=request.sources or [],
            receivers=request.receivers or [],
            params=params_dict
        )
        
        # 5. Validar sin ejecutar
        simulator.validate()
        
        # 6. Warnings sobre temperatura
        temp = params.environmental.temperature_celsius
        if temp < 15:
            warnings.append(
                f"Temperatura baja ({temp}°C). Velocidad del sonido reducida. "
                f"Considerar calefacción para mejor acústica."
            )
        elif temp > 28:
            warnings.append(
                f"Temperatura alta ({temp}°C). Puede afectar confort de congregación. "
                f"Considerar ventilación/AC."
            )
        
        humidity = params.environmental.humidity_percent
        if humidity < 30:
            warnings.append(
                f"Humedad baja ({humidity}%). Mayor absorción del aire en altas frecuencias."
            )
        elif humidity > 70:
            warnings.append(
                f"Humedad alta ({humidity}%). Puede causar incomodidad y problemas con equipos."
            )
        
        return {
            "valid": True,
            "errors": [],
            "warnings": warnings,
            "info": {
                "simulation_type": request.simulation_type.value,
                "requires_sources": request.simulation_type in [
                    SimulationType.RT60_PYROOMACOUSTICS,
                    SimulationType.RAY_TRACING_BASIC,
                    SimulationType.RAY_TRACING_PYROOMACOUSTICS
                ],
                "supports_auto_grid": request.simulation_type in [
                    SimulationType.RAY_TRACING_BASIC,
                    SimulationType.RAY_TRACING_PYROOMACOUSTICS
                ],
                "environmental_conditions": {
                    "temperature_celsius": temp,
                    "humidity_percent": humidity,
                    "speed_of_sound_ms": _calculate_speed_of_sound(temp, humidity)
                }
            }
        }
        
    except ValueError as e:
        errors.append(str(e))
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings
        }
    except Exception as e:
        errors.append(f"Error inesperado: {str(e)}")
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings
        }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _validate_sources_only(
    simulation_type: SimulationType,
    sources: Optional[List[SoundSource]]
) -> None:
    """
    Valida SOLO sources (receivers se validan después en el simulador).
    
    CRÍTICO: Esta función NO valida receivers para permitir grid automático.
    
    Args:
        simulation_type: Tipo de simulación
        sources: Lista de fuentes (puede ser None)
        
    Raises:
        ValueError: Si faltan sources requeridos
    """
    # RT60 pyroomacoustics requiere sources
    if simulation_type == SimulationType.RT60_PYROOMACOUSTICS:
        if not sources or len(sources) == 0:
            raise ValueError(
                f"{simulation_type.value} requiere al menos una fuente de sonido (source)."
            )
    
    # Ray tracing requiere sources (receivers se generan automáticamente si es necesario)
    if simulation_type in [
        SimulationType.RAY_TRACING_BASIC,
        SimulationType.RAY_TRACING_PYROOMACOUSTICS
    ]:
        if not sources or len(sources) == 0:
            raise ValueError(
                f"Ray tracing requiere al menos una fuente de sonido (source)."
            )


def _calculate_speed_of_sound(
    temperature_celsius: float,
    humidity_percent: float
) -> float:
    """
    Calcula velocidad del sonido para metadata.
    
    Args:
        temperature_celsius: Temperatura en °C
        humidity_percent: Humedad en %
        
    Returns:
        Velocidad del sonido en m/s
    """
    # Fórmula simplificada
    c = 331.3 + (0.606 * temperature_celsius)
    
    # Corrección menor por humedad
    humidity_correction = 0.0124 * humidity_percent / 100.0
    c += humidity_correction
    
    return round(c, 2)