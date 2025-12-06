# app/models/responses/__init__.py
"""
Modelos de response para el sistema de simulación.

Este módulo agrupa todos los modelos Pydantic usados
en los responses de la API.
"""

# Common
from app.models.responses.common import (
    SimulationMetadata,
    BaseResponse,
    ErrorDetail,
    ErrorResponse,
    ErrorCodes,
    create_success_response,
    create_error_response,
    create_error_detail,
    SuccessResponse,
)

# RT60
from app.models.responses.rt60 import (
    RT60Results,
    SourceReceiverRT60,
    DetailedRT60Results,
    RT60Response,
    DetailedRT60Response,
    create_rt60_response,
)

# Ray Tracing
from app.models.responses.ray_tracing import (
    FrequencyBandMetrics,
    ReceiverMetrics,
    SourceReceiverPairMetrics,
    RayTracingResults,
    RayTracingResponse,
    create_receiver_metrics,
)

__all__ = [
    # Common
    "SimulationMetadata",
    "BaseResponse",
    "ErrorDetail",
    "ErrorResponse",
    "ErrorCodes",
    "create_success_response",
    "create_error_response",
    "create_error_detail",
    "SuccessResponse",
    
    # RT60
    "RT60Results",
    "SourceReceiverRT60",
    "DetailedRT60Results",
    "RT60Response",
    "DetailedRT60Response",
    "create_rt60_response",
    
    # Ray Tracing
    "FrequencyBandMetrics",
    "ReceiverMetrics",
    "SourceReceiverPairMetrics",
    "RayTracingResults",
    "RayTracingResponse",
    "create_receiver_metrics",
]