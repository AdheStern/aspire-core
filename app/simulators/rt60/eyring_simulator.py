# app/simulators/rt60/eyring_simulator.py

"""
Simulador RT60 usando la fórmula de Eyring con temperatura configurable.

La fórmula de Eyring es una mejora sobre Sabine, más precisa para
salas con alta absorción (α > 0.3).

Fórmula de Eyring:
==================
RT60 = K * V / (-S * ln(1 - α_avg))

Donde:
- V = Volumen de la sala (m³)
- S = Área superficial total (m²)
- α_avg = Coeficiente de absorción promedio ponderado
- ln = Logaritmo natural
- K = Constante ajustable por temperatura = (24 * ln(10)) / c

Diferencias con Sabine:
========================
| Aspecto | Sabine | Eyring |
|---------|--------|--------|
| Modelo | Sonido viaja infinitamente antes de absorción | Corrección logarítmica realista |
| Precisión | α < 0.3 | α > 0.3 |
| RT60 calculado | Mayor (sobrestima) | Menor (más realista) |
| Uso típico | Salas reverberantes | Salas tratadas/estudios |

Cuándo usar Eyring:
===================
✅ Salas con tratamiento acústico (α > 0.3)
✅ Estudios de grabación
✅ Salas con alfombras, cortinas pesadas
✅ Cuando Sabine da valores irrealmente altos

❌ Salas muy reverberantes (iglesias sin tratamiento)
❌ Cuando α promedio < 0.2 (Sabine es suficiente)
"""

from typing import Dict

from app.core.simulation.base import AnalyticSimulator
from app.core.simulation.utils.helpers import calculate_eyring_rt60_with_temperature
from app.models.responses.rt60 import RT60Results
from app.schemas.enums import SimulationType
from app.core.simulation.factory import register_simulator
from app.core.acoustics import calculate_speed_of_sound


@register_simulator(SimulationType.RT60_EYRING)
class EyringSimulator(AnalyticSimulator):
    """
    Simulador RT60 usando la fórmula de Eyring con temperatura.
    
    Mejora la precisión de Sabine para salas con absorción media-alta
    mediante corrección logarítmica que modela más realísticamente
    el decaimiento de energía sonora.
    
    La corrección logarítmica ln(1 - α) representa el hecho de que
    en cada reflexión, una fracción constante de energía se absorbe,
    no una cantidad constante como asume Sabine.
    
    Ideal para:
    - Estudios de grabación con tratamiento acústico
    - Salas con α promedio > 0.3
    - Diseño de salas secas (poco reverberantes)
    - Validación de tratamiento acústico instalado
    
    No usar para:
    - Salas muy reverberantes (α < 0.2) → usar Sabine
    - Absorción muy no-uniforme → usar Millington-Sette
    """
    
    @property
    def engine_name(self) -> str:
        """Nombre del motor de simulación."""
        return "eyring_formula"
    
    @property
    def simulation_type(self) -> SimulationType:
        """Tipo de simulación."""
        return SimulationType.RT60_EYRING
    
    def simulate(self) -> RT60Results:
        """
        Ejecuta simulación RT60 con fórmula de Eyring.
        
        Proceso:
        1. Obtener temperatura y calcular velocidad del sonido
        2. Calcular volumen de la sala
        3. Para cada banda de frecuencia:
           a. Calcular absorción total y área total
           b. Calcular α promedio ponderado (absorción / área)
           c. Aplicar fórmula de Eyring ajustada por temperatura
           d. Guardar resultado
        4. Calcular RT60 promedio de todas las bandas
        5. Calcular metadata
        
        Returns:
            RT60Results con tiempos por banda y promedio
        
        Nota:
            Si α_avg ≥ 1.0, la fórmula no es válida (ln(0) = -∞).
            En la práctica, se limita α_avg a 0.99 máximo.
        """
        self.validate_request()
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        humidity = env.get("humidity_percent", 50.0)
        
        speed_of_sound = calculate_speed_of_sound(temperature, humidity)
        
        print(f"🌡️  Eyring @ {temperature}°C | Velocidad: {speed_of_sound} m/s")
        
        volume = self.get_room_volume()
        
        rt60_by_band: Dict[str, float] = {}
        total_area = 0.0
        
        for frequency in self.get_frequency_bands():
            total_absorption, area = self.calculate_total_absorption(frequency)
            
            if total_area == 0:
                total_area = area
            
            average_alpha = total_absorption / area if area > 0 else 0.0
            
            rt60 = calculate_eyring_rt60_with_temperature(
                volume, 
                area, 
                average_alpha,
                speed_of_sound
            )
            
            rt60_by_band[frequency] = round(rt60, 3)
        
        average_rt60 = sum(rt60_by_band.values()) / len(rt60_by_band)
        
        total_abs_sum = 0.0
        for freq in self.get_frequency_bands():
            total_abs, _ = self.calculate_total_absorption(freq)
            total_abs_sum += total_abs
        
        absorption_average = total_abs_sum / (total_area * len(self.get_frequency_bands()))
        
        return RT60Results(
            rt60_by_band=rt60_by_band,
            average_rt60=round(average_rt60, 3),
            volume=round(volume, 2),
            surface_area=round(total_area, 2),
            absorption_average=round(absorption_average, 3)
        )