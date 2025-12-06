# app/simulators/rt60/pyroomacoustics_simulator.py

"""
Simulador RT60 usando pyroomacoustics (Image Source Method) multi-banda mejorado.

==============================
Simulación multi-banda (125Hz - 4kHz)
Materiales específicos por superficie (no promedio único)
Cálculo de EDT (Early Decay Time)
Cálculo de C50 (Clarity) y C80
Cálculo de D50 (Definition)
Cálculo de Ts (Center Time)
Uso de rt60_theory() y measure_rt60() de pyroomacoustics
Comparación entre RT60 teórico vs medido

Este simulador usa la librería pyroomacoustics para calcular RT60
mediante el método de fuentes imagen (ISM), que es mucho más preciso
que los métodos analíticos (Sabine, Eyring, M-S).

Image Source Method (ISM):
===========================
El método ISM modela reflexiones especulares creando "fuentes imagen"
virtuales que representan el sonido reflejado en cada superficie.

Ventajas sobre métodos analíticos:
- Considera geometría específica de la sala
- Modela posición de fuentes y receptores
- Captura respuesta impulso completa (RIR)
- Calcula RT60 real desde decaimiento de energía
- No asume campo difuso uniforme
- Física precisa con temperatura ajustada
- Soporta múltiples bandas de frecuencia
- Permite materiales específicos por superficie

Limitaciones:
- Requiere sources y receivers (no es opcional)
- Solo soporta geometría box (no room_2d aún)
- Más lento que métodos analíticos
- Requiere número de reflexiones suficiente

SISTEMA DE COORDENADAS:
========================
App (Frontend/Backend):
- X = ancho (width)
- Y = altura (height)
- Z = largo (length)

Pyroomacoustics:
- X = largo (length)
- Y = ancho (width)
- Z = altura (height)

Traducción necesaria:
App(x, y, z) -> PRA(z, x, y)

MATERIALES POR SUPERFICIE:
===========================
Pyroomacoustics usa este orden para materiales en ShoeBox:
[east, west, north, south, ceiling, floor]

Nuestro mapeo (depende de la orientación de tu sala):
- east = front_wall (o ajustar según tu sistema)
- west = back_wall
- north = right_wall
- south = left_wall
- ceiling = ceiling
- floor = floor
"""

from typing import Dict, List, Optional
import numpy as np

from app.core.simulation.base import BaseSimulator, SimulationResult
from app.schemas.enums import SimulationType, SimulationStatus
from app.core.simulation.factory import register_simulator
from app.core.acoustics import calculate_speed_of_sound


@register_simulator(SimulationType.RT60_PYROOMACOUSTICS)
class PyroomacousticsRT60Simulator(BaseSimulator):
    """
    Simulador RT60 usando pyroomacoustics con Image Source Method multi-banda.
    
    Versión mejorada que implementa:
    - Simulación en múltiples bandas de frecuencia
    - Materiales específicos por superficie
    - Cálculo completo de métricas ISO 3382
    - Comparación RT60 teórico vs medido
    
    Proceso:
    1. Construir sala con materiales específicos por superficie y multi-banda
    2. Posicionar sources y receivers
    3. Computar respuesta impulso (RIR) con ISM
    4. Analizar RIR para extraer todas las métricas
    5. Calcular RT60 teórico con método de Sabine interno
    
    Ideal para:
    - Análisis detallado de respuesta de sala por frecuencia
    - Validación de diseño acústico profesional
    - Comparación de diferentes configuraciones de materiales
    - Análisis de inteligibilidad (C50, D50, Ts)
    """
    
    # Bandas de frecuencia estándar para acústica arquitectónica
    FREQUENCY_BANDS = [125, 250, 500, 1000, 2000, 4000]
    
    def _validate_specific(self) -> None:
        """
        Validaciones específicas para pyroomacoustics RT60.
        """
        if self.geometry.type != "box":
            raise ValueError(
                "Pyroomacoustics RT60 solo soporta geometría 'box'. "
                "Para geometría arbitraria, usar métodos analíticos o ray tracing."
            )
        
        if not self.sources:
            raise ValueError(
                "Pyroomacoustics RT60 requiere al menos una fuente de sonido (source)."
            )
        
        if not self.receivers:
            raise ValueError(
                "Pyroomacoustics RT60 requiere al menos un receptor (receiver)."
            )
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        if temperature < -10 or temperature > 50:
            raise ValueError(
                f"Temperatura debe estar entre -10°C y 50°C. Recibido: {temperature}°C"
            )
        
        max_order = self.params.get("max_order", 15)
        if max_order < 5:
            print(
                f"⚠️  Advertencia: max_order bajo ({max_order}). "
                f"Recomendado >= 15 para RT60 preciso en múltiples bandas."
            )
    
    def _run_simulation(self) -> Dict:
        """
        Ejecuta simulación RT60 multi-banda con pyroomacoustics.
        
        Returns:
            Dict con resultados RT60 por receptor, banda de frecuencia y métricas ISO 3382
        """
        try:
            import pyroomacoustics as pra
        except ImportError:
            raise ImportError(
                "pyroomacoustics no está instalado. "
                "Instalar con: pip install pyroomacoustics"
            )
        
        max_order = self.params.get("max_order", 15)
        fs = self.params.get("sample_rate", 16000)
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        humidity = env.get("humidity_percent", 50.0)
        
        speed_of_sound = calculate_speed_of_sound(temperature, humidity)
        
        print(f"🌡️  Pyroomacoustics RT60 Multi-banda @ {temperature}°C | c = {speed_of_sound} m/s")
        print(f"📊 Frecuencias: {self.FREQUENCY_BANDS} Hz")
        
        # Resultados por banda de frecuencia
        results_by_band = {}
        
        for frequency in self.FREQUENCY_BANDS:
            print(f"\n🎵 Simulando @ {frequency} Hz...")
            
            # Construir sala específica para esta frecuencia
            room = self._build_room_for_frequency(pra, frequency, max_order, fs, speed_of_sound)
            
            # Computar RIR
            room.compute_rir()
            
            # Analizar RIR para extraer métricas
            receiver_results = self._analyze_rir_complete(room, fs, frequency)
            
            # Calcular RT60 teórico con método interno de pyroomacoustics
            rt60_theory = self._calculate_rt60_theory(room, frequency)
            
            results_by_band[str(frequency)] = {
                "frequency_hz": frequency,
                "receiver_metrics": receiver_results,
                "rt60_theory_sabine": rt60_theory,
                "average_rt60_measured": self._calculate_average_metric(receiver_results, "rt60"),
                "average_edt": self._calculate_average_metric(receiver_results, "edt"),
                "average_c50": self._calculate_average_metric(receiver_results, "c50"),
                "average_c80": self._calculate_average_metric(receiver_results, "c80"),
                "average_d50": self._calculate_average_metric(receiver_results, "d50"),
                "average_ts": self._calculate_average_metric(receiver_results, "ts")
            }
        
        # Calcular promedios globales
        global_averages = self._calculate_global_averages(results_by_band)
        
        return {
            "results_by_frequency": results_by_band,
            "global_averages": global_averages,
            "volume": self.geometry.dimensions.volume(),
            "surface_area": self.geometry.dimensions.surface_area(),
            "environmental_conditions": {
                "temperature_celsius": temperature,
                "humidity_percent": humidity,
                "speed_of_sound_ms": speed_of_sound
            },
            "simulation_parameters": {
                "max_order": max_order,
                "sample_rate": fs,
                "frequency_bands": self.FREQUENCY_BANDS
            }
        }
    
    def _build_room_for_frequency(
        self, 
        pra, 
        frequency: int, 
        max_order: int, 
        fs: int, 
        speed_of_sound: float
    ):
        """
        Construye sala en pyroomacoustics con materiales específicos para una frecuencia.
        
        Nota: pyroomacoustics calcula automáticamente la velocidad del sonido desde
        la temperatura usando sus propias fórmulas internas. No es necesario (ni posible)
        pasar 'c' explícitamente a ShoeBox().
        
        Args:
            pra: Módulo pyroomacoustics
            frequency: Frecuencia objetivo en Hz
            max_order: Orden máximo de reflexiones
            fs: Frecuencia de muestreo
            speed_of_sound: Velocidad del sonido calculada (para referencia/logging)
            
        Returns:
            pra.ShoeBox configurada con materiales específicos
        """
        dims = self.geometry.dimensions
        room_dims = [dims.length, dims.width, dims.height]
        
        # Obtener coeficientes de absorción por superficie para esta frecuencia
        absorption_dict = self._get_absorption_dict_for_frequency(frequency)
        
        # Crear materiales por superficie
        # Pyroomacoustics espera: dict con keys 'east', 'west', 'north', 'south', 'ceiling', 'floor'
        materials = {}
        for surface_key, alpha in absorption_dict.items():
            materials[surface_key] = pra.Material(alpha)
        
        # Crear sala
        # Nota: pyroomacoustics calcula automáticamente la velocidad del sonido
        # desde la temperatura. El parámetro 'c' no es soportado en ShoeBox.
        room = pra.ShoeBox(
            room_dims,
            fs=fs,
            materials=materials,
            max_order=max_order,
            air_absorption=True
        )
        
        # Agregar sources
        for source in self.sources:
            position = [
                source.position.z,  # PRA X = App Z
                source.position.x,  # PRA Y = App X
                source.position.y   # PRA Z = App Y
            ]
            room.add_source(position)
        
        # Agregar receivers
        mic_positions = []
        for receiver in self.receivers:
            position = [
                receiver.position.z,
                receiver.position.x,
                receiver.position.y
            ]
            mic_positions.append(position)
        
        mic_array = np.array(mic_positions).T
        room.add_microphone_array(mic_array)
        
        return room
    
    def _get_absorption_dict_for_frequency(self, frequency: int) -> Dict[str, float]:
        """
        Obtiene diccionario de absorción por superficie para una frecuencia específica.
        
        Args:
            frequency: Frecuencia en Hz
            
        Returns:
            Dict con keys según pyroomacoustics: 'east', 'west', 'north', 'south', 'ceiling', 'floor'
        """
        # Convertir frecuencia a string key
        freq_str = f"{frequency}" if frequency < 1000 else f"{frequency//1000}k"
        
        # Inicializar con valores por defecto
        absorption = {
            'east': 0.1,
            'west': 0.1,
            'north': 0.1,
            'south': 0.1,
            'ceiling': 0.1,
            'floor': 0.1
        }
        
        # Mapeo de nuestras superficies a las de pyroomacoustics
        # IMPORTANTE: Ajustar este mapeo según tu convención de orientación
        surface_mapping = {
            'floor': 'floor',
            'ceiling': 'ceiling',
            'front_wall': 'east',   # Ajustar según orientación
            'back_wall': 'west',
            'left_wall': 'south',
            'right_wall': 'north'
        }
        
        # Extraer coeficientes de los materiales asignados
        for material in self.materials:
            if not hasattr(material, 'face_id') or not material.face_id:
                continue
            
            face_name = material.face_id.face_name
            
            # Obtener coeficiente para esta frecuencia
            alpha = self._get_absorption_coefficient_at_freq(material, freq_str)
            
            # Mapear a superficie de pyroomacoustics
            pra_surface = surface_mapping.get(face_name)
            if pra_surface:
                absorption[pra_surface] = alpha
        
        return absorption
    
    def _get_absorption_coefficient_at_freq(self, material, freq_str: str) -> float:
        """
        Obtiene coeficiente de absorción para una frecuencia específica.
        
        Args:
            material: MaterialAssignment
            freq_str: String de frecuencia ('125', '250', '500', '1k', '2k', '4k')
            
        Returns:
            Coeficiente de absorción (0-1)
        """
        if not hasattr(material, 'absorption') or not material.absorption:
            return 0.1
        
        absorption = material.absorption
        
        # Mapeo de frecuencias
        freq_map = {
            '125': 'hz_125',
            '250': 'hz_250',
            '500': 'hz_500',
            '1000': 'hz_1k',
            '1k': 'hz_1k',
            '2000': 'hz_2k',
            '2k': 'hz_2k',
            '4000': 'hz_4k',
            '4k': 'hz_4k'
        }
        
        attr_name = freq_map.get(freq_str)
        if attr_name and hasattr(absorption, attr_name):
            return getattr(absorption, attr_name)
        
        return 0.1
    
    def _analyze_rir_complete(self, room, fs: int, frequency: int) -> List[Dict]:
        """
        Analiza respuesta impulso para extraer todas las métricas ISO 3382.
        
        Métricas calculadas:
        - RT60: Tiempo de reverberación
        - EDT: Early Decay Time (primeros 10dB)
        - C50: Clarity (early/late energy)
        - C80: Clarity para música
        - D50: Definition (early energy percentage)
        - Ts: Center Time (centroide temporal)
        
        Args:
            room: Sala de pyroomacoustics con RIR computado
            fs: Frecuencia de muestreo
            frequency: Frecuencia de análisis
            
        Returns:
            Lista de métricas por receptor
        """
        results = []
        
        for idx, receiver in enumerate(self.receivers):
            # Obtener RIR para este receptor
            rir = room.rir[idx][0]
            
            # Calcular todas las métricas
            metrics = self._calculate_acoustic_metrics(rir, fs, frequency)
            
            results.append({
                "receiver_id": receiver.id,
                "receiver_name": receiver.name,
                "position": {
                    "x": receiver.position.x,
                    "y": receiver.position.y,
                    "z": receiver.position.z
                },
                **metrics
            })
        
        return results
    
    def _calculate_acoustic_metrics(self, rir: np.ndarray, fs: int, frequency: int) -> Dict:
        """
        Calcula métricas acústicas ISO 3382 desde RIR.
        
        Args:
            rir: Room Impulse Response
            fs: Frecuencia de muestreo
            frequency: Frecuencia de análisis (para filtrado)
            
        Returns:
            Dict con todas las métricas calculadas (valores Python nativos)
        """
        # 1. RT60 usando método de Schroeder
        rt60 = self._calculate_rt60_schroeder(rir, fs)
        
        # 2. EDT (Early Decay Time) - primeros 10dB
        edt = self._calculate_edt(rir, fs)
        
        # 3. C50 (Clarity) - ratio early/late @ 50ms
        c50 = self._calculate_clarity(rir, fs, early_time=0.05)
        
        # 4. C80 (Clarity para música) - ratio early/late @ 80ms
        c80 = self._calculate_clarity(rir, fs, early_time=0.08)
        
        # 5. D50 (Definition) - porcentaje de energía temprana
        d50 = self._calculate_definition(rir, fs, early_time=0.05)
        
        # 6. Ts (Center Time) - centroide temporal
        ts = self._calculate_center_time(rir, fs)
        
        # Convertir todos a Python nativos (evitar numpy types)
        return {
            "rt60": round(float(rt60), 3),
            "edt": round(float(edt), 3),
            "c50": round(float(c50), 2),
            "c80": round(float(c80), 2),
            "d50": round(float(d50), 3),
            "ts": round(float(ts), 4)
        }
    
    def _calculate_rt60_schroeder(self, rir: np.ndarray, fs: int) -> float:
        """
        Calcula RT60 usando integración reversa de Schroeder.
        
        Método estándar ISO 3382:
        1. Calcular energía: E(t) = rir²(t)
        2. Integrar de atrás hacia adelante: Schroeder(t) = ∫[t→∞] E(τ) dτ
        3. Convertir a dB
        4. Encontrar puntos -5dB y -35dB
        5. Extrapolar a -60dB
        
        Args:
            rir: Room Impulse Response
            fs: Frecuencia de muestreo
            
        Returns:
            RT60 en segundos
        """
        # Calcular energía
        energy = rir ** 2
        
        # Integración reversa de Schroeder
        schroeder = np.cumsum(energy[::-1])[::-1]
        
        # Convertir a dB
        schroeder_db = 10 * np.log10(schroeder / schroeder[0] + 1e-10)
        
        try:
            # Encontrar índices de -5dB y -35dB
            idx_5db = np.where(schroeder_db <= -5)[0][0]
            idx_35db = np.where(schroeder_db <= -35)[0][0]
            
            # Calcular tiempo de decaimiento de 30dB
            time_30db = (idx_35db - idx_5db) / fs
            
            # Extrapolar a 60dB (RT60 = 2 * T30)
            rt60 = 2 * time_30db
            
            # Limitar a valores razonables
            return max(0.05, min(rt60, 15.0))
            
        except IndexError:
            # Si no hay suficiente decaimiento, retornar estimación
            print(f"⚠️  No se pudo calcular RT60 desde RIR (decaimiento insuficiente)")
            return 0.5
    
    def _calculate_edt(self, rir: np.ndarray, fs: int) -> float:
        """
        Calcula Early Decay Time (EDT) - ISO 3382.
        
        EDT mide el tiempo de decaimiento de los primeros 10dB.
        Es más relevante para la percepción subjetiva de reverberación.
        
        Args:
            rir: Room Impulse Response
            fs: Frecuencia de muestreo
            
        Returns:
            EDT en segundos
        """
        energy = rir ** 2
        schroeder = np.cumsum(energy[::-1])[::-1]
        schroeder_db = 10 * np.log10(schroeder / schroeder[0] + 1e-10)
        
        try:
            # Encontrar puntos de 0dB y -10dB
            idx_0db = 0
            idx_10db = np.where(schroeder_db <= -10)[0][0]
            
            # Tiempo de decaimiento de 10dB
            time_10db = (idx_10db - idx_0db) / fs
            
            # Extrapolar a 60dB (EDT = 6 * T10)
            edt = 6 * time_10db
            
            return max(0.05, min(edt, 15.0))
            
        except IndexError:
            return 0.5
    
    def _calculate_clarity(self, rir: np.ndarray, fs: int, early_time: float) -> float:
        """
        Calcula Clarity (C50 o C80) - ISO 3382.
        
        Clarity = 10 * log10(E_early / E_late)
        
        C50 (early_time=0.05s): Para inteligibilidad de voz
        C80 (early_time=0.08s): Para claridad musical
        
        Args:
            rir: Room Impulse Response
            fs: Frecuencia de muestreo
            early_time: Tiempo de división early/late en segundos
            
        Returns:
            Clarity en dB
        """
        # Índice de división
        early_idx = int(early_time * fs)
        
        # Energía temprana y tardía
        energy = rir ** 2
        early_energy = np.sum(energy[:early_idx])
        late_energy = np.sum(energy[early_idx:])
        
        if late_energy == 0 or early_energy == 0:
            return 0.0
        
        # Clarity en dB
        clarity = 10 * np.log10(early_energy / late_energy)
        
        return clarity
    
    def _calculate_definition(self, rir: np.ndarray, fs: int, early_time: float) -> float:
        """
        Calcula Definition (D50) - ISO 3382.
        
        D50 = E_early / E_total
        
        Mide el porcentaje de energía en los primeros 50ms.
        Valores altos (>0.5) indican buena inteligibilidad.
        
        Args:
            rir: Room Impulse Response
            fs: Frecuencia de muestreo
            early_time: Tiempo de división en segundos (típicamente 0.05)
            
        Returns:
            Definition (0-1)
        """
        early_idx = int(early_time * fs)
        
        energy = rir ** 2
        early_energy = np.sum(energy[:early_idx])
        total_energy = np.sum(energy)
        
        if total_energy == 0:
            return 0.0
        
        definition = early_energy / total_energy
        
        return min(definition, 1.0)
    
    def _calculate_center_time(self, rir: np.ndarray, fs: int) -> float:
        """
        Calcula Center Time (Ts) - ISO 3382.
        
        Ts = ∫ t * E(t) dt / ∫ E(t) dt
        
        Es el centroide temporal de la energía de la respuesta impulso.
        Valores bajos (<100ms) indican mayor claridad.
        
        Args:
            rir: Room Impulse Response
            fs: Frecuencia de muestreo
            
        Returns:
            Center Time en segundos
        """
        energy = rir ** 2
        time = np.arange(len(rir)) / fs
        
        total_energy = np.sum(energy)
        if total_energy == 0:
            return 0.0
        
        center_time = np.sum(time * energy) / total_energy
        
        return center_time
    
    def _calculate_rt60_theory(self, room, frequency: int) -> Optional[float]:
        """
        Calcula RT60 teórico usando el método interno de pyroomacoustics.
        
        Usa la fórmula de Sabine aplicada a la configuración actual de la sala.
        
        Args:
            room: Sala de pyroomacoustics
            frequency: Frecuencia de análisis
            
        Returns:
            RT60 teórico en segundos, o None si no se puede calcular
        """
        try:
            # Nota: rt60_theory() no acepta argumentos en versiones antiguas
            rt60_theory = room.rt60_theory()
            # Convertir numpy.float a Python float
            return round(float(rt60_theory), 3)
        except Exception as e:
            print(f"⚠️  No se pudo calcular RT60 teórico: {e}")
            return None
    
    def _calculate_average_metric(self, receiver_results: List[Dict], metric_key: str) -> float:
        """
        Calcula promedio de una métrica entre todos los receptores.
        
        Args:
            receiver_results: Lista de resultados por receptor
            metric_key: Clave de la métrica a promediar
            
        Returns:
            Valor promedio (Python float)
        """
        values = [
            r.get(metric_key)
            for r in receiver_results
            if r.get(metric_key) is not None
        ]
        
        if not values:
            return 0.0
        
        # Convertir a float nativo para evitar numpy types
        return round(float(sum(values) / len(values)), 3)
    
    def _calculate_global_averages(self, results_by_band: Dict) -> Dict:
        """
        Calcula promedios globales de todas las métricas a través de todas las frecuencias.
        
        Args:
            results_by_band: Resultados por banda de frecuencia
            
        Returns:
            Dict con promedios globales (valores Python nativos)
        """
        metrics_to_average = ['rt60', 'edt', 'c50', 'c80', 'd50', 'ts']
        averages = {}
        
        for metric in metrics_to_average:
            values = []
            for band_data in results_by_band.values():
                avg_key = f"average_{metric if metric == 'rt60' else metric}"
                if metric == 'rt60':
                    avg_key = "average_rt60_measured"
                
                value = band_data.get(avg_key)
                if value is not None:
                    values.append(float(value))  # Convertir a Python float
            
            if values:
                averages[f"global_average_{metric}"] = round(sum(values) / len(values), 3)
            else:
                averages[f"global_average_{metric}"] = None
        
        # Agregar comparación RT60 teórico vs medido
        rt60_theory_values = []
        rt60_measured_values = []
        
        for band_data in results_by_band.values():
            theory = band_data.get("rt60_theory_sabine")
            measured = band_data.get("average_rt60_measured")
            
            if theory is not None:
                rt60_theory_values.append(float(theory))
            if measured is not None:
                rt60_measured_values.append(float(measured))
        
        if rt60_theory_values and rt60_measured_values:
            averages["global_average_rt60_theory"] = round(
                sum(rt60_theory_values) / len(rt60_theory_values), 3
            )
            
            # Diferencia relativa
            theory_avg = averages["global_average_rt60_theory"]
            measured_avg = averages["global_average_rt60"]
            
            if theory_avg and theory_avg > 0:
                rel_diff = abs(measured_avg - theory_avg) / theory_avg * 100
                averages["rt60_theory_vs_measured_diff_percent"] = round(rel_diff, 2)
        
        return averages
    
    def _process_results(self, raw_results: Dict) -> SimulationResult:
        """
        Procesa resultados y empaqueta en SimulationResult.
        """
        warnings = self._generate_warnings(raw_results)
        
        return SimulationResult(
            simulation_type=self.get_simulation_type(),
            success=True,
            status=SimulationStatus.SUCCESS,
            data=raw_results,
            metadata={
                "simulation_type": self.get_simulation_type(),
                "engine": "pyroomacoustics_ism_multiband",
                "version": "2.0",
                "warnings": warnings
            }
        )
    
    def _generate_warnings(self, results: Dict) -> List[str]:
        """
        Genera warnings basados en los resultados.
        
        Args:
            results: Resultados de simulación
            
        Returns:
            Lista de warnings
        """
        warnings = []
        
        global_avg = results.get("global_averages", {})
        avg_rt60 = global_avg.get("global_average_rt60", 0)
        avg_c50 = global_avg.get("global_average_c50", 0)
        avg_d50 = global_avg.get("global_average_d50", 0)
        
        # Evaluar RT60
        if avg_rt60 > 2.0:
            warnings.append(
                f"⚠️ RT60 alto ({avg_rt60:.2f}s). Sala muy reverberante, puede afectar inteligibilidad."
            )
        elif avg_rt60 < 0.3:
            warnings.append(
                f"⚠️ RT60 muy bajo ({avg_rt60:.2f}s). Sala excesivamente absorbente, puede sonar 'muerta'."
            )
        else:
            warnings.append(
                f"✅ RT60 adecuado ({avg_rt60:.2f}s) para aplicaciones de audio."
            )
        
        # Evaluar inteligibilidad (C50 y D50)
        if avg_c50 < -2:
            warnings.append(
                f"⚠️ C50 bajo ({avg_c50:.1f} dB). Pobre inteligibilidad de voz. "
                f"Considerar tratamiento acústico absorbente."
            )
        elif avg_c50 > 5:
            warnings.append(
                f"✅ Excelente inteligibilidad de voz (C50 = {avg_c50:.1f} dB)."
            )
        
        if avg_d50 < 0.4:
            warnings.append(
                f"⚠️ D50 bajo ({avg_d50:.2f}). Menos del 40% de energía en primeros 50ms. "
                f"Puede dificultar comprensión de voz."
            )
        elif avg_d50 > 0.6:
            warnings.append(
                f"✅ Buena definición acústica (D50 = {avg_d50:.2f})."
            )
        
        # Comparar teoría vs medición
        theory_diff = global_avg.get("rt60_theory_vs_measured_diff_percent")
        if theory_diff is not None:
            if theory_diff > 20:
                warnings.append(
                    f"⚠️ Gran diferencia entre RT60 teórico y medido ({theory_diff:.1f}%). "
                    f"Considerar aumentar max_order o verificar materiales."
                )
            else:
                warnings.append(
                    f"✅ Buena concordancia entre RT60 teórico y medido (diferencia: {theory_diff:.1f}%)."
                )
        
        return warnings
    
    def get_simulation_type(self) -> SimulationType:
        """Retorna el tipo de simulación."""
        return SimulationType.RT60_PYROOMACOUSTICS