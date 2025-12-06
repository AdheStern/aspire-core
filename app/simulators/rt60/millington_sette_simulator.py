# app/simulators/rt60/millington_sette_simulator.py

"""
Simulador RT60 usando la fórmula de Millington-Sette con temperatura.

La fórmula de Millington-Sette es la más precisa de los métodos analíticos
para salas con distribución no uniforme de absorción.

Fórmula de Millington-Sette:
=============================
RT60 = K * V / (-Σ[S_i * ln(1 - α_i)])

Donde:
- V = Volumen de la sala (m³)
- S_i = Área de la superficie i (m²)
- α_i = Coeficiente de absorción de la superficie i
- Σ = Suma sobre todas las superficies
- ln = Logaritmo natural
- K = Constante ajustable por temperatura = (24 * ln(10)) / c

Diferencias entre métodos:
===========================
| Método | Modelo | Mejor para |
|--------|--------|------------|
| Sabine | α promedio simple | Absorción uniforme, α < 0.3 |
| Eyring | α promedio + ln | Absorción uniforme, α > 0.3 |
| Millington-Sette | ln individual por superficie | Absorción NO uniforme |

Ejemplo de cuándo usar M-S:
============================
Sala con:
- Piso alfombrado (α = 0.6)
- Techo acústico absorbente (α = 0.8)
- Paredes de concreto pintado (α = 0.05)

Esta distribución tan desigual hace que Sabine y Eyring sean imprecisos.
Millington-Sette modela cada superficie individualmente y es más exacto.

Cuándo usar Millington-Sette:
==============================
✅ Salas con tratamiento acústico parcial
✅ Estudios con difusores en paredes pero piso absorbente
✅ Iglesias con techo tratado pero paredes reflectantes
✅ Cuando hay diferencia > 0.3 entre α_max y α_min

❌ Salas con absorción uniforme (usar Sabine/Eyring más simples)
❌ Cuando todas las superficies tienen α similar
"""

from typing import Dict
import math

from app.core.simulation.base import AnalyticSimulator
from app.models.responses.rt60 import RT60Results
from app.schemas.enums import SimulationType
from app.core.simulation.factory import register_simulator
from app.core.acoustics import calculate_speed_of_sound


@register_simulator(SimulationType.RT60_MILLINGTON_SETTE)
class MillingtonSetteSimulator(AnalyticSimulator):
    """
    Simulador RT60 usando la fórmula de Millington-Sette con temperatura.
    
    El método más sofisticado de los analíticos, considera cada
    superficie individualmente aplicando corrección logarítmica
    de Eyring superficie por superficie.
    
    Esto captura mejor el efecto de distribuciones no uniformes
    de absorción, común en estudios reales donde se trata
    selectivamente ciertas superficies pero no otras.
    
    Ideal para:
    - Estudios con tratamiento acústico parcial
    - Salas con zonas vivas y zonas muertas
    - Validación de tratamiento selectivo
    - Cuando Sabine y Eyring dan resultados muy diferentes
    
    Limitaciones:
    - Más sensible a errores en coeficientes de absorción
    - Requiere materiales bien definidos por superficie
    - No considera geometría específica (igual que otros analíticos)
    """
    
    @property
    def engine_name(self) -> str:
        """Nombre del motor de simulación."""
        return "millington_sette_formula"
    
    @property
    def simulation_type(self) -> SimulationType:
        """Tipo de simulación."""
        return SimulationType.RT60_MILLINGTON_SETTE
    
    def simulate(self) -> RT60Results:
        """
        Ejecuta simulación RT60 con fórmula de Millington-Sette.
        
        Proceso:
        1. Obtener temperatura y calcular velocidad del sonido
        2. Calcular volumen de la sala
        3. Para cada banda de frecuencia:
           a. Para cada material/superficie:
              - Obtener área S_i
              - Obtener coeficiente α_i
              - Calcular -S_i * ln(1 - α_i)
           b. Sumar todos los términos: Σ[-S_i * ln(1 - α_i)]
           c. Aplicar fórmula con constante ajustada por temperatura
           d. Guardar resultado
        4. Calcular RT60 promedio
        5. Calcular metadata
        
        Returns:
            RT60Results con tiempos por banda y promedio
        
        Nota matemática:
            -ln(1 - α) crece rápidamente cuando α → 1
            Por eso M-S es más sensible a superficies muy absorbentes.
        """
        self.validate_request()
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        humidity = env.get("humidity_percent", 50.0)
        
        speed_of_sound = calculate_speed_of_sound(temperature, humidity)
        
        sabine_constant = (24 * math.log(10)) / speed_of_sound
        
        print(f"🌡️  Millington-Sette @ {temperature}°C | K = {sabine_constant:.4f}")
        
        volume = self.get_room_volume()
        
        rt60_by_band: Dict[str, float] = {}
        total_area = 0.0
        
        for frequency in self.get_frequency_bands():
            sum_millington_sette = 0.0
            
            for material in self.materials:
                area_i = self._calculate_material_area(material)
                
                alpha_i = self._get_absorption_coefficient(material, frequency)
                
                alpha_i = min(alpha_i, 0.99)
                
                if alpha_i > 0.001:
                    term = -area_i * math.log(1.0 - alpha_i)
                    sum_millington_sette += term
                
                if total_area == 0 or frequency == self.get_frequency_bands()[0]:
                    total_area += area_i
            
            if sum_millington_sette > 0:
                rt60 = (sabine_constant * volume) / sum_millington_sette
            else:
                rt60 = 10.0
            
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