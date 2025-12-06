# app/models/requests/sources.py

"""
Modelos de request para fuentes sonoras y puntos de medición.
"""

from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class Position3D(BaseModel):
    """Posición 3D en metros (sistema App: X=ancho, Y=altura, Z=largo)."""
    x: float = Field(..., description="Posición en eje X (ancho) en metros")
    y: float = Field(..., description="Posición en eje Y (altura) en metros")
    z: float = Field(..., description="Posición en eje Z (largo) en metros")


class Orientation3D(BaseModel):
    """Orientación 3D en ángulos Euler (grados)."""
    yaw: float = Field(default=0, description="Rotación horizontal (0°=frente, 90°=derecha)")
    pitch: float = Field(default=0, description="Inclinación vertical (0°=horizontal, -10°=abajo)")
    roll: float = Field(default=0, description="Rotación axial (típicamente 0° para speakers)")


class SpeakerSpecifications(BaseModel):
    """
    Especificaciones técnicas completas de un parlante.
    
    Incluye datos de catálogo + parámetros opcionales para directividad avanzada.
    """
    catalog_id: str = Field(..., description="ID del catálogo (ej: 'jbl-prx915')")
    brand: str = Field(..., description="Fabricante (ej: 'JBL')")
    model: str = Field(..., description="Modelo (ej: 'PRX915')")
    type: str = Field(..., description="Tipo de speaker (ej: 'Powered Two-Way Loudspeaker')")
    
    # Potencia
    power_watts_peak: Optional[float] = Field(None, description="Potencia pico en watts")
    power_watts_rms: Optional[float] = Field(None, description="Potencia RMS en watts")
    
    # SPL
    spl_1m: float = Field(..., description="SPL @ 1m en dB")
    max_spl: Optional[float] = Field(None, description="SPL máximo en dB")
    
    # Frecuencia
    frequency_range: list[float] = Field(..., description="Rango [min_hz, max_hz]")
    
    # Dispersión nominal @ 1kHz
    dispersion: Dict[str, Any] = Field(
        ...,
        description="Dispersión nominal: {'h': 90, 'v': 50} o {'h': 'Omni', 'v': 'Omni'}"
    )
    
    # Directividad avanzada (opcional - para futuro)
    q_factor: Optional[float] = Field(
        None,
        description="Factor Q de directividad (1.5-40). Si None, se estima automáticamente."
    )
    
    dispersion_by_frequency: Optional[Dict[str, Dict[str, float]]] = Field(
        None,
        description="Dispersión por banda de octava. Ej: {'1k': {'horizontal': 90, 'vertical': 50}}. Si None, se estima."
    )
    
    # Físicas
    weight_kg: Optional[float] = Field(None, description="Peso en kilogramos")
    dimensions_mm: Optional[Dict[str, float]] = Field(None, description="Dimensiones en mm")
    
    # Metadata
    notes: Optional[str] = Field(None, description="Notas adicionales")
    
    class Config:
        json_schema_extra = {
            "example": {
                "catalog_id": "jbl-prx915",
                "brand": "JBL",
                "model": "PRX915",
                "type": "Powered Two-Way Loudspeaker",
                "spl_1m": 134,
                "max_spl": 136,
                "frequency_range": [55, 20000],
                "dispersion": {"h": 90, "v": 50},
                "q_factor": 9.0,
                "dispersion_by_frequency": {
                    "125": {"horizontal": 225, "vertical": 100},
                    "1k": {"horizontal": 90, "vertical": 50},
                    "4k": {"horizontal": 54, "vertical": 30}
                }
            }
        }
    
    def is_subwoofer(self) -> bool:
        """Detecta si el speaker es un subwoofer."""
        type_lower = self.type.lower()
        model_lower = self.model.lower()
        
        # Detección por tipo o modelo
        if "subwoofer" in type_lower or "sub" in type_lower:
            return True
        
        if "xlf" in model_lower or "sub" in model_lower:
            return True
        
        # Detección por dispersión omnidireccional
        disp_h = self.dispersion.get("h", 0)
        disp_v = self.dispersion.get("v", 0)
        
        if disp_h == "Omni" or disp_v == "Omni":
            return True
        
        # Detección por rango de frecuencias (solo graves)
        if self.frequency_range:
            max_freq = self.frequency_range[1] if len(self.frequency_range) > 1 else 20000
            if max_freq < 300:
                return True
        
        return False


class SoundSource(BaseModel):
    """Fuente sonora (parlante) con posición, orientación y especificaciones."""
    id: str = Field(..., description="Identificador único de la fuente")
    name: Optional[str] = Field(None, description="Nombre descriptivo")
    
    # Referencia al catálogo
    catalog_id: str = Field(..., description="ID del speaker en catálogo")
    
    # Geometría
    position: Position3D = Field(..., description="Posición 3D en la sala")
    orientation: Orientation3D = Field(
        default_factory=Orientation3D,
        description="Orientación 3D del parlante"
    )
    
    # Especificaciones (cargadas desde catálogo)
    specifications: SpeakerSpecifications = Field(
        ...,
        description="Especificaciones técnicas completas del speaker"
    )
    
    # Estado operacional
    enabled: bool = Field(default=True, description="Si la fuente está activa")
    gain_db: float = Field(default=0.0, description="Ganancia adicional en dB")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "main_left",
                "name": "Main Left Speaker",
                "catalog_id": "jbl-prx915",
                "position": {"x": 5.0, "y": 4.0, "z": 2.0},
                "orientation": {"yaw": 0, "pitch": -10, "roll": 0},
                "specifications": {
                    "catalog_id": "jbl-prx915",
                    "brand": "JBL",
                    "model": "PRX915",
                    "type": "Powered Two-Way Loudspeaker",
                    "spl_1m": 134,
                    "frequency_range": [55, 20000],
                    "dispersion": {"h": 90, "v": 50}
                }
            }
        }


class MeasurementPoint(BaseModel):
    """Punto de medición (receptor) para análisis acústico."""
    id: str = Field(..., description="Identificador único del receptor")
    name: Optional[str] = Field(None, description="Nombre descriptivo")
    position: Position3D = Field(..., description="Posición 3D en la sala")
    enabled: bool = Field(default=True, description="Si el receptor está activo")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "audience_center",
                "name": "Centro Audiencia",
                "position": {"x": 7.5, "y": 1.2, "z": 10.0}
            }
        }