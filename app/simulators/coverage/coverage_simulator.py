# app/simulators/coverage/coverage_simulator.py

"""
Simulador de cobertura SPL optimizado con compresión matricial.

- Serialización matricial (reduce JSON 90%)
- Detección de zonas muertas con clustering
- Recomendaciones específicas con ubicaciones
- Análisis de reflexiones básico
- Heatmap 2D listo para frontend

FÍSICA:
SPL_total = SPL_direct + directivity + air_absorption + reverb
- Directividad por frecuencia
- Multi-banda (125Hz-4kHz)
- Inverse square law
- Absorción atmosférica
"""

from typing import Dict, List, Tuple, Optional
import numpy as np
from dataclasses import dataclass
from collections import defaultdict

from app.core.simulation.base import BaseSimulator, SimulationResult
from app.schemas.enums import SimulationType, SimulationStatus
from app.core.simulation.factory import register_simulator

from app.core.acoustics.directivity import (
    DirectivityPattern,
    orientation_to_vector,
    calculate_directivity_attenuation_by_frequency
)
from app.core.acoustics import (
    calculate_spl_at_distance,
    calculate_speed_of_sound
)


@dataclass
class CoveragePoint:
    """Punto individual del grid de cobertura."""
    position: Tuple[float, float, float]
    level_name: str
    spl_by_band: Dict[str, float]
    is_covered: bool
    coverage_quality: float
    worst_band: str
    worst_margin_db: float
    grid_indices: Tuple[int, int]


@dataclass
class DeadZone:
    """Zona sin cobertura adecuada."""
    zone_id: str
    bbox: Dict[str, List[float]]
    center: Tuple[float, float, float]
    affected_points: int
    severity: str
    avg_spl_deficit_db: float
    recommendation: str


@dataclass
class AcousticIssue:
    """Problema acústico detectado."""
    issue_type: str
    surface_name: str
    affected_area: Dict[str, List[float]]
    severity: str
    description: str
    recommendation: str


@register_simulator(SimulationType.COVERAGE)
class CoverageSimulator(BaseSimulator):
    """
    Simulador de cobertura SPL con compresión matricial.
    
    Genera mapas de calor optimizados para visualización 2D/3D.
    Detecta zonas críticas y genera recomendaciones específicas.
    """
    
    def _validate_specific(self) -> None:
        """Validaciones específicas."""
        if not self.sources:
            raise ValueError("Coverage requiere al menos una fuente.")
        
        threshold = self.params.get("coverage_threshold_db", 85)
        if threshold < 60 or threshold > 110:
            raise ValueError(f"Threshold debe estar entre 60-110 dB. Recibido: {threshold}")
        
        grid_res = self.params.get("grid_resolution", 0.5)
        if grid_res < 0.1 or grid_res > 2.0:
            raise ValueError(f"Resolución debe estar entre 0.1-2.0 m. Recibido: {grid_res}")
    
    def _run_simulation(self) -> Dict:
        """Ejecuta simulación de cobertura completa."""
        threshold_db = self.params.get("coverage_threshold_db", 85)
        grid_resolution = self.params.get("grid_resolution", 0.5)
        frequency_bands = self.params.get("frequency_bands", ["125", "500", "1k", "4k"])
        height_levels = self._get_height_levels()
        
        env = self.params.get("environmental", {})
        temperature = env.get("temperature_celsius", 20.0)
        humidity = env.get("humidity_percent", 50.0)
        include_reverb = self.params.get("include_reverb_contribution", True)
        
        speed_of_sound = calculate_speed_of_sound(temperature, humidity)
        
        print(f"🎯 Coverage Simulator v2.0 (Optimizado)")
        print(f"   Temperatura: {temperature}°C | Humedad: {humidity}%")
        print(f"   Bandas: {frequency_bands}")
        print(f"   Threshold: {threshold_db} dB SPL")
        print(f"   Resolución: {grid_resolution} m")
        
        coverage_grid = self._generate_coverage_grid(
            grid_resolution,
            height_levels,
            frequency_bands,
            threshold_db,
            temperature,
            humidity,
            include_reverb
        )
        
        print(f"   📊 Comprimiendo datos a formato matricial...")
        compressed_data = self._compress_to_matrix_format(
            coverage_grid,
            grid_resolution,
            height_levels,
            frequency_bands
        )
        
        print(f"   🔍 Detectando zonas críticas...")
        dead_zones = self._detect_dead_zones(
            coverage_grid,
            threshold_db,
            grid_resolution
        )
        
        print(f"   🏗️  Analizando problemas acústicos...")
        acoustic_issues = self._analyze_acoustic_issues(
            coverage_grid,
            threshold_db
        )
        
        statistics = self._calculate_statistics(
            coverage_grid,
            frequency_bands,
            height_levels,
            threshold_db
        )
        
        recommendations = self._generate_recommendations(
            statistics,
            dead_zones,
            acoustic_issues
        )
        
        return {
            "coverage_data": compressed_data,
            "dead_zones": [self._serialize_dead_zone(z) for z in dead_zones],
            "acoustic_issues": [self._serialize_acoustic_issue(i) for i in acoustic_issues],
            "statistics": statistics,
            "recommendations": recommendations,
            "simulation_params": {
                "threshold_db": threshold_db,
                "grid_resolution": grid_resolution,
                "frequency_bands": frequency_bands,
                "height_levels": [l["name"] for l in height_levels],
                "temperature_celsius": temperature,
                "humidity_percent": humidity,
                "speed_of_sound_ms": speed_of_sound,
                "reverb_contribution_enabled": include_reverb
            }
        }
    
    def _get_height_levels(self) -> List[Dict]:
        """Define niveles de altura para la grilla."""
        custom_levels = self.params.get("height_levels", None)
        
        if custom_levels:
            return custom_levels
        
        dims = self.geometry.dimensions
        default_levels = [
            {"name": "seated", "height": 1.2, "description": "Audiencia sentada"},
            {"name": "standing", "height": 1.7, "description": "Audiencia de pie"}
        ]
        
        if dims.height > 5.0:
            default_levels.append({
                "name": "balcony",
                "height": min(dims.height * 0.7, dims.height - 1.0),
                "description": "Nivel de balcón"
            })
        
        return default_levels
    
    def _generate_coverage_grid(
        self,
        resolution: float,
        height_levels: List[Dict],
        frequency_bands: List[str],
        threshold_db: float,
        temperature: float,
        humidity: float,
        include_reverb: bool
    ) -> List[CoveragePoint]:
        """Genera grilla 3D completa con cálculos de cobertura."""
        dims = self.geometry.dimensions
        
        x_points = np.arange(0.5, dims.width, resolution)
        z_points = np.arange(0.5, dims.length, resolution)
        
        coverage_points = []
        total_points = len(x_points) * len(z_points) * len(height_levels)
        current_point = 0
        
        for level in height_levels:
            y = level["height"]
            level_name = level["name"]
            
            for i, x in enumerate(x_points):
                for j, z in enumerate(z_points):
                    current_point += 1
                    
                    if current_point % 100 == 0:
                        progress = (current_point / total_points) * 100
                        print(f"   Calculando: {progress:.1f}%")
                    
                    point_position = (x, y, z)
                    
                    coverage_point = self._calculate_coverage_at_point(
                        point_position,
                        level_name,
                        frequency_bands,
                        threshold_db,
                        temperature,
                        humidity,
                        include_reverb,
                        grid_indices=(i, j)
                    )
                    
                    coverage_points.append(coverage_point)
        
        print(f"   ✅ Grilla: {len(coverage_points)} puntos calculados")
        return coverage_points
    
    def _calculate_coverage_at_point(
        self,
        position: Tuple[float, float, float],
        level_name: str,
        frequency_bands: List[str],
        threshold_db: float,
        temperature: float,
        humidity: float,
        include_reverb: bool,
        grid_indices: Tuple[int, int]
    ) -> CoveragePoint:
        """Calcula cobertura en un punto específico."""
        point_array = np.array(position)
        spl_by_band = {}
        
        for freq in frequency_bands:
            freq_hz = self._band_to_hz(freq)
            spl_contributions = []
            
            for source in self.sources:
                spl_from_source = self._calculate_spl_from_source(
                    source,
                    point_array,
                    freq,
                    freq_hz,
                    temperature,
                    humidity
                )
                spl_contributions.append(spl_from_source)
            
            if spl_contributions:
                spl_combined = self._combine_spl_sources(spl_contributions)
                
                if include_reverb:
                    spl_with_reverb = self._add_reverb_contribution(
                        spl_combined,
                        position,
                        freq
                    )
                    spl_by_band[freq] = round(spl_with_reverb, 2)
                else:
                    spl_by_band[freq] = round(spl_combined, 2)
            else:
                spl_by_band[freq] = 0.0
        
        critical_bands = ["500", "1k"]
        is_covered = all(
            spl_by_band.get(band, 0) >= threshold_db
            for band in critical_bands
            if band in frequency_bands
        )
        
        margins = {
            band: spl_by_band.get(band, 0) - threshold_db
            for band in frequency_bands
        }
        worst_band = min(margins, key=margins.get)
        worst_margin = margins[worst_band]
        
        if worst_margin >= 10:
            quality = 1.0
        elif worst_margin >= 0:
            quality = 0.5 + (worst_margin / 20)
        else:
            quality = max(0.0, 0.5 + (worst_margin / 20))
        
        return CoveragePoint(
            position=position,
            level_name=level_name,
            spl_by_band=spl_by_band,
            is_covered=is_covered,
            coverage_quality=round(quality, 3),
            worst_band=worst_band,
            worst_margin_db=round(worst_margin, 2),
            grid_indices=grid_indices
        )
    
    def _calculate_spl_from_source(
        self,
        source,
        point: np.ndarray,
        frequency_band: str,
        frequency_hz: int,
        temperature: float,
        humidity: float
    ) -> float:
        """Calcula SPL desde una fuente con directividad."""
        source_pos = np.array([
            source.position.x,
            source.position.y,
            source.position.z
        ])
        
        distance = np.linalg.norm(point - source_pos)
        distance = max(distance, 0.1)
        
        direction_to_point = (point - source_pos) / distance
        
        source_direction = orientation_to_vector(
            source.orientation.yaw,
            source.orientation.pitch,
            source.orientation.roll
        )
        
        is_omni = source.specifications.is_subwoofer()
        
        if is_omni:
            directivity_factor = 1.0
        else:
            directivity_pattern = DirectivityPattern(
                nominal_h=self._get_dispersion_angle(source.specifications.dispersion, "h"),
                nominal_v=self._get_dispersion_angle(source.specifications.dispersion, "v"),
                speaker_type=source.specifications.type,
                dispersion_by_frequency=source.specifications.dispersion_by_frequency,
                q_factor=source.specifications.q_factor
            )
            
            directivity_factor = calculate_directivity_attenuation_by_frequency(
                source_direction,
                direction_to_point,
                directivity_pattern,
                frequency_band
            )
        
        spl_base = calculate_spl_at_distance(
            source.specifications.spl_1m,
            distance,
            include_air_absorption=True,
            temperature_celsius=temperature,
            humidity_percent=humidity,
            frequency_hz=frequency_hz
        )
        
        # Directivity factor es un multiplicador (0.0-1.0)
        # 1.0 = on-axis (sin atenuación), <1.0 = off-axis (con atenuación)
        # Convertir a dB y aplicar como atenuación:
        # SPL_final = SPL_base + 20*log10(directivity_factor)
        if directivity_factor >= 0.001:
            directivity_db = 20 * np.log10(directivity_factor)
        else:
            directivity_db = -60  # Límite de atenuación extrema
        
        spl_final = spl_base + directivity_db
        
        return spl_final
    
    def _get_dispersion_angle(self, dispersion: Dict, axis: str) -> float:
        """Obtiene ángulo de dispersión."""
        value = dispersion.get(axis, 90)
        if isinstance(value, str) and value.lower() == "omni":
            return 360.0
        return float(value)
    
    def _band_to_hz(self, band: str) -> int:
        """Convierte banda a Hz."""
        mapping = {
            "125": 125, "250": 250, "500": 500,
            "1k": 1000, "2k": 2000, "4k": 4000, "8k": 8000
        }
        return mapping.get(band, 1000)
    
    def _combine_spl_sources(self, spl_list: List[float]) -> float:
        """Combina SPL de múltiples fuentes (suma logarítmica)."""
        if not spl_list:
            return 0.0
        
        energies = [10 ** (spl / 10) for spl in spl_list]
        total_energy = sum(energies)
        spl_combined = 10 * np.log10(max(total_energy, 1e-10))
        
        return spl_combined
    
    def _add_reverb_contribution(
        self,
        spl_direct: float,
        position: Tuple[float, float, float],
        frequency_band: str
    ) -> float:
        """
        Agrega contribución del campo reverberante.
        
        En salas reverberantes, el campo difuso agrega +2 a +3 dB típicamente.
        Esta es una estimación conservadora basada en RT60.
        """
        volume = self.geometry.dimensions.volume()
        rt60_estimate = volume / 100
        rt60_estimate = max(0.5, min(rt60_estimate, 3.0))
        
        # Contribución más realista del campo reverberante
        if rt60_estimate > 2.0:
            reverb_boost_db = 2.5
        elif rt60_estimate > 1.5:
            reverb_boost_db = 2.0
        elif rt60_estimate > 1.0:
            reverb_boost_db = 1.5
        else:
            reverb_boost_db = 1.0
        
        # Suma logarítmica correcta (suma de energías)
        # SPL_total = 10*log10(10^(SPL_direct/10) + 10^(SPL_reverb/10))
        energy_direct = 10 ** (spl_direct / 10)
        
        # Campo reverberante es ~15-20 dB menor que campo directo
        spl_reverb = spl_direct - 15 + reverb_boost_db
        energy_reverb = 10 ** (spl_reverb / 10)
        
        energy_total = energy_direct + energy_reverb
        spl_total = 10 * np.log10(max(energy_total, 1e-10))
        
        return spl_total
    
    def _compress_to_matrix_format(
        self,
        coverage_grid: List[CoveragePoint],
        resolution: float,
        height_levels: List[Dict],
        frequency_bands: List[str]
    ) -> Dict:
        """Comprime grid a formato matricial (reduce 90% tamaño JSON)."""
        dims = self.geometry.dimensions
        
        x_points = np.arange(0.5, dims.width, resolution)
        z_points = np.arange(0.5, dims.length, resolution)
        nx, nz = len(x_points), len(z_points)
        
        grid_by_level = defaultdict(list)
        for point in coverage_grid:
            grid_by_level[point.level_name].append(point)
        
        matrices_by_level = {}
        
        for level_name, level_points in grid_by_level.items():
            spl_matrices = {}
            
            for freq in frequency_bands:
                matrix = np.zeros((nx, nz))
                
                for point in level_points:
                    i, j = point.grid_indices
                    matrix[i, j] = point.spl_by_band.get(freq, 0.0)
                
                spl_matrices[freq] = matrix.tolist()
            
            coverage_mask = np.zeros((nx, nz), dtype=bool)
            for point in level_points:
                i, j = point.grid_indices
                coverage_mask[i, j] = point.is_covered
            
            quality_matrix = np.zeros((nx, nz))
            for point in level_points:
                i, j = point.grid_indices
                quality_matrix[i, j] = point.coverage_quality
            
            matrices_by_level[level_name] = {
                "spl_matrices": spl_matrices,
                "coverage_mask": coverage_mask.tolist(),
                "quality_matrix": quality_matrix.tolist()
            }
        
        critical_points = [
            {
                "position": {"x": p.position[0], "y": p.position[1], "z": p.position[2]},
                "level": p.level_name,
                "spl_by_band": p.spl_by_band,
                "is_covered": p.is_covered,
                "worst_margin_db": p.worst_margin_db
            }
            for p in coverage_grid
            if not p.is_covered or p.worst_margin_db > 15 or p.worst_margin_db < -10
        ]
        
        return {
            "format": "matrix_2d",
            "grid_config": {
                "x_range": [float(x_points[0]), float(x_points[-1]), resolution],
                "z_range": [float(z_points[0]), float(z_points[-1]), resolution],
                "dimensions": [nx, nz],
                "height_levels": {
                    level["name"]: level["height"]
                    for level in height_levels
                }
            },
            "matrices_by_level": matrices_by_level,
            "critical_points": critical_points[:50]
        }
    
    def _detect_dead_zones(
        self,
        coverage_grid: List[CoveragePoint],
        threshold_db: float,
        resolution: float
    ) -> List[DeadZone]:
        """Detecta zonas sin cobertura usando clustering."""
        uncovered_points = [p for p in coverage_grid if not p.is_covered]
        
        if len(uncovered_points) < 3:
            return []
        
        positions = np.array([p.position for p in uncovered_points])
        
        try:
            from sklearn.cluster import DBSCAN  # type: ignore
            
            eps = resolution * 2.0
            clustering = DBSCAN(eps=eps, min_samples=3).fit(positions[:, [0, 2]])
            labels = clustering.labels_
            
        except (ImportError, ModuleNotFoundError):
            print("   ⚠️  sklearn no disponible. Usando clustering simple.")
            labels = self._simple_clustering(positions, resolution)
        
        dead_zones = []
        unique_labels = set(labels)
        
        for label in unique_labels:
            if label == -1:
                continue
            
            cluster_points = [
                uncovered_points[i]
                for i in range(len(uncovered_points))
                if labels[i] == label
            ]
            
            if len(cluster_points) < 3:
                continue
            
            cluster_positions = [p.position for p in cluster_points]
            x_coords = [pos[0] for pos in cluster_positions]
            z_coords = [pos[2] for pos in cluster_positions]
            
            bbox = {
                "x": [min(x_coords), max(x_coords)],
                "z": [min(z_coords), max(z_coords)]
            }
            
            center_x = (bbox["x"][0] + bbox["x"][1]) / 2
            center_z = (bbox["z"][0] + bbox["z"][1]) / 2
            center_y = cluster_points[0].position[1]
            
            avg_deficit = np.mean([abs(p.worst_margin_db) for p in cluster_points])
            
            if avg_deficit > 10:
                severity = "high"
            elif avg_deficit > 5:
                severity = "medium"
            else:
                severity = "low"
            
            recommendation = self._generate_dead_zone_recommendation(
                bbox,
                (center_x, center_y, center_z),
                len(cluster_points),
                avg_deficit
            )
            
            dead_zones.append(DeadZone(
                zone_id=f"dead_zone_{label}",
                bbox=bbox,
                center=(center_x, center_y, center_z),
                affected_points=len(cluster_points),
                severity=severity,
                avg_spl_deficit_db=round(avg_deficit, 2),
                recommendation=recommendation
            ))
        
        dead_zones.sort(key=lambda z: z.affected_points, reverse=True)
        return dead_zones[:10]
    
    def _simple_clustering(self, positions: np.ndarray, resolution: float) -> np.ndarray:
        """Clustering simple sin sklearn."""
        n = len(positions)
        labels = -np.ones(n, dtype=int)
        current_label = 0
        eps = resolution * 2.0
        
        for i in range(n):
            if labels[i] != -1:
                continue
            
            cluster = [i]
            labels[i] = current_label
            
            for j in range(i + 1, n):
                if labels[j] != -1:
                    continue
                
                dist = np.linalg.norm(positions[i, [0, 2]] - positions[j, [0, 2]])
                if dist <= eps:
                    labels[j] = current_label
                    cluster.append(j)
            
            if len(cluster) >= 3:
                current_label += 1
            else:
                for idx in cluster:
                    labels[idx] = -1
        
        return labels
    
    def _generate_dead_zone_recommendation(
        self,
        bbox: Dict,
        center: Tuple[float, float, float],
        affected_points: int,
        deficit_db: float
    ) -> str:
        """Genera recomendación específica para zona muerta."""
        dims = self.geometry.dimensions
        
        x_center, y_center, z_center = center
        
        area_m2 = (bbox["x"][1] - bbox["x"][0]) * (bbox["z"][1] - bbox["z"][0])
        
        if z_center > dims.length * 0.7:
            location = "zona trasera"
            solution = f"Agregar delay speaker @ ({x_center:.1f}, {y_center + 0.5:.1f}, {z_center - 2:.1f})"
        elif z_center < dims.length * 0.3:
            location = "zona frontal"
            solution = f"Ajustar ángulo de main speakers o agregar fill @ ({x_center:.1f}, {y_center:.1f}, {z_center + 2:.1f})"
        elif x_center < dims.width * 0.3:
            location = "lateral izquierda"
            solution = f"Agregar side fill @ ({x_center + 1:.1f}, {y_center:.1f}, {z_center:.1f})"
        elif x_center > dims.width * 0.7:
            location = "lateral derecha"
            solution = f"Agregar side fill @ ({x_center - 1:.1f}, {y_center:.1f}, {z_center:.1f})"
        else:
            location = "zona central"
            solution = f"Revisar posición de main speakers o agregar refuerzo @ ({x_center:.1f}, {y_center:.1f}, {z_center:.1f})"
        
        return (
            f"Zona muerta en {location} ({area_m2:.1f} m²). "
            f"Déficit promedio: {deficit_db:.1f} dB. "
            f"SOLUCIÓN: {solution}"
        )
    
    def _analyze_acoustic_issues(
        self,
        coverage_grid: List[CoveragePoint],
        threshold_db: float
    ) -> List[AcousticIssue]:
        """Analiza problemas acústicos detectables desde coverage."""
        issues = []
        
        dims = self.geometry.dimensions
        
        back_wall_points = [
            p for p in coverage_grid
            if p.position[2] > dims.length * 0.8
        ]
        
        if back_wall_points:
            high_spl_back = [
                p for p in back_wall_points
                if p.spl_by_band.get("1k", 0) > threshold_db + 10
            ]
            
            if len(high_spl_back) > len(back_wall_points) * 0.3:
                issues.append(AcousticIssue(
                    issue_type="strong_reflection",
                    surface_name="back_wall",
                    affected_area={
                        "x": [dims.width * 0.2, dims.width * 0.8],
                        "z": [dims.length * 0.8, dims.length]
                    },
                    severity="medium",
                    description=f"SPL elevado en zona trasera sugiere reflexión fuerte desde pared de fondo",
                    recommendation=f"Agregar paneles absorbentes (2-3 m²) en pared trasera zona central"
                ))
        
        side_left = [p for p in coverage_grid if p.position[0] < dims.width * 0.2]
        side_right = [p for p in coverage_grid if p.position[0] > dims.width * 0.8]
        
        for side_points, side_name, x_range in [
            (side_left, "left_wall", [0, dims.width * 0.2]),
            (side_right, "right_wall", [dims.width * 0.8, dims.width])
        ]:
            if not side_points:
                continue
            
            spl_variance = np.var([p.spl_by_band.get("1k", 0) for p in side_points])
            
            if spl_variance > 25:
                issues.append(AcousticIssue(
                    issue_type="uneven_distribution",
                    surface_name=side_name,
                    affected_area={
                        "x": x_range,
                        "z": [0, dims.length]
                    },
                    severity="low",
                    description=f"Distribución desigual en lateral sugiere reflexiones variables",
                    recommendation=f"Considerar difusores en {side_name} para mejorar uniformidad"
                ))
        
        issues.sort(key=lambda i: {"high": 0, "medium": 1, "low": 2}[i.severity])
        return issues[:5]
    
    def _calculate_statistics(
        self,
        coverage_grid: List[CoveragePoint],
        frequency_bands: List[str],
        height_levels: List[Dict],
        threshold_db: float
    ) -> Dict:
        """Calcula estadísticas de cobertura."""
        stats = {
            "overall": {},
            "by_frequency": {},
            "by_height_level": {}
        }
        
        total_points = len(coverage_grid)
        covered_points = sum(1 for p in coverage_grid if p.is_covered)
        
        stats["overall"] = {
            "total_points": total_points,
            "covered_points": covered_points,
            "coverage_percentage": round((covered_points / total_points) * 100, 2) if total_points > 0 else 0,
            "average_quality": round(
                sum(p.coverage_quality for p in coverage_grid) / total_points, 3
            ) if total_points > 0 else 0
        }
        
        for freq in frequency_bands:
            freq_covered = sum(
                1 for p in coverage_grid
                if p.spl_by_band.get(freq, 0) >= threshold_db
            )
            
            spl_values = [p.spl_by_band.get(freq, 0) for p in coverage_grid]
            
            stats["by_frequency"][freq] = {
                "coverage_percentage": round((freq_covered / total_points) * 100, 2) if total_points > 0 else 0,
                "average_spl": round(sum(spl_values) / len(spl_values), 2) if spl_values else 0,
                "min_spl": round(min(spl_values), 2) if spl_values else 0,
                "max_spl": round(max(spl_values), 2) if spl_values else 0,
                "std_deviation": round(float(np.std(spl_values)), 2) if spl_values else 0
            }
        
        for level in height_levels:
            level_name = level["name"]
            level_points = [p for p in coverage_grid if p.level_name == level_name]
            
            if level_points:
                level_covered = sum(1 for p in level_points if p.is_covered)
                
                stats["by_height_level"][level_name] = {
                    "total_points": len(level_points),
                    "covered_points": level_covered,
                    "coverage_percentage": round((level_covered / len(level_points)) * 100, 2),
                    "average_quality": round(
                        sum(p.coverage_quality for p in level_points) / len(level_points), 3
                    )
                }
        
        return stats
    
    def _generate_recommendations(
        self,
        statistics: Dict,
        dead_zones: List[DeadZone],
        acoustic_issues: List[AcousticIssue]
    ) -> List[str]:
        """Genera recomendaciones basadas en análisis completo."""
        recommendations = []
        
        overall = statistics.get("overall", {})
        coverage_pct = overall.get("coverage_percentage", 0)
        
        if coverage_pct >= 90:
            recommendations.append(
                f"✅ Excelente cobertura ({coverage_pct:.1f}%). Sistema cumple requisitos."
            )
        elif coverage_pct >= 75:
            recommendations.append(
                f"🟡 Cobertura aceptable ({coverage_pct:.1f}%). "
                f"Optimizar posiciones para mejor uniformidad."
            )
        else:
            recommendations.append(
                f"❌ Cobertura insuficiente ({coverage_pct:.1f}%). "
                f"Se requieren speakers adicionales o reposicionamiento."
            )
        
        for zone in dead_zones[:3]:
            recommendations.append(f"🎯 {zone.recommendation}")
        
        for issue in acoustic_issues[:2]:
            recommendations.append(f"🔧 {issue.recommendation}")
        
        by_freq = statistics.get("by_frequency", {})
        
        low_freq_bands = ["125", "250"]
        low_coverage = [
            (freq, stats["coverage_percentage"])
            for freq, stats in by_freq.items()
            if freq in low_freq_bands and stats["coverage_percentage"] < 70
        ]
        
        if low_coverage:
            recommendations.append(
                f"🔉 Cobertura baja en graves. Considerar agregar subwoofers."
            )
        
        high_freq_bands = ["4k", "8k"]
        high_coverage = [
            (freq, stats["coverage_percentage"])
            for freq, stats in by_freq.items()
            if freq in high_freq_bands and stats["coverage_percentage"] < 60
        ]
        
        if high_coverage:
            recommendations.append(
                f"🔊 Cobertura baja en agudos. Revisar orientación y directividad."
            )
        
        return recommendations
    
    def _serialize_dead_zone(self, zone: DeadZone) -> Dict:
        """Serializa zona muerta para JSON."""
        return {
            "zone_id": zone.zone_id,
            "bbox": zone.bbox,
            "center": {
                "x": round(zone.center[0], 2),
                "y": round(zone.center[1], 2),
                "z": round(zone.center[2], 2)
            },
            "affected_points": zone.affected_points,
            "severity": zone.severity,
            "avg_spl_deficit_db": zone.avg_spl_deficit_db,
            "recommendation": zone.recommendation
        }
    
    def _serialize_acoustic_issue(self, issue: AcousticIssue) -> Dict:
        """Serializa problema acústico para JSON."""
        return {
            "type": issue.issue_type,
            "surface": issue.surface_name,
            "affected_area": issue.affected_area,
            "severity": issue.severity,
            "description": issue.description,
            "recommendation": issue.recommendation
        }
    
    def _process_results(self, raw_results: Dict) -> SimulationResult:
        """Procesa resultados finales."""
        return SimulationResult(
            simulation_type=self.get_simulation_type(),
            success=True,
            status=SimulationStatus.SUCCESS,
            data=raw_results,
            metadata={
                "simulation_type": self.get_simulation_type(),
                "engine": "coverage_simulator_v2_optimized",
                "features": [
                    "matrix_compression",
                    "dead_zone_detection",
                    "acoustic_issue_analysis",
                    "specific_recommendations"
                ]
            }
        )
    
    def get_simulation_type(self) -> SimulationType:
        """Retorna tipo de simulación."""
        return SimulationType.COVERAGE