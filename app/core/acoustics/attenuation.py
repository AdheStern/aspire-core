# app/core/acoustics/attenuation.py

"""
Cálculos de atenuación acústica.

Implementa modelos físicos de atenuación del sonido:
- Inverse square law (dispersión geométrica)
- Absorción atmosférica (temperatura, humedad, frecuencia)
- Atenuación combinada para ray tracing

Referencias:
- ISO 9613-1: Attenuation of sound during propagation outdoors
- ANSI S1.26: Method for calculation of the absorption of sound by the atmosphere
"""

import numpy as np
from typing import Tuple


# ============================================================================
# CONSTANTES FÍSICAS
# ============================================================================

SPEED_OF_SOUND_BASE = 343.0  # m/s @ 20°C, nivel del mar
REFERENCE_PRESSURE = 20e-6   # Pa (20 µPa - umbral auditivo)
REFERENCE_INTENSITY = 1e-12  # W/m² (intensidad de referencia)


# ============================================================================
# INVERSE SQUARE LAW
# ============================================================================

def calculate_spl_at_distance(
    spl_1m: float,
    distance: float,
    include_air_absorption: bool = False,
    temperature_celsius: float = 20.0,
    humidity_percent: float = 50.0,
    frequency_hz: float = 1000.0
) -> float:
    """
    Calcula SPL a una distancia usando inverse square law.
    
    Fórmula base:
    SPL(d) = SPL(1m) - 20*log10(d)
    
    Con absorción del aire:
    SPL(d) = SPL(1m) - 20*log10(d) - α*d
    
    Donde:
    - SPL(1m) = SPL de referencia a 1 metro (dB)
    - d = distancia en metros
    - α = coeficiente de absorción atmosférica (dB/m)
    
    Args:
        spl_1m: SPL del parlante @ 1m (dB)
        distance: Distancia en metros
        include_air_absorption: Si incluir absorción del aire
        temperature_celsius: Temperatura ambiente (°C)
        humidity_percent: Humedad relativa (%)
        frequency_hz: Frecuencia central (Hz)
    
    Returns:
        SPL a la distancia especificada (dB)
    
    Examples:
        >>> calculate_spl_at_distance(134, 5.0)
        120.0  # 134 - 20*log10(5) ≈ 134 - 14 = 120 dB
        
        >>> calculate_spl_at_distance(134, 10.0, include_air_absorption=True)
        113.8  # Incluye ~0.2 dB de absorción en 10m
    """
    if distance <= 0:
        raise ValueError(f"Distance must be > 0, got {distance}")
    
    # Inverse square law (dispersión geométrica)
    geometric_loss = 20 * np.log10(distance)
    
    # SPL base
    spl = spl_1m - geometric_loss
    
    # Absorción atmosférica (opcional)
    if include_air_absorption:
        alpha = calculate_air_absorption_coefficient(
            frequency_hz,
            temperature_celsius,
            humidity_percent
        )
        air_loss = alpha * distance
        spl -= air_loss
    
    return round(spl, 2)


# ============================================================================
# ABSORCIÓN ATMOSFÉRICA
# ============================================================================

def calculate_air_absorption_coefficient(
    frequency_hz: float,
    temperature_celsius: float = 20.0,
    humidity_percent: float = 50.0
) -> float:
    """
    Calcula coeficiente de absorción del aire (dB/m).
    
    Implementa ISO 9613-1 simplificado para salas cerradas.
    
    Factores que afectan:
    - Frecuencia: Mayor frecuencia → mayor absorción
    - Temperatura: Menor temperatura → mayor absorción
    - Humedad: Extremos (muy seco/húmedo) → mayor absorción
    
    Args:
        frequency_hz: Frecuencia en Hz
        temperature_celsius: Temperatura (°C)
        humidity_percent: Humedad relativa (%)
    
    Returns:
        Coeficiente de absorción en dB/m
    
    Notes:
        Para salas cerradas pequeñas (<50m), la absorción del aire
        es despreciable (<0.5 dB total). Es más relevante en:
        - Salas grandes (>50m)
        - Frecuencias altas (>4kHz)
        - Aire muy seco (<20% humedad)
    
    Examples:
        >>> calculate_air_absorption_coefficient(1000, 20, 50)
        0.0027  # Muy bajo @ 1kHz en condiciones normales
        
        >>> calculate_air_absorption_coefficient(8000, 20, 50)
        0.0412  # Mayor @ 8kHz
        
        >>> calculate_air_absorption_coefficient(1000, 10, 30)
        0.0051  # Mayor con aire frío y seco
    """
    # Validar inputs
    if frequency_hz < 20 or frequency_hz > 20000:
        raise ValueError(f"Frequency must be 20-20000 Hz, got {frequency_hz}")
    
    if temperature_celsius < -10 or temperature_celsius > 50:
        raise ValueError(f"Temperature must be -10 to 50°C, got {temperature_celsius}")
    
    if humidity_percent < 0 or humidity_percent > 100:
        raise ValueError(f"Humidity must be 0-100%, got {humidity_percent}")
    
    # Conversión a temperatura absoluta
    T = temperature_celsius + 273.15  # Kelvin
    T_ref = 293.15  # 20°C en Kelvin
    
    # Temperatura relativa
    T_rel = T / T_ref
    
    # Frecuencia de relajación del oxígeno
    f_rO = (24.0 + 4.04e4 * humidity_percent * 
            (0.02 + humidity_percent) / (0.391 + humidity_percent))
    
    # Frecuencia de relajación del nitrógeno
    f_rN = (T_rel ** (-0.5)) * (9.0 + 280.0 * humidity_percent * 
            np.exp(-4.170 * ((T_rel ** (-1.0/3.0)) - 1.0)))
    
    # Coeficientes de absorción
    alpha = (frequency_hz ** 2) * (
        1.84e-11 * (1.0 / T_rel ** 0.5) +
        (T_rel ** (-2.5)) * (
            0.01275 * np.exp(-2239.1 / T) * 
            (f_rO + (frequency_hz ** 2) / f_rO) ** (-1) +
            0.1068 * np.exp(-3352.0 / T) * 
            (f_rN + (frequency_hz ** 2) / f_rN) ** (-1)
        )
    )
    
    # Convertir de Np/m a dB/m
    alpha_db = alpha * 8.686
    
    return alpha_db


def get_air_absorption_by_band(
    temperature_celsius: float = 20.0,
    humidity_percent: float = 50.0
) -> dict[str, float]:
    """
    Obtiene coeficientes de absorción para bandas de octava estándar.
    
    Args:
        temperature_celsius: Temperatura ambiente (°C)
        humidity_percent: Humedad relativa (%)
    
    Returns:
        Dict con coeficientes por banda {"125": 0.001, "250": 0.002, ...}
    
    Example:
        >>> coeffs = get_air_absorption_by_band(20, 50)
        >>> print(coeffs["4k"])
        0.0231  # ~0.23 dB cada 10 metros @ 4kHz
    """
    frequencies = {
        "125": 125,
        "250": 250,
        "500": 500,
        "1k": 1000,
        "2k": 2000,
        "4k": 4000
    }
    
    return {
        band: round(
            calculate_air_absorption_coefficient(
                freq, 
                temperature_celsius, 
                humidity_percent
            ), 
            6
        )
        for band, freq in frequencies.items()
    }


# ============================================================================
# VELOCIDAD DEL SONIDO
# ============================================================================

def calculate_speed_of_sound(
    temperature_celsius: float = 20.0,
    humidity_percent: float = 50.0
) -> float:
    """
    Calcula velocidad del sonido en función de temperatura y humedad.
    
    Fórmula simplificada para aire:
    c = 331.3 + 0.606 * T (m/s)
    
    Donde T es temperatura en °C.
    
    La humedad tiene efecto menor (<1 m/s) y se ignora en primera aproximación.
    
    Args:
        temperature_celsius: Temperatura ambiente (°C)
        humidity_percent: Humedad relativa (%) - efecto menor
    
    Returns:
        Velocidad del sonido en m/s
    
    Examples:
        >>> calculate_speed_of_sound(20)
        343.45  # Velocidad estándar @ 20°C
        
        >>> calculate_speed_of_sound(0)
        331.30  # Más lento en frío
        
        >>> calculate_speed_of_sound(30)
        349.48  # Más rápido en calor
    
    Notes:
        Cambio de velocidad afecta:
        - Tiempo de llegada de reflexiones
        - Wavelength (λ = c/f)
        - Efectos de interferencia
    """
    # Fórmula simplificada
    c = 331.3 + (0.606 * temperature_celsius)
    
    # Corrección menor por humedad (opcional, <1% efecto)
    # Aire húmedo es menos denso → sonido viaja ligeramente más rápido
    humidity_correction = 0.0124 * humidity_percent / 100.0
    c += humidity_correction
    
    return round(c, 2)


# ============================================================================
# ATENUACIÓN COMBINADA
# ============================================================================

def calculate_total_attenuation(
    distance: float,
    temperature_celsius: float = 20.0,
    humidity_percent: float = 50.0,
    frequency_hz: float = 1000.0
) -> Tuple[float, dict]:
    """
    Calcula atenuación total combinando todos los factores.
    
    Args:
        distance: Distancia en metros
        temperature_celsius: Temperatura (°C)
        humidity_percent: Humedad (%)
        frequency_hz: Frecuencia (Hz)
    
    Returns:
        Tupla (attenuation_total_db, breakdown_dict)
        
        breakdown_dict contiene:
        - geometric_loss: Pérdida por dispersión geométrica (dB)
        - air_absorption: Pérdida por absorción del aire (dB)
        - total: Pérdida total (dB)
    
    Example:
        >>> loss, breakdown = calculate_total_attenuation(10, 20, 50, 1000)
        >>> print(breakdown)
        {
            'geometric_loss': 20.0,  # -20 dB @ 10m
            'air_absorption': 0.03,  # despreciable @ 1kHz
            'total': 20.03
        }
    """
    # Pérdida geométrica (inverse square law)
    geometric_loss = 20 * np.log10(max(distance, 1.0))
    
    # Absorción del aire
    alpha = calculate_air_absorption_coefficient(
        frequency_hz,
        temperature_celsius,
        humidity_percent
    )
    air_absorption = alpha * distance
    
    # Total
    total = geometric_loss + air_absorption
    
    breakdown = {
        "geometric_loss": round(geometric_loss, 2),
        "air_absorption": round(air_absorption, 3),
        "total": round(total, 2),
        "distance_m": distance,
        "frequency_hz": frequency_hz,
        "temperature_c": temperature_celsius
    }
    
    return round(total, 2), breakdown


# ============================================================================
# HELPERS PARA RAY TRACING
# ============================================================================

def apply_distance_attenuation_to_energy(
    initial_energy: float,
    distance: float,
    spl_reference: float = 134.0,
    temperature_celsius: float = 20.0
) -> float:
    """
    Aplica atenuación por distancia a la energía de un rayo.
    
    Convierte SPL loss a factor de energía multiplicativo.
    
    Args:
        initial_energy: Energía inicial del rayo (0-1)
        distance: Distancia recorrida (m)
        spl_reference: SPL de referencia @ 1m (dB)
        temperature_celsius: Temperatura (°C)
    
    Returns:
        Energía atenuada (0-1)
    
    Notes:
        SPL loss (dB) se convierte a factor de energía:
        energy_factor = 10^(-loss_db / 10)
    
    Example:
        >>> apply_distance_attenuation_to_energy(1.0, 10, 134, 20)
        0.01  # Energía reducida a 1% @ 10m (-20 dB)
    """
    if distance <= 0:
        return initial_energy
    
    # Calcular pérdida en dB
    loss_db, _ = calculate_total_attenuation(
        distance,
        temperature_celsius,
        frequency_hz=1000  # Usar 1kHz como referencia
    )
    
    # Convertir dB a factor de energía
    # dB = 10*log10(E2/E1) → E2/E1 = 10^(dB/10)
    energy_factor = 10 ** (-loss_db / 10)
    
    return initial_energy * energy_factor