# # app/core/simulation/rt60_sabine.py
# """
# Simulador RT60 usando la fórmula de Sabine.

# La fórmula de Sabine es el método analítico más simple para calcular
# tiempo de reverberación. Es preciso para salas con absorción baja (α < 0.3).
# """

# from typing import Dict

# from app.core.simulation.base import AnalyticSimulator
# from app.core.simulation.utils.helpers import calculate_sabine_rt60
# from app.models.responses.rt60 import RT60Results


# class SabineSimulator(AnalyticSimulator):
#     """
#     Simulador RT60 usando la fórmula clásica de Sabine.
    
#     Fórmula: RT60 = 0.161 * V / A
#     Donde:
#         V = Volumen de la sala (m³)
#         A = Absorción total (Sabins = m² × α)
    
#     Características:
#     - Muy rápido (cálculo algebraico simple)
#     - No requiere sources ni receivers
#     - Preciso para α < 0.3
#     - Sobrestima RT60 para α > 0.3
    
#     Limitaciones:
#     - No considera geometría específica
#     - No considera posición de materiales
#     - Asume difusión perfecta del sonido
#     """
    
#     @property
#     def engine_name(self) -> str:
#         return "sabine_formula"
    
#     def simulate(self) -> RT60Results:
#         """
#         Ejecuta simulación RT60 con Sabine.
        
#         Proceso:
#         1. Calcular volumen de la sala
#         2. Para cada banda de frecuencia:
#            - Calcular absorción total (área × coeficiente)
#            - Aplicar fórmula de Sabine
#         3. Calcular RT60 promedio
        
#         Returns:
#             RT60Results con tiempos por banda y promedio
#         """
#         self.validate_request()
        
#         # Obtener volumen
#         volume = self.get_room_volume()
        
#         # Calcular RT60 por banda de frecuencia
#         rt60_by_band: Dict[str, float] = {}
        
#         for frequency in self.get_frequency_bands():
#             # Calcular absorción total para esta frecuencia
#             total_absorption, total_area = self.calculate_total_absorption(frequency)
            
#             # Aplicar fórmula de Sabine
#             rt60 = calculate_sabine_rt60(volume, total_absorption)
            
#             # Guardar resultado
#             rt60_by_band[frequency] = round(rt60, 3)
        
#         # Calcular RT60 promedio
#         average_rt60 = sum(rt60_by_band.values()) / len(rt60_by_band)
        
#         # Calcular área superficial total (para metadata)
#         _, total_area = self.calculate_total_absorption(self.get_frequency_bands()[0])
        
#         # Calcular absorción promedio (para metadata)
#         total_abs_sum = sum(
#             self.calculate_total_absorption(freq)[0]
#             for freq in self.get_frequency_bands()
#         )
#         absorption_average = total_abs_sum / (total_area * len(self.get_frequency_bands()))
        
#         return RT60Results(
#             rt60_by_band=rt60_by_band,
#             average_rt60=round(average_rt60, 3),
#             volume=round(volume, 2),
#             surface_area=round(total_area, 2),
#             absorption_average=round(absorption_average, 3)
#         )

# app/core/simulation/rt60_sabine.py

"""
Simulador RT60 usando la fórmula de Sabine.
"""
from typing import Dict
from app.core.simulation.base import AnalyticSimulator
from app.core.simulation.utils.helpers import calculate_sabine_rt60
from app.models.responses.rt60 import RT60Results
from app.schemas.enums import SimulationType  # ← CAMBIO AQUÍ


class SabineSimulator(AnalyticSimulator):
    """
    Simulador RT60 usando la fórmula clásica de Sabine.
    
    Fórmula: RT60 = 0.161 * V / A
    Donde:
        V = Volumen de la sala (m³)
        A = Absorción total (Sabins = m² × α)
    
    Características:
    - Muy rápido (cálculo algebraico simple)
    - No requiere sources ni receivers
    - Preciso para α < 0.3
    - Sobrestima RT60 para α > 0.3
    
    Limitaciones:
    - No considera geometría específica
    - No considera posición de materiales
    - Asume difusión perfecta del sonido
    """
    
    @property
    def engine_name(self) -> str:
        return "sabine_formula"
    
    @property
    def simulation_type(self) -> SimulationType:
        return SimulationType.RT60_SABINE
    
    def simulate(self) -> RT60Results:
        """
        Ejecuta simulación RT60 con Sabine.
        """
        self.validate_request()
        
        volume = self.get_room_volume()
        rt60_by_band: Dict[str, float] = {}
        
        for frequency in self.get_frequency_bands():
            total_absorption, total_area = self.calculate_total_absorption(frequency)
            rt60 = calculate_sabine_rt60(volume, total_absorption)
            rt60_by_band[frequency] = round(rt60, 3)
        
        average_rt60 = sum(rt60_by_band.values()) / len(rt60_by_band)
        
        _, total_area = self.calculate_total_absorption(self.get_frequency_bands()[0])
        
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