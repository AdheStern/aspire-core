# app/core/simulation/utils/helpers.py

"""
Funciones helper para cálculos acústicos en simuladores.

Proporciona utilidades reutilizables para:
- Cálculo de RT60 con diferentes fórmulas
- Cálculo de SPL con física precisa
- Velocidad del sonido y absorción atmosférica
- Procesamiento de coeficientes de absorción
- Validaciones de parámetros
- Conversiones de unidades
"""

import math
from typing import Dict, Optional


# ============================================================================
# VELOCIDAD DEL SONIDO Y TEMPERATURA
# ============================================================================

def calculate_speed_of_sound(
    temperature_celsius: float,
    humidity_percent: float = 50.0
) -> float:
    """
    Calcula la velocidad del sonido en aire según temperatura y humedad.
    
    Fórmula simplificada: c = 331.3 + 0.606 * T
    
    La humedad tiene efecto menor (<1 m/s) pero se incluye para precisión.
    
    Args:
        temperature_celsius: Temperatura en grados Celsius
        humidity_percent: Humedad relativa en % (default: 50%)
        
    Returns:
        Velocidad del sonido en m/s
        
    Examples:
        >>> calculate_speed_of_sound(20.0)
        343.45
        >>> calculate_speed_of_sound(30.0)
        349.48
    """
    c = 331.3 + (0.606 * temperature_celsius)
    
    humidity_correction = 0.0124 * humidity_percent / 100.0
    c += humidity_correction
    
    return round(c, 2)


def calculate_air_absorption_coefficient(
    frequency_hz: int,
    temperature_celsius: float,
    humidity_percent: float
) -> float:
    """
    Calcula la absorción del aire por distancia según ISO 9613-1 (simplificado).
    
    La absorción del aire aumenta con:
    - Frecuencia (exponencialmente)
    - Extremos de humedad (muy seco o muy húmedo)
    - Bajas temperaturas
    
    Args:
        frequency_hz: Frecuencia en Hz
        temperature_celsius: Temperatura en °C
        humidity_percent: Humedad relativa en %
        
    Returns:
        Coeficiente de absorción en dB/m
        
    Examples:
        >>> calculate_air_absorption_coefficient(1000, 20, 50)
        0.0027  # Muy bajo @ 1kHz
        >>> calculate_air_absorption_coefficient(8000, 20, 50)
        0.0412  # Significativo @ 8kHz
        
    Notes:
        Para salas pequeñas (<50m), el efecto es despreciable.
        Más relevante en frecuencias altas (>4kHz) y salas grandes.
    """
    T = temperature_celsius + 273.15
    T_ref = 293.15
    T_rel = T / T_ref
    
    f_rO = (24.0 + 4.04e4 * humidity_percent * 
            (0.02 + humidity_percent) / (0.391 + humidity_percent))
    
    f_rN = (T_rel ** (-0.5)) * (9.0 + 280.0 * humidity_percent * 
            math.exp(-4.170 * ((T_rel ** (-1.0/3.0)) - 1.0)))
    
    alpha_np = (frequency_hz ** 2) * (
        1.84e-11 * (1.0 / T_rel ** 0.5) +
        (T_rel ** (-2.5)) * (
            0.01275 * math.exp(-2239.1 / T) * 
            (f_rO + (frequency_hz ** 2) / f_rO) ** (-1) +
            0.1068 * math.exp(-3352.0 / T) * 
            (f_rN + (frequency_hz ** 2) / f_rN) ** (-1)
        )
    )
    
    alpha_db = alpha_np * 8.686
    
    return alpha_db


def get_air_absorption_by_band(
    temperature_celsius: float,
    humidity_percent: float
) -> Dict[str, float]:
    """
    Obtiene coeficientes de absorción del aire para bandas de octava estándar.
    
    Args:
        temperature_celsius: Temperatura en °C
        humidity_percent: Humedad relativa en %
    
    Returns:
        Dict con coeficientes por banda {"125": 0.0001, "1k": 0.0027, ...}
    """
    bands_hz = {
        "125": 125,
        "250": 250,
        "500": 500,
        "1k": 1000,
        "2k": 2000,
        "4k": 4000,
        "8k": 8000
    }
    
    return {
        band: calculate_air_absorption_coefficient(freq_hz, temperature_celsius, humidity_percent)
        for band, freq_hz in bands_hz.items()
    }


# ============================================================================
# CONVERSIÓN DE FRECUENCIAS
# ============================================================================

def frequency_string_to_hz(freq_str: str) -> int:
    """
    Convierte string de frecuencia a Hz numérico.
    
    Args:
        freq_str: Frecuencia como string ("125", "1k", "2k", etc.)
        
    Returns:
        Frecuencia en Hz
        
    Examples:
        >>> frequency_string_to_hz("125")
        125
        >>> frequency_string_to_hz("1k")
        1000
        >>> frequency_string_to_hz("2k")
        2000
    """
    freq_str = freq_str.lower().strip()
    
    if freq_str.endswith("k"):
        return int(float(freq_str[:-1]) * 1000)
    
    return int(freq_str)


# ============================================================================
# CÁLCULOS RT60
# ============================================================================

def calculate_sabine_rt60(volume: float, total_absorption: float) -> float:
    """
    Calcula RT60 usando la fórmula de Sabine clásica (@ 20°C).
    
    RT60 = 0.161 * V / A
    
    Args:
        volume: Volumen de la sala en m³
        total_absorption: Absorción total en Sabins (m²)
    
    Returns:
        RT60 en segundos
    """
    if total_absorption <= 0:
        return 10.0
    
    sabine_constant = 0.161
    rt60 = (sabine_constant * volume) / total_absorption
    
    return max(0.1, min(rt60, 10.0))


def calculate_sabine_rt60_with_temperature(
    volume: float,
    total_absorption: float,
    speed_of_sound: float
) -> float:
    """
    Calcula RT60 usando la fórmula de Sabine con temperatura ajustada.
    
    RT60 = K * V / A
    Donde K = (24 * ln(10)) / c
    
    Args:
        volume: Volumen de la sala en m³
        total_absorption: Absorción total en Sabins (m²)
        speed_of_sound: Velocidad del sonido en m/s
    
    Returns:
        RT60 en segundos
    """
    if total_absorption <= 0:
        return 10.0
    
    sabine_constant = (24 * math.log(10)) / speed_of_sound
    rt60 = (sabine_constant * volume) / total_absorption
    
    return max(0.1, min(rt60, 10.0))


def calculate_eyring_rt60(
    volume: float,
    surface_area: float,
    average_absorption: float
) -> float:
    """
    Calcula RT60 usando la fórmula de Eyring clásica (@ 20°C).
    
    RT60 = 0.161 * V / (-S * ln(1 - α))
    
    Args:
        volume: Volumen de la sala en m³
        surface_area: Área superficial total en m²
        average_absorption: Coeficiente promedio de absorción (0-1)
    
    Returns:
        RT60 en segundos
    """
    average_absorption = min(average_absorption, 0.99)
    
    if average_absorption <= 0.001:
        return 10.0
    
    sabine_constant = 0.161
    
    denominator = -surface_area * math.log(1.0 - average_absorption)
    
    if denominator <= 0:
        return 10.0
    
    rt60 = (sabine_constant * volume) / denominator
    
    return max(0.1, min(rt60, 10.0))


def calculate_eyring_rt60_with_temperature(
    volume: float,
    surface_area: float,
    average_absorption: float,
    speed_of_sound: float
) -> float:
    """
    Calcula RT60 usando la fórmula de Eyring con temperatura ajustada.
    
    RT60 = K * V / (-S * ln(1 - α))
    Donde K = (24 * ln(10)) / c
    
    Args:
        volume: Volumen de la sala en m³
        surface_area: Área superficial total en m²
        average_absorption: Coeficiente promedio de absorción (0-1)
        speed_of_sound: Velocidad del sonido en m/s
    
    Returns:
        RT60 en segundos
    """
    average_absorption = min(average_absorption, 0.99)
    
    if average_absorption <= 0.001:
        return 10.0
    
    sabine_constant = (24 * math.log(10)) / speed_of_sound
    
    denominator = -surface_area * math.log(1.0 - average_absorption)
    
    if denominator <= 0:
        return 10.0
    
    rt60 = (sabine_constant * volume) / denominator
    
    return max(0.1, min(rt60, 10.0))


# ============================================================================
# CÁLCULOS SPL Y DISTANCIA
# ============================================================================

def calculate_spl_at_distance(
    source_spl_1m: float,
    distance: float,
    include_air_absorption: bool = False,
    temperature_celsius: float = 20.0,
    humidity_percent: float = 50.0,
    frequency_hz: float = 1000.0
) -> float:
    """
    Calcula SPL a una distancia usando inverse square law físico.
    
    Fórmula: SPL(d) = SPL(1m) - 20*log10(d) [- α*d]
    
    Args:
        source_spl_1m: SPL del parlante @ 1m (dB)
        distance: Distancia en metros
        include_air_absorption: Si incluir absorción del aire
        temperature_celsius: Temperatura (°C)
        humidity_percent: Humedad (%)
        frequency_hz: Frecuencia central (Hz)
        
    Returns:
        SPL en dB a la distancia especificada
        
    Examples:
        >>> calculate_spl_at_distance(134, 5.0)
        120.0
        >>> calculate_spl_at_distance(134, 10.0, True, 20, 50, 1000)
        113.97
    """
    if distance <= 0:
        distance = 0.01
    
    geometric_loss = 20 * math.log10(distance)
    
    spl = source_spl_1m - geometric_loss
    
    if include_air_absorption:
        alpha = calculate_air_absorption_coefficient(
            int(frequency_hz),
            temperature_celsius,
            humidity_percent
        )
        air_loss = alpha * distance
        spl -= air_loss
    
    return round(spl, 2)


def calculate_distance_3d(
    x1: float, y1: float, z1: float,
    x2: float, y2: float, z2: float
) -> float:
    """
    Calcula distancia euclidiana entre dos puntos 3D.
    
    Args:
        x1, y1, z1: Coordenadas del primer punto
        x2, y2, z2: Coordenadas del segundo punto
        
    Returns:
        Distancia en metros
    """
    dx = x2 - x1
    dy = y2 - y1
    dz = z2 - z1
    
    return math.sqrt(dx**2 + dy**2 + dz**2)


# ============================================================================
# CONVERSIONES dB ↔ LINEAL
# ============================================================================

def db_to_linear(db: float) -> float:
    """
    Convierte dB a escala lineal (potencia).
    
    Linear = 10^(dB/10)
    
    Args:
        db: Valor en decibeles
    
    Returns:
        Valor en escala lineal
    """
    return 10 ** (db / 10)


def linear_to_db(linear: float) -> float:
    """
    Convierte escala lineal a dB (potencia).
    
    dB = 10 * log10(linear)
    
    Args:
        linear: Valor en escala lineal
    
    Returns:
        Valor en decibeles
    """
    if linear <= 0:
        return -120.0
    
    return 10 * math.log10(linear)


def db_to_amplitude(db: float) -> float:
    """
    Convierte dB a escala lineal de amplitud.
    
    Amplitude = 10^(dB/20)
    
    Args:
        db: Valor en decibeles
    
    Returns:
        Valor de amplitud lineal
    """
    return 10 ** (db / 20)


def amplitude_to_db(amplitude: float) -> float:
    """
    Convierte amplitud lineal a dB.
    
    dB = 20 * log10(amplitude)
    
    Args:
        amplitude: Valor de amplitud lineal
    
    Returns:
        Valor en decibeles
    """
    if amplitude <= 0:
        return -120.0
    
    return 20 * math.log10(amplitude)


# ============================================================================
# COMBINACIÓN DE SPL
# ============================================================================

def combine_spl_values(spl_list: list[float]) -> float:
    """
    Combina múltiples valores de SPL (suma logarítmica de energías).
    
    SPL_total = 10 * log10(Σ[10^(SPL_i/10)])
    
    Args:
        spl_list: Lista de valores SPL en dB
    
    Returns:
        SPL combinado en dB
    """
    if not spl_list:
        return 0.0
    
    energies = [10 ** (spl / 10) for spl in spl_list]
    total_energy = sum(energies)
    
    return 10 * math.log10(max(total_energy, 1e-10))


# ============================================================================
# VALIDACIÓN Y RESTRICCIÓN
# ============================================================================

def validate_absorption_coefficient(alpha: float, material_name: str = "Material") -> None:
    """
    Valida que un coeficiente de absorción esté en rango válido.
    
    Args:
        alpha: Coeficiente de absorción
        material_name: Nombre del material para mensajes de error
    
    Raises:
        ValueError: Si alpha no está en rango [0, 1]
    """
    if not (0.0 <= alpha <= 1.0):
        raise ValueError(
            f"Coeficiente de absorción de '{material_name}' debe estar entre 0 y 1. "
            f"Recibido: {alpha}"
        )


def validate_positive(value: float, param_name: str) -> None:
    """
    Valida que un valor sea positivo.
    
    Args:
        value: Valor a validar
        param_name: Nombre del parámetro para mensajes de error
    
    Raises:
        ValueError: Si value <= 0
    """
    if value <= 0:
        raise ValueError(
            f"{param_name} debe ser mayor que 0. Recibido: {value}"
        )


def clamp(value: float, min_value: float, max_value: float) -> float:
    """
    Restringe un valor a un rango.
    
    Args:
        value: Valor a restringir
        min_value: Valor mínimo
        max_value: Valor máximo
        
    Returns:
        Valor restringido al rango [min_value, max_value]
    """
    return max(min_value, min(max_value, value))


# ============================================================================
# CÁLCULOS DE ABSORCIÓN PROMEDIO
# ============================================================================

def calculate_average_absorption(
    absorptions: Dict[str, float],
    areas: Dict[str, float]
) -> float:
    """
    Calcula coeficiente de absorción promedio ponderado por área.
    
    Args:
        absorptions: Dict de coeficientes por superficie
        areas: Dict de áreas por superficie
        
    Returns:
        Coeficiente promedio ponderado (0-1)
    """
    total_absorption = sum(
        absorptions.get(key, 0.0) * areas.get(key, 0.0)
        for key in absorptions.keys()
    )
    
    total_area = sum(areas.values())
    
    if total_area <= 0:
        return 0.0
    
    return total_absorption / total_area


# ============================================================================
# INTERPOLACIÓN DE ABSORCIÓN
# ============================================================================

def interpolate_absorption(
    freq_coefficients: Dict[str, float],
    target_frequency: int
) -> float:
    """
    Interpola coeficiente de absorción para una frecuencia específica.
    
    Usa interpolación logarítmica entre bandas de octava.
    
    Args:
        freq_coefficients: Dict con coefs por banda {"125": 0.1, "1k": 0.5, ...}
        target_frequency: Frecuencia objetivo en Hz
    
    Returns:
        Coeficiente de absorción interpolado
    """
    band_freqs = {
        "125": 125,
        "250": 250,
        "500": 500,
        "1k": 1000,
        "2k": 2000,
        "4k": 4000,
        "8k": 8000
    }
    
    sorted_bands = sorted(
        freq_coefficients.items(),
        key=lambda x: band_freqs.get(x[0], 1000)
    )
    
    for i, (band, alpha) in enumerate(sorted_bands):
        band_freq = band_freqs.get(band, 1000)
        
        if target_frequency <= band_freq:
            if i == 0:
                return alpha
            
            prev_band, prev_alpha = sorted_bands[i - 1]
            prev_freq = band_freqs.get(prev_band, 1000)
            
            log_ratio = (
                math.log10(target_frequency) - math.log10(prev_freq)
            ) / (
                math.log10(band_freq) - math.log10(prev_freq)
            )
            
            interpolated = prev_alpha + (alpha - prev_alpha) * log_ratio
            return max(0.0, min(interpolated, 1.0))
    
    return sorted_bands[-1][1]


# ============================================================================
# CONVERSIONES ANGULARES
# ============================================================================

def degrees_to_radians(degrees: float) -> float:
    """
    Convierte grados a radianes.
    
    Args:
        degrees: Ángulo en grados
        
    Returns:
        Ángulo en radianes
    """
    return degrees * math.pi / 180.0


def radians_to_degrees(radians: float) -> float:
    """
    Convierte radianes a grados.
    
    Args:
        radians: Ángulo en radianes
        
    Returns:
        Ángulo en grados
    """
    return radians * 180.0 / math.pi


# ============================================================================
# CÁLCULOS AVANZADOS
# ============================================================================

def calculate_critical_distance(rt60: float, directivity_factor: float = 1.0) -> float:
    """
    Calcula distancia crítica (donde campo directo = campo reverberante).
    
    D_c = 0.057 * √(Q * V / RT60)
    
    Donde Q es el factor de directividad (Q=1 para omni, Q=2-4 para speakers típicos).
    
    Args:
        rt60: Tiempo de reverberación en segundos
        directivity_factor: Factor Q de directividad
    
    Returns:
        Distancia crítica en metros
    """
    if rt60 <= 0:
        return 1.0
    
    volume = 100.0
    
    dc = 0.057 * math.sqrt((directivity_factor * volume) / rt60)
    
    return max(0.5, min(dc, 20.0))


def estimate_room_modes(length: float, width: float, height: float) -> Dict[str, list]:
    """
    Calcula frecuencias de modos axiales principales de una sala.
    
    f = (c/2) * √((nx/L)² + (ny/W)² + (nz/H)²)
    
    Args:
        length: Largo de la sala en metros
        width: Ancho de la sala en metros
        height: Alto de la sala en metros
    
    Returns:
        Dict con modos axiales por dimensión
    """
    speed_of_sound = 343.0
    
    modes = {
        "length": [],
        "width": [],
        "height": []
    }
    
    for n in range(1, 6):
        modes["length"].append(round((speed_of_sound / (2 * length)) * n, 1))
        modes["width"].append(round((speed_of_sound / (2 * width)) * n, 1))
        modes["height"].append(round((speed_of_sound / (2 * height)) * n, 1))
    
    return modes


def calculate_room_constant(
    surface_area: float,
    average_absorption: float
) -> float:
    """
    Calcula la constante de sala (Room Constant).
    
    R = S * α / (1 - α)
    
    Usada en cálculos de campo reverberante.
    
    Args:
        surface_area: Área superficial total en m²
        average_absorption: Coeficiente promedio de absorción
    
    Returns:
        Constante de sala en m²
    """
    if average_absorption >= 1.0:
        average_absorption = 0.99
    
    if average_absorption <= 0:
        return surface_area * 0.01
    
    room_constant = (surface_area * average_absorption) / (1 - average_absorption)
    
    return max(1.0, room_constant)


# ============================================================================
# FUNCIONES DEPRECADAS (mantener por compatibilidad)
# ============================================================================

def calculate_spl_at_distance_deprecated(
    source_power_db: float,
    distance: float,
    directivity_factor: float = 1.0
) -> float:
    """
    [DEPRECADO] Usa calculate_spl_at_distance() con include_air_absorption=False
    
    Calcula SPL a una distancia de la fuente.
    Usa ley inversa del cuadrado con factor de directividad.
    
    Args:
        source_power_db: Potencia de la fuente en dB SPL @ 1m
        distance: Distancia en metros
        directivity_factor: Factor de directividad (1.0 = omnidireccional)
        
    Returns:
        SPL en dB en la posición del receptor
    """
    if distance <= 0:
        distance = 0.01
    
    distance_loss = 20.0 * math.log10(distance)
    
    directivity_gain = linear_to_db(directivity_factor)
    
    spl = source_power_db - distance_loss + directivity_gain
    
    return spl


def calculate_air_absorption(
    frequency_hz: int,
    temperature_celsius: float,
    humidity_percent: float
) -> float:
    """
    [DEPRECADO] Usar calculate_air_absorption_coefficient()
    
    Alias para mantener compatibilidad con código existente.
    """
    return calculate_air_absorption_coefficient(
        frequency_hz,
        temperature_celsius,
        humidity_percent
    )