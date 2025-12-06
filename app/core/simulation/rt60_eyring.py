# # app/core/simulation/rt60_eyring.py
# """
# Simulador RT60 usando la fórmula de Eyring.

# La fórmula de Eyring es una mejora sobre Sabine, más precisa para
# salas con alta absorción (α > 0.3).
# """

# from typing import Dict

# from app.core.simulation.base import AnalyticSimulator
# from app.core.simulation.utils.helpers import calculate_eyring_rt60
# from app.models.responses.rt60 import RT60Results


# class EyringSimulator(AnalyticSimulator):
#     """
#     Simulador RT60 usando la fórmula de Eyring.
    
#     Fórmula: RT60 = 0.161 * V / (-S * ln(1 - α_avg))
#     Donde:
#         V = Volumen de la sala (m³)
#         S = Área superficial total (m²)
#         α_avg = Coeficiente de absorción promedio ponderado
    
#     Características:
#     - Rápido (cálculo algebraico simple)
#     - No requiere sources ni receivers
#     - Más preciso que Sabine para α > 0.3
#     - Corrección logarítmica para alta absorción
    
#     Diferencias con Sabine:
#     - Sabine asume que el sonido viaja infinitamente antes de absorción
#     - Eyring corrige esto usando logaritmo natural
#     - Eyring da RT60 menores para alta absorción (más realista)
    
#     Limitaciones (similares a Sabine):
#     - No considera geometría específica
#     - No considera posición de materiales
#     - Asume difusión perfecta del sonido
#     """
    
#     @property
#     def engine_name(self) -> str:
#         return "eyring_formula"
    
#     def simulate(self) -> RT60Results:
#         """
#         Ejecuta simulación RT60 con Eyring.
        
#         Proceso:
#         1. Calcular volumen de la sala
#         2. Para cada banda de frecuencia:
#            - Calcular absorción total y área total
#            - Calcular α promedio ponderado
#            - Aplicar fórmula de Eyring
#         3. Calcular RT60 promedio
        
#         Returns:
#             RT60Results con tiempos por banda y promedio
#         """
#         self.validate_request()
        
#         # Obtener volumen
#         volume = self.get_room_volume()
        
#         # Calcular RT60 por banda de frecuencia
#         rt60_by_band: Dict[str, float] = {}
#         total_area = 0.0
        
#         for frequency in self.get_frequency_bands():
#             # Calcular absorción total y área para esta frecuencia
#             total_absorption, area = self.calculate_total_absorption(frequency)
            
#             if total_area == 0:
#                 total_area = area  # Guardar área (es igual para todas las frecuencias)
            
#             # Calcular α promedio ponderado
#             average_alpha = total_absorption / area if area > 0 else 0.0
            
#             # Aplicar fórmula de Eyring
#             rt60 = calculate_eyring_rt60(volume, area, average_alpha)
            
#             # Guardar resultado
#             rt60_by_band[frequency] = round(rt60, 3)
        
#         # Calcular RT60 promedio
#         average_rt60 = sum(rt60_by_band.values()) / len(rt60_by_band)
        
#         # Calcular absorción promedio para metadata
#         total_abs_sum = 0.0
#         for freq in self.get_frequency_bands():
#             total_abs, _ = self.calculate_total_absorption(freq)
#             total_abs_sum += total_abs
        
#         absorption_average = total_abs_sum / (total_area * len(self.get_frequency_bands()))
        
#         return RT60Results(
#             rt60_by_band=rt60_by_band,
#             average_rt60=round(average_rt60, 3),
#             volume=round(volume, 2),
#             surface_area=round(total_area, 2),
#             absorption_average=round(absorption_average, 3)
#         )
        
# app/core/simulation/rt60_eyring.py

"""
Simulador RT60 usando la fórmula de Eyring.
"""
from typing import Dict
from app.core.simulation.base import AnalyticSimulator
from app.core.simulation.utils.helpers import calculate_eyring_rt60
from app.models.responses.rt60 import RT60Results
from app.schemas.enums import SimulationType  # ← CAMBIO AQUÍ


class EyringSimulator(AnalyticSimulator):
    """
    Simulador RT60 usando la fórmula de Eyring.
    
    Fórmula: RT60 = 0.161 * V / (-S * ln(1 - α_avg))
    Donde:
        V = Volumen de la sala (m³)
        S = Área superficial total (m²)
        α_avg = Coeficiente de absorción promedio ponderado
    
    Características:
    - Rápido (cálculo algebraico simple)
    - No requiere sources ni receivers
    - Más preciso que Sabine para α > 0.3
    - Corrección logarítmica para alta absorción
    
    Diferencias con Sabine:
    - Sabine asume que el sonido viaja infinitamente antes de absorción
    - Eyring corrige esto usando logaritmo natural
    - Eyring da RT60 menores para alta absorción (más realista)
    
    Limitaciones (similares a Sabine):
    - No considera geometría específica
    - No considera posición de materiales
    - Asume difusión perfecta del sonido
    """
    
    @property
    def engine_name(self) -> str:
        return "eyring_formula"
    
    @property
    def simulation_type(self) -> SimulationType:
        return SimulationType.RT60_EYRING
    
    def simulate(self) -> RT60Results:
        """
        Ejecuta simulación RT60 con Eyring.
        """
        self.validate_request()
        
        volume = self.get_room_volume()
        rt60_by_band: Dict[str, float] = {}
        total_area = 0.0
        
        for frequency in self.get_frequency_bands():
            total_absorption, area = self.calculate_total_absorption(frequency)
            
            if total_area == 0:
                total_area = area
            
            average_alpha = total_absorption / area if area > 0 else 0.0
            rt60 = calculate_eyring_rt60(volume, area, average_alpha)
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