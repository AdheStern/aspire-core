# app/models/responses/common.py
"""
Modelos de response comunes para todas las simulaciones.

Este módulo define:
- BaseResponse genérico
- SimulationMetadata
- Modelos de error
"""

from datetime import datetime
from typing import Generic, TypeVar, Optional
from pydantic import BaseModel, Field

from app.schemas.enums import SimulationStatus, SimulationType


# ============================================================================
# METADATA DE SIMULACIÓN
# ============================================================================

class SimulationMetadata(BaseModel):
    """
    Metadata de la simulación ejecutada.
    
    Contiene información sobre el proceso de simulación,
    no sobre los resultados.
    """
    simulation_type: SimulationType = Field(
        ...,
        description="Tipo de simulación ejecutada"
    )
    engine: str = Field(
        ...,
        description="Motor de simulación usado (ej: 'sabine_formula', 'pyroomacoustics_ism')"
    )
    execution_time_ms: float = Field(
        ...,
        ge=0.0,
        description="Tiempo de ejecución en milisegundos"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp de la simulación (UTC)"
    )
    version: str = Field(
        "1.0.0",
        description="Versión del motor de simulación"
    )
    
    # Información adicional opcional
    warnings: list[str] = Field(
        default_factory=list,
        description="Advertencias durante la simulación (no críticas)"
    )
    
    class Config:
        # --- MODIFICACIÓN: Asegura que los enums se serialicen a sus valores de string ---
        use_enum_values = True
        json_schema_extra = {
            "example": {
                "simulation_type": "rt60_sabine",
                "engine": "sabine_formula",
                "execution_time_ms": 42.5,
                "timestamp": "2025-11-05T12:00:00Z",
                "version": "1.0.0",
                "warnings": []
            }
        }


# ============================================================================
# BASE RESPONSE GENÉRICO
# ============================================================================

TData = TypeVar('TData')


class BaseResponse(BaseModel, Generic[TData]):
    """
    Response base genérico para todas las simulaciones.
    
    Usa Generic para permitir diferentes tipos de datos.
    Siempre incluye status, data y metadata.
    
    Type Parameters:
        TData: Tipo de los datos de respuesta (RT60Results, RayTracingResults, etc.)
    """
    status: SimulationStatus = Field(
        ...,
        description="Estado de la simulación"
    )
    data: TData = Field(
        ...,
        description="Datos de resultado de la simulación"
    )
    metadata: SimulationMetadata = Field(
        ...,
        description="Metadata de la simulación"
    )
    message: Optional[str] = Field(
        None,
        description="Mensaje adicional (ej: descripción de error)"
    )
    
    class Config:
        # --- MODIFICACIÓN: Asegura que los enums se serialicen a sus valores de string ---
        use_enum_values = True
        # Permitir tipos genéricos en schema
        json_schema_extra = {
            "example": {
                "status": "success",
                "data": {},  # Será reemplazado por el tipo específico
                "metadata": {
                    "simulation_type": "rt60_sabine",
                    "engine": "sabine_formula",
                    "execution_time_ms": 42.5,
                    "timestamp": "2025-11-05T12:00:00Z",
                    "version": "1.0.0"
                },
                "message": None
            }
        }


# ============================================================================
# RESPONSE DE ERROR
# ============================================================================

class ErrorDetail(BaseModel):
    """
    Detalle de un error durante la simulación.
    
    Proporciona información estructurada sobre errores.
    """
    error_code: str = Field(
        ...,
        description="Código de error (ej: 'INVALID_GEOMETRY', 'SIMULATION_FAILED')"
    )
    error_message: str = Field(
        ...,
        description="Mensaje de error legible"
    )
    field: Optional[str] = Field(
        None,
        description="Campo específico que causó el error (si aplica)"
    )
    details: Optional[dict] = Field(
        None,
        description="Detalles adicionales del error"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "error_code": "INVALID_MATERIAL",
                "error_message": "Absorption coefficient out of range",
                "field": "materials.floor.hz_1k",
                "details": {
                    "value": 1.5,
                    "valid_range": [0.0, 1.0]
                }
            }
        }


class ErrorResponse(BaseModel):
    """
    Response para errores durante la simulación.
    
    Similar a BaseResponse pero sin datos de resultado.
    """
    status: SimulationStatus = Field(
        SimulationStatus.ERROR,
        description="Estado de la simulación (siempre 'error')"
    )
    message: str = Field(
        ...,
        description="Mensaje de error principal"
    )
    errors: list[ErrorDetail] = Field(
        default_factory=list,
        description="Lista de errores detallados"
    )
    metadata: Optional[SimulationMetadata] = Field(
        None,
        description="Metadata parcial (si la simulación comenzó)"
    )
    
    class Config:
        # --- MODIFICACIÓN: Asegura que los enums se serialicen a sus valores de string ---
        use_enum_values = True
        json_schema_extra = {
            "example": {
                "status": "error",
                "message": "Simulation failed due to invalid input",
                "errors": [
                    {
                        "error_code": "INVALID_GEOMETRY",
                        "error_message": "Room height must be positive",
                        "field": "geometry.room_height",
                        "details": {"value": -1.0}
                    }
                ],
                "metadata": None
            }
        }


# ============================================================================
# HELPERS PARA CREAR RESPONSES
# ============================================================================

def create_success_response(
    data: TData,
    simulation_type: SimulationType,
    engine: str,
    execution_time_ms: float,
    warnings: list[str] | None = None
) -> BaseResponse[TData]:
    """
    Helper para crear response de éxito.
    """
    return BaseResponse(
        status=SimulationStatus.SUCCESS,
        data=data,
        metadata=SimulationMetadata(
            simulation_type=simulation_type,
            engine=engine,
            execution_time_ms=execution_time_ms,
            warnings=warnings or []
        )
    )


def create_error_response(
    message: str,
    errors: list[ErrorDetail] | None = None,
    metadata: SimulationMetadata | None = None
) -> ErrorResponse:
    """
    Helper para crear response de error.
    """
    return ErrorResponse(
        status=SimulationStatus.ERROR,
        message=message,
        errors=errors or [],
        metadata=metadata
    )


def create_error_detail(
    error_code: str,
    error_message: str,
    field: str | None = None,
    details: dict | None = None
) -> ErrorDetail:
    """
    Helper para crear un ErrorDetail.
    """
    return ErrorDetail(
        error_code=error_code,
        error_message=error_message,
        field=field,
        details=details
    )


# ============================================================================
# CÓDIGOS DE ERROR COMUNES
# ============================================================================

class ErrorCodes:
    """
    Códigos de error estándar del sistema.
    """
    # Errores de validación
    INVALID_GEOMETRY = "INVALID_GEOMETRY"
    INVALID_MATERIAL = "INVALID_MATERIAL"
    INVALID_SOURCE = "INVALID_SOURCE"
    INVALID_RECEIVER = "INVALID_RECEIVER"
    INVALID_PARAMS = "INVALID_PARAMS"
    
    # Errores de simulación
    SIMULATION_FAILED = "SIMULATION_FAILED"
    ENGINE_ERROR = "ENGINE_ERROR"
    CONVERGENCE_ERROR = "CONVERGENCE_ERROR"
    TIMEOUT = "TIMEOUT"
    
    # Errores de configuración
    UNSUPPORTED_GEOMETRY = "UNSUPPORTED_GEOMETRY"
    UNSUPPORTED_SIMULATION_TYPE = "UNSUPPORTED_SIMULATION_TYPE"
    MISSING_DEPENDENCIES = "MISSING_DEPENDENCIES"
    
    # Errores de datos
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    INVALID_FREQUENCY_BAND = "INVALID_FREQUENCY_BAND"
    
    @classmethod
    def is_validation_error(cls, code: str) -> bool:
        return code in {
            cls.INVALID_GEOMETRY, cls.INVALID_MATERIAL, cls.INVALID_SOURCE,
            cls.INVALID_RECEIVER, cls.INVALID_PARAMS
        }
    
    @classmethod
    def is_simulation_error(cls, code: str) -> bool:
        return code in {
            cls.SIMULATION_FAILED, cls.ENGINE_ERROR, cls.CONVERGENCE_ERROR,
            cls.TIMEOUT
        }


# ============================================================================
# TYPE ALIASES PARA RESPUESTAS COMUNES
# ============================================================================

SuccessResponse = BaseResponse