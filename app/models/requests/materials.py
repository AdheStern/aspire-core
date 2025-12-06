# app/models/requests/materials.py
"""
Modelos de materiales acústicos y asignación a superficies.

Este módulo define:
- Coeficientes de absorción por banda de frecuencia
- Sistema de identificación de caras (FaceId)
- Asignación de materiales a caras específicas
"""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# ============================================================================
# COEFICIENTES DE ABSORCIÓN
# ============================================================================

class AbsorptionCoefficients(BaseModel):
    """
    Coeficientes de absorción sonora por banda de frecuencia.
    
    Según ISO 354 y ISO 11654.
    Rango válido: 0.0 (reflectante) a 1.0 (100% absorbente)
    
    IMPORTANTE: Keys como strings para compatibilidad con frontend.
    Formato: "125", "250", "500", "1k", "2k", "4k"
    """
    hz_125: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        alias="125",
        description="Coeficiente a 125 Hz"
    )
    hz_250: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        alias="250",
        description="Coeficiente a 250 Hz"
    )
    hz_500: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        alias="500",
        description="Coeficiente a 500 Hz"
    )
    hz_1k: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        alias="1k",
        description="Coeficiente a 1000 Hz"
    )
    hz_2k: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        alias="2k",
        description="Coeficiente a 2000 Hz"
    )
    hz_4k: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        alias="4k",
        description="Coeficiente a 4000 Hz"
    )
    
    class Config:
        populate_by_name = True  # Permite ambos formatos (alias y nombre)
        json_schema_extra = {
            "example": {
                "125": 0.10,
                "250": 0.05,
                "500": 0.06,
                "1k": 0.07,
                "2k": 0.09,
                "4k": 0.08
            }
        }
    
    def to_dict(self) -> Dict[str, float]:
        """
        Retorna coeficientes como diccionario con keys string.
        
        Returns:
            {"125": 0.10, "250": 0.05, ..., "4k": 0.08}
        """
        return {
            "125": self.hz_125,
            "250": self.hz_250,
            "500": self.hz_500,
            "1k": self.hz_1k,
            "2k": self.hz_2k,
            "4k": self.hz_4k
        }
    
    def get_by_frequency(self, freq: str) -> float:
        """
        Obtiene coeficiente para una frecuencia específica.
        
        Args:
            freq: Frecuencia como string ("125", "1k", etc.)
            
        Returns:
            Coeficiente de absorción
            
        Raises:
            ValueError: Si la frecuencia no es válida
        """
        freq_map = {
            "125": self.hz_125,
            "250": self.hz_250,
            "500": self.hz_500,
            "1k": self.hz_1k,
            "1000": self.hz_1k,
            "2k": self.hz_2k,
            "2000": self.hz_2k,
            "4k": self.hz_4k,
            "4000": self.hz_4k
        }
        
        if freq not in freq_map:
            raise ValueError(f"Invalid frequency: {freq}")
        
        return freq_map[freq]
    
    def average(self) -> float:
        """
        Calcula el coeficiente de absorción promedio (NRC aproximado).
        
        NRC (Noise Reduction Coefficient) = promedio de 250, 500, 1k, 2k Hz
        
        Returns:
            Coeficiente promedio redondeado a 2 decimales
        """
        nrc = (self.hz_250 + self.hz_500 + self.hz_1k + self.hz_2k) / 4.0
        return round(nrc, 2)
    
    def is_highly_absorptive(self, threshold: float = 0.5) -> bool:
        """
        Verifica si el material es altamente absorbente.
        
        Args:
            threshold: Umbral de absorción promedio
            
        Returns:
            True si el promedio supera el umbral
        """
        return self.average() >= threshold
    
    def is_reflective(self, threshold: float = 0.2) -> bool:
        """
        Verifica si el material es principalmente reflectante.
        
        Args:
            threshold: Umbral de absorción promedio
            
        Returns:
            True si el promedio está por debajo del umbral
        """
        return self.average() < threshold


# ============================================================================
# IDENTIFICACIÓN DE CARAS (FaceId)
# ============================================================================

class FaceId(BaseModel):
    """
    Identificador único de una cara en la geometría.
    
    Sistema de identificación jerárquico:
    - element_type: Tipo de elemento (wall, room, pillar, etc.)
    - element_id: ID único del elemento
    - face_name: Nombre de la cara específica
    
    Ejemplos:
    - FaceId(element_type="wall", element_id="wall_1", face_name="front")
    - FaceId(element_type="room", element_id="main", face_name="floor")
    - FaceId(element_type="opening", element_id="door_1", face_name="frame")
    """
    element_type: Literal["wall", "room", "opening", "pillar", "platform", "stage"] = Field(
        ...,
        description="Tipo de elemento geométrico"
    )
    element_id: str = Field(
        ...,
        description="ID único del elemento"
    )
    face_name: str = Field(
        ...,
        description="Nombre de la cara (front, back, floor, ceiling, etc.)"
    )
    
    @field_validator('element_id', 'face_name')
    @classmethod
    def validate_not_empty(cls, v: str) -> str:
        """Valida que los campos no estén vacíos"""
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()
    
    def to_string(self) -> str:
        """
        Convierte FaceId a string único.
        
        Returns:
            String en formato "element_type:element_id:face_name"
        """
        return f"{self.element_type}:{self.element_id}:{self.face_name}"
    
    def __hash__(self):
        """Permite usar FaceId como key en diccionarios"""
        return hash(self.to_string())
    
    def __eq__(self, other):
        """Permite comparar FaceIds"""
        if not isinstance(other, FaceId):
            return False
        return self.to_string() == other.to_string()
    
    class Config:
        frozen = True  # Hace el modelo inmutable (necesario para hash)
        json_schema_extra = {
            "examples": [
                {
                    "element_type": "wall",
                    "element_id": "wall_1",
                    "face_name": "front"
                },
                {
                    "element_type": "room",
                    "element_id": "main",
                    "face_name": "floor"
                }
            ]
        }


# ============================================================================
# HELPERS PARA CREAR FaceId
# ============================================================================

class FaceIdHelpers:
    """
    Helper class para crear FaceIds comunes.
    
    Proporciona métodos estáticos para crear FaceIds de forma consistente.
    """
    
    @staticmethod
    def wall_front(wall_id: str) -> FaceId:
        """Crea FaceId para cara frontal de pared"""
        return FaceId(element_type="wall", element_id=wall_id, face_name="front")
    
    @staticmethod
    def wall_back(wall_id: str) -> FaceId:
        """Crea FaceId para cara posterior de pared"""
        return FaceId(element_type="wall", element_id=wall_id, face_name="back")
    
    @staticmethod
    def room_floor() -> FaceId:
        """Crea FaceId para piso de la sala"""
        return FaceId(element_type="room", element_id="main", face_name="floor")
    
    @staticmethod
    def room_ceiling() -> FaceId:
        """Crea FaceId para techo de la sala"""
        return FaceId(element_type="room", element_id="main", face_name="ceiling")
    
    @staticmethod
    def opening(opening_id: str) -> FaceId:
        """Crea FaceId para abertura (puerta/ventana)"""
        return FaceId(element_type="opening", element_id=opening_id, face_name="front")
    
    @staticmethod
    def pillar(pillar_id: str) -> FaceId:
        """Crea FaceId para pilar"""
        return FaceId(element_type="pillar", element_id=pillar_id, face_name="all")
    
    @staticmethod
    def platform_top(platform_id: str) -> FaceId:
        """Crea FaceId para superficie superior de plataforma"""
        return FaceId(element_type="platform", element_id=platform_id, face_name="top")
    
    @staticmethod
    def from_string(face_id_str: str) -> FaceId:
        """
        Crea FaceId desde string.
        
        Args:
            face_id_str: String en formato "element_type:element_id:face_name"
            
        Returns:
            FaceId correspondiente
            
        Raises:
            ValueError: Si el formato es inválido
        """
        parts = face_id_str.split(":")
        if len(parts) != 3:
            raise ValueError(f"Invalid FaceId string format: {face_id_str}")
        
        return FaceId(
            element_type=parts[0],
            element_id=parts[1],
            face_name=parts[2]
        )


# ============================================================================
# ASIGNACIÓN DE MATERIALES
# ============================================================================

class MaterialAssignment(BaseModel):
    """
    Asignación de material a una cara específica.
    
    Vincula un FaceId con sus coeficientes de absorción y
    opcionalmente un ID de material del catálogo.
    """
    face_id: FaceId = Field(
        ...,
        description="Identificador de la cara"
    )
    material_id: Optional[str] = Field(
        None,
        description="ID del material en el catálogo (opcional)"
    )
    absorption: AbsorptionCoefficients = Field(
        ...,
        description="Coeficientes de absorción"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "face_id": {
                    "element_type": "wall",
                    "element_id": "wall_1",
                    "face_name": "front"
                },
                "material_id": "concrete-block-painted",
                "absorption": {
                    "125": 0.10,
                    "250": 0.05,
                    "500": 0.06,
                    "1k": 0.07,
                    "2k": 0.09,
                    "4k": 0.08
                }
            }
        }


# ============================================================================
# ASIGNACIÓN SIMPLIFICADA PARA BOX
# ============================================================================

class BoxFaceMaterials(BaseModel):
    """
    Asignación simplificada de materiales para geometría Box.
    
    Agrupa caras similares:
    - floor: Piso
    - ceiling: Techo
    - walls: Las 4 paredes (mismo material)
    
    Uso: Simplifica requests para salas rectangulares simples.
    """
    floor: AbsorptionCoefficients = Field(
        ...,
        description="Material del piso"
    )
    ceiling: AbsorptionCoefficients = Field(
        ...,
        description="Material del techo"
    )
    walls: AbsorptionCoefficients = Field(
        ...,
        description="Material de las 4 paredes"
    )
    
    def to_material_assignments(self) -> List[MaterialAssignment]:
        """
        Convierte a lista de MaterialAssignments explícitos.
        
        Returns:
            Lista con 6 asignaciones (floor, ceiling, 4 paredes)
        """
        return [
            # Piso
            MaterialAssignment(
                face_id=FaceIdHelpers.room_floor(),
                absorption=self.floor
            ),
            # Techo
            MaterialAssignment(
                face_id=FaceIdHelpers.room_ceiling(),
                absorption=self.ceiling
            ),
            # 4 paredes (todas con el mismo material)
            MaterialAssignment(
                face_id=FaceId(element_type="wall", element_id="north", face_name="front"),
                absorption=self.walls
            ),
            MaterialAssignment(
                face_id=FaceId(element_type="wall", element_id="south", face_name="front"),
                absorption=self.walls
            ),
            MaterialAssignment(
                face_id=FaceId(element_type="wall", element_id="east", face_name="front"),
                absorption=self.walls
            ),
            MaterialAssignment(
                face_id=FaceId(element_type="wall", element_id="west", face_name="front"),
                absorption=self.walls
            ),
        ]
    
    class Config:
        json_schema_extra = {
            "example": {
                "floor": {
                    "125": 0.02,
                    "250": 0.06,
                    "500": 0.14,
                    "1k": 0.37,
                    "2k": 0.60,
                    "4k": 0.65
                },
                "ceiling": {
                    "125": 0.30,
                    "250": 0.50,
                    "500": 0.70,
                    "1k": 0.80,
                    "2k": 0.75,
                    "4k": 0.70
                },
                "walls": {
                    "125": 0.10,
                    "250": 0.05,
                    "500": 0.06,
                    "1k": 0.07,
                    "2k": 0.09,
                    "4k": 0.08
                }
            }
        }


# ============================================================================
# TYPE ALIASES
# ============================================================================

MaterialsMap = Dict[FaceId, MaterialAssignment]
"""
Diccionario que mapea FaceIds a sus MaterialAssignments.

Uso interno para almacenar asignaciones de materiales.
"""