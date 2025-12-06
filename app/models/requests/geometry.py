# app/models/requests/geometry.py
"""
Modelos de geometría para el sistema de simulación.

Este módulo define las estructuras de geometría soportadas:
- BoxGeometry: Sala rectangular simple (para Sabine/Eyring)
- Room2DGeometry: Paredes arbitrarias extruidas (para ISM/Ray Tracing)
"""

from typing import List, Literal, Union
from pydantic import BaseModel, Field, field_validator


# ============================================================================
# MODELOS BASE - POSICIÓN Y ORIENTACIÓN
# ============================================================================

class Position2D(BaseModel):
    """
    Posición en 2D (plano horizontal).
    
    Unidades: metros (m)
    Sistema de coordenadas: X (ancho), Y (profundidad)
    """
    x: float = Field(..., description="Coordenada X en metros")
    y: float = Field(..., description="Coordenada Y en metros")
    
    def to_list(self) -> List[float]:
        """Retorna posición como lista [x, y]"""
        return [self.x, self.y]


class Position3D(BaseModel):
    """
    Posición en 3D (espacio completo).
    
    Unidades: metros (m)
    Sistema de coordenadas: X (ancho), Y (altura), Z (profundidad)
    """
    x: float = Field(..., description="Coordenada X en metros")
    y: float = Field(..., description="Coordenada Y (altura) en metros")
    z: float = Field(..., description="Coordenada Z en metros")
    
    def to_list(self) -> List[float]:
        """Retorna posición como lista [x, y, z]"""
        return [self.x, self.y, self.z]


class Orientation3D(BaseModel):
    """
    Orientación 3D usando ángulos de Euler.
    
    Unidades: grados
    Sistema: Yaw-Pitch-Roll (Y-X-Z)
    
    - Yaw: Rotación horizontal (izquierda/derecha)
    - Pitch: Rotación vertical (arriba/abajo)
    - Roll: Rotación lateral (inclinación)
    """
    yaw: float = Field(
        0.0,
        ge=-180.0,
        le=180.0,
        description="Rotación Y (horizontal) en grados"
    )
    pitch: float = Field(
        0.0,
        ge=-90.0,
        le=90.0,
        description="Rotación X (vertical) en grados"
    )
    roll: float = Field(
        0.0,
        ge=-180.0,
        le=180.0,
        description="Rotación Z (inclinación) en grados"
    )
    
    def to_radians(self) -> List[float]:
        """Convierte orientación a radianes [pitch, yaw, roll]"""
        import math
        return [
            math.radians(self.pitch),
            math.radians(self.yaw),
            math.radians(self.roll)
        ]
    
    def to_list(self) -> List[float]:
        """Retorna orientación como lista [yaw, pitch, roll] en grados"""
        return [self.yaw, self.pitch, self.roll]


# ============================================================================
# GEOMETRÍA TIPO BOX - SALA RECTANGULAR SIMPLE
# ============================================================================

class BoxDimensions(BaseModel):
    """
    Dimensiones de una sala rectangular.
    
    Unidades: metros (m)
    Validación: Todas las dimensiones > 0
    """
    length: float = Field(
        ...,
        gt=0.0,
        le=100.0,
        description="Largo de la sala en metros"
    )
    width: float = Field(
        ...,
        gt=0.0,
        le=100.0,
        description="Ancho de la sala en metros"
    )
    height: float = Field(
        ...,
        gt=0.0,
        le=20.0,
        description="Altura de la sala en metros"
    )
    
    def volume(self) -> float:
        """Calcula el volumen de la sala en m³"""
        return self.length * self.width * self.height
    
    def surface_area(self) -> float:
        """Calcula el área superficial total en m²"""
        return 2 * (
            self.length * self.width +  # Piso + Techo
            self.length * self.height +  # Paredes largas
            self.width * self.height     # Paredes cortas
        )
    
    def floor_area(self) -> float:
        """Calcula el área del piso en m²"""
        return self.length * self.width
    
    def ceiling_area(self) -> float:
        """Calcula el área del techo en m²"""
        return self.length * self.width
    
    def walls_area(self) -> float:
        """Calcula el área total de paredes en m²"""
        return 2 * self.height * (self.length + self.width)


class BoxGeometry(BaseModel):
    """
    Geometría rectangular simple (caja).
    
    Uso:
    - Simulaciones RT60 con Sabine/Eyring (analíticas)
    - Cuando no se requiere precisión geométrica
    - Cálculos rápidos de acústica básica
    
    Limitaciones:
    - No soporta paredes arbitrarias
    - No soporta irregularidades
    - Asume sala perfectamente rectangular
    """
    type: Literal["box"] = "box"
    dimensions: BoxDimensions = Field(
        ...,
        description="Dimensiones de la sala rectangular"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "box",
                "dimensions": {
                    "length": 15.0,
                    "width": 10.0,
                    "height": 4.0
                }
            }
        }


# ============================================================================
# GEOMETRÍA TIPO ROOM_2D - PAREDES ARBITRARIAS
# ============================================================================

class WallGeometry(BaseModel):
    """
    Pared definida por dos puntos en 2D.
    
    La pared se extruye verticalmente desde el piso hasta su altura.
    Cada pared tiene dos caras materializables: frontal y posterior.
    """
    id: str = Field(..., description="ID único de la pared")
    start: Position2D = Field(..., description="Punto inicial (2D)")
    end: Position2D = Field(..., description="Punto final (2D)")
    height: float = Field(
        ...,
        gt=0.0,
        le=20.0,
        description="Altura de la pared en metros"
    )
    thickness: float = Field(
        0.2,
        gt=0.0,
        le=1.0,
        description="Grosor de la pared en metros"
    )
    
    @field_validator('id')
    @classmethod
    def validate_id(cls, v: str) -> str:
        """Valida que el ID no esté vacío"""
        if not v or not v.strip():
            raise ValueError("Wall ID cannot be empty")
        return v.strip()
    
    def length(self) -> float:
        """Calcula la longitud de la pared en metros"""
        import math
        dx = self.end.x - self.start.x
        dy = self.end.y - self.start.y
        return math.sqrt(dx**2 + dy**2)
    
    def angle(self) -> float:
        """Calcula el ángulo de la pared en radianes"""
        import math
        dx = self.end.x - self.start.x
        dy = self.end.y - self.start.y
        return math.atan2(dy, dx)
    
    def center(self) -> Position2D:
        """Calcula el punto central de la pared"""
        return Position2D(
            x=(self.start.x + self.end.x) / 2,
            y=(self.start.y + self.end.y) / 2
        )
    
    def area(self) -> float:
        """Calcula el área de una cara de la pared en m²"""
        return self.length() * self.height
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "wall_1",
                "start": {"x": 0.0, "y": 0.0},
                "end": {"x": 10.0, "y": 0.0},
                "height": 3.0,
                "thickness": 0.2
            }
        }


class Room2DGeometry(BaseModel):
    """
    Geometría 2D con paredes arbitrarias que se extruyen verticalmente.
    
    Uso:
    - Simulaciones RT60 con ISM (Image Source Method)
    - Ray Tracing acústico
    - Cuando se requiere precisión geométrica
    
    Características:
    - Paredes pueden estar en cualquier posición/ángulo
    - Piso y techo se generan automáticamente desde las paredes
    - Soporta salas irregulares (no rectangulares)
    
    Validaciones:
    - Mínimo 3 paredes (para formar polígono cerrado)
    - IDs de paredes únicos
    - Altura consistente entre paredes (warning, no error)
    """
    type: Literal["room_2d"] = "room_2d"
    walls: List[WallGeometry] = Field(
        ...,
        min_length=3,
        description="Lista de paredes que forman la sala"
    )
    room_height: float = Field(
        ...,
        gt=0.0,
        le=20.0,
        description="Altura del techo de la sala en metros"
    )
    
    @field_validator('walls')
    @classmethod
    def validate_walls(cls, walls: List[WallGeometry]) -> List[WallGeometry]:
        """Valida que los IDs de paredes sean únicos"""
        ids = [w.id for w in walls]
        if len(ids) != len(set(ids)):
            raise ValueError("Wall IDs must be unique")
        return walls
    
    def get_wall_by_id(self, wall_id: str) -> WallGeometry | None:
        """Busca una pared por su ID"""
        for wall in self.walls:
            if wall.id == wall_id:
                return wall
        return None
    
    def total_wall_area(self) -> float:
        """Calcula el área total de todas las paredes (ambas caras) en m²"""
        return sum(wall.area() * 2 for wall in self.walls)
    
    def extract_floor_points(self) -> List[Position2D]:
        """
        Extrae puntos únicos de todas las paredes para formar el polígono del piso.
        
        Returns:
            Lista de puntos únicos sin orden específico
        """
        points_set = set()
        points_list = []
        
        for wall in self.walls:
            # Agregar punto inicial
            start_key = (round(wall.start.x, 6), round(wall.start.y, 6))
            if start_key not in points_set:
                points_set.add(start_key)
                points_list.append(wall.start)
            
            # Agregar punto final
            end_key = (round(wall.end.x, 6), round(wall.end.y, 6))
            if end_key not in points_set:
                points_set.add(end_key)
                points_list.append(wall.end)
        
        return points_list
    
    def sort_points_clockwise(self, points: List[Position2D]) -> List[Position2D]:
        """
        Ordena puntos en sentido horario alrededor del centroide.
        
        Args:
            points: Lista de puntos a ordenar
            
        Returns:
            Lista de puntos ordenados en sentido horario
        """
        if len(points) < 3:
            return points
        
        # Calcular centroide
        cx = sum(p.x for p in points) / len(points)
        cy = sum(p.y for p in points) / len(points)
        
        # Ordenar por ángulo desde el centroide
        import math
        def angle_from_centroid(p: Position2D) -> float:
            return math.atan2(p.y - cy, p.x - cx)
        
        return sorted(points, key=angle_from_centroid)
    
    def estimate_floor_area(self) -> float:
        """
        Estima el área del piso usando el algoritmo Shoelace.
        
        Returns:
            Área aproximada del piso en m²
        """
        points = self.extract_floor_points()
        if len(points) < 3:
            return 0.0
        
        sorted_points = self.sort_points_clockwise(points)
        
        # Algoritmo Shoelace
        area = 0.0
        n = len(sorted_points)
        for i in range(n):
            j = (i + 1) % n
            area += sorted_points[i].x * sorted_points[j].y
            area -= sorted_points[j].x * sorted_points[i].y
        
        return abs(area) / 2.0
    
    def estimate_volume(self) -> float:
        """Estima el volumen de la sala en m³"""
        return self.estimate_floor_area() * self.room_height
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "room_2d",
                "walls": [
                    {
                        "id": "wall_north",
                        "start": {"x": 0.0, "y": 0.0},
                        "end": {"x": 10.0, "y": 0.0},
                        "height": 3.0,
                        "thickness": 0.2
                    },
                    {
                        "id": "wall_east",
                        "start": {"x": 10.0, "y": 0.0},
                        "end": {"x": 10.0, "y": 8.0},
                        "height": 3.0,
                        "thickness": 0.2
                    },
                    {
                        "id": "wall_south",
                        "start": {"x": 10.0, "y": 8.0},
                        "end": {"x": 0.0, "y": 8.0},
                        "height": 3.0,
                        "thickness": 0.2
                    },
                    {
                        "id": "wall_west",
                        "start": {"x": 0.0, "y": 8.0},
                        "end": {"x": 0.0, "y": 0.0},
                        "height": 3.0,
                        "thickness": 0.2
                    }
                ],
                "room_height": 3.0
            }
        }


# ============================================================================
# UNION TYPE - GEOMETRÍA DE ENTRADA
# ============================================================================

GeometryInput = Union[BoxGeometry, Room2DGeometry]
"""
Union type para geometría de entrada en requests.

Permite que el frontend elija el tipo de geometría según necesidad:
- BoxGeometry: Para simulaciones rápidas (Sabine/Eyring)
- Room2DGeometry: Para simulaciones precisas (ISM/Ray Tracing)
"""


# ============================================================================
# FUNCIONES HELPER
# ============================================================================

def is_box_geometry(geometry: GeometryInput) -> bool:
    """Verifica si la geometría es tipo Box"""
    return geometry.type == "box"


def is_room_2d_geometry(geometry: GeometryInput) -> bool:
    """Verifica si la geometría es tipo Room2D"""
    return geometry.type == "room_2d"


def get_room_height(geometry: GeometryInput) -> float:
    """
    Obtiene la altura de la sala independientemente del tipo.
    
    Args:
        geometry: Geometría de entrada
        
    Returns:
        Altura de la sala en metros
    """
    if is_box_geometry(geometry):
        return geometry.dimensions.height
    else:
        return geometry.room_height


def estimate_volume(geometry: GeometryInput) -> float:
    """
    Estima el volumen de la sala independientemente del tipo.
    
    Args:
        geometry: Geometría de entrada
        
    Returns:
        Volumen estimado en m³
    """
    if is_box_geometry(geometry):
        return geometry.dimensions.volume()
    else:
        return geometry.estimate_volume()