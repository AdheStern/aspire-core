# app/core/acoustics/directivity.py

"""
Sistema de directividad acústica para simulación de propagación de sonido.

Implementa cálculos de atenuación por directividad de parlantes considerando:
- Patrones de dispersión horizontal y vertical
- Dependencia de frecuencia (bajas más omnidireccionales)
- Q-factor para rolloff realista
- Modelo 2D combinado (elipse vs. multiplicación simple)
- Detección automática de subwoofers

Sistema de coordenadas:
- App: X=ancho, Y=altura, Z=largo
- Vectores de dirección normalizados (módulo = 1)
"""

from typing import Tuple, Dict, Optional
import numpy as np


# ============================================================================
# CONSTANTES Y CONFIGURACIÓN
# ============================================================================

Q_FACTORS_BY_TYPE = {
    "point_source": 3.0,
    "two_way": 8.0,
    "three_way": 10.0,
    "line_array": 25.0,
    "powered_line_array": 25.0,
    "passive_line_array": 20.0,
    "subwoofer": 1.5,
    "horn_loaded": 12.0,
    "ceiling_speaker": 4.0,
    "column_array": 15.0
}


# ============================================================================
# CLASE PRINCIPAL: PATRÓN DE DIRECTIVIDAD
# ============================================================================

class DirectivityPattern:
    """
    Patrón de directividad dependiente de frecuencia.
    
    Gestiona la dispersión del sonido de un parlante considerando que:
    - Frecuencias bajas se dispersan más (casi omnidireccional)
    - Frecuencias altas son más direccionales (haz estrecho)
    - El tipo de speaker afecta el comportamiento
    
    Soporta dos modos:
    1. Datos reales del fabricante (si disponibles)
    2. Estimación empírica desde ángulos nominales
    """
    
    def __init__(
        self,
        nominal_h: float,
        nominal_v: float,
        speaker_type: str,
        dispersion_by_frequency: Optional[Dict[str, Dict[str, float]]] = None,
        q_factor: Optional[float] = None
    ):
        """
        Inicializa patrón de directividad.
        
        Args:
            nominal_h: Ángulo horizontal nominal @ 1kHz (grados)
            nominal_v: Ángulo vertical nominal @ 1kHz (grados)
            speaker_type: Tipo de speaker ("Powered Two-Way Loudspeaker", etc.)
            dispersion_by_frequency: Dict con ángulos reales por banda (opcional)
            q_factor: Factor Q de directividad (opcional)
        """
        self.nominal_h = nominal_h
        self.nominal_v = nominal_v
        self.speaker_type = speaker_type
        
        # Usar datos reales si están disponibles, sino estimar
        if dispersion_by_frequency:
            self.frequency_map = dispersion_by_frequency
        else:
            self.frequency_map = self._estimate_frequency_map()
        
        # Usar Q-factor real si está disponible, sino estimar
        if q_factor:
            self.q_factor = q_factor
        else:
            self.q_factor = self._estimate_q_factor()
    
    def get_angles_at_frequency(self, frequency: str) -> Tuple[float, float]:
        """
        Obtiene ángulos de cobertura para una frecuencia específica.
        
        Args:
            frequency: Banda de octava ("125", "250", "500", "1k", "2k", "4k")
        
        Returns:
            Tupla (horizontal_degrees, vertical_degrees)
        """
        angles = self.frequency_map.get(frequency, {})
        h = angles.get("horizontal", self.nominal_h)
        v = angles.get("vertical", self.nominal_v)
        return (h, v)
    
    def _estimate_frequency_map(self) -> Dict[str, Dict[str, float]]:
        """
        Estima directividad por frecuencia desde parámetros nominales.
        
        Usa modelos empíricos basados en comportamiento físico típico:
        - Bajas frecuencias (125-500 Hz): Dispersión amplia
        - Frecuencia nominal (1 kHz): Dispersión especificada
        - Altas frecuencias (2-4 kHz): Dispersión estrecha
        
        Returns:
            Dict con estructura: {"125": {"horizontal": 225, "vertical": 100}, ...}
        """
        type_lower = self.speaker_type.lower()
        
        # Subwoofers: omnidireccionales en todo el rango
        if "subwoofer" in type_lower:
            return {
                "125": {"horizontal": 360, "vertical": 360},
                "250": {"horizontal": 360, "vertical": 360},
                "500": {"horizontal": 360, "vertical": 360},
                "1k": {"horizontal": 360, "vertical": 360},
                "2k": {"horizontal": 270, "vertical": 270},
                "4k": {"horizontal": 180, "vertical": 180}
            }
        
        # Line arrays: muy direccionales verticalmente
        if "line array" in type_lower or "powered line array" in type_lower:
            multipliers = {
                "125": (2.0, 3.0),
                "250": (1.7, 2.5),
                "500": (1.3, 2.0),
                "1k": (1.0, 1.0),
                "2k": (0.8, 0.7),
                "4k": (0.6, 0.5)
            }
        
        # Three-way: mejor control en frecuencias medias
        elif "three-way" in type_lower or "three way" in type_lower:
            multipliers = {
                "125": (2.5, 2.0),
                "250": (2.0, 1.7),
                "500": (1.4, 1.2),
                "1k": (1.0, 1.0),
                "2k": (0.9, 0.9),
                "4k": (0.7, 0.7)
            }
        
        # Two-way y otros (comportamiento estándar)
        else:
            multipliers = {
                "125": (2.5, 2.0),
                "250": (2.0, 1.7),
                "500": (1.5, 1.3),
                "1k": (1.0, 1.0),
                "2k": (0.8, 0.8),
                "4k": (0.6, 0.6)
            }
        
        # Aplicar multiplicadores a ángulos nominales
        frequency_map = {}
        for freq, (mult_h, mult_v) in multipliers.items():
            h = min(self.nominal_h * mult_h, 360)
            v = min(self.nominal_v * mult_v, 360)
            frequency_map[freq] = {
                "horizontal": round(h, 1),
                "vertical": round(v, 1)
            }
        
        return frequency_map
    
    def _estimate_q_factor(self) -> float:
        """
        Estima Q-factor desde tipo de speaker y ángulos de cobertura.
        
        Q-factor relaciona directividad con ganancia:
        - Q = 1: Omnidireccional (esfera)
        - Q = 2: Hemiesférico
        - Q = 8: Speaker típico two-way
        - Q = 25: Line array
        
        Fórmula teórica: Q ≈ 4π / Ω
        Donde Ω = ángulo sólido ≈ (θ_h × θ_v) en radianes²
        
        Returns:
            Q-factor estimado
        """
        type_lower = self.speaker_type.lower()
        
        # Q-factor base según tipo
        if "subwoofer" in type_lower:
            base_q = 1.5
        elif "line array" in type_lower or "powered line array" in type_lower:
            base_q = 25.0
        elif "three-way" in type_lower or "three way" in type_lower:
            base_q = 10.0
        elif "horn" in type_lower:
            base_q = 12.0
        else:
            base_q = 8.0
        
        # Calcular Q teórico desde ángulos
        h_rad = np.radians(self.nominal_h)
        v_rad = np.radians(self.nominal_v)
        solid_angle = h_rad * v_rad
        
        if solid_angle > 0:
            q_theoretical = (4 * np.pi) / solid_angle
        else:
            q_theoretical = base_q
        
        # Promedio entre empírico y teórico para mayor robustez
        q_estimated = (base_q + q_theoretical) / 2.0
        
        return round(q_estimated, 1)


# ============================================================================
# FUNCIONES DE CÁLCULO DE DIRECTIVIDAD
# ============================================================================

def calculate_directivity_attenuation_by_frequency(
    source_direction: np.ndarray,
    ray_direction: np.ndarray,
    directivity_pattern: DirectivityPattern,
    frequency: str
) -> float:
    """
    Calcula atenuación por directividad para una frecuencia específica.
    
    Usa modelo 2D con elipse de cobertura considerando interacción H×V.
    
    Args:
        source_direction: Vector director del parlante (normalizado)
        ray_direction: Vector dirección del rayo (normalizado)
        directivity_pattern: Patrón de directividad del speaker
        frequency: Banda de octava ("125", "250", "500", "1k", "2k", "4k")
    
    Returns:
        Factor de atenuación (0-1), donde 1 = sin atenuación
    """
    # Obtener ángulos para esta frecuencia
    h_angle, v_angle = directivity_pattern.get_angles_at_frequency(frequency)
    q_factor = directivity_pattern.q_factor
    
    # Calcular con modelo 2D
    return calculate_2d_directivity(
        source_direction,
        ray_direction,
        h_angle,
        v_angle,
        q_factor
    )


def calculate_2d_directivity(
    source_direction: np.ndarray,
    ray_direction: np.ndarray,
    h_angle: float,
    v_angle: float,
    q_factor: float
) -> float:
    """
    Calcula atenuación con modelo 2D que considera interacción H×V.
    
    Modela la cobertura como una elipse en lugar de dos ejes independientes.
    Esto es más preciso para ángulos diagonales.
    
    Proceso:
    1. Calcular proyecciones horizontal y vertical del rayo
    2. Determinar distancia al borde de la elipse de cobertura
    3. Aplicar atenuación basada en Q-factor
    
    Args:
        source_direction: Vector director del parlante [x, y, z] normalizado
        ray_direction: Vector dirección del rayo [x, y, z] normalizado
        h_angle: Ángulo de cobertura horizontal (grados)
        v_angle: Ángulo de cobertura vertical (grados)
        q_factor: Factor Q de directividad
    
    Returns:
        Factor de atenuación (0.01-1.0)
    """
    # Normalizar vectores
    source_dir = source_direction / (np.linalg.norm(source_direction) + 1e-10)
    ray_dir = ray_direction / (np.linalg.norm(ray_direction) + 1e-10)
    
    # Calcular ángulo 3D entre vectores
    dot_product = np.clip(np.dot(source_dir, ray_dir), -1.0, 1.0)
    angle_3d_rad = np.arccos(dot_product)
    
    # Proyección en plano horizontal (XZ)
    h_proj_source = np.array([source_dir[0], 0, source_dir[2]])
    h_proj_source = h_proj_source / (np.linalg.norm(h_proj_source) + 1e-10)
    
    h_proj_ray = np.array([ray_dir[0], 0, ray_dir[2]])
    h_proj_ray = h_proj_ray / (np.linalg.norm(h_proj_ray) + 1e-10)
    
    dot_h = np.clip(np.dot(h_proj_source, h_proj_ray), -1.0, 1.0)
    angle_h_rad = np.arccos(dot_h)
    
    # Proyección en plano vertical (YZ)
    v_proj_source = np.array([0, source_dir[1], source_dir[2]])
    v_proj_source = v_proj_source / (np.linalg.norm(v_proj_source) + 1e-10)
    
    v_proj_ray = np.array([0, ray_dir[1], ray_dir[2]])
    v_proj_ray = v_proj_ray / (np.linalg.norm(v_proj_ray) + 1e-10)
    
    dot_v = np.clip(np.dot(v_proj_source, v_proj_ray), -1.0, 1.0)
    angle_v_rad = np.arccos(dot_v)
    
    # Semi-ángulos en radianes
    h_half_rad = np.radians(h_angle / 2.0)
    v_half_rad = np.radians(v_angle / 2.0)
    
    # Ecuación de elipse: (angle_h / h_half)² + (angle_v / v_half)² ≤ 1
    if h_half_rad > 0 and v_half_rad > 0:
        ellipse_distance = (angle_h_rad / h_half_rad) ** 2 + (angle_v_rad / v_half_rad) ** 2
    else:
        # Fallback para ángulos inválidos
        ellipse_distance = 0.0
    
    # Atenuación basada en distancia a borde de elipse
    if ellipse_distance <= 1.0:
        # Dentro de cobertura nominal
        # Patrón suave basado en Q-factor
        pattern_exponent = q_factor / 10.0
        attenuation = (1.0 - np.sqrt(ellipse_distance)) ** pattern_exponent
        return max(attenuation, 0.1)
    else:
        # Fuera de cobertura nominal - rolloff rápido
        excess = np.sqrt(ellipse_distance) - 1.0
        rolloff_db = -20 * excess  # ~-20 dB por unidad de exceso
        rolloff_linear = 10 ** (rolloff_db / 20.0)
        return max(rolloff_linear, 0.01)


def calculate_directivity_attenuation(
    source_direction: np.ndarray,
    ray_direction: np.ndarray,
    h_angle: float,
    v_angle: float,
    is_omni: bool
) -> float:
    """
    Calcula atenuación por directividad (versión simple sin frecuencia).
    
    Mantiene compatibilidad con código existente que no especifica frecuencia.
    Usa Q-factor estimado genérico.
    
    Args:
        source_direction: Vector director del parlante normalizado
        ray_direction: Vector dirección del rayo normalizado
        h_angle: Ángulo horizontal de cobertura (grados) o 360 para omni
        v_angle: Ángulo vertical de cobertura (grados) o 360 para omni
        is_omni: Si True, retorna 1.0 (sin atenuación)
    
    Returns:
        Factor de atenuación (0.01-1.0)
    """
    # Omnidireccional: sin atenuación
    if is_omni or h_angle >= 360 or v_angle >= 360:
        return 1.0
    
    # Q-factor genérico para compatibilidad
    q_factor = 8.0
    
    # Usar modelo 2D
    return calculate_2d_directivity(
        source_direction,
        ray_direction,
        h_angle,
        v_angle,
        q_factor
    )


# ============================================================================
# HELPERS PARA GEOMETRÍA Y ORIENTACIÓN
# ============================================================================

def orientation_to_vector(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """
    Convierte orientación euler (yaw, pitch, roll) a vector director.
    
    Convención:
    - Yaw: Rotación horizontal (0° = frente, 90° = derecha)
    - Pitch: Inclinación vertical (0° = horizontal, -10° = abajo)
    - Roll: Rotación axial (típicamente 0° para speakers)
    
    Args:
        yaw: Ángulo horizontal en grados
        pitch: Ángulo vertical en grados
        roll: Ángulo de roll en grados (usualmente 0)
    
    Returns:
        Vector director normalizado [x, y, z]
    """
    yaw_rad = np.radians(yaw)
    pitch_rad = np.radians(pitch)
    
    # Conversión a vector cartesiano
    x = np.cos(pitch_rad) * np.sin(yaw_rad)
    y = np.sin(pitch_rad)
    z = np.cos(pitch_rad) * np.cos(yaw_rad)
    
    vector = np.array([x, y, z])
    return vector / np.linalg.norm(vector)


def calculate_angle_between(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Calcula ángulo entre dos vectores en grados.
    
    Args:
        vec1: Primer vector
        vec2: Segundo vector
    
    Returns:
        Ángulo en grados (0-180)
    """
    # Normalizar vectores
    v1 = vec1 / (np.linalg.norm(vec1) + 1e-10)
    v2 = vec2 / (np.linalg.norm(vec2) + 1e-10)
    
    # Producto punto limitado a [-1, 1]
    dot_product = np.clip(np.dot(v1, v2), -1.0, 1.0)
    
    # Ángulo en radianes y convertir a grados
    angle_rad = np.arccos(dot_product)
    return np.degrees(angle_rad)


# ============================================================================
# VALIDACIÓN DE POSICIONES
# ============================================================================

def validate_position_in_bounds(
    position: Tuple[float, float, float],
    bounds: Tuple[float, float, float],
    entity_name: str = "Entity"
) -> None:
    """
    Valida que una posición esté dentro de los límites de la sala.
    
    Args:
        position: Tupla (x, y, z) en metros
        bounds: Tupla (width, height, length) límites de sala
        entity_name: Nombre descriptivo para mensajes de error
    
    Raises:
        ValueError: Si la posición está fuera de límites
    """
    x, y, z = position
    (x_min, x_max), (y_min, y_max), (z_min, z_max) = bounds
    
    if not (x_min <= x <= x_max):  
        raise ValueError(
            f"{entity_name} X={x:.2f}m fuera de límites [{x_min:.2f}, {x_max:.2f}]m"
        )
    
    if not (y_min <= y <= y_max): 
        raise ValueError(
            f"{entity_name} Y={y:.2f}m fuera de límites [{y_min:.2f}, {y_max:.2f}]m"
        )
    
    if not (z_min <= z <= z_max): 
        raise ValueError(
            f"{entity_name} Z={z:.2f}m fuera de límites [{z_min:.2f}, {z_max:.2f}]m"
        )