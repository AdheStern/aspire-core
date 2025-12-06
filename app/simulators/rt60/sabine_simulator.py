# app/simulators/rt60/sabine_simulator.py

"""
Simulador RT60 usando la fórmula de Sabine con temperatura configurable.

La fórmula de Sabine es el método analítico más simple para calcular
tiempo de reverberación. Es preciso para salas con absorción baja (α < 0.3).

Fórmula de Sabine:
==================
RT60 = K * V / A

Donde:
- V = Volumen de la sala (m³)
- A = Absorción total (Sabins = m² × α)
- K = Constante de Sabine = (24 * ln(10)) / c
- c = Velocidad del sonido (m/s)

La temperatura afecta la velocidad del sonido:
- @ 20°C: c = 343 m/s → K = 0.161
- @ 30°C: c = 349 m/s → K = 0.156

Características:
- Muy rápido (cálculo algebraico simple)
- No requiere sources ni receivers
- Preciso para α < 0.3
- Sobrestima RT60 para α > 0.3

Limitaciones:
- No considera geometría específica
- No considera posición de materiales
- Asume difusión perfecta del sonido
- Asume campo sonoro difuso uniforme

SISTEMA DE COORDENADAS:
Para simuladores analíticos RT60, el sistema de coordenadas es irrelevante
ya que solo se usan dimensiones totales (largo, ancho, alto), no posiciones
específicas de elementos.
"""

from typing import Dict

from app.core.simulation.base import AnalyticSimulator
from app.core.simulation.utils.helpers import calculate_sabine_rt60_with_temperature
from app.models.responses.rt60 import RT60Results
from app.schemas.enums import SimulationType
from app.core.simulation.factory import register_simulator
from app.core.acoustics import calculate_speed_of_sound


@register_simulator(SimulationType.RT60_SABINE)
class SabineSimulator(AnalyticSimulator):
    """
    Simulador RT60 usando la fórmula clásica de Sabine con temperatura.
    
    Implementación directa de la ecuación de Sabine para predecir
    tiempo de reverberación basándose únicamente en:
    - Volumen de la sala
    - Área superficial total
    - Coeficientes de absorción de materiales
    - Temperatura ambiente
    
    Ideal para:
    - Estimaciones rápidas
    - Salas con absorción baja-media (α < 0.3)
    - Diseño preliminar de acústica
    - Verificación de órdenes de magnitud
    
    No usar para:
    - Salas con absorción muy alta (α > 0.5) → usar Eyring
    - Salas con absorción no uniforme → usar Millington-Sette
    - Análisis detallado de respuesta espacial → usar ISM o Ray Tracing
    """
    
    @property
    def engine_name(self) -> str:
        """Nombre del motor de simulación."""
        return "sabine_formula"
    
    @property
    def simulation_type(self) -> SimulationType:
        """Tipo de simulación."""
        return SimulationType.RT60_SABINE
    
    def simulate(self) -> RT60Results:
        """
        Ejecuta simulación RT60 con fórmula de Sabine.
        
        Proceso:
        1. Obtener temperatura y calcular velocidad del sonido
        2. Calcular volumen de la sala
        3. Para cada banda de frecuencia:
           a. Calcular absorción total (área × coeficiente)
           b. Aplicar fórmula de Sabine ajustada por temperatura
           c. Guardar resultado
        4. Calcular RT60 promedio de todas las bandas
        5. Calcular metadata (volumen, área, absorción promedio, temperatura)
        
        Returns:
            RT60Results con tiempos por banda y promedio
        
        Raises:
            ValueError: Si volumen es <= 0
        """
        self.validate_request()
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        humidity = env.get("humidity_percent", 50.0)
        
        speed_of_sound = calculate_speed_of_sound(temperature, humidity)
        
        print(f"🌡️  Sabine @ {temperature}°C | Velocidad: {speed_of_sound} m/s")
        
        volume = self.get_room_volume()
        
        rt60_by_band: Dict[str, float] = {}
        total_area = 0.0
        
        for frequency in self.get_frequency_bands():
            total_absorption, area = self.calculate_total_absorption(frequency)
            
            if total_area == 0:
                total_area = area
            
            rt60 = calculate_sabine_rt60_with_temperature(
                volume, 
                total_absorption,
                speed_of_sound
            )
            
            rt60_by_band[frequency] = round(rt60, 3)
        
        average_rt60 = sum(rt60_by_band.values()) / len(rt60_by_band)
        
        total_abs_sum = sum(
            self.calculate_total_absorption(freq)[0]
            for freq in self.get_frequency_bands()
        )
        absorption_average = total_abs_sum / (total_area * len(self.get_frequency_bands()))
        
        return RT60Results(
            rt60_by_band=rt60_by_band,
            average_rt60=round(average_rt60, 3),
            volume=round(volume, 2),
            surface_area=round(total_area, 2),
            absorption_average=round(absorption_average, 3)
        )