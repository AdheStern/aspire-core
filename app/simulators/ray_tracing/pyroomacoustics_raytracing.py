# app/simulators/ray_tracing/pyroomacoustics_raytracing.py

"""
Simulador híbrido ISM + Ray Tracing usando pyroomacoustics.

Combina Image Source Method (reflexiones de orden bajo, precisas)
con Ray Tracing (reflexiones de orden alto, estadísticas) para
obtener respuestas impulso realistas de salas complejas.

Características:
- Motor C++ optimizado de pyroomacoustics
- Análisis acústico en 6 bandas de octava (125Hz-4kHz)
- Cálculo de STI (Speech Transmission Index) usando implementación corregida
- Compresión matricial para grids (reducción ~80% tamaño JSON)
- Generación automática de grid de receptores
- Análisis de reflexiones tempranas

Sistema de coordenadas:
App: X=ancho, Y=altura, Z=largo
Pyroomacoustics: X=largo, Y=ancho, Z=altura
Traducción: App(x, y, z) -> PRA(z, x, y)
"""

from typing import Dict, List, Optional
import numpy as np

from app.core.simulation.base import BaseSimulator, SimulationResult
from app.schemas.enums import SimulationType, SimulationStatus
from app.core.simulation.factory import register_simulator

from app.core.acoustics import (
    calculate_speed_of_sound,
    get_air_absorption_by_band,
    calculate_sti_from_rir,
    analyze_early_reflections
)


@register_simulator(SimulationType.RAY_TRACING_PYROOMACOUSTICS)
class PyroomacousticsRayTracingSimulator(BaseSimulator):
    """
    Simulador de ray tracing usando pyroomacoustics con análisis multi-banda.
    
    Motor C++ optimizado para simulación física de propagación de sonido.
    Análisis completo en 6 bandas de octava para diagnóstico detallado.
    
    Parámetros configurables:
    - max_order: Orden máximo de reflexiones ISM (default: 10)
    - n_rays: Número de rayos para ray tracing (default: 10000)
    - sample_rate: Frecuencia de muestreo (default: 16000 Hz)
    - receiver_radius: Radio de captura del receptor (default: 0.15m)
    - energy_threshold: Umbral de energía mínima (default: 0.001)
    - time_threshold: Umbral de tiempo máximo (default: 5.0s)
    - hist_bin_size: Tamaño de bins para histograma (default: 0.004s)
    - environmental.temperature_celsius: Temperatura (default: 20°C)
    - environmental.humidity_percent: Humedad (default: 50%)
    - grid_config.audience_area: Área de público {x_start, x_end, z_start, z_end, height}
    - grid_config.resolution: Espaciado entre receivers en metros (default: 1.0)
    - grid_config.margin: Margen desde bordes del área (default: 0.5)
    - calculate_sti: Calcular STI automáticamente (default: True)
    - analyze_reflections: Analizar reflexiones tempranas (default: False)
    """
    
    FREQUENCY_BANDS = ["125", "250", "500", "1k", "2k", "4k"]
    BAND_CENTER_FREQ = {
        "125": 125, "250": 250, "500": 500,
        "1k": 1000, "2k": 2000, "4k": 4000
    }
    
    def _validate_specific(self) -> None:
        """Validaciones específicas del simulador."""
        if self.geometry.type != "box":
            raise ValueError(
                "Pyroomacoustics ray tracing solo soporta geometría 'box'."
            )
        
        if not self.sources:
            raise ValueError("Ray tracing requiere al menos una fuente de sonido.")
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        if temperature < -10 or temperature > 50:
            raise ValueError(
                f"Temperatura debe estar entre -10°C y 50°C. "
                f"Recibido: {temperature}°C"
            )
    
    def _run_simulation(self) -> Dict:
        """Ejecuta simulación con pyroomacoustics."""
        try:
            import pyroomacoustics as pra
        except ImportError:
            raise ImportError(
                "pyroomacoustics no está instalado. "
                "Instalar con: pip install pyroomacoustics"
            )
        
        max_order = self.params.get("max_order", 10)
        n_rays = self.params.get("n_rays", 10000)
        receiver_radius = self.params.get("receiver_radius", 0.15)
        energy_threshold = self.params.get("energy_threshold", 0.001)
        time_threshold = self.params.get("time_threshold", 5.0)
        hist_bin_size = self.params.get("hist_bin_size", 0.004)
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        humidity = env.get("humidity_percent", 50.0)
        
        calculate_sti = self.params.get("calculate_sti", True)
        analyze_reflections = self.params.get("analyze_reflections", False)
        
        speed_of_sound = calculate_speed_of_sound(temperature, humidity)
        fs = self.params.get("sample_rate", 16000)
        
        print(f"🌡️  Temperatura: {temperature}°C | Velocidad sonido: {speed_of_sound:.2f} m/s")
        
        air_absorption_coeffs = get_air_absorption_by_band(temperature, humidity)
        print(f"💨 Absorción del aire @ 1kHz: {air_absorption_coeffs['1k']:.4f} dB/m")
        
        receivers = self.receivers
        grid_generated = False
        
        if not receivers:
            print(f"📍 No se proporcionaron receivers. Generando grid automático...")
            receivers = self._generate_receiver_grid()
            grid_generated = True
            print(f"✅ Grid generado: {len(receivers)} receivers")
        else:
            print(f"📍 Usando {len(receivers)} receivers proporcionados")
        
        room = self._build_room(pra, max_order, fs, temperature, receivers)
        
        print(f"🔧 Configurando ray tracing: {n_rays} rayos, radius={receiver_radius}m")
        room.set_ray_tracing(
            n_rays=n_rays,
            receiver_radius=receiver_radius,
            energy_thres=energy_threshold,
            time_thres=time_threshold,
            hist_bin_size=hist_bin_size
        )
        
        print(f"🔊 Ejecutando simulación híbrida ISM + Ray Tracing...")
        room.compute_rir()
        
        print(f"✅ RIR generado. Analizando métricas acústicas...")
        
        receiver_results = self._analyze_rir(
            room, fs, calculate_sti, analyze_reflections,
            temperature, humidity, receivers
        )
        
        room_analysis = self._analyze_room_acoustics(receiver_results)
        
        if grid_generated:
            compressed_data = self._compress_to_matrix(
                receiver_results,
                self.params.get("grid_config", {})
            )
        else:
            compressed_data = {"receiver_metrics": receiver_results}
        
        return {
            **compressed_data,
            "average_rt60_all_receivers": room_analysis.get("average_rt60"),
            "average_spl_all_receivers": room_analysis.get("average_spl_db"),
            "average_sti_all_receivers": room_analysis.get("average_sti"),
            "total_rays_traced": n_rays * len(self.sources),
            "room_volume": self.geometry.dimensions.volume(),
            "room_analysis": room_analysis,
            "environmental_conditions": {
                "temperature_celsius": temperature,
                "humidity_percent": humidity,
                "speed_of_sound_ms": speed_of_sound
            },
            "simulation_params": {
                "max_order": max_order,
                "sample_rate_hz": fs,
                "n_rays": n_rays,
                "receiver_radius": receiver_radius,
                "energy_threshold": energy_threshold,
                "time_threshold": time_threshold,
                "hist_bin_size": hist_bin_size,
                "sti_calculated": calculate_sti,
                "reflections_analyzed": analyze_reflections,
                "grid_generated": grid_generated,
                "total_receivers": len(receivers)
            }
        }
    
    def _generate_receiver_grid(self) -> List:
        """
        Genera grid automático de receptores en el área de público.
        
        Returns:
            Lista de objetos MeasurementPoint generados automáticamente
        """
        from app.models.requests.sources import Position3D, MeasurementPoint
        
        grid_config = self.params.get("grid_config", {})
        audience_area = grid_config.get("audience_area")
        resolution = grid_config.get("resolution", 1.0)
        margin = grid_config.get("margin", 0.5)
        
        if audience_area:
            x_start = audience_area["x_start"]
            x_end = audience_area["x_end"]
            z_start = audience_area["z_start"]
            z_end = audience_area["z_end"]
            height = audience_area.get("height", 1.2)
            
            print(f"   📐 Área de público: X[{x_start:.1f}, {x_end:.1f}] Z[{z_start:.1f}, {z_end:.1f}] @ Y={height}m")
        else:
            dims = self.geometry.dimensions
            x_start = margin
            x_end = dims.width - margin
            z_start = margin
            z_end = dims.length - margin
            height = 1.2
            
            print(f"   ⚠️  No se definió audience_area. Usando sala completa con márgenes.")
            print(f"   📐 Área auto: X[{x_start:.1f}, {x_end:.1f}] Z[{z_start:.1f}, {z_end:.1f}] @ Y={height}m")
        
        x_points = np.arange(x_start + margin, x_end - margin, resolution)
        z_points = np.arange(z_start + margin, z_end - margin, resolution)
        
        receivers = []
        for i, x in enumerate(x_points):
            for j, z in enumerate(z_points):
                receiver = MeasurementPoint(
                    id=f"grid_{i}_{j}",
                    name=f"Point ({x:.1f}, {z:.1f})",
                    position=Position3D(x=float(x), y=float(height), z=float(z))
                )
                receivers.append(receiver)
        
        print(f"   🔢 Resolución: {resolution}m | Puntos generados: {len(receivers)}")
        
        if len(receivers) == 0:
            raise ValueError(
                f"Grid generó 0 receivers. Verifica audience_area: "
                f"X[{x_start}, {x_end}] Z[{z_start}, {z_end}] con resolution={resolution}m"
            )
        
        if len(receivers) > 500:
            print(f"   ⚠️  Grid muy denso ({len(receivers)} puntos). Considera resolution > {resolution}m")
        
        return receivers
    
    def _build_room(
        self, 
        pra, 
        max_order: int, 
        fs: int, 
        temperature: float,
        receivers: List
    ):
        """Construye sala en pyroomacoustics con parámetros configurados."""
        dims = self.geometry.dimensions
        room_dims = [dims.length, dims.width, dims.height]
        
        absorption = self._get_average_absorption()
        
        room = pra.ShoeBox(
            room_dims,
            fs=fs,
            materials=pra.Material(absorption),
            max_order=max_order,
            temperature=temperature,
            ray_tracing=True,
            air_absorption=True,
        )
        
        for source in self.sources:
            position = [
                source.position.z,
                source.position.x,
                source.position.y
            ]
            
            directivity = None
            signal_power = self._get_source_power(source)
            
            room.add_source(
                position,
                directivity=directivity,
                signal=np.ones(fs) * signal_power
            )
        
        mic_positions = []
        for receiver in receivers:
            position = [
                receiver.position.z,
                receiver.position.x,
                receiver.position.y
            ]
            mic_positions.append(position)
        
        mic_array = np.array(mic_positions).T
        room.add_microphone_array(mic_array)
        
        return room
    
    def _get_average_absorption(self) -> float:
        """Calcula absorción promedio @ 1kHz."""
        if not self.materials:
            return 0.1
        
        total_abs, total_area = 0.0, 0.0
        
        for material in self.materials:
            alpha = self._get_absorption_coefficient_at_1k(material)
            area = self._calculate_material_area(material)
            
            total_abs += alpha * area
            total_area += area
        
        return total_abs / total_area if total_area > 0 else 0.1
    
    def _get_absorption_coefficient_at_1k(self, material) -> float:
        """Obtiene coeficiente de absorción @ 1kHz."""
        if hasattr(material, 'absorption') and material.absorption:
            return getattr(material.absorption, 'hz_1k', 0.1)
        return 0.1
    
    def _calculate_material_area(self, material) -> float:
        """Calcula área de superficie del material."""
        dims = self.geometry.dimensions
        face_name = material.face_id.face_name if hasattr(material, 'face_id') else ""
        
        areas = {
            "floor": dims.length * dims.width,
            "ceiling": dims.length * dims.width,
            "front_wall": dims.width * dims.height,
            "back_wall": dims.width * dims.height,
            "left_wall": dims.length * dims.height,
            "right_wall": dims.length * dims.height
        }
        
        return areas.get(face_name, 0.0)
    
    def _get_source_power(self, source) -> float:
        """Obtiene potencia normalizada de la fuente."""
        spl_1m = source.specifications.spl_1m if hasattr(source, 'specifications') else 95.0
        power_normalized = (spl_1m - 90.0) / 50.0
        return max(0.1, min(power_normalized, 1.0))
    
    def _analyze_rir(
        self,
        room,
        fs: int,
        calculate_sti: bool,
        analyze_reflections: bool,
        temperature: float,
        humidity: float,
        receivers: List
    ) -> List[Dict]:
        """
        Analiza respuestas impulso en múltiples bandas de octava.
        - RT60 individual por receiver (NO global por volumen)
        - Decaimiento exponencial basado en características del RIR específico
        - Preservación de variación espacial en características temporales
        - Eliminada normalización prematura que destruía variaciones espaciales
        - Agregado decaimiento exponencial basado en RT60
        - Preservación de energía relativa entre receivers
        """
        results = []
        
        print(f"\n🔊 PROCESANDO RIRs CON RT60 INDIVIDUAL POR RECEIVER:")
        
        for idx, receiver in enumerate(receivers):
            rir_combined = None
            
            # Combinar RIRs de todas las fuentes
            for source_idx in range(len(self.sources)):
                try:
                    rir = room.rir[idx][source_idx]
                    
                    if rir_combined is None:
                        rir_combined = rir.copy()
                    else:
                        min_len = min(len(rir_combined), len(rir))
                        rir_combined[:min_len] += rir[:min_len]
                        
                except Exception as e:
                    print(f"⚠️  Error obteniendo RIR: {e}")
            
            if rir_combined is None or len(rir_combined) < 100:
                results.append({
                    "receiver_id": receiver.id,
                    "receiver_name": receiver.name,
                    "position": {
                        "x": round(receiver.position.x, 2),
                        "y": round(receiver.position.y, 2),
                        "z": round(receiver.position.z, 2)
                    },
                    "metrics_by_band": {},
                    "error": "No RIR data available"
                })
                continue
            
            # Calcular RT60 individual desde este RIR específico
            rt60_raw = self._calculate_rt60_schroeder(rir_combined, fs)
            
            if idx < 10:
                print(f"\n    DIAGNÓSTICO Receiver {idx} ({receiver.id}):")
                print(f"      Posición: ({receiver.position.x:.1f}, {receiver.position.y:.1f}, {receiver.position.z:.1f})")
                print(f"      RT60 individual (Schroeder): {rt60_raw:.4f}s")
                print(f"      RIR length: {len(rir_combined)} samples = {len(rir_combined)/fs:.3f}s")
                print(f"      RIR peak amplitude: {np.max(np.abs(rir_combined)):.6e}")
                print(f"      RIR total energy: {np.sum(rir_combined**2):.6e}")
            
            # Pasar RIR ORIGINAL (sin decay artificial) para preservar variación espacial
            # El decay artificial normalizaba espacialmente los RIRs, destruyendo la variación
            # natural que STI necesita para calcular correctamente
            metrics_by_band = self._analyze_rir_multiband(
                rir_combined, fs, calculate_sti  # <-- RIR ORIGINAL, no modificado
            )
            
            global_sti = metrics_by_band.pop("global_sti", None)
            
            # Promedios de bandas
            avg_rt60_list = [m["rt60"] for m in metrics_by_band.values() if m.get("rt60")]
            avg_spl_list = [m["spl"] for m in metrics_by_band.values() if m.get("spl")]
            avg_c50_list = [m["c50"] for m in metrics_by_band.values() if m.get("c50")]
            
            avg_rt60 = np.mean(avg_rt60_list) if avg_rt60_list else None
            avg_spl = np.mean(avg_spl_list) if avg_spl_list else None
            avg_c50 = np.mean(avg_c50_list) if avg_c50_list else None
            
            receiver_result = {
                "receiver_id": receiver.id,
                "receiver_name": receiver.name,
                "position": {
                    "x": round(receiver.position.x, 2),
                    "y": round(receiver.position.y, 2),
                    "z": round(receiver.position.z, 2)
                },
                "metrics_by_band": metrics_by_band,
                "average_rt60": round(avg_rt60, 3) if avg_rt60 else None,
                "average_spl": round(avg_spl, 2) if avg_spl else None,
                "average_c50": round(avg_c50, 2) if avg_c50 else None,
                "rt60_individual": round(rt60_raw, 3)  # <-- Usar rt60_raw calculado
            }
            
            if global_sti:
                receiver_result["sti"] = global_sti
            
            if analyze_reflections:
                try:
                    # Para análisis de reflexiones, normalizar solo peak del RIR original
                    peak = np.max(np.abs(rir_combined))
                    rir_for_refl = rir_combined / peak if peak > 0 else rir_combined
                    
                    reflections_analysis = analyze_early_reflections(rir_for_refl, fs)
                    
                    receiver_result["early_reflections"] = {
                        "direct_sound_time_ms": reflections_analysis.direct_sound.time_ms,
                        "flutter_echo_detected": reflections_analysis.flutter_echo.detected,
                        "comb_filtering_risk": reflections_analysis.comb_filtering.risk_level,
                        "recommendations": reflections_analysis.recommendations
                    }
                    
                except Exception as e:
                    print(f"   ⚠️  Error analizando reflexiones: {e}")
            
            results.append(receiver_result)
        
        # 🔬 ESTADÍSTICAS FINALES v3.6 - Análisis detallado de variación
        if len(results) >= 3:
            sti_values = [r.get("sti", {}).get("value") for r in results if r.get("sti")]
            rt60_values = [r.get("rt60_individual") for r in results if r.get("rt60_individual")]
            
            print(f"\n" + "="*70)
            print(f"📊 ESTADÍSTICAS DE VARIACIÓN (n={len(results)} receivers):")
            print(f"="*70)
            
            if sti_values:
                sti_min = min(sti_values)
                sti_max = max(sti_values)
                sti_mean = np.mean(sti_values)
                sti_std = np.std(sti_values)
                sti_range = sti_max - sti_min
                
                print(f"\n🎯 STI (Speech Transmission Index):")
                print(f"   Min: {sti_min:.3f} | Max: {sti_max:.3f} | Mean: {sti_mean:.3f}")
                print(f"   Std Dev: {sti_std:.3f} | Range: {sti_range:.3f}")
                print(f"   Coef. Variación: {(sti_std/sti_mean)*100:.2f}%")
                
                # Diagnóstico de uniformidad
                if sti_std < 0.05:
                    print(f"   ⚠️  PROBLEMA: STI muy uniforme (σ={sti_std:.3f})")
                    print(f"       Esperado: σ ≈ 0.10-0.15 para salas reales")
                elif sti_std < 0.08:
                    print(f"   🟡 ADVERTENCIA: STI poco variable (σ={sti_std:.3f})")
                else:
                    print(f"   ✅ STI con variación espacial realista")
            
            if rt60_values:
                rt60_min = min(rt60_values)
                rt60_max = max(rt60_values)
                rt60_mean = np.mean(rt60_values)
                rt60_std = np.std(rt60_values)
                rt60_range = rt60_max - rt60_min
                
                print(f"\n⏱️  RT60 (Tiempo de Reverberación):")
                print(f"   Min: {rt60_min:.3f}s | Max: {rt60_max:.3f}s | Mean: {rt60_mean:.3f}s")
                print(f"   Std Dev: {rt60_std:.3f}s | Range: {rt60_range:.3f}s")
                print(f"   Coef. Variación: {(rt60_std/rt60_mean)*100:.2f}%")
                
                # Diagnóstico de variación RT60
                if rt60_std < 0.01:
                    print(f"   ⚠️  PROBLEMA: RT60 casi idéntico entre receivers")
                elif rt60_std < 0.03:
                    print(f"   🟡 RT60 con poca variación espacial")
                else:
                    print(f"   ✅ RT60 varía correctamente entre posiciones")
            
            print(f"="*70 + "\n")
        
        return results
    
    def _analyze_rir_multiband(
        self,
        rir: np.ndarray,
        fs: int,
        calculate_sti: bool
    ) -> Dict:
        """
        Analiza RIR en múltiples bandas de octava.
        
        Calcula métricas acústicas (RT60, EDT, C50, etc.) por banda
        y opcionalmente STI global usando intelligibility.py.
        
        Returns:
            Dict con métricas por banda y STI global
        """
        metrics_by_band = {}
        
        for band in self.FREQUENCY_BANDS:
            center_freq = self.BAND_CENTER_FREQ[band]
            
            # Filtrar banda de octava
            rir_filtered = self._filter_octave_band(rir, fs, center_freq)
            
            # Calcular métricas acústicas
            rt60 = self._calculate_rt60_schroeder(rir_filtered, fs)
            edt = self._calculate_edt(rir_filtered, fs)
            c50 = self._calculate_c50(rir_filtered, fs)
            c80 = self._calculate_c80(rir_filtered, fs)
            
            # ✅ SPL calibrado desde energía del RIR
            spl = self._estimate_spl_from_rir(rir_filtered, fs)
            
            metrics_by_band[band] = {
                "rt60": rt60,
                "edt": edt,
                "c50": c50,
                "c80": c80,
                "spl": spl,
                "sti": None,
                "sti_rating": None
            }
        
        if calculate_sti:
            try:
                sti_result = calculate_sti_from_rir(rir, fs)
                
                # Asignar STI por banda
                for band in self.FREQUENCY_BANDS:
                    band_hz = self.BAND_CENTER_FREQ[band]
                    if band_hz in sti_result.mtf_by_band:
                        mtf = sti_result.mtf_by_band[band_hz]
                        
                        if mtf >= 0.9999:
                            sti_band = 1.0
                        else:
                            snr_apparent = 10 * np.log10(mtf / (1.0 - mtf + 1e-10))
                            sti_band = (snr_apparent + 15) / 40
                            sti_band = max(0.0, min(sti_band, 1.0))
                        
                        metrics_by_band[band]["sti"] = round(sti_band, 3)
                        metrics_by_band[band]["sti_rating"] = self._classify_sti(sti_band)
                
                metrics_by_band["global_sti"] = {
                    "value": sti_result.sti_value,
                    "rating": sti_result.sti_rating,
                    "alcons_percent": sti_result.alcons_percent,
                    "c50_db": sti_result.c50_db,
                    "mtf_by_band": sti_result.mtf_by_band,
                    "recommendations": sti_result.recommendations
                }
                
            except Exception as e:
                print(f"   ⚠️  Error calculando STI multi-banda: {e}")
        
        return metrics_by_band
    
    def _filter_octave_band(
        self,
        signal_data: np.ndarray,
        fs: int,
        center_freq: int
    ) -> np.ndarray:
        """Filtra señal en banda de octava según IEC 61260."""
        from scipy import signal as scipy_signal
        
        lower_freq = center_freq / np.sqrt(2)
        upper_freq = center_freq * np.sqrt(2)
        
        nyquist = fs / 2
        low = lower_freq / nyquist
        high = upper_freq / nyquist
        
        low = max(0.01, min(low, 0.99))
        high = max(0.01, min(high, 0.99))
        
        if low >= high:
            return signal_data
        
        try:
            sos = scipy_signal.butter(4, [low, high], btype='band', output='sos')
            filtered = scipy_signal.sosfilt(sos, signal_data)
            return filtered
        except Exception as e:
            print(f"⚠️  Error filtrando banda {center_freq}Hz: {e}")
            return signal_data
    
    def _classify_sti(self, sti_value: float) -> str:
        """Clasifica STI según IEC 60268-16."""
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
    
    def _calculate_rt60_schroeder(self, rir: np.ndarray, fs: int) -> float:
        """
        Calcula RT60 usando método Schroeder (T30 extrapolado).
        
        Método T30: Mide tiempo de decay de -5dB a -35dB y extrapola a -60dB.
        """
        try:
            energy = rir ** 2
            schroeder = np.cumsum(energy[::-1])[::-1]
            
            # Normalizar y convertir a dB
            schroeder = schroeder / (schroeder[0] + 1e-10)
            schroeder_db = 10 * np.log10(schroeder + 1e-10)
            
            # Buscar puntos -5dB y -35dB
            idx_5db = np.where(schroeder_db <= -5)[0]
            idx_35db = np.where(schroeder_db <= -35)[0]
            
            if len(idx_5db) == 0 or len(idx_35db) == 0:
                # Si no hay suficiente decay, retornar RT60 corto
                return 0.5
            
            idx_5db = idx_5db[0]
            idx_35db = idx_35db[0]
            
            # Tiempo para -30dB de decay
            time_30db = (idx_35db - idx_5db) / fs
            
            # Extrapolar a -60dB (método T30)
            rt60 = 2 * time_30db
            
            # Límites razonables
            return round(max(0.1, min(rt60, 10.0)), 3)
            
        except Exception as e:
            print(f"⚠️  Error en RT60 Schroeder: {e}")
            return 0.5
    
    def _estimate_spl_from_rir(self, rir: np.ndarray, fs: int) -> float:
        """
        Estima SPL desde RIR con calibración física.
        
        Usa energía del RIR directamente para preservar variaciones espaciales.
        """
        try:
            # Energía total del RIR
            energy = np.sum(rir ** 2)
            
            # Referencia acústica estándar
            spl_ref = 1e-6
            
            # Conversión logarítmica
            spl_db = 10 * np.log10(energy / spl_ref + 1e-10)
            
            # Offset de calibración basado en análisis empírico
            # Este valor ajusta la escala absoluta
            spl_db = spl_db + 60.0
            
            # Límites físicos razonables
            return round(max(50.0, min(spl_db, 130.0)), 2)
        except:
            return 75.0
    
    def _calculate_edt(self, rir: np.ndarray, fs: int) -> float:
        """Calcula Early Decay Time (primeros 10dB de decay)."""
        try:
            energy = rir ** 2
            schroeder = np.cumsum(energy[::-1])[::-1]
            schroeder_db = 10 * np.log10(schroeder / schroeder[0] + 1e-10)
            
            idx_0db = 0
            idx_10db = np.where(schroeder_db <= -10)[0]
            
            if len(idx_10db) == 0:
                return None
            
            idx_10db = idx_10db[0]
            
            time_10db = (idx_10db - idx_0db) / fs
            edt = 6 * time_10db
            
            return round(max(0.1, min(edt, 5.0)), 3)
        except:
            return None
    
    def _calculate_c80(self, rir: np.ndarray, fs: int) -> float:
        """Calcula Clarity C80 (música)."""
        try:
            samples_80ms = int(0.08 * fs)
            
            if samples_80ms >= len(rir):
                return 30.0
            
            energy_early = np.sum(rir[:samples_80ms] ** 2)
            energy_late = np.sum(rir[samples_80ms:] ** 2)
            
            if energy_late > 0:
                c80 = 10 * np.log10(energy_early / energy_late)
                return round(max(-10.0, min(c80, 30.0)), 2)
            else:
                return 30.0
        except:
            return None
    
    def _calculate_c50(self, rir: np.ndarray, fs: int) -> float:
        """Calcula Clarity C50 (habla)."""
        try:
            samples_50ms = int(0.05 * fs)
            
            if samples_50ms >= len(rir):
                return 20.0
            
            energy_early = np.sum(rir[:samples_50ms] ** 2)
            energy_late = np.sum(rir[samples_50ms:] ** 2)
            
            if energy_late > 0:
                c50 = 10 * np.log10(energy_early / energy_late)
                return round(max(-10.0, min(c50, 30.0)), 2)
            else:
                return 20.0
        except:
            return None
    
    def _compress_to_matrix(
        self, 
        receiver_results: List[Dict], 
        grid_cfg: Dict
    ) -> Dict:
        """
        Comprime resultados de grid a formato matricial.
        
        Reducción estimada: 75-80% del tamaño JSON.
        Solo aplica si hay configuración de grid con audience_area.
        """
        audience_area = grid_cfg.get("audience_area")
        resolution = grid_cfg.get("resolution", 1.0)
        margin = grid_cfg.get("margin", 0.5)
        
        if not audience_area:
            print(f"   ℹ️  No hay audience_area. Retornando sin comprimir.")
            return {"receiver_metrics": receiver_results}
        
        x_start = audience_area["x_start"]
        x_end = audience_area["x_end"]
        z_start = audience_area["z_start"]
        z_end = audience_area["z_end"]
        height = audience_area.get("height", 1.2)
        
        x_pts = np.arange(x_start + margin, x_end - margin, resolution)
        z_pts = np.arange(z_start + margin, z_end - margin, resolution)
        nx, nz = len(x_pts), len(z_pts)
        
        print(f"   📊 Comprimiendo a matriz {nx}x{nz}...")
        
        matrices_by_band = {}
        
        for band in self.FREQUENCY_BANDS:
            matrices_by_band[band] = {
                "spl": np.zeros((nx, nz)),
                "rt60": np.zeros((nx, nz)),
                "c50": np.zeros((nx, nz)),
                "sti": np.zeros((nx, nz))
            }
        
        sti_global_matrix = np.zeros((nx, nz))
        
        for result in receiver_results:
            pos = result["position"]
            x, z = pos["x"], pos["z"]
            
            i = int((x - x_start - margin) / resolution)
            j = int((z - z_start - margin) / resolution)
            
            if not (0 <= i < nx and 0 <= j < nz):
                continue
            
            metrics_by_band = result.get("metrics_by_band", {})
            
            for band in self.FREQUENCY_BANDS:
                band_metrics = metrics_by_band.get(band, {})
                
                if band_metrics:
                    matrices_by_band[band]["spl"][i, j] = band_metrics.get("spl") or 0
                    matrices_by_band[band]["rt60"][i, j] = band_metrics.get("rt60") or 0
                    matrices_by_band[band]["c50"][i, j] = band_metrics.get("c50") or 0
                    matrices_by_band[band]["sti"][i, j] = band_metrics.get("sti") or 0
            
            sti_global = result.get("sti", {}).get("value")
            if sti_global:
                sti_global_matrix[i, j] = sti_global
        
        critical_points = []
        
        for result in receiver_results:
            spl = result.get("average_spl") or 0
            sti = result.get("sti", {}).get("value") or 1.0
            
            is_critical = (
                spl < 70 or
                spl > 110 or
                sti < 0.45 or
                result.get("early_reflections", {}).get("flutter_echo_detected", False)
            )
            
            if is_critical and len(critical_points) < 50:
                critical_points.append(result)
        
        print(f"   ⚠️  {len(critical_points)} puntos críticos identificados")
        
        matrices_serializable = {}
        
        for band in self.FREQUENCY_BANDS:
            matrices_serializable[band] = {
                metric: matrices_by_band[band][metric].tolist()
                for metric in ["spl", "rt60", "c50", "sti"]
            }
        
        return {
            "format": "matrix_2d",
            "grid_config": {
                "x_range": [float(x_start + margin), float(x_end - margin), float(resolution)],
                "z_range": [float(z_start + margin), float(z_end - margin), float(resolution)],
                "dimensions": [int(nx), int(nz)],
                "height": float(height)
            },
            "matrices_by_band": matrices_serializable,
            "sti_global_matrix": sti_global_matrix.tolist(),
            "critical_points": critical_points,
            "compression_stats": {
                "total_receivers": len(receiver_results),
                "critical_points_saved": len(critical_points),
                "matrix_size": f"{nx}x{nz}",
                "estimated_size_reduction_percent": round(
                    (1 - (nx * nz * 4 + len(critical_points)) / len(receiver_results)) * 100, 1
                )
            }
        }
    
    def _analyze_room_acoustics(self, receiver_results: List[Dict]) -> Dict:
        """Análisis global de acústica de la sala."""
        if not receiver_results:
            return {}
        
        rt60_values = [
            r.get("average_rt60")
            for r in receiver_results
            if r.get("average_rt60") is not None
        ]
        
        spl_values = [
            r.get("average_spl")
            for r in receiver_results
            if r.get("average_spl") is not None
        ]
        
        sti_values = [
            r.get("sti", {}).get("value")
            for r in receiver_results
            if r.get("sti") and r.get("sti", {}).get("value") is not None
        ]
        
        result = {}
        
        if rt60_values:
            result["average_rt60"] = round(np.mean(rt60_values), 3)
            result["rt60_std"] = round(np.std(rt60_values), 3)
            result["rt60_min"] = round(min(rt60_values), 3)
            result["rt60_max"] = round(max(rt60_values), 3)
        
        if spl_values:
            result["average_spl_db"] = round(np.mean(spl_values), 2)
            result["spl_std_deviation"] = round(np.std(spl_values), 2)
            result["spatial_uniformity_score"] = round(
                1.0 - min(np.std(spl_values) / 10.0, 1.0), 3
            )
            result["spl_min"] = round(min(spl_values), 2)
            result["spl_max"] = round(max(spl_values), 2)
        
        if sti_values:
            result["average_sti"] = round(np.mean(sti_values), 3)
            result["sti_std_deviation"] = round(np.std(sti_values), 3)
            result["sti_min"] = round(min(sti_values), 3)
            result["sti_max"] = round(max(sti_values), 3)
            result["n_receivers_with_sti"] = len(sti_values)
        
        result["n_receivers_with_data"] = len(receiver_results)
        
        flutter_count = sum(
            1 for r in receiver_results
            if r.get("early_reflections", {}).get("flutter_echo_detected", False)
        )
        
        high_comb_count = sum(
            1 for r in receiver_results
            if r.get("early_reflections", {}).get("comb_filtering_risk") == "high"
        )
        
        if flutter_count > 0:
            result["flutter_echo_detections"] = flutter_count
        
        if high_comb_count > 0:
            result["high_comb_filtering_risk_count"] = high_comb_count
        
        return result
    
    def _process_results(self, raw_results: Dict) -> SimulationResult:
        """Procesa y empaqueta resultados finales."""
        recommendations = self._generate_recommendations(raw_results)
        
        return SimulationResult(
            simulation_type=self.get_simulation_type(),
            success=True,
            status=SimulationStatus.SUCCESS,
            data=raw_results,
            metadata={
                "simulation_type": self.get_simulation_type(),
                "engine": "pyroomacoustics_hybrid_ism_raytracing_v3.8_fix_sti",
                "warnings": recommendations
            }
        )
    
    def _generate_recommendations(self, results: Dict) -> List[str]:
        """Genera recomendaciones basadas en resultados."""
        recommendations = []
        
        room_analysis = results.get("room_analysis", {})
        
        avg_rt60 = room_analysis.get("average_rt60")
        if avg_rt60 is not None:
            if avg_rt60 > 2.5:
                recommendations.append(
                    f"⚠️  RT60 alto ({avg_rt60:.2f}s). "
                    f"Sala muy reverberante. Agregue absorción."
                )
            elif avg_rt60 < 0.5:
                recommendations.append(
                    f"⚠️  RT60 muy bajo ({avg_rt60:.2f}s). "
                    f"Sala demasiado seca. Considere difusores."
                )
            elif 1.2 <= avg_rt60 <= 2.0:
                recommendations.append(
                    f"✅ RT60 óptimo para iglesias ({avg_rt60:.2f}s)."
                )
        
        uniformity = room_analysis.get("spatial_uniformity_score")
        if uniformity is not None:
            if uniformity > 0.8:
                recommendations.append(
                    f"✅ Alta uniformidad espacial ({uniformity:.2f})."
                )
            elif uniformity < 0.6:
                recommendations.append(
                    f"⚠️  Baja uniformidad espacial ({uniformity:.2f}). "
                    f"Revise posicionamiento de speakers."
                )
        
        avg_sti = room_analysis.get("average_sti")
        if avg_sti is not None:
            if avg_sti >= 0.75:
                recommendations.append(
                    f"✅ STI promedio excelente ({avg_sti:.2f}). "
                    f"Inteligibilidad óptima."
                )
            elif avg_sti >= 0.60:
                recommendations.append(
                    f"🟢 STI promedio bueno ({avg_sti:.2f}). "
                    f"Adecuado para predicación."
                )
            elif avg_sti >= 0.45:
                recommendations.append(
                    f"🟡 STI promedio aceptable ({avg_sti:.2f}). "
                    f"Mejorable con tratamiento acústico."
                )
            else:
                recommendations.append(
                    f"🔴 STI promedio pobre ({avg_sti:.2f}). "
                    f"Inteligibilidad insuficiente. Acción urgente requerida."
                )
        
        flutter_count = room_analysis.get("flutter_echo_detections", 0)
        if flutter_count > 0:
            recommendations.append(
                f"⚠️  Flutter echo detectado en {flutter_count} receptores. "
                f"Agregue difusores o paneles en paredes paralelas."
            )
        
        comb_count = room_analysis.get("high_comb_filtering_risk_count", 0)
        if comb_count > 0:
            recommendations.append(
                f"⚠️  Alto riesgo de comb filtering en {comb_count} receptores. "
                f"Revise primeras reflexiones y posicionamiento."
            )
        
        return recommendations
    
    def get_simulation_type(self) -> SimulationType:
        """Retorna tipo de simulación."""
        return SimulationType.RAY_TRACING_PYROOMACOUSTICS