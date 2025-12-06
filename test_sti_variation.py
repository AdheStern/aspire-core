#!/usr/bin/env python3
"""
Test de diagnóstico: ¿Por qué STI es constante?

Genera RIRs sintéticos diferentes y verifica si STI varía.
"""

import numpy as np
import sys
import os

# Agregar path al proyecto (compatible Windows/Linux)
current_dir = os.path.dirname(os.path.abspath(__file__))
app_dir = os.path.join(current_dir, 'app')
sys.path.insert(0, app_dir)

# Importar función STI
from core.acoustics.intelligibility import calculate_sti_from_rir

def generate_synthetic_rir(rt60: float, fs: int = 16000, duration: float = 2.0) -> np.ndarray:
    """
    Genera RIR sintético con RT60 específico.
    
    Args:
        rt60: Tiempo de reverberación en segundos
        fs: Frecuencia de muestreo
        duration: Duración del RIR
    
    Returns:
        RIR sintético con decaimiento exponencial
    """
    n_samples = int(duration * fs)
    t = np.arange(n_samples) / fs
    
    # Impulso directo
    rir = np.zeros(n_samples)
    rir[100] = 1.0  # Sonido directo @ 6.25ms
    
    # Reflexiones tempranas (primeros 50ms)
    early_samples = int(0.050 * fs)
    n_early = 20
    for i in range(n_early):
        delay = int(np.random.uniform(0.005, 0.050) * fs)
        energy = np.random.uniform(0.2, 0.6)
        rir[100 + delay] += energy
    
    # Decaimiento exponencial (campo reverberante)
    decay_constant = -6.91 / rt60
    reverb_start = 100 + early_samples
    
    for i in range(reverb_start, n_samples):
        time_from_direct = (i - 100) / fs
        decay = np.exp(decay_constant * time_from_direct)
        noise = np.random.randn() * 0.1
        rir[i] += noise * decay
    
    # Normalizar
    rir = rir / np.max(np.abs(rir))
    
    return rir

def test_sti_variation():
    """Prueba si STI varía con diferentes RIRs."""
    
    print("=" * 70)
    print("TEST: Variación STI con diferentes RT60")
    print("=" * 70)
    
    # Generar RIRs con diferentes RT60
    test_cases = [
        ("Sala seca (RT60=0.5s)", 0.5),
        ("Sala normal (RT60=1.0s)", 1.0),
        ("Sala media (RT60=1.5s)", 1.5),
        ("Sala reverberante (RT60=2.5s)", 2.5),
    ]
    
    results = []
    
    for name, rt60 in test_cases:
        print(f"\n{name}:")
        print(f"  Generando RIR con RT60={rt60:.1f}s...")
        
        rir = generate_synthetic_rir(rt60, fs=16000)
        
        print(f"  Calculando STI...")
        try:
            sti_result = calculate_sti_from_rir(rir, fs=16000)
            
            sti_value = sti_result.sti_value
            c50_db = sti_result.c50_db
            alcons = sti_result.alcons_percent
            
            print(f"  ✅ STI = {sti_value:.3f}")
            print(f"     C50 = {c50_db:.1f} dB")
            print(f"     ALcons = {alcons:.1f}%")
            print(f"     Rating = {sti_result.sti_rating}")
            
            results.append({
                "name": name,
                "rt60": rt60,
                "sti": sti_value,
                "c50": c50_db
            })
            
        except Exception as e:
            print(f"  ❌ ERROR: {e}")
            import traceback
            traceback.print_exc()
            results.append({
                "name": name,
                "rt60": rt60,
                "sti": None,
                "c50": None
            })
    
    # Análisis de resultados
    print("\n" + "=" * 70)
    print("RESUMEN DE RESULTADOS")
    print("=" * 70)
    
    sti_values = [r["sti"] for r in results if r["sti"] is not None]
    
    if len(sti_values) == 0:
        print("❌ CRÍTICO: Todos los cálculos STI fallaron!")
        return False
    
    if len(set(sti_values)) == 1:
        print(f"❌ PROBLEMA DETECTADO: Todos los STI son idénticos = {sti_values[0]:.3f}")
        print("   Esto confirma que hay un bug en el cálculo STI.")
        print("\n   Posibles causas:")
        print("   1. _calculate_rt60_schroeder siempre retorna mismo valor")
        print("   2. _calculate_mtf_improved no usa correctamente el RIR")
        print("   3. Normalización está aplastando diferencias")
        return False
    
    sti_std = np.std(sti_values)
    sti_range = max(sti_values) - min(sti_values)
    
    print(f"✅ STI varía correctamente:")
    print(f"   Mínimo: {min(sti_values):.3f}")
    print(f"   Máximo: {max(sti_values):.3f}")
    print(f"   Rango: {sti_range:.3f}")
    print(f"   Desv. Std: {sti_std:.3f}")
    
    if sti_range < 0.05:
        print("\n⚠️  ADVERTENCIA: Rango muy pequeño (<0.05)")
        print("   STI debería variar más con RT60 tan diferentes.")
    
    # Tabla comparativa
    print("\n" + "-" * 70)
    print(f"{'Caso':<30} {'RT60':>8} {'STI':>8} {'C50':>8}")
    print("-" * 70)
    for r in results:
        sti_str = f"{r['sti']:.3f}" if r['sti'] else "ERROR"
        c50_str = f"{r['c50']:.1f}" if r['c50'] else "ERROR"
        print(f"{r['name']:<30} {r['rt60']:>8.1f} {sti_str:>8} {c50_str:>8}")
    print("-" * 70)
    
    return True

if __name__ == "__main__":
    print("Directorio actual:", os.getcwd())
    print("Directorio app:", os.path.join(os.getcwd(), 'app'))
    print()
    
    success = test_sti_variation()
    
    print("\n" + "=" * 70)
    if success:
        print("✅ DIAGNÓSTICO: Sistema STI funciona correctamente")
        print("\n💡 Si tu simulación real sigue dando STI constante:")
        print("   1. Los RIRs generados por ray tracing son demasiado similares")
        print("   2. Verifica que el código _generate_rir esté siendo ejecutado")
        print("   3. Limpia caché de Python y reinicia servidor")
    else:
        print("❌ DIAGNÓSTICO: Bug confirmado en cálculo STI")
        print("\n💡 Próximos pasos:")
        print("   1. Revisar _calculate_rt60_schroeder en intelligibility.py")
        print("   2. Agregar logging extensivo en _calculate_mtf_improved")
        print("   3. Verificar que el RIR no esté siendo sobre-normalizado")
    print("=" * 70)