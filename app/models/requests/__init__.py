# app/models/requests/__init__.py

"""
Modelos de request para el sistema de simulación.
"""

# Geometry
from app.models.requests.geometry import (
    Position2D,
    Position3D,
    Orientation3D,
    BoxDimensions,
    BoxGeometry,
    WallGeometry,
    Room2DGeometry,
    GeometryInput,
)

# Materials
from app.models.requests.materials import (
    AbsorptionCoefficients,
    FaceId,
    MaterialAssignment,
    BoxFaceMaterials,
)

# Sources
from app.models.requests.sources import (
    SoundSource,
    MeasurementPoint,
    SpeakerSpecifications,
)

# Simulation
from app.models.requests.simulation import (
    EnvironmentalConditions,
    SimulationParameters,
)

# Auto Simulation 
from app.models.requests.auto_simulation import (
    AutoSimulationParams,
    AutoSimulationRequest,
)

__all__ = [
    # Geometry
    "Position2D",
    "Position3D",
    "Orientation3D",
    "BoxDimensions",
    "BoxGeometry",
    "WallGeometry",
    "Room2DGeometry",
    "GeometryInput",
    
    # Materials
    "AbsorptionCoefficients",
    "FaceId",
    "MaterialAssignment",
    "BoxFaceMaterials",
    
    # Sources
    "SoundSource",
    "MeasurementPoint",
    "SpeakerSpecifications",
    
    # Simulation
    "EnvironmentalConditions",
    "SimulationParameters",
    
    # Auto Simulation
    "AutoSimulationParams",
    "AutoSimulationRequest",
]