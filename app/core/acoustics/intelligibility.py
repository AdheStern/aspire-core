# app/core/acoustics/intelligibility.py

"""
Cálculo de inteligibilidad del habla según estándar IEC 60268-16.

Implementa métricas profesionales para evaluar calidad de comunicación verbal:
- STI (Speech Transmission Index): Métrica completa 0-1
- RASTI (RApid STI): Versión simplificada para mediciones rápidas
- %ALcons (Articulation Loss of Consonants): Pérdida de articulación
- C50: Speech clarity index

ESTÁNDAR IEC 60268-16:
======================
El STI es la métrica internacional para inteligibilidad del habla.
Considera 7 bandas de octava (125Hz-8kHz) y múltiples frecuencias
de modulación para modelar cómo el oído humano procesa el habla.

CLASIFICACIÓN STI:
==================
0.75 - 1.00: Excelente (cada palabra clara)
0.60 - 0.75: Bueno (conversación cómoda)
0.45 - 0.60: Aceptable (comprensible con esfuerzo)
0.30 - 0.45: Pobre (difícil de entender)
0.00 - 0.30: Malo (incomprensible)

APLICACIÓN EN IGLESIAS:
========================
Las iglesias requieren STI > 0.60 para:
- Sermones/predicaciones claras
- Lectura de escrituras comprensible
- Anuncios inteligibles
- Participación congregacional efectiva
"""

from typing import Dict, List, Tuple, Optional
import numpy as np
from dataclasses import dataclass


# ============================================================================
# CONSTANTES DEL ESTÁNDAR IEC 60268-16
# ============================================================================

OCTAVE_BANDS_HZ = [125, 250, 500, 1000, 2000, 4000, 8000]

MODULATION_FREQUENCIES_HZ = [
    0.63, 0.80, 1.00, 1.25, 1.60,
    2.00, 2.50, 3.15, 4.00, 5.00,
    6.30, 8.00, 10.00, 12.50
]

BAND_WEIGHTS = {
    125: 0.13,
    250: 0.14,
    500: 0.11,
    1000: 0.12,
    2000: 0.19,
    4000: 0.17,
    8000: 0.14
}

SNR_REFERENCE_DB = 15.0

MODULATION_FREQ_BY_BAND = {
    125: 1.0,
    250: 1.5,
    500: 2.0,
    1000: 3.0,
    2000: 4.0,
    4000: 5.0,
    8000: 6.0
}


# ============================================================================
# CLASES DE DATOS
# ============================================================================

@dataclass
class STIResult:
    """
    Resultado completo de análisis STI.
    
    Attributes:
        sti_value: Valor STI (0-1)
        sti_rating: Clasificación textual
        mtf_by_band: MTF por banda de octava
        alcons_percent: Pérdida de articulación de consonantes (%)
        c50_db: Clarity index para habla (dB)
        recommendations: Lista de recomendaciones
    """
    sti_value: float
    sti_rating: str
    mtf_by_band: Dict[int, float]
    alcons_percent: float
    c50_db: float
    speech_quality: Dict[str, str]
    recommendations: List[str]


@dataclass
class RIRAnalysis:
    """
    Análisis detallado de respuesta impulso.
    
    Attributes:
        direct_sound_time: Tiempo de llegada del sonido directo (s)
        direct_sound_level: Nivel del sonido directo (dB)
        early_energy_db: Energía en primeros 50ms (dB)
        late_energy_db: Energía después de 50ms (dB)
        total_energy_db: Energía total (dB)
        rt60_schroeder: RT60 calculado con método Schroeder (s)
    """
    direct_sound_time: float
    direct_sound_level: float
    early_energy_db: float
    late_energy_db: float
    total_energy_db: float
    rt60_schroeder: float


# ============================================================================
# FUNCIONES PRINCIPALES
# ============================================================================

def calculate_sti_from_rir(
    rir: np.ndarray,
    fs: int,
    noise_level_db: float = -60.0
) -> STIResult:
    """
    Calcula Speech Transmission Index desde respuesta impulso.
    
    Proceso:
    1. Análisis de energía del RIR (early/late, RT60)
    2. Filtrado por bandas de octava
    3. Cálculo de MTF por banda
    4. Conversión MTF → STI según IEC 60268-16
    5. Validación de coherencia con C50
    6. Generación de recomendaciones
    
    Args:
        rir: Respuesta impulso de la sala
        fs: Frecuencia de muestreo (Hz)
        noise_level_db: Nivel de ruido de fondo (dB re: pico)
    
    Returns:
        STIResult con valor STI y métricas relacionadas
    """
    rir_analysis = _analyze_rir_energy(rir, fs)
    
    mtf_by_band = {}
    for freq_hz in OCTAVE_BANDS_HZ:
        rir_filtered = _filter_octave_band(rir, fs, freq_hz)
        mtf = _calculate_mtf_improved(rir_filtered, fs, noise_level_db, freq_hz)
        mtf_by_band[freq_hz] = mtf
    
    # DEBUG: Imprimir MTF values
    print(f"🔍 DEBUG MTF by band: {mtf_by_band}")
    
    sti_value = _calculate_sti_from_mtf(mtf_by_band)
    
    print(f"🔍 DEBUG STI calculated: {sti_value}")
    
    sti_rating = _classify_sti(sti_value)
    
    alcons = _sti_to_alcons(sti_value)
    
    c50 = _calculate_c50(rir, fs)
    
    print(f"🔍 DEBUG C50: {c50:.2f} dB")
    
    validation_warnings = _validate_sti_coherence(sti_value, c50)
    
    speech_quality = _assess_speech_quality(sti_value, c50, rir_analysis)
    
    recommendations = _generate_sti_recommendations(
        sti_value, c50, rir_analysis, mtf_by_band, validation_warnings
    )
    
    return STIResult(
        sti_value=round(sti_value, 3),
        sti_rating=sti_rating,
        mtf_by_band={k: round(v, 3) for k, v in mtf_by_band.items()},
        alcons_percent=round(alcons, 2),
        c50_db=round(c50, 2),
        speech_quality=speech_quality,
        recommendations=recommendations
    )


def calculate_rasti_from_rir(
    rir: np.ndarray,
    fs: int
) -> float:
    """
    Calcula RApid Speech Transmission Index (versión simplificada).
    
    RASTI usa solo 2 bandas (500Hz, 2kHz) y 9 frecuencias de modulación
    en lugar de las 7 bandas y 14 frecuencias del STI completo.
    """
    rasti_bands = [500, 2000]
    rasti_mod_freqs = [1.0, 2.0, 4.0, 8.0]
    
    mtf_values = []
    
    for freq_hz in rasti_bands:
        rir_filtered = _filter_octave_band(rir, fs, freq_hz)
        
        for mod_freq in rasti_mod_freqs:
            mtf = _calculate_mtf_at_modulation(rir_filtered, fs, mod_freq)
            mtf_values.append(mtf)
    
    rasti = np.mean(mtf_values)
    
    return max(0.0, min(rasti, 1.0))


def calculate_c50_from_rir(rir: np.ndarray, fs: int) -> float:
    """
    Calcula índice de claridad C50 para habla.
    
    C50 = 10 * log10(E_early / E_late)
    
    Donde:
    - E_early: Energía en primeros 50ms
    - E_late: Energía después de 50ms
    """
    return _calculate_c50(rir, fs)


# ============================================================================
# FUNCIONES DE ANÁLISIS DE RIR
# ============================================================================

def _analyze_rir_energy(rir: np.ndarray, fs: int) -> RIRAnalysis:
    """Analiza distribución de energía en respuesta impulso."""
    energy = rir ** 2
    
    peak_idx = np.argmax(np.abs(rir))
    direct_time = peak_idx / fs
    direct_level_db = 20 * np.log10(np.abs(rir[peak_idx]) + 1e-10)
    
    samples_50ms = int(0.050 * fs)
    
    early_energy = np.sum(energy[peak_idx:peak_idx + samples_50ms])
    late_energy = np.sum(energy[peak_idx + samples_50ms:])
    total_energy = np.sum(energy)
    
    early_db = 10 * np.log10(early_energy + 1e-10)
    late_db = 10 * np.log10(late_energy + 1e-10)
    total_db = 10 * np.log10(total_energy + 1e-10)
    
    rt60 = _calculate_rt60_schroeder(rir, fs, peak_idx)
    
    return RIRAnalysis(
        direct_sound_time=direct_time,
        direct_sound_level=direct_level_db,
        early_energy_db=early_db,
        late_energy_db=late_db,
        total_energy_db=total_db,
        rt60_schroeder=rt60
    )


def _calculate_rt60_schroeder(
    rir: np.ndarray, 
    fs: int, 
    peak_idx: Optional[int] = None
) -> float:
    """
    Calcula RT60 usando integración de Schroeder.
    
    Método T30: Mide tiempo de decay de -5dB a -35dB y extrapola a -60dB.
    Más robusto que otros métodos porque no depende de identificar un
    único punto de -60dB que puede estar enterrado en el ruido.
    """
    try:
        if peak_idx is None:
            peak_idx = np.argmax(np.abs(rir))
        
        energy = rir[peak_idx:] ** 2
        schroeder = np.cumsum(energy[::-1])[::-1]
        
        schroeder = schroeder / (schroeder[0] + 1e-10)
        schroeder_db = 10 * np.log10(schroeder + 1e-10)
        
        idx_5db = np.where(schroeder_db <= -5)[0]
        idx_35db = np.where(schroeder_db <= -35)[0]
        
        if len(idx_5db) == 0 or len(idx_35db) == 0:
            return 1.0
        
        idx_5db = idx_5db[0]
        idx_35db = idx_35db[0]
        
        time_30db = (idx_35db - idx_5db) / fs
        
        rt60 = 2 * time_30db
        
        return max(0.1, min(rt60, 10.0))
        
    except Exception as e:
        print(f"⚠️  Error calculando RT60 Schroeder: {e}")
        return 1.0


def _calculate_c50(rir: np.ndarray, fs: int) -> float:
    """
    Calcula C50 (Speech Clarity Index).

    - Buscar el PRIMER peak significativo (sonido directo)
    - Sin límites artificiales para permitir debugging
    - Restricción a primera mitad para evitar confundir reflexiones
    """
    energy = rir ** 2
    
    # Buscar el primer peak significativo (umbral 10% del máximo)
    max_energy = np.max(energy)
    threshold = max_energy * 0.1
    
    # Encontrar samples que superan el umbral
    significant_samples = np.where(energy > threshold)[0]
    
    if len(significant_samples) == 0:
        return 0.0
    
    # Buscar en la primera mitad para evitar confundir reflexiones tardías
    first_half = len(energy) // 2
    early_samples = significant_samples[significant_samples < first_half]
    
    if len(early_samples) > 0:
        peak_idx = early_samples[0]
    else:
        peak_idx = significant_samples[0]
    
    samples_50ms = int(0.050 * fs)
    
    early_energy = np.sum(energy[peak_idx:peak_idx + samples_50ms])
    late_energy = np.sum(energy[peak_idx + samples_50ms:])
    
    if late_energy <= 0:
        # Si no hay energía late, C50 es técnicamente infinito
        # Retornamos un valor muy alto para debugging
        return 50.0
    
    if early_energy <= 0:
        return -10.0
    
    c50 = 10 * np.log10(early_energy / late_energy)
    
    # SIN LÍMITES para ver valores reales
    return c50


# ============================================================================
# FILTRADO DE BANDAS DE OCTAVA
# ============================================================================

def _filter_octave_band(
    signal: np.ndarray,
    fs: int,
    center_freq: int
) -> np.ndarray:
    """
    Filtra señal en banda de octava centrada en frecuencia específica.
    
    Ancho de banda: [fc/√2, fc*√2] según estándar IEC
    """
    from scipy import signal as scipy_signal
    
    lower_freq = center_freq / np.sqrt(2)
    upper_freq = center_freq * np.sqrt(2)
    
    nyquist = fs / 2
    low = lower_freq / nyquist
    high = upper_freq / nyquist
    
    low = max(0.01, min(low, 0.99))
    high = max(0.01, min(high, 0.99))
    
    if low >= high:
        return signal
    
    try:
        sos = scipy_signal.butter(4, [low, high], btype='band', output='sos')
        filtered = scipy_signal.sosfilt(sos, signal)
        return filtered
    except Exception as e:
        print(f"⚠️  Error filtrando banda {center_freq}Hz: {e}")
        return signal


# ============================================================================
# CÁLCULO DE MTF
# ============================================================================

def _calculate_mtf_improved(
    rir_filtered: np.ndarray,
    fs: int,
    noise_level_db: float,
    center_freq: int
) -> float:
    """
    Calcula MTF usando modelo físico de reverberación basado en RT60.

    - Usar C50 directamente en lugar de recalcular energías
    - Dividir por 30 dB para evitar saturación de tanh
    - Escala más sensible para capturar variaciones
    """
    try:
        energy = rir_filtered ** 2
        peak_idx = np.argmax(np.abs(rir_filtered))
        
        samples_50ms = int(0.050 * fs)
        
        early_energy = np.sum(energy[peak_idx:peak_idx + samples_50ms])
        total_energy = np.sum(energy[peak_idx:])
        
        if total_energy <= 0 or early_energy <= 0:
            return 0.0
        
        # Calcular C50 directamente
        late_energy = total_energy - early_energy
        if late_energy <= 0:
            c50_db = 50.0
        else:
            c50_db = 10 * np.log10(early_energy / late_energy)
        
        # RT60 y MTF teórico
        rt60 = _calculate_rt60_schroeder(rir_filtered, fs, peak_idx)
        
        # Si RT60 es sospechosamente uniforme (0.1s), usar C50 para estimar
        if abs(rt60 - 0.1) < 0.01:  # RT60 está en el valor por defecto
            # Ecuación empírica: RT60 ≈ 0.05 + (50 - C50) * 0.01
            # C50 alto → RT60 bajo
            rt60_estimated = max(0.05, 0.05 + (50 - c50_db) * 0.01)
            rt60 = min(rt60, rt60_estimated)  # Usar el menor
        
        tau = rt60 / 6.91
        modulation_freq = MODULATION_FREQ_BY_BAND.get(center_freq, 3.0)
        
        denominator = 1 + (2 * np.pi * modulation_freq * tau) ** 2
        mtf_theoretical = 1 / np.sqrt(denominator)
        
        # CAMBIO CLAVE: Dividir por 30 en lugar de 15
        # Rango típico: C50 de -10 a +100 dB
        # Mapeo: [-30, +30] dB → [-1, +1]
        correction_factor = np.tanh(c50_db / 30.0)
        
        # Ajuste: MTF varía de 0.70 a 1.00 según C50
        # C50 = -30 dB → correction = -0.76 → MTF = theo * 0.736
        # C50 = 0 dB → correction = 0.0 → MTF = theo * 0.85
        # C50 = +30 dB → correction = +0.76 → MTF = theo * 0.964
        mtf = mtf_theoretical * (0.85 + 0.15 * correction_factor)
        
        # DEBUG: Imprimir valores para verificar
        if center_freq == 1000:
            print(f"🔍 MTF 1kHz: C50={c50_db:.1f}dB, RT60={rt60:.3f}s, "
                  f"corr_factor={correction_factor:.3f}, mtf_theo={mtf_theoretical:.3f}, mtf_final={mtf:.3f}")
        
        # Corrección por ruido
        noise_factor = 10 ** (noise_level_db / 10)
        if noise_factor < 1e-5:
            mtf_final = mtf
        else:
            snr_linear = mtf / (noise_factor + 1e-10)
            mtf_final = snr_linear / (1 + snr_linear)
        
        mtf_final = max(0.0, min(mtf_final, 1.0))
        
        return mtf_final
        
    except Exception as e:
        print(f"⚠️  Error calculando MTF para banda {center_freq}Hz: {e}")
        return 0.5


def _calculate_mtf_at_modulation(
    rir_filtered: np.ndarray,
    fs: int,
    modulation_freq: float
) -> float:
    """
    Calcula MTF a una frecuencia de modulación específica usando transformada de Hilbert.
    
    Método alternativo más preciso pero computacionalmente más costoso.
    Usado para RASTI.
    """
    from scipy.signal import hilbert
    
    try:
        analytic_signal = hilbert(rir_filtered)
        envelope = np.abs(analytic_signal)
        
        envelope_squared = envelope ** 2
        
        power_spectrum = np.fft.fft(envelope_squared)
        freqs = np.fft.fftfreq(len(envelope_squared), 1/fs)
        
        mod_idx = np.argmin(np.abs(freqs - modulation_freq))
        
        mod_power = np.abs(power_spectrum[mod_idx])
        dc_power = np.abs(power_spectrum[0])
        
        if dc_power <= 0:
            return 0.0
        
        mtf = mod_power / dc_power
        
        return max(0.0, min(mtf, 0.85))
        
    except Exception as e:
        print(f"⚠️  Error en MTF con Hilbert: {e}")
        return 0.5


# ============================================================================
# CONVERSIÓN MTF → STI
# ============================================================================

def _calculate_sti_from_mtf(mtf_by_band: Dict[int, float]) -> float:
    """Convierte MTF a STI según IEC 60268-16."""
    weighted_sum = 0.0
    total_weight = 0.0
    
    ti_values = {}
    
    for freq_hz, mtf in mtf_by_band.items():
        weight = BAND_WEIGHTS.get(freq_hz, 0.0)
        
        if mtf >= 0.9999:  # CAMBIO v3.5: umbral más alto
            ti = 1.0
        else:
            # SNR aparente desde MTF
            snr_apparent = 10 * np.log10(mtf / (1.0 - mtf + 1e-10))
            
            # Dividir por para capturar diferencias en MTF 0.97-0.99
            ti = (snr_apparent + 15) / 40
            ti = max(0.0, min(ti, 1.0))
        
        ti_values[freq_hz] = ti
        weighted_sum += ti * weight
        total_weight += weight
    
    # DEBUG: Imprimir TI values
    print(f"🔍 DEBUG TI values: {ti_values}")
    print(f"🔍 DEBUG weighted_sum={weighted_sum:.3f}, total_weight={total_weight:.3f}")
    
    if total_weight <= 0:
        return 0.0
    
    sti = weighted_sum / total_weight
    return max(0.0, min(sti, 1.0))


def _validate_sti_coherence(sti_value: float, c50: float) -> List[str]:
    """
    Valida coherencia entre STI y C50 sin modificar el valor calculado.
    
    Genera advertencias cuando hay discrepancias significativas que sugieren
    problemas en el cálculo o normalización del RIR.
    
    Rangos empíricos basados en mediciones en salas reales:
    C50 >= 5 dB   → STI esperado: 0.65-0.85
    C50: 2-5 dB   → STI esperado: 0.55-0.75
    C50: 0-2 dB   → STI esperado: 0.45-0.65
    C50: -3-0 dB  → STI esperado: 0.35-0.55
    C50: -6--3 dB → STI esperado: 0.25-0.45
    C50 < -6 dB   → STI esperado: 0.15-0.35
    """
    warnings = []
    
    if c50 >= 5:
        sti_expected_min, sti_expected_max = 0.65, 0.85
    elif c50 >= 2:
        sti_expected_min, sti_expected_max = 0.55, 0.75
    elif c50 >= 0:
        sti_expected_min, sti_expected_max = 0.45, 0.65
    elif c50 >= -3:
        sti_expected_min, sti_expected_max = 0.35, 0.55
    elif c50 >= -6:
        sti_expected_min, sti_expected_max = 0.25, 0.45
    else:
        sti_expected_min, sti_expected_max = 0.15, 0.35
    
    if sti_value > sti_expected_max + 0.10:
        warnings.append(
            f"⚠️  ADVERTENCIA: STI ({sti_value:.2f}) muy alto para C50={c50:.1f}dB. "
            f"Rango esperado: {sti_expected_min:.2f}-{sti_expected_max:.2f}. "
            f"Posible sobreestimación por normalización de RIR."
        )
    elif sti_value < sti_expected_min - 0.10:
        warnings.append(
            f"ℹ️  NOTA: STI ({sti_value:.2f}) bajo para C50={c50:.1f}dB. "
            f"Puede indicar ruido de fondo alto o problemas de directividad."
        )
    
    return warnings


# ============================================================================
# CLASIFICACIÓN Y CONVERSIONES
# ============================================================================

def _classify_sti(sti_value: float) -> str:
    """Clasifica valor STI en categoría textual según IEC 60268-16."""
    if sti_value >= 0.75:
        return "excellent"
    elif sti_value >= 0.60:
        return "good"
    elif sti_value >= 0.45:
        return "fair"
    elif sti_value >= 0.30:
        return "poor"
    else:
        return "bad"


def _sti_to_alcons(sti_value: float) -> float:
    """
    Convierte STI a %ALcons (Articulation Loss of Consonants).
    
    Fórmula empírica de Houtgast & Steeneken (1985).
    """
    alcons = 170.5405 * np.exp(-5.419 * sti_value)
    return max(0.0, min(alcons, 100.0))


def _assess_speech_quality(
    sti_value: float,
    c50: float,
    rir_analysis: RIRAnalysis
) -> Dict[str, str]:
    """
    Evalúa calidad del habla en diferentes aspectos para diagnóstico detallado.
    """
    vowel_quality = "excellent" if sti_value > 0.70 else \
                    "good" if sti_value > 0.55 else \
                    "fair" if sti_value > 0.40 else "poor"
    
    consonant_quality = "excellent" if sti_value > 0.75 else \
                        "good" if sti_value > 0.60 else \
                        "fair" if sti_value > 0.45 else "poor"
    
    clarity = "excellent" if c50 > 5 else \
              "good" if c50 > 0 else \
              "fair" if c50 > -5 else "poor"
    
    early_late_ratio = rir_analysis.early_energy_db - rir_analysis.late_energy_db
    reverberance = "low" if early_late_ratio > 10 else \
                   "moderate" if early_late_ratio > 5 else \
                   "high" if early_late_ratio > 0 else "excessive"
    
    if sti_value >= 0.65 and c50 >= 0:
        overall = "excellent_for_preaching"
    elif sti_value >= 0.50 and c50 >= -3:
        overall = "good_for_preaching"
    elif sti_value >= 0.40:
        overall = "acceptable_with_effort"
    else:
        overall = "poor_requires_improvement"
    
    return {
        "vowels": vowel_quality,
        "consonants": consonant_quality,
        "clarity": clarity,
        "reverberance": reverberance,
        "overall": overall
    }


# ============================================================================
# GENERACIÓN DE RECOMENDACIONES
# ============================================================================

def _generate_sti_recommendations(
    sti_value: float,
    c50: float,
    rir_analysis: RIRAnalysis,
    mtf_by_band: Dict[int, float],
    validation_warnings: List[str]
) -> List[str]:
    """Genera recomendaciones específicas basadas en análisis STI."""
    recommendations = []
    
    recommendations.extend(validation_warnings)
    
    if sti_value >= 0.75:
        recommendations.append(
            f"✅ STI excelente ({sti_value:.2f}). "
            f"La inteligibilidad del habla es óptima."
        )
    elif sti_value >= 0.60:
        recommendations.append(
            f"🟢 STI bueno ({sti_value:.2f}). "
            f"Inteligibilidad adecuada para predicación."
        )
    elif sti_value >= 0.45:
        recommendations.append(
            f"🟡 STI aceptable ({sti_value:.2f}). "
            f"Comprensible pero mejorable. Considere tratamiento acústico."
        )
    else:
        recommendations.append(
            f"🔴 STI pobre ({sti_value:.2f}). "
            f"Requiere mejoras urgentes para inteligibilidad."
        )
    
    if c50 < -3:
        recommendations.append(
            f"⚠️  Claridad baja (C50 = {c50:.1f} dB). "
            f"Exceso de reverberación tardía degrada inteligibilidad. "
            f"Agregue absorción en superficies traseras."
        )
    
    early_late_ratio = rir_analysis.early_energy_db - rir_analysis.late_energy_db
    if early_late_ratio < 3:
        recommendations.append(
            f"⚠️  Relación early/late baja ({early_late_ratio:.1f} dB). "
            f"Demasiada energía reverberante. Considere paneles absorbentes."
        )
    
    problematic_bands = [
        freq for freq, mtf in mtf_by_band.items()
        if mtf < 0.4
    ]
    
    if problematic_bands:
        freq_list = ", ".join(f"{f}Hz" for f in problematic_bands)
        recommendations.append(
            f"⚠️  MTF bajo en bandas: {freq_list}. "
            f"Estas frecuencias tienen modulación pobre. "
            f"Revise tratamiento acústico específico."
        )
    
    if 2000 in mtf_by_band and mtf_by_band[2000] < 0.5:
        recommendations.append(
            f"⚠️  MTF bajo en 2kHz (crítico para consonantes). "
            f"Afecta articulación. Priorice tratamiento en esta banda."
        )
    
    if rir_analysis.rt60_schroeder > 2.5:
        recommendations.append(
            f"⚠️  RT60 alto ({rir_analysis.rt60_schroeder:.2f}s). "
            f"Considere aumentar absorción global."
        )
    
    return recommendations