# app/schemas/enums.py

"""
Enumeraciones para el sistema de simulación acústica.

Este módulo define todos los tipos enumerados usados en el sistema,
y es la ÚNICA FUENTE DE VERDAD para estos tipos.
"""

from enum import Enum
from typing import List


class GeometryType(str, Enum):
    """
    Tipos de geometría soportados para las salas.
    
    - BOX: Geometría rectangular simple (6 caras)
    - POLYGON: Geometría 2D arbitraria extruida (Fase 2)
    - MESH: Geometría 3D compleja (Fase 3)
    """
    BOX = "box"
    POLYGON = "polygon"
    MESH = "mesh"


class SimulationType(str, Enum):
    """
    Tipos de simulación acústica disponibles.
    UNIFICADO para ser la única fuente de verdad.
    """
    # RT60 - Tiempo de reverberación
    RT60_SABINE = "rt60_sabine"
    RT60_EYRING = "rt60_eyring"
    RT60_ISM = "rt60_ism"
    RT60_MILLINGTON_SETTE = "rt60_millington_sette"
    RT60_PYROOMACOUSTICS = "rt60_pyroomacoustics"
    
    # Ray Tracing
    RAY_TRACING_STOCHASTIC = "ray_tracing_stochastic"
    RAY_TRACING_DETERMINISTIC = "ray_tracing_deterministic"
    RAY_TRACING_HYBRID = "ray_tracing_hybrid"
    RAY_TRACING_BASIC = "ray_tracing_basic"
    RAY_TRACING_PYROOMACOUSTICS = "ray_tracing_pyroomacoustics"

    # Coverage / SPL Analysis
    COVERAGE = "coverage"  
    
    @classmethod
    def get_rt60_types(cls) -> List['SimulationType']:
        """Obtiene todos los tipos de simulación RT60."""
        return [
            cls.RT60_SABINE,
            cls.RT60_EYRING,
            cls.RT60_ISM,
            cls.RT60_MILLINGTON_SETTE,
            cls.RT60_PYROOMACOUSTICS
        ]
    
    @classmethod
    def get_ray_tracing_types(cls) -> List['SimulationType']:
        """Obtiene todos los tipos de ray tracing."""
        return [
            cls.RAY_TRACING_STOCHASTIC,
            cls.RAY_TRACING_DETERMINISTIC,
            cls.RAY_TRACING_HYBRID,
            cls.RAY_TRACING_BASIC,
            cls.RAY_TRACING_PYROOMACOUSTICS
        ]
    
    @classmethod
    def is_rt60(cls, simulation_type: 'SimulationType') -> bool:
        """Verifica si un tipo es RT60."""
        return simulation_type in cls.get_rt60_types()
    
    @classmethod
    def is_ray_tracing(cls, simulation_type: 'SimulationType') -> bool:
        """Verifica si un tipo es Ray Tracing."""
        return simulation_type in cls.get_ray_tracing_types()
    
    @classmethod
    def get_coverage_types(cls) -> List['SimulationType']:  
        """Obtiene todos los tipos de simulación de cobertura."""
        return [cls.COVERAGE]
    
    @classmethod
    def is_coverage(cls, simulation_type: 'SimulationType') -> bool: 
        """Verifica si un tipo es Coverage."""
        return simulation_type in cls.get_coverage_types()


class SimulationStatus(str, Enum):
    """
    Estados posibles de una simulación.
    Esta es la ÚNICA FUENTE DE VERDAD para los estados.
    """
    SUCCESS = "success"
    ERROR = "error"
    PENDING = "pending"
    RUNNING = "running"
    
    # Aliases para compatibilidad con código interno
    COMPLETED = "success"
    FAILED = "error"
    CANCELLED = "error"


class SourceType(str, Enum):
    """
    Tipos de fuentes sonoras.
    """
    SPEAKER = "speaker"
    INSTRUMENT = "instrument"
    VOICE = "voice"
    AMBIENT = "ambient"


class DirectivityType(str, Enum):
    """
    Tipos de patrones de directividad para fuentes sonoras.
    """
    OMNIDIRECTIONAL = "omnidirectional"
    CARDIOID = "cardioid"
    HYPERCARDIOID = "hypercardioid"
    FIGURE_8 = "figure_8"
    CONE = "cone"
    BALLOON = "balloon"


class AcousticMetric(str, Enum):
    """
    Métricas acústicas calculables según ISO 3382.
    """
    # Tiempo de reverberación
    RT60 = "rt60"
    EDT = "edt"
    
    # Claridad
    C80 = "c80"     # Clarity - Música
    D50 = "d50"     # Definition - Palabra
    C50 = "c50"     # Clarity - Palabra
    
    # Nivel sonoro
    SPL = "spl"     # Sound Pressure Level
    G = "g"         # Strength
    
    # Inteligibilidad
    STI = "sti"     # Speech Transmission Index
    RASTI = "rasti" # Rapid STI
    
    # Espacialidad
    LF = "lf"       # Lateral Fraction
    IACC = "iacc"   # Inter-aural Cross Correlation


class FrequencyBand(str, Enum):
    """
    Bandas de frecuencia estándar para acústica arquitectónica.
    """
    HZ_125 = "125"
    HZ_250 = "250"
    HZ_500 = "500"
    HZ_1K = "1k"    # 1000 Hz
    HZ_2K = "2k"    # 2000 Hz
    HZ_4K = "4k"    # 4000 Hz
    HZ_8K = "8k"    # 8000 Hz (opcional, raramente usado)


class RayTracingMethod(str, Enum):
    """
    Métodos de Ray Tracing disponibles.
    """
    STOCHASTIC = "stochastic"
    DETERMINISTIC = "deterministic"
    HYBRID = "hybrid"


class AbsorptionModel(str, Enum):
    """
    Modelos de absorción para materiales.
    """
    FREQUENCY_DEPENDENT = "frequency_dependent"
    AVERAGE = "average"
    COMPLEX = "complex"


class RoomType(str, Enum):
    """
    Tipos de salas predefinidos para validación y recomendaciones.
    """
    RECORDING_STUDIO = "recording_studio"
    MIXING_ROOM = "mixing_room"
    MASTERING_ROOM = "mastering_room"
    REHEARSAL_ROOM = "rehearsal_room"
    LIVE_ROOM = "live_room"
    VOCAL_BOOTH = "vocal_booth"
    CONTROL_ROOM = "control_room"
    HOME_STUDIO = "home_studio"
    PODCAST_STUDIO = "podcast_studio"
    CUSTOM = "custom"


# Constantes útiles
DEFAULT_FREQUENCY_BANDS = ["125", "250", "500", "1k", "2k", "4k"]
DEFAULT_TEMPERATURE = 20.0  # °C
DEFAULT_HUMIDITY = 50.0     # %
DEFAULT_SAMPLE_RATE = 16000 # Hz para pyroomacoustics


def get_simulation_type_category(sim_type: SimulationType) -> str:
    """
    Obtiene la categoría de un tipo de simulación.
    """
    if SimulationType.is_rt60(sim_type):
        return "rt60"
    else:
        return "ray_tracing"


def is_rt60_type(sim_type: SimulationType) -> bool:
    """
    Verifica si un tipo de simulación es RT60.
    """
    return SimulationType.is_rt60(sim_type)


def is_ray_tracing_type(sim_type: SimulationType) -> bool:
    """
    Verifica si un tipo de simulación es Ray Tracing.
    """
    return SimulationType.is_ray_tracing(sim_type)


# Mapeo de nombres human-readable
SIMULATION_TYPE_NAMES = {
    SimulationType.RT60_SABINE: "RT60 - Sabine (Analítico)",
    SimulationType.RT60_EYRING: "RT60 - Eyring (Analítico)",
    SimulationType.RT60_ISM: "RT60 - Image Source Method",
    SimulationType.RT60_MILLINGTON_SETTE: "RT60 - Millington-Sette",
    SimulationType.RT60_PYROOMACOUSTICS: "RT60 - Pyroomacoustics (Físico)",
    SimulationType.RAY_TRACING_STOCHASTIC: "Ray Tracing - Estocástico",
    SimulationType.RAY_TRACING_DETERMINISTIC: "Ray Tracing - Determinístico",
    SimulationType.RAY_TRACING_HYBRID: "Ray Tracing - Híbrido",
    SimulationType.RAY_TRACING_BASIC: "Ray Tracing - Básico",
    SimulationType.RAY_TRACING_PYROOMACOUSTICS: "Ray Tracing - Pyroomacoustics",
    SimulationType.COVERAGE: "Coverage - Análisis de Cobertura SPL",
}


ACOUSTIC_METRIC_NAMES = {
    AcousticMetric.RT60: "Tiempo de Reverberación (RT60)",
    AcousticMetric.EDT: "Early Decay Time (EDT)",
    AcousticMetric.C80: "Clarity Musical (C80)",
    AcousticMetric.D50: "Definition de Palabra (D50)",
    AcousticMetric.C50: "Clarity de Palabra (C50)",
    AcousticMetric.SPL: "Nivel de Presión Sonora (SPL)",
    AcousticMetric.G: "Strength (G)",
    AcousticMetric.STI: "Índice de Transmisión del Habla (STI)",
    AcousticMetric.RASTI: "RASTI",
    AcousticMetric.LF: "Fracción Lateral (LF)",
    AcousticMetric.IACC: "Correlación Inter-aural (IACC)",
}


# Funciones para conversión de frecuencias
def frequency_string_to_hz(freq_str: str) -> int:
    """
    Convierte string de frecuencia a Hz numérico.
    """
    if freq_str.endswith("k"):
        return int(float(freq_str[:-1]) * 1000)
    return int(freq_str)


def frequency_hz_to_string(freq_hz: int) -> str:
    """
    Convierte Hz numérico a string de frecuencia (formato frontend).
    """
    if freq_hz >= 1000 and freq_hz % 1000 == 0:
        return f"{freq_hz // 1000}k"
    return str(freq_hz)


def get_frequency_bands_as_hz() -> list[int]:
    """
    Retorna las bandas de frecuencia por defecto como números (Hz).
    """
    return [frequency_string_to_hz(f) for f in DEFAULT_FREQUENCY_BANDS]