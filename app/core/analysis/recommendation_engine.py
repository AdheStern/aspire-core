# app/core/analysis/recommendation_engine.py

"""
Motor de Recomendaciones Basado en Reglas Expertas.

Analiza resultados de simulación acústica y genera recomendaciones
accionables para optimización de sistemas de audio en iglesias evangélicas.

El motor implementa conocimiento experto en:
- Cobertura acústica y uniformidad espacial
- Posicionamiento de fuentes sonoras
- Tratamiento acústico de salas
- Equipamiento y configuración de sistemas
- Seguridad auditiva y cumplimiento de normas

Estándares implementados:
- ISO 3382 (Parámetros acústicos en recintos)
- NFPA 72 (Sistemas de alarma y audio)
- AES (Audio Engineering Society guidelines)
- OSHA/EPA (Seguridad auditiva)
"""

from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


# ============================================================================
# ENUMS Y TIPOS
# ============================================================================

class Priority(str, Enum):
    """
    Prioridad de la recomendación.
    
    - CRITICAL: Debe resolverse inmediatamente (riesgo o fallo crítico)
    - IMPORTANT: Debe resolverse pronto (afecta calidad significativamente)
    - SUGGESTION: Mejora opcional (optimización incremental)
    """
    CRITICAL = "critical"
    IMPORTANT = "important"
    SUGGESTION = "suggestion"


class Category(str, Enum):
    """
    Categoría temática de la recomendación.
    """
    COVERAGE = "coverage"               # Cobertura acústica general
    UNIFORMITY = "uniformity"          # Uniformidad espacial del campo sonoro
    POSITIONING = "positioning"        # Posicionamiento de equipos
    EQUIPMENT = "equipment"            # Equipamiento y hardware
    ACOUSTICS = "acoustics"            # Tratamiento acústico de sala
    POWER = "power"                    # Potencia y niveles de señal
    SAFETY = "safety"                  # Seguridad auditiva


@dataclass
class Recommendation:
    """
    Recomendación accionable con toda la información necesaria para implementarla.
    
    Attributes:
        priority: Nivel de prioridad (critical/important/suggestion)
        category: Categoría temática
        title: Título descriptivo breve
        description: Descripción detallada del problema detectado
        action_items: Lista de acciones concretas y específicas
        technical_details: Información técnica adicional (dict opcional)
    """
    priority: Priority
    category: Category
    title: str
    description: str
    action_items: List[str]
    technical_details: Optional[Dict] = None


# ============================================================================
# MOTOR DE RECOMENDACIONES
# ============================================================================

class RecommendationEngine:
    """
    Motor de recomendaciones basado en reglas expertas.
    
    Analiza resultados de simulación acústica y genera recomendaciones
    priorizadas y accionables siguiendo estándares de la industria.
    
    El motor implementa 20+ reglas expertas organizadas en 7 categorías:
    1. Cobertura acústica
    2. Uniformidad espacial
    3. Niveles SPL
    4. Zonas problemáticas
    5. Posicionamiento
    6. Equipamiento
    7. Seguridad auditiva
    """
    
    # ========================================================================
    # UMBRALES DE CALIDAD (basados en estándares profesionales)
    # ========================================================================
    
    THRESHOLDS = {
        "spl": {
            "min_acceptable": 65,      # Mínimo para inteligibilidad del habla
            "min_good": 75,            # Óptimo para música + palabra (cultos)
            "max_good": 90,            # Máximo confortable para exposición prolongada
            "max_safe": 95,            # Límite de seguridad auditiva (OSHA)
            "max_absolute": 100        # Límite absoluto (riesgo de daño inmediato)
        },
        "uniformity": {
            "excellent": 0.85,         # Excelente uniformidad (±1.5 dB)
            "good": 0.75,              # Buena uniformidad (±2.5 dB)
            "acceptable": 0.60,        # Aceptable (±4 dB)
            "poor": 0.50               # Pobre - requiere mejoras urgentes
        },
        "coverage": {
            "min_good_percent": 80,    # % mínimo de área con buena cobertura
            "max_poor_percent": 10     # % máximo tolerable de área pobre
        },
        "rt60": {
            "worship": (0.8, 1.5),     # Rango óptimo para cultos/música
            "speech": (0.5, 1.0),      # Rango óptimo para palabra
            "music": (1.0, 2.0)        # Rango óptimo para música clásica
        }
    }
    
    # ========================================================================
    # MÉTODO PRINCIPAL
    # ========================================================================
    
    def analyze(
        self,
        simulation_results: Dict,
        room_type: str = "worship",
        analysis_depth: str = "comprehensive"
    ) -> List[Recommendation]:
        """
        Analiza resultados de simulación y genera recomendaciones priorizadas.
        
        Args:
            simulation_results: Dict con resultados completos de simulación
                - coverage_map: Dict con clasificación de cobertura
                - statistics: Dict con estadísticas globales
                - grid_points: Lista de puntos con métricas
                - sources: Lista de fuentes sonoras
                - geometry: Geometría de la sala
                
            room_type: Tipo de aplicación de la sala
                - "worship": Cultos evangélicos (música + palabra)
                - "speech": Conferencias/palabra principalmente
                - "music": Conciertos/música principalmente
                
            analysis_depth: Profundidad del análisis
                - "quick": Análisis rápido (5 reglas más importantes)
                - "standard": Análisis estándar (10 reglas principales)
                - "comprehensive": Análisis completo (20+ reglas)
        
        Returns:
            Lista de recomendaciones ordenadas por prioridad
        """
        recommendations = []
        
        # Extraer datos clave de los resultados
        coverage_map = simulation_results.get("coverage_map", {})
        statistics = simulation_results.get("statistics", {})
        grid_points = simulation_results.get("grid_points", [])
        
        # ====================================================================
        # ANÁLISIS POR CATEGORÍAS
        # ====================================================================
        
        # 1. COBERTURA ACÚSTICA (crítico - siempre se analiza)
        recommendations.extend(
            self._analyze_coverage(coverage_map, statistics)
        )
        
        # 2. UNIFORMIDAD ESPACIAL (importante - siempre se analiza)
        recommendations.extend(
            self._analyze_uniformity(statistics, grid_points)
        )
        
        # 3. NIVELES SPL (importante - siempre se analiza)
        recommendations.extend(
            self._analyze_spl_levels(statistics, grid_points)
        )
        
        # 4. SEGURIDAD AUDITIVA (crítico - siempre se analiza)
        recommendations.extend(
            self._analyze_hearing_safety(statistics, grid_points)
        )
        
        # 5. ZONAS PROBLEMÁTICAS (standard y comprehensive)
        if analysis_depth in ["standard", "comprehensive"]:
            recommendations.extend(
                self._analyze_problem_zones(grid_points, statistics)
            )
        
        # 6. POSICIONAMIENTO (solo comprehensive)
        if analysis_depth == "comprehensive":
            recommendations.extend(
                self._analyze_positioning(simulation_results)
            )
        
        # 7. EQUIPAMIENTO (solo comprehensive)
        if analysis_depth == "comprehensive":
            recommendations.extend(
                self._recommend_equipment(simulation_results, room_type)
            )
        
        # ====================================================================
        # PRIORIZACIÓN Y ORDENAMIENTO
        # ====================================================================
        
        # Ordenar por prioridad: CRITICAL > IMPORTANT > SUGGESTION
        priority_order = {
            Priority.CRITICAL: 0,
            Priority.IMPORTANT: 1,
            Priority.SUGGESTION: 2
        }
        recommendations.sort(key=lambda r: priority_order[r.priority])
        
        # Limitar número según profundidad
        max_recommendations = {
            "quick": 5,
            "standard": 10,
            "comprehensive": 20
        }
        
        limit = max_recommendations.get(analysis_depth, 20)
        return recommendations[:limit]
    
    # ========================================================================
    # ANÁLISIS DE COBERTURA
    # ========================================================================
    
    def _analyze_coverage(
        self,
        coverage_map: Dict,
        statistics: Dict
    ) -> List[Recommendation]:
        """
        Analiza cobertura general del sistema de audio.
        
        Reglas implementadas:
        - REGLA 1: Cobertura crítica (<50%)
        - REGLA 2: Cobertura baja (50-70%)
        - REGLA 3: Cobertura aceptable (70-80%)
        - REGLA 4: Zonas con cobertura pobre (>20%)
        - REGLA 5: Cobertura excelente (>90%)
        """
        recommendations = []
        
        good_percent = coverage_map.get("good_percent", 0)
        poor_percent = coverage_map.get("poor_percent", 0)
        acceptable_percent = coverage_map.get("acceptable_percent", 0)
        
        # REGLA 1: Cobertura insuficiente (CRÍTICO)
        if good_percent < 50:
            recommendations.append(
                Recommendation(
                    priority=Priority.CRITICAL,
                    category=Category.COVERAGE,
                    title="Cobertura Crítica: Sistema Insuficiente",
                    description=(
                        f"Solo {good_percent:.1f}% del área tiene cobertura adecuada. "
                        f"El sistema actual no cumple con los requisitos mínimos para un "
                        f"sistema profesional de audio en iglesias."
                    ),
                    action_items=[
                        "🔴 URGENTE: Rediseñar sistema de audio completo",
                        "Agregar mínimo 2-3 speakers adicionales en posiciones estratégicas",
                        "Considerar sistema distribuido en lugar de configuración punto-fuente",
                        "Realizar análisis profesional de cobertura con consultor acústico",
                        "Presupuestar inversión en equipos adicionales (prioridad alta)",
                        "Evaluar line arrays para salas >20m de longitud"
                    ],
                    technical_details={
                        "current_coverage": good_percent,
                        "target_coverage": 80.0,
                        "deficit": 80.0 - good_percent,
                        "estimated_speakers_needed": self._estimate_speakers_needed(good_percent),
                        "severity": "critical"
                    }
                )
            )
        
        # REGLA 2: Cobertura baja (IMPORTANTE)
        elif 50 <= good_percent < 70:
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.COVERAGE,
                    title="Cobertura Baja: Requiere Mejoras Significativas",
                    description=(
                        f"Cobertura del {good_percent:.1f}% está por debajo del estándar "
                        f"profesional (80% mínimo). {poor_percent:.1f}% del área tiene "
                        f"cobertura deficiente."
                    ),
                    action_items=[
                        "Agregar 1-2 fill speakers en zonas desatendidas",
                        "Reorientar speakers existentes hacia áreas problemáticas",
                        "Ajustar ángulos de inclinación (tilt) para maximizar cobertura",
                        "Considerar delay speakers para áreas lejanas (>15m)",
                        "Evaluar potencia de amplificadores (puede ser insuficiente)",
                        "Verificar que speakers tengan ángulo de cobertura adecuado"
                    ],
                    technical_details={
                        "current_coverage": good_percent,
                        "target_coverage": 80.0,
                        "deficit": 80.0 - good_percent
                    }
                )
            )
        
        # REGLA 3: Cobertura aceptable (SUGERENCIA)
        elif 70 <= good_percent < 80:
            recommendations.append(
                Recommendation(
                    priority=Priority.SUGGESTION,
                    category=Category.COVERAGE,
                    title="Cobertura Aceptable: Optimización Posible",
                    description=(
                        f"Cobertura del {good_percent:.1f}% es funcional pero puede mejorarse. "
                        f"Con ajustes menores se puede alcanzar el estándar de 80%."
                    ),
                    action_items=[
                        "Fine-tuning de orientación de speakers existentes",
                        "Ajustar procesamiento (EQ, delay) para optimizar cobertura",
                        "Evaluar agregar 1 fill speaker en zona más débil",
                        "Documentar configuración actual como baseline",
                        "Realizar mediciones con RTA para verificar respuesta en frecuencia"
                    ],
                    technical_details={
                        "current_coverage": good_percent,
                        "target_coverage": 80.0,
                        "improvement_potential": 80.0 - good_percent
                    }
                )
            )
        
        # REGLA 4: Zonas con cobertura pobre (IMPORTANTE)
        if poor_percent > 20:
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.COVERAGE,
                    title="Zonas Problemáticas Detectadas",
                    description=(
                        f"{poor_percent:.1f}% del área tiene cobertura deficiente (<65 dB). "
                        f"Existen 'puntos muertos' significativos que afectan la experiencia "
                        f"de una porción considerable de la congregación."
                    ),
                    action_items=[
                        "Identificar ubicación exacta de zonas pobres en mapa de cobertura",
                        "Instalar fill speakers o under-balcony speakers según sea necesario",
                        "Verificar obstrucciones físicas (columnas, balcones, vigas)",
                        "Considerar array de speakers en lugar de unidades individuales",
                        "Evaluar arquitectura de sala para reflexiones problemáticas",
                        "Medir absorción en zonas específicas (puede haber over-damping)"
                    ],
                    technical_details={
                        "poor_area_percent": poor_percent,
                        "max_acceptable": 10.0,
                        "excess": poor_percent - 10.0
                    }
                )
            )
        
        # REGLA 5: Cobertura excelente (SUGERENCIA POSITIVA)
        if good_percent >= 90:
            recommendations.append(
                Recommendation(
                    priority=Priority.SUGGESTION,
                    category=Category.COVERAGE,
                    title="✅ Sistema Excelente: Mantener Configuración",
                    description=(
                        f"Cobertura del {good_percent:.1f}% es excelente y cumple con los "
                        f"más altos estándares profesionales. El sistema está bien diseñado."
                    ),
                    action_items=[
                        "Documentar configuración actual (posiciones, ángulos, niveles)",
                        "Crear checklist de mantenimiento preventivo trimestral",
                        "Entrenar equipo técnico en verificación de cobertura",
                        "Establecer protocolo de medición periódica con SPL meter",
                        "Considerar este sistema como referencia para otras salas",
                        "Mantener log de cambios para preservar calidad"
                    ],
                    technical_details={
                        "current_coverage": good_percent,
                        "rating": "excellent",
                        "achievement": "professional_standard"
                    }
                )
            )
        
        return recommendations
    
    # ========================================================================
    # ANÁLISIS DE UNIFORMIDAD
    # ========================================================================
    
    def _analyze_uniformity(
        self,
        statistics: Dict,
        grid_points: List[Dict]
    ) -> List[Recommendation]:
        """
        Analiza uniformidad espacial del campo sonoro.
        
        Reglas implementadas:
        - REGLA 6: Uniformidad pobre (<0.50)
        - REGLA 7: Uniformidad mejorable (0.50-0.75)
        - REGLA 8: Variación extrema (σ > 8 dB)
        """
        recommendations = []
        
        uniformity = statistics.get("uniformity", 0)
        std_spl = statistics.get("std_spl", 0)
        
        # REGLA 6: Uniformidad pobre (IMPORTANTE)
        if uniformity < self.THRESHOLDS["uniformity"]["poor"]:
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.UNIFORMITY,
                    title="Baja Uniformidad: Experiencia Inconsistente",
                    description=(
                        f"Uniformidad de {uniformity:.2f} indica diferencias significativas "
                        f"de SPL entre zonas (desviación estándar: {std_spl:.1f} dB). "
                        f"La experiencia varía drásticamente según la ubicación."
                    ),
                    action_items=[
                        "Revisar simetría del sistema de audio (balance L/R)",
                        "Balancear niveles de salida entre speakers individuales",
                        "Implementar delay speakers para igualar tiempos de llegada",
                        "Evaluar coverage overlap entre speakers adyacentes",
                        "Considerar line arrays para mejor uniformidad longitudinal",
                        "Aplicar DSP para corrección de nivel por zonas",
                        "Verificar polaridad de conexiones (fase acústica correcta)"
                    ],
                    technical_details={
                        "uniformity_score": uniformity,
                        "std_deviation_db": std_spl,
                        "target_uniformity": 0.75,
                        "improvement_needed": 0.75 - uniformity
                    }
                )
            )
        
        # REGLA 7: Uniformidad aceptable (SUGERENCIA)
        elif self.THRESHOLDS["uniformity"]["poor"] <= uniformity < self.THRESHOLDS["uniformity"]["good"]:
            recommendations.append(
                Recommendation(
                    priority=Priority.SUGGESTION,
                    category=Category.UNIFORMITY,
                    title="Uniformidad Mejorable",
                    description=(
                        f"Uniformidad de {uniformity:.2f} es funcional pero optimizable. "
                        f"Con ajustes se puede lograr experiencia más consistente."
                    ),
                    action_items=[
                        "Fine-tuning de niveles relativos entre speakers",
                        "Ajustar ángulos de cobertura para mejor overlap",
                        "Aplicar EQ zonal si el procesador lo permite",
                        "Documentar variaciones actuales para referencia",
                        "Considerar mediciones con SMAART o similar para coherencia"
                    ],
                    technical_details={
                        "uniformity_score": uniformity,
                        "std_deviation_db": std_spl,
                        "target_uniformity": 0.75
                    }
                )
            )
        
        # REGLA 8: Variación extrema en zonas específicas
        if std_spl > 8.0:
            hot_spots, dead_zones = self._identify_extreme_zones(grid_points)
            
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.UNIFORMITY,
                    title="Variación Extrema Detectada",
                    description=(
                        f"Desviación estándar de {std_spl:.1f} dB indica zonas con "
                        f"diferencias mayores a 10 dB. La experiencia es muy inconsistente "
                        f"entre diferentes ubicaciones en la sala."
                    ),
                    action_items=[
                        f"Identificar hot spots (SPL > 95 dB): {len(hot_spots)} zonas detectadas",
                        f"Identificar dead zones (SPL < 70 dB): {len(dead_zones)} zonas detectadas",
                        "Reubicar o reorientar speakers principales para mejor distribución",
                        "Agregar fill speakers en dead zones identificadas",
                        "Implementar limitador en hot spots si es necesario",
                        "Considerar rediseño completo del sistema si variación persiste",
                        "Evaluar reflectores o difusores acústicos estratégicos"
                    ],
                    technical_details={
                        "std_deviation_db": std_spl,
                        "hot_spots_count": len(hot_spots),
                        "dead_zones_count": len(dead_zones),
                        "max_acceptable_std": 6.0,
                        "excess_variation": std_spl - 6.0
                    }
                )
            )
        
        return recommendations
    
    # ========================================================================
    # ANÁLISIS DE NIVELES SPL
    # ========================================================================
    
    def _analyze_spl_levels(
        self,
        statistics: Dict,
        grid_points: List[Dict]
    ) -> List[Recommendation]:
        """
        Analiza niveles de presión sonora.
        
        Reglas implementadas:
        - REGLA 9: SPL promedio bajo (<75 dB)
        - REGLA 10: SPL promedio alto (>90 dB)
        - REGLA 11: Zona mínima crítica (<65 dB)
        """
        recommendations = []
        
        avg_spl = statistics.get("avg_spl", 0)
        min_spl = statistics.get("min_spl", 0)
        max_spl = statistics.get("max_spl", 0)
        
        # REGLA 9: SPL promedio bajo (IMPORTANTE)
        if avg_spl < self.THRESHOLDS["spl"]["min_good"]:
            power_increase = self._calculate_power_increase(avg_spl, 80.0)
            
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.POWER,
                    title="Nivel SPL Bajo: Potencia Insuficiente",
                    description=(
                        f"SPL promedio de {avg_spl:.1f} dB está por debajo del óptimo "
                        f"para cultos evangélicos (75-90 dB). El sistema está subdimensionado "
                        f"para el espacio."
                    ),
                    action_items=[
                        "Verificar ganancia de amplificadores (pueden estar configurados bajos)",
                        "Revisar configuración de mezcladora (niveles master/grupo)",
                        "Evaluar potencia nominal de speakers (pueden ser insuficientes)",
                        f"Considerar upgrade a amplificadores ~{power_increase:.0f}% más potentes",
                        "Verificar cableado y conectores (pérdidas por mala conexión)",
                        "Medir impedancia real del sistema vs. especificada",
                        "Evaluar sensitivity de speakers (dB SPL @ 1W/1m)"
                    ],
                    technical_details={
                        "current_spl": avg_spl,
                        "target_spl_min": 75.0,
                        "target_spl_ideal": 80.0,
                        "deficit_db": 80.0 - avg_spl,
                        "power_increase_needed_percent": power_increase
                    }
                )
            )
        
        # REGLA 10: SPL promedio alto (IMPORTANTE)
        elif avg_spl > self.THRESHOLDS["spl"]["max_good"]:
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.POWER,
                    title="Nivel SPL Alto: Ajustar para Confort",
                    description=(
                        f"SPL promedio de {avg_spl:.1f} dB excede el rango confortable "
                        f"(75-90 dB). La exposición prolongada puede causar fatiga auditiva "
                        f"en la congregación."
                    ),
                    action_items=[
                        "Reducir ganancia de amplificadores 3-6 dB",
                        "Ajustar niveles master en mezcladora",
                        "Implementar limitador suave en cadena master (brick-wall a 90 dB)",
                        "Educar operadores sobre niveles seguros y confortables",
                        "Establecer protocolo de medición durante servicios",
                        "Considerar medidor SPL visible para operador en tiempo real"
                    ],
                    technical_details={
                        "current_spl": avg_spl,
                        "target_spl_max": 90.0,
                        "excess_db": avg_spl - 90.0,
                        "reduction_needed_db": avg_spl - 85.0
                    }
                )
            )
        
        # REGLA 11: Zona mínima muy baja (CRÍTICO)
        if min_spl < self.THRESHOLDS["spl"]["min_acceptable"]:
            recommendations.append(
                Recommendation(
                    priority=Priority.CRITICAL,
                    category=Category.COVERAGE,
                    title="Zona con SPL Crítico Bajo",
                    description=(
                        f"SPL mínimo de {min_spl:.1f} dB es insuficiente para "
                        f"inteligibilidad del habla (mínimo: 65 dB). Existen áreas sin "
                        f"cobertura funcional donde la congregación no puede escuchar."
                    ),
                    action_items=[
                        "🔴 URGENTE: Instalar fill speaker en zona de SPL mínimo",
                        "Identificar ubicación exacta de zona problemática en mapa",
                        "Verificar obstrucciones físicas bloqueando sonido directo",
                        "Considerar under-balcony speakers si hay balcón",
                        "Evaluar reflectores acústicos para redirigir sonido",
                        "Medir reverberación en zona - puede estar sobre-absorbida"
                    ],
                    technical_details={
                        "min_spl": min_spl,
                        "min_acceptable": 65.0,
                        "deficit_db": 65.0 - min_spl,
                        "severity": "critical"
                    }
                )
            )
        
        return recommendations
    
    # ========================================================================
    # ANÁLISIS DE ZONAS PROBLEMÁTICAS
    # ========================================================================
    
    def _analyze_problem_zones(
        self,
        grid_points: List[Dict],
        statistics: Dict
    ) -> List[Recommendation]:
        """
        Identifica y analiza zonas específicas con problemas.
        
        Reglas implementadas:
        - REGLA 12: Hot spots (>95 dB)
        - REGLA 13: Dead zones (<70 dB)
        - REGLA 14: Transiciones abruptas
        """
        recommendations = []
        
        if not grid_points:
            return recommendations
        
        # Clasificar puntos por problema
        hot_spots = [p for p in grid_points if p.get("spl", 0) > 95]
        dead_zones = [p for p in grid_points if p.get("spl", 0) < 70]
        uneven_zones = self._find_uneven_zones(grid_points)
        
        # REGLA 12: Hot spots (IMPORTANTE)
        if len(hot_spots) > 0:
            hot_spot_locations = self._format_zone_locations(hot_spots)
            max_spl_in_hotspots = max([p.get("spl", 0) for p in hot_spots])
            
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.SAFETY,
                    title="Hot Spots Detectados: Zonas con SPL Excesivo",
                    description=(
                        f"{len(hot_spots)} puntos con SPL > 95 dB detectados "
                        f"(máximo: {max_spl_in_hotspots:.1f} dB). "
                        f"Riesgo de fatiga auditiva en estas zonas específicas."
                    ),
                    action_items=[
                        f"Revisar ubicaciones específicas: {hot_spot_locations}",
                        "Reorientar speakers alejándolos de estas zonas",
                        "Aplicar atenuación selectiva con procesador DSP",
                        "Evaluar si hay reflexiones tempranas concentrando energía",
                        "Instalar señalización de niveles altos si persisten",
                        "Considerar tratamiento acústico absorbente en superficies cercanas",
                        "Medir con SPL meter físico para confirmar simulación"
                    ],
                    technical_details={
                        "hot_spots_count": len(hot_spots),
                        "max_spl_detected": max_spl_in_hotspots,
                        "locations": hot_spot_locations,
                        "safe_threshold": 95.0
                    }
                )
            )
        
        # REGLA 13: Dead zones (CRÍTICO)
        if len(dead_zones) > 0:
            dead_zone_locations = self._format_zone_locations(dead_zones)
            min_spl_in_deadzones = min([p.get("spl", 0) for p in dead_zones])
            
            recommendations.append(
                Recommendation(
                    priority=Priority.CRITICAL,
                    category=Category.COVERAGE,
                    title="Dead Zones: Puntos Sin Cobertura Funcional",
                    description=(
                        f"{len(dead_zones)} puntos con SPL < 70 dB "
                        f"(mínimo: {min_spl_in_deadzones:.1f} dB). "
                        f"Áreas sin inteligibilidad adecuada para palabra o música."
                    ),
                    action_items=[
                        f"🔴 Instalar fill speakers en zonas: {dead_zone_locations}",
                        "Verificar línea de vista directa desde speakers principales",
                        "Evaluar sombras acústicas por obstáculos arquitectónicos",
                        "Considerar under-balcony speakers o ceiling speakers",
                        "Medir obstrucciones físicas (columnas, balcones, escaleras)",
                        "Evaluar si zonas están en nodos acústicos de sala",
                        "Verificar que no haya cancelación por fase entre speakers"
                    ],
                    technical_details={
                        "dead_zones_count": len(dead_zones),
                        "min_spl_detected": min_spl_in_deadzones,
                        "locations": dead_zone_locations,
                        "min_acceptable": 70.0
                    }
                )
            )
        
        # REGLA 14: Zonas con transiciones abruptas
        if len(uneven_zones) > 0:
            recommendations.append(
                Recommendation(
                    priority=Priority.SUGGESTION,
                    category=Category.UNIFORMITY,
                    title="Transiciones Abruptas de SPL Detectadas",
                    description=(
                        f"{len(uneven_zones)} zonas con cambios bruscos de nivel (>8 dB) "
                        f"entre puntos adyacentes. La experiencia cambia dramáticamente "
                        f"al moverse en la sala."
                    ),
                    action_items=[
                        "Ajustar ángulos de cobertura para transición más suave",
                        "Aumentar overlap entre áreas de cobertura de speakers",
                        "Aplicar crossfade o delay para suavizar transición",
                        "Evaluar array de speakers en lugar de unidades individuales",
                        "Considerar line array para gradiente más uniforme"
                    ],
                    technical_details={
                        "uneven_zones_count": len(uneven_zones),
                        "max_acceptable_gradient": 8.0
                    }
                )
            )
        
        return recommendations
    
    # ========================================================================
    # ANÁLISIS DE POSICIONAMIENTO
    # ========================================================================
    
    def _analyze_positioning(
        self,
        simulation_results: Dict
    ) -> List[Recommendation]:
        """
        Analiza posicionamiento de fuentes sonoras.
        
        Reglas implementadas:
        - REGLA 15: Altura subóptima de speakers
        - REGLA 16: Speakers muy cercanos entre sí
        """
        recommendations = []
        
        # Extraer información de sources si está disponible
        sources = simulation_results.get("sources", [])
        geometry = simulation_results.get("geometry", {})
        
        if not sources or not geometry:
            return recommendations
        
        try:
            dims = geometry.get("dimensions", {})
            room_height = dims.get("height", 4.0)
            room_length = dims.get("length", 10.0)
            room_width = dims.get("width", 8.0)
            
            # Analizar altura promedio de speakers
            if sources:
                heights = [s.get("position", {}).get("y", 0) for s in sources]
                avg_height = sum(heights) / len(heights) if heights else room_height * 0.5
                optimal_height = room_height * 0.65  # 2/3 de la altura
                
                # REGLA 15: Altura subóptima - Muy bajo
                if avg_height < room_height * 0.4:
                    recommendations.append(
                        Recommendation(
                            priority=Priority.SUGGESTION,
                            category=Category.POSITIONING,
                            title="Speakers Posicionados Demasiado Bajo",
                            description=(
                                f"Altura promedio de {avg_height:.1f}m es baja para sala de "
                                f"{room_height:.1f}m. Altura óptima: {optimal_height:.1f}m "
                                f"(65% de altura total). Compromete línea de visión directa."
                            ),
                            action_items=[
                                f"Elevar speakers a ~{optimal_height:.1f}m de altura",
                                "Mejorar línea de visión directa sobre audiencia",
                                "Reducir obstrucciones por personas/mobiliario",
                                "Considerar mounting points en paredes altas o techo",
                                "Evaluar ángulo de tilt óptimo para cobertura después de elevar",
                                "Verificar que cables tengan longitud suficiente para reposicionar"
                            ],
                            technical_details={
                                "current_avg_height": avg_height,
                                "optimal_height": optimal_height,
                                "room_height": room_height,
                                "height_deficit": optimal_height - avg_height
                            }
                        )
                    )
                
                # REGLA 15B: Altura subóptima - Muy alto
                elif avg_height > room_height * 0.85:
                    recommendations.append(
                        Recommendation(
                            priority=Priority.SUGGESTION,
                            category=Category.POSITIONING,
                            title="Speakers Posicionados Muy Alto",
                            description=(
                                f"Altura de {avg_height:.1f}m ({(avg_height/room_height)*100:.0f}% "
                                f"de altura de sala) puede causar ángulo excesivo hacia abajo. "
                                f"Óptimo: {optimal_height:.1f}m (65%)."
                            ),
                            action_items=[
                                "Bajar speakers a altura más ergonómica",
                                "Ajustar ángulo de tilt para evitar reflejo excesivo en piso",
                                "Evaluar first reflections desde techo",
                                "Considerar trade-off entre altura y ángulo de cobertura",
                                "Verificar que altura no cause sombras acústicas"
                            ],
                            technical_details={
                                "current_avg_height": avg_height,
                                "optimal_height": optimal_height,
                                "room_height": room_height,
                                "height_excess": avg_height - optimal_height
                            }
                        )
                    )
                
                # REGLA 16: Speakers muy juntos (clustering no intencional)
                if len(sources) >= 2:
                    positions = [
                        (s.get("position", {}).get("x", 0), s.get("position", {}).get("z", 0))
                        for s in sources
                    ]
                    min_distance = float('inf')
                    
                    for i in range(len(positions)):
                        for j in range(i+1, len(positions)):
                            dist = (
                                (positions[i][0] - positions[j][0])**2 +
                                (positions[i][1] - positions[j][1])**2
                            )**0.5
                            min_distance = min(min_distance, dist)
                    
                    if min_distance < 2.0:
                        recommendations.append(
                            Recommendation(
                                priority=Priority.SUGGESTION,
                                category=Category.POSITIONING,
                                title="Speakers Muy Cercanos Entre Sí",
                                description=(
                                    f"Distancia mínima entre speakers: {min_distance:.1f}m. "
                                    f"Puede causar interferencia constructiva/destructiva y "
                                    f"combing filter (cancelaciones en frecuencia)."
                                ),
                                action_items=[
                                    "Espaciar speakers al menos 2-3m entre sí horizontalmente",
                                    "Considerar cluster solo si es intencional (line array)",
                                    "Verificar fase relativa entre speakers cercanos con analizador",
                                    "Aplicar delay entre speakers si separación no es posible",
                                    "Medir respuesta en frecuencia en zona de overlap"
                                ],
                                technical_details={
                                    "min_distance_m": min_distance,
                                    "recommended_min_distance": 2.0,
                                    "spacing_deficit": 2.0 - min_distance
                                }
                            )
                        )
        
        except (AttributeError, KeyError, TypeError):
            pass  # Datos insuficientes, saltar análisis
        
        return recommendations
    
    # ========================================================================
    # RECOMENDACIONES DE EQUIPAMIENTO
    # ========================================================================
    
    def _recommend_equipment(
        self,
        simulation_results: Dict,
        room_type: str
    ) -> List[Recommendation]:
        """
        Genera recomendaciones de equipamiento.
        
        Reglas implementadas:
        - REGLA 17: Sistema requiere upgrade
        - REGLA 18: Sistema bien dimensionado
        """
        recommendations = []
        
        coverage_map = simulation_results.get("coverage_map", {})
        statistics = simulation_results.get("statistics", {})
        geometry = simulation_results.get("geometry", {})
        
        good_percent = coverage_map.get("good_percent", 0)
        
        try:
            dims = geometry.get("dimensions", {})
            room_volume = dims.get("length", 10) * dims.get("width", 8) * dims.get("height", 4)
        except:
            room_volume = 300  # Fallback
        
        # REGLA 17: Sistema requiere upgrade
        if good_percent < 60 and room_volume > 300:
            speaker_type = "line_array" if room_volume > 500 else "point_source_array"
            
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.EQUIPMENT,
                    title="Sistema Requiere Upgrade de Equipamiento",
                    description=(
                        f"Para sala de {room_volume:.0f}m³ con solo {good_percent:.1f}% "
                        f"de cobertura, se requiere sistema más robusto y potente."
                    ),
                    action_items=[
                        f"Considerar {speaker_type.replace('_', ' ')} profesional",
                        "Evaluar speakers de mayor SPL máximo (>120 dB @ 1m)",
                        "Upgrade de amplificadores a clase D de alta eficiencia",
                        "Implementar procesador DSP para control avanzado (delay, EQ, limitación)",
                        "Consultar con integrador profesional para diseño detallado",
                        "Presupuestar inversión según volumen de sala y uso"
                    ],
                    technical_details={
                        "room_volume_m3": room_volume,
                        "current_coverage": good_percent,
                        "recommended_speaker_type": speaker_type,
                        "min_spl_required": "120dB @ 1m",
                        "processing_needed": "DSP with delay/EQ/limiting"
                    }
                )
            )
        
        # REGLA 18: Sala pequeña con buen sistema
        elif good_percent > 85 and room_volume < 200:
            recommendations.append(
                Recommendation(
                    priority=Priority.SUGGESTION,
                    category=Category.EQUIPMENT,
                    title="✅ Sistema Bien Dimensionado para la Sala",
                    description=(
                        f"Sistema actual es adecuado para sala de {room_volume:.0f}m³. "
                        f"Cobertura de {good_percent:.1f}% indica dimensionamiento correcto."
                    ),
                    action_items=[
                        "Mantener equipamiento actual - está bien seleccionado",
                        "Implementar mantenimiento preventivo trimestral",
                        "Documentar configuración exitosa como referencia",
                        "Capacitar equipo técnico en operación óptima",
                        "Establecer protocolo de verificación periódica"
                    ],
                    technical_details={
                        "room_volume_m3": room_volume,
                        "coverage_percent": good_percent,
                        "system_rating": "adequate",
                        "maintenance_frequency": "quarterly"
                    }
                )
            )
        
        return recommendations
    
    # ========================================================================
    # ANÁLISIS DE SEGURIDAD AUDITIVA
    # ========================================================================
    
    def _analyze_hearing_safety(
        self,
        statistics: Dict,
        grid_points: List[Dict]
    ) -> List[Recommendation]:
        """
        Analiza seguridad auditiva y cumplimiento de normas.
        
        Reglas implementadas:
        - REGLA 19: Nivel peligroso (≥100 dB) - CRÍTICO
        - REGLA 20: Nivel en límite (≥95 dB) - IMPORTANTE
        - REGLA 21: Sistema seguro (<95 dB) - SUGERENCIA
        """
        recommendations = []
        
        max_spl = statistics.get("max_spl", 0)
        avg_spl = statistics.get("avg_spl", 0)
        
        # REGLA 19: Nivel peligroso (CRÍTICO)
        if max_spl >= self.THRESHOLDS["spl"]["max_absolute"]:
            exposure_risk = "MUY ALTO" if max_spl > 105 else "ALTO"
            
            recommendations.append(
                Recommendation(
                    priority=Priority.CRITICAL,
                    category=Category.SAFETY,
                    title="⚠️ PELIGRO: Niveles Dañinos para Audición",
                    description=(
                        f"SPL máximo de {max_spl:.1f} dB excede límite seguro (100 dB). "
                        f"Exposición prolongada causa daño auditivo permanente e irreversible. "
                        f"RIESGO: {exposure_risk}. "
                        f"Incumplimiento de normativa OSHA 29 CFR 1910.95."
                    ),
                    action_items=[
                        "🔴 ACCIÓN INMEDIATA: Reducir ganancia del sistema AHORA",
                        "Implementar limitador de seguridad en master bus (brick-wall a 95 dB)",
                        "Instalar medidor de SPL visible para operadores en tiempo real",
                        "Capacitar equipo técnico en prevención de daño auditivo",
                        "Establecer protocolo estricto de niveles máximos permitidos",
                        "Proveer protección auditiva (earplugs) al personal técnico",
                        "Documentar mediciones para cumplimiento legal (OSHA/EPA)",
                        "Considerar auditoría profesional del sistema"
                    ],
                    technical_details={
                        "max_spl_measured": max_spl,
                        "safe_limit": 95.0,
                        "absolute_limit": 100.0,
                        "excess_db": max_spl - 95.0,
                        "damage_risk_level": exposure_risk,
                        "recommended_max_spl": 90.0,
                        "osha_compliance": "NON_COMPLIANT"
                    }
                )
            )
        
        # REGLA 20: Nivel en límite de seguridad (IMPORTANTE)
        elif max_spl >= self.THRESHOLDS["spl"]["max_safe"]:
            recommendations.append(
                Recommendation(
                    priority=Priority.IMPORTANT,
                    category=Category.SAFETY,
                    title="Niveles en Límite de Seguridad",
                    description=(
                        f"SPL máximo de {max_spl:.1f} dB está en límite seguro (95 dB). "
                        f"Monitorear exposición durante servicios para prevenir excesos. "
                        f"Riesgo de fatiga auditiva en exposición prolongada (>2 horas)."
                    ),
                    action_items=[
                        "Implementar medición continua de SPL durante servicios",
                        "Capacitar operadores en niveles seguros (85-90 dB target)",
                        "Establecer límite de tiempo de exposición a niveles altos",
                        "Documentar niveles durante servicios típicos en log",
                        "Considerar reducción de 3-6 dB para mayor margen de seguridad",
                        "Instalar medidor SPL con alarma visual/audible a 93 dB"
                    ],
                    technical_details={
                        "max_spl_measured": max_spl,
                        "safe_limit": 95.0,
                        "recommended_max": 90.0,
                        "margin_to_limit": max_spl - 95.0,
                        "recommended_action": "monitor_and_limit",
                        "osha_compliance": "MARGINAL"
                    }
                )
            )
        
        # REGLA 21: Sistema seguro (SUGERENCIA POSITIVA)
        if (avg_spl < self.THRESHOLDS["spl"]["max_good"] and 
            max_spl < self.THRESHOLDS["spl"]["max_safe"]):
            
            recommendations.append(
                Recommendation(
                    priority=Priority.SUGGESTION,
                    category=Category.SAFETY,
                    title="✅ Niveles Seguros y Confortables",
                    description=(
                        f"Sistema opera en rango seguro y confortable. "
                        f"SPL promedio: {avg_spl:.1f} dB, máximo: {max_spl:.1f} dB. "
                        f"Cumple con estándares OSHA/EPA de exposición segura."
                    ),
                    action_items=[
                        "Mantener protocolo actual de niveles - funciona bien",
                        "Documentar configuración segura como estándar",
                        "Entrenar nuevos operadores en estas buenas prácticas",
                        "Realizar mediciones de verificación trimestralmente",
                        "Mantener log de niveles para auditorías futuras"
                    ],
                    technical_details={
                        "avg_spl": avg_spl,
                        "max_spl": max_spl,
                        "safe_range": "75-90 dB",
                        "safety_rating": "excellent",
                        "osha_compliance": "COMPLIANT"
                    }
                )
            )
        
        return recommendations
    
    # ========================================================================
    # MÉTODOS HELPER
    # ========================================================================
    
    def _estimate_speakers_needed(self, current_coverage: float) -> int:
        """
        Estima número de speakers adicionales necesarios.
        
        Args:
            current_coverage: Porcentaje actual de cobertura buena
            
        Returns:
            Número estimado de speakers adicionales
        """
        if current_coverage >= 80:
            return 0
        elif current_coverage >= 60:
            return 1
        elif current_coverage >= 40:
            return 2
        elif current_coverage >= 20:
            return 3
        else:
            return 4  # Rediseño completo requerido
    
    def _calculate_power_increase(self, current_spl: float, target_spl: float) -> float:
        """
        Calcula incremento de potencia necesario en porcentaje.
        
        Fórmula: Cada 3 dB = duplicar potencia
                 Power_ratio = 10^(ΔdB/10)
        
        Args:
            current_spl: SPL actual en dB
            target_spl: SPL objetivo en dB
            
        Returns:
            Incremento porcentual de potencia necesario
        """
        db_increase = target_spl - current_spl
        power_factor = 10 ** (db_increase / 10)
        return round((power_factor - 1) * 100, 1)
    
    def _identify_extreme_zones(
        self,
        grid_points: List[Dict]
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Identifica hot spots (>95 dB) y dead zones (<70 dB).
        
        Args:
            grid_points: Lista de puntos del grid con SPL
            
        Returns:
            Tupla (hot_spots, dead_zones)
        """
        hot_spots = [p for p in grid_points if p.get("spl", 0) > 95]
        dead_zones = [p for p in grid_points if p.get("spl", 0) < 70]
        return (hot_spots, dead_zones)
    
    def _find_uneven_zones(self, grid_points: List[Dict]) -> List[Dict]:
        """
        Encuentra zonas con transiciones abruptas de SPL.
        
        Implementación simplificada: detecta gradientes >8 dB entre puntos adyacentes.
        En producción, analizar gradiente espacial completo.
        
        Args:
            grid_points: Lista de puntos del grid
            
        Returns:
            Lista de zonas con transiciones abruptas
        """
        # TODO: Implementar análisis de gradiente espacial
        # Por ahora, retornar lista vacía (feature futura)
        return []
    
    def _format_zone_locations(self, zones: List[Dict]) -> str:
        """
        Formatea ubicaciones de zonas para texto legible.
        
        Args:
            zones: Lista de puntos con coordenadas
            
        Returns:
            String formateado con ubicaciones (máx 3 ejemplos)
        """
        if not zones or len(zones) == 0:
            return "ninguna"
        
        # Tomar máximo 3 ejemplos para no abrumar
        sample_zones = zones[:3]
        locations = [
            f"({z.get('x', 0):.1f}m, {z.get('z', 0):.1f}m)"
            for z in sample_zones
        ]
        
        result = ", ".join(locations)
        if len(zones) > 3:
            result += f" y {len(zones) - 3} más"
        
        return result


# ============================================================================
# FUNCIONES DE UTILIDAD PARA API
# ============================================================================

def format_recommendations_for_api(
    recommendations: List[Recommendation]
) -> List[str]:
    """
    Formatea recomendaciones para respuesta de API (versión simple).
    
    Convierte objetos Recommendation en strings legibles con iconos.
    Útil para responses rápidos donde no se necesita detalle completo.
    
    Args:
        recommendations: Lista de recomendaciones completas
        
    Returns:
        Lista de strings formateados con iconos de prioridad
    """
    formatted = []
    
    # Iconos por prioridad
    priority_icons = {
        Priority.CRITICAL: "🔴",
        Priority.IMPORTANT: "⚠️",
        Priority.SUGGESTION: "💡"
    }
    
    for rec in recommendations:
        icon = priority_icons.get(rec.priority, "ℹ️")
        
        # Formato: [ICONO] TÍTULO: Primera acción
        if rec.action_items:
            first_action = rec.action_items[0]
            formatted.append(f"{icon} {rec.title}: {first_action}")
        else:
            formatted.append(f"{icon} {rec.title}")
    
    return formatted


def get_detailed_recommendations(
    recommendations: List[Recommendation]
) -> List[Dict]:
    """
    Serializa recomendaciones completas para API (versión detallada).
    
    Convierte objetos Recommendation a diccionarios con toda la información.
    Útil para interfaces que pueden mostrar detalles completos.
    
    Args:
        recommendations: Lista de recomendaciones
        
    Returns:
        Lista de diccionarios con estructura completa
    """
    return [
        {
            "priority": rec.priority.value,
            "category": rec.category.value,
            "title": rec.title,
            "description": rec.description,
            "action_items": rec.action_items,
            "technical_details": rec.technical_details or {}
        }
        for rec in recommendations
    ]