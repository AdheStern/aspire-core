# app/core/acoustics/early_reflections.py

"""
Análisis de reflexiones tempranas y detección de problemas acústicos.

Las reflexiones tempranas (primeros 50-80ms) son críticas para inteligibilidad:
- Reflexiones < 20ms: Suman constructivamente (bueno)
- Reflexiones 20-50ms: Pueden degradar inteligibilidad
- Reflexiones > 50ms: Parte del campo reverberante

PROBLEMAS DETECTABLES:
=======================
1. Flutter Echo: Reflexiones rápidas entre superficies paralelas
2. Comb Filtering: Interferencia por diferencia de camino
3. Slap Echo: Reflexión fuerte única que se percibe separada
4. First Reflection Too Strong: Primera reflexión casi tan fuerte como directo

APLICACIÓN EN IGLESIAS:
========================
Detectar y corregir reflexiones problemáticas mejora dramáticamente
la inteligibilidad, especialmente en salas grandes y reverberantes.
"""

from typing import Dict, List, Tuple, Optional
import numpy as np
from dataclasses import dataclass

from app.models.requests.geometry import GeometryInput, BoxGeometry


# ============================================================================
# CONSTANTES
# ============================================================================

SPEED_OF_SOUND_DEFAULT = 343.0  # m/s @ 20°C

REFLECTION_TIME_THRESHOLDS = {
    "early_beneficial": 0.020,      # < 20ms: Suma constructiva
    "early_acceptable": 0.050,      # 20-50ms: Aceptable
    "late_reverb": 0.080            # > 80ms: Reverberación tardía
}

FLUTTER_ECHO_THRESHOLDS = {
    "frequency_min_hz": 50,         # Frecuencia mínima detectable
    "frequency_max_hz": 500,        # Flutter típico < 500 Hz
    "repetition_rate_min": 10,      # Mínimo 10 repeticiones/segundo
    "amplitude_threshold": 0.3      # Amplitud mínima para detectar
}


# ============================================================================
# CLASES DE DATOS
# ============================================================================

@dataclass
class Reflection:
    """
    Información de una reflexión individual.
    
    Attributes:
        time_ms: Tiempo de llegada en milisegundos
        delay_from_direct_ms: Retraso respecto al sonido directo
        level_db: Nivel de la reflexión (dB re: directo)
        level_relative_db: Nivel relativo al sonido directo
        surface_name: Superficie que causó la reflexión
        order: Orden de reflexión (1=primera, 2=segunda, etc.)
    """
    time_ms: float
    delay_from_direct_ms: float
    level_db: float
    level_relative_db: float
    surface_name: Optional[str]
    order: int


@dataclass
class FlutterEchoResult:
    """
    Resultado de análisis de flutter echo.
    
    Attributes:
        detected: Si se detectó flutter echo
        dominant_frequency_hz: Frecuencia dominante del flutter
        repetition_rate_hz: Tasa de repetición (Hz)
        amplitude: Amplitud del flutter (0-1)
        affected_surfaces: Superficies involucradas
    """
    detected: bool
    dominant_frequency_hz: Optional[float]
    repetition_rate_hz: Optional[float]
    amplitude: Optional[float]
    affected_surfaces: Optional[List[str]]


@dataclass
class CombFilteringRisk:
    """
    Evaluación de riesgo de comb filtering.
    
    Attributes:
        risk_level: "low", "medium", "high"
        problematic_frequencies_hz: Lista de frecuencias afectadas
        path_difference_m: Diferencia de camino que causa el problema
        recommendation: Recomendación para mitigar
    """
    risk_level: str
    problematic_frequencies_hz: List[float]
    path_difference_m: Optional[float]
    recommendation: str


@dataclass
class EarlyReflectionsAnalysis:
    """
    Análisis completo de reflexiones tempranas.
    
    Attributes:
        direct_sound: Info del sonido directo
        first_reflection: Primera reflexión detectada
        significant_reflections: Lista de reflexiones significativas
        flutter_echo: Resultado de análisis de flutter
        comb_filtering: Evaluación de comb filtering
        recommendations: Lista de recomendaciones
    """
    direct_sound: Reflection
    first_reflection: Optional[Reflection]
    significant_reflections: List[Reflection]
    flutter_echo: FlutterEchoResult
    comb_filtering: CombFilteringRisk
    total_early_reflections: int
    energy_ratio_early_late: float
    recommendations: List[str]


# ============================================================================
# FUNCIONES PRINCIPALES
# ============================================================================

def analyze_early_reflections(
    rir: np.ndarray,
    fs: int,
    geometry: Optional[GeometryInput] = None,
    speed_of_sound: float = SPEED_OF_SOUND_DEFAULT
) -> EarlyReflectionsAnalysis:
    """
    Analiza reflexiones tempranas en respuesta impulso.
    
    Identifica:
    1. Sonido directo
    2. Primera reflexión y su nivel
    3. Reflexiones significativas tempranas
    4. Flutter echo
    5. Riesgo de comb filtering
    6. Recomendaciones de corrección
    
    Args:
        rir: Respuesta impulso de la sala
        fs: Frecuencia de muestreo (Hz)
        geometry: Geometría de la sala (opcional, mejora análisis)
        speed_of_sound: Velocidad del sonido (m/s)
    
    Returns:
        EarlyReflectionsAnalysis con información completa
    """
    direct = _find_direct_sound(rir, fs)
    
    reflections = _find_reflections(rir, fs, direct)
    
    first_reflection = reflections[0] if reflections else None
    
    flutter = _detect_flutter_echo(rir, fs, geometry)
    
    comb_filtering = _assess_comb_filtering_risk(reflections, geometry)
    
    early_reflections = [r for r in reflections if r.time_ms < 80]
    
    energy_ratio = _calculate_early_late_ratio(rir, fs, direct.time_ms)
    
    recommendations = _generate_early_reflections_recommendations(
        direct,
        first_reflection,
        early_reflections,
        flutter,
        comb_filtering,
        energy_ratio
    )
    
    return EarlyReflectionsAnalysis(
        direct_sound=direct,
        first_reflection=first_reflection,
        significant_reflections=early_reflections[:10],
        flutter_echo=flutter,
        comb_filtering=comb_filtering,
        total_early_reflections=len(early_reflections),
        energy_ratio_early_late=round(energy_ratio, 2),
        recommendations=recommendations
    )


def estimate_reflection_surfaces(
    reflections: List[Reflection],
    geometry: BoxGeometry,
    source_position: Tuple[float, float, float],
    receiver_position: Tuple[float, float, float],
    speed_of_sound: float = SPEED_OF_SOUND_DEFAULT
) -> List[Reflection]:
    """
    Estima qué superficies causaron cada reflexión (solo para box geometry).
    
    Calcula tiempo de viaje esperado para cada superficie y
    asigna reflexiones a la superficie más probable.
    
    Args:
        reflections: Lista de reflexiones detectadas
        geometry: Geometría box de la sala
        source_position: Posición de la fuente (x, y, z)
        receiver_position: Posición del receptor (x, y, z)
        speed_of_sound: Velocidad del sonido
    
    Returns:
        Lista de reflexiones con surface_name asignado
    """
    dims = geometry.dimensions
    
    surfaces = {
        "floor": (0, dims.height, 0),
        "ceiling": (0, 0, dims.height),
        "front_wall": (0, 0, 0),
        "back_wall": (dims.length, dims.width, 0),
        "left_wall": (0, 0, 0),
        "right_wall": (dims.length, 0, 0)
    }
    
    updated_reflections = []
    
    for reflection in reflections:
        best_surface = None
        min_time_diff = float('inf')
        
        for surface_name, mirror_point in surfaces.items():
            path_length = (
                np.linalg.norm(np.array(source_position) - np.array(mirror_point)) +
                np.linalg.norm(np.array(mirror_point) - np.array(receiver_position))
            )
            
            expected_time_ms = (path_length / speed_of_sound) * 1000
            
            time_diff = abs(expected_time_ms - reflection.time_ms)
            
            if time_diff < min_time_diff:
                min_time_diff = time_diff
                best_surface = surface_name
        
        if min_time_diff < 5.0:
            reflection.surface_name = best_surface
        
        updated_reflections.append(reflection)
    
    return updated_reflections


# ============================================================================
# DETECCIÓN DE SONIDO DIRECTO Y REFLEXIONES
# ============================================================================

def _find_direct_sound(rir: np.ndarray, fs: int) -> Reflection:
    """
    Encuentra el sonido directo en la respuesta impulso.
    """
    peak_idx = np.argmax(np.abs(rir))
    
    time_ms = (peak_idx / fs) * 1000
    
    level_db = 20 * np.log10(np.abs(rir[peak_idx]) + 1e-10)
    
    return Reflection(
        time_ms=round(time_ms, 2),
        delay_from_direct_ms=0.0,
        level_db=round(level_db, 2),
        level_relative_db=0.0,
        surface_name="direct",
        order=0
    )


def _find_reflections(
    rir: np.ndarray,
    fs: int,
    direct: Reflection,
    threshold_db: float = -40.0
) -> List[Reflection]:
    """
    Encuentra reflexiones significativas en la respuesta impulso.
    """
    from scipy.signal import find_peaks
    
    direct_idx = int((direct.time_ms / 1000) * fs)
    
    rir_after_direct = rir[direct_idx + 10:]
    
    threshold_amplitude = 10 ** (threshold_db / 20)
    peak_height = threshold_amplitude * np.abs(rir[direct_idx])
    
    peaks, properties = find_peaks(
        np.abs(rir_after_direct),
        height=peak_height,
        distance=int(0.005 * fs)
    )
    
    reflections = []
    
    for i, peak_idx in enumerate(peaks[:50]):
        actual_idx = direct_idx + 10 + peak_idx
        
        time_ms = (actual_idx / fs) * 1000
        delay_ms = time_ms - direct.time_ms
        
        level_db = 20 * np.log10(np.abs(rir[actual_idx]) + 1e-10)
        relative_db = level_db - direct.level_db
        
        order = i + 1
        
        reflections.append(Reflection(
            time_ms=round(time_ms, 2),
            delay_from_direct_ms=round(delay_ms, 2),
            level_db=round(level_db, 2),
            level_relative_db=round(relative_db, 2),
            surface_name=None,
            order=order
        ))
    
    reflections.sort(key=lambda r: r.time_ms)
    
    return reflections


# ============================================================================
# DETECCIÓN DE FLUTTER ECHO
# ============================================================================

def _detect_flutter_echo(
    rir: np.ndarray,
    fs: int,
    geometry: Optional[GeometryInput]
) -> FlutterEchoResult:
    """
    Detecta flutter echo usando autocorrelación.
    
    Flutter echo ocurre cuando hay reflexiones rápidas y repetitivas
    entre superficies paralelas (típicamente paredes laterales).
    """
    autocorr = np.correlate(rir, rir, mode='full')
    autocorr = autocorr[len(autocorr)//2:]
    
    autocorr = autocorr / autocorr[0]
    
    from scipy.signal import find_peaks
    
    min_distance_samples = int(FLUTTER_ECHO_THRESHOLDS["repetition_rate_min"] / fs)
    
    peaks, properties = find_peaks(
        autocorr[1:],
        height=FLUTTER_ECHO_THRESHOLDS["amplitude_threshold"],
        distance=min_distance_samples
    )
    
    if len(peaks) < 3:
        return FlutterEchoResult(
            detected=False,
            dominant_frequency_hz=None,
            repetition_rate_hz=None,
            amplitude=None,
            affected_surfaces=None
        )
    
    peak_intervals = np.diff(peaks)
    mean_interval = np.mean(peak_intervals)
    
    repetition_rate = fs / mean_interval
    
    if not (FLUTTER_ECHO_THRESHOLDS["frequency_min_hz"] <= 
            repetition_rate <= 
            FLUTTER_ECHO_THRESHOLDS["frequency_max_hz"]):
        return FlutterEchoResult(
            detected=False,
            dominant_frequency_hz=None,
            repetition_rate_hz=None,
            amplitude=None,
            affected_surfaces=None
        )
    
    amplitude = float(np.max(properties['peak_heights']))
    
    affected_surfaces = []
    if geometry and isinstance(geometry, BoxGeometry):
        dims = geometry.dimensions
        
        expected_distance = (SPEED_OF_SOUND_DEFAULT / repetition_rate) / 2
        
        if abs(expected_distance - dims.width) < 1.0:
            affected_surfaces = ["left_wall", "right_wall"]
        elif abs(expected_distance - dims.length) < 1.0:
            affected_surfaces = ["front_wall", "back_wall"]
    
    return FlutterEchoResult(
        detected=True,
        dominant_frequency_hz=round(repetition_rate, 1),
        repetition_rate_hz=round(repetition_rate, 1),
        amplitude=round(amplitude, 3),
        affected_surfaces=affected_surfaces if affected_surfaces else None
    )


# ============================================================================
# EVALUACIÓN DE COMB FILTERING
# ============================================================================

def _assess_comb_filtering_risk(
    reflections: List[Reflection],
    geometry: Optional[GeometryInput]
) -> CombFilteringRisk:
    """
    Evalúa riesgo de comb filtering por diferencias de camino.
    
    Comb filtering ocurre cuando dos señales correlacionadas
    (directo + reflexión) llegan con diferencia de tiempo pequeña,
    causando cancelaciones a ciertas frecuencias.
    """
    if not reflections or len(reflections) < 1:
        return CombFilteringRisk(
            risk_level="low",
            problematic_frequencies_hz=[],
            path_difference_m=None,
            recommendation="No hay reflexiones significativas detectadas."
        )
    
    first_reflection = reflections[0]
    
    delay_ms = first_reflection.delay_from_direct_ms
    delay_s = delay_ms / 1000
    
    path_diff_m = delay_s * SPEED_OF_SOUND_DEFAULT
    
    if delay_ms < 1.0:
        risk_level = "high"
        problematic_freqs = [
            round(n * (1000 / delay_ms) / 2, 1)
            for n in range(1, 6)
            if (n * (1000 / delay_ms) / 2) < 10000
        ]
        recommendation = (
            f"Riesgo alto de comb filtering. Primera reflexión muy cercana ({delay_ms:.1f}ms). "
            f"Agregue absorción en superficie reflectante o cambie posicionamiento."
        )
    
    elif delay_ms < 5.0:
        risk_level = "medium"
        problematic_freqs = [
            round(n * (1000 / delay_ms) / 2, 1)
            for n in range(1, 4)
            if (n * (1000 / delay_ms) / 2) < 5000
        ]
        recommendation = (
            f"Riesgo moderado de comb filtering en medios/agudos. "
            f"Considere tratamiento acústico selectivo."
        )
    
    else:
        risk_level = "low"
        problematic_freqs = []
        recommendation = "Riesgo bajo de comb filtering. Tiempo de primera reflexión aceptable."
    
    if first_reflection.level_relative_db > -6:
        risk_level = "high"
        recommendation += (
            f" ADVERTENCIA: Primera reflexión muy fuerte ({first_reflection.level_relative_db:.1f} dB). "
            f"Reducir nivel de reflexión."
        )
    
    return CombFilteringRisk(
        risk_level=risk_level,
        problematic_frequencies_hz=problematic_freqs[:5],
        path_difference_m=round(path_diff_m, 3) if path_diff_m else None,
        recommendation=recommendation
    )


# ============================================================================
# CÁLCULOS DE ENERGÍA
# ============================================================================

def _calculate_early_late_ratio(
    rir: np.ndarray,
    fs: int,
    direct_time_ms: float
) -> float:
    """
    Calcula ratio de energía temprana (0-80ms) vs tardía (>80ms).
    
    Ratio alto (>10 dB) = bueno para inteligibilidad
    Ratio bajo (<3 dB) = exceso de reverberación
    """
    direct_idx = int((direct_time_ms / 1000) * fs)
    
    samples_80ms = int(0.080 * fs)
    
    early_energy = np.sum(rir[direct_idx:direct_idx + samples_80ms] ** 2)
    late_energy = np.sum(rir[direct_idx + samples_80ms:] ** 2)
    
    if late_energy <= 0 or early_energy <= 0:
        return 20.0
    
    ratio_db = 10 * np.log10(early_energy / late_energy)
    
    return ratio_db


# ============================================================================
# GENERACIÓN DE RECOMENDACIONES
# ============================================================================

def _generate_early_reflections_recommendations(
    direct: Reflection,
    first_reflection: Optional[Reflection],
    early_reflections: List[Reflection],
    flutter: FlutterEchoResult,
    comb_filtering: CombFilteringRisk,
    energy_ratio: float
) -> List[str]:
    """
    Genera recomendaciones específicas basadas en análisis de reflexiones.
    """
    recommendations = []
    
    if not first_reflection:
        recommendations.append(
            "✅ No se detectaron reflexiones tempranas significativas. "
            "Campo sonoro limpio."
        )
        return recommendations
    
    delay_ms = first_reflection.delay_from_direct_ms
    level_db = first_reflection.level_relative_db
    
    if delay_ms < 20:
        if level_db > -3:
            recommendations.append(
                f"⚠️  Primera reflexión MUY cercana y fuerte "
                f"({delay_ms:.1f}ms, {level_db:+.1f} dB). "
                f"Causa coloración del sonido. "
                f"URGENTE: Agregar absorción en superficie reflectante."
            )
        else:
            recommendations.append(
                f"🟡 Primera reflexión cercana ({delay_ms:.1f}ms, {level_db:+.1f} dB). "
                f"Suma constructiva aceptable, pero monitorear."
            )
    
    elif 20 <= delay_ms <= 50:
        if level_db > -6:
            recommendations.append(
                f"⚠️  Primera reflexión fuerte en zona crítica "
                f"({delay_ms:.1f}ms, {level_db:+.1f} dB). "
                f"Degrada inteligibilidad. Reducir con absorción."
            )
        else:
            recommendations.append(
                f"✅ Primera reflexión en tiempo aceptable "
                f"({delay_ms:.1f}ms, {level_db:+.1f} dB)."
            )
    
    else:
        recommendations.append(
            f"✅ Primera reflexión tardía ({delay_ms:.1f}ms). "
            f"No afecta inteligibilidad directamente."
        )
    
    if flutter.detected:
        recommendation = (
            f"🔴 FLUTTER ECHO detectado @ {flutter.dominant_frequency_hz:.0f} Hz. "
            f"Causado por reflexiones rápidas entre superficies paralelas. "
        )
        
        if flutter.affected_surfaces:
            surfaces = " y ".join(flutter.affected_surfaces)
            recommendation += f"Superficies: {surfaces}. "
        
        recommendation += (
            "SOLUCIÓN: Agregue difusores o paneles absorbentes en una de las paredes paralelas, "
            "o angule ligeramente una pared."
        )
        
        recommendations.append(recommendation)
    
    if comb_filtering.risk_level == "high":
        recommendations.append(f"🔴 {comb_filtering.recommendation}")
    elif comb_filtering.risk_level == "medium":
        recommendations.append(f"🟡 {comb_filtering.recommendation}")
    
    if energy_ratio < 3:
        recommendations.append(
            f"⚠️  Ratio energía temprana/tardía bajo ({energy_ratio:.1f} dB). "
            f"Exceso de reverberación. Agregue absorción en superficies traseras."
        )
    elif energy_ratio > 15:
        recommendations.append(
            f"✅ Excelente ratio energía temprana/tardía ({energy_ratio:.1f} dB). "
            f"Campo sonoro bien controlado."
        )
    
    strong_reflections = [
        r for r in early_reflections
        if r.level_relative_db > -10 and r.delay_from_direct_ms > 20
    ]
    
    if len(strong_reflections) > 5:
        recommendations.append(
            f"⚠️  Múltiples reflexiones tempranas fuertes detectadas ({len(strong_reflections)}). "
            f"Considere tratamiento acústico distribuido para reducir densidad de reflexiones."
        )
    
    return recommendations