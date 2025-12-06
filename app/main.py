# app/main.py

"""
Aplicación principal FastAPI.

Punto de entrada de la aplicación Aspire Acoustic Simulation API.
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_router

# ============================================================================
# CONFIGURACIÓN
# ============================================================================

def get_cors_origins():
    """
    Obtiene los orígenes permitidos desde variable de entorno.
    
    En producción, configurar ALLOWED_ORIGINS en Render con los dominios del frontend.
    Ejemplo: "https://aspire.vercel.app,https://app.aspire.com"
    
    Returns:
        Lista de orígenes permitidos para CORS
    """
    origins_str = os.getenv("ALLOWED_ORIGINS", "*")
    
    # Si es "*", permitir todos los orígenes (solo para desarrollo)
    if origins_str == "*":
        return ["*"]
    
    # Parsear lista separada por comas
    origins = [origin.strip() for origin in origins_str.split(",") if origin.strip()]
    
    return origins if origins else ["*"]


# ============================================================================
# APLICACIÓN
# ============================================================================

app = FastAPI(
    title="Aspire Acoustic Simulation API",
    description="""
    API REST para simulaciones acústicas en espacios cerrados.
    
    ## Características
    
    * **RT60**: Cálculo de tiempo de reverberación con 4 métodos (Sabine, Eyring, M-S, Pyroomacoustics)
    * **Ray Tracing**: Simulación física con trazado de rayos + STI
    * **Coverage**: Mapas de cobertura SPL con directividad avanzada
    * **STI Analysis**: Speech Transmission Index según IEC 60268-16
    * **Early Reflections**: Análisis de reflexiones tempranas, flutter echo, comb filtering
    * **Métricas ISO 3382**: RT60, EDT, C80, C50, D50, SPL
    * **Múltiples geometrías**: Box (rectangular) y Room2D (arbitraria)
    * **Materiales acústicos**: Base de datos extensible de coeficientes de absorción
    
    ## Endpoints Principales
    
    ### Simulación
    * `POST /api/v1/simulate/rt60` - Simulación RT60
    * `POST /api/v1/simulate/ray-tracing` - Simulación Ray Tracing
    * `POST /api/v1/simulate/coverage` - Simulación de cobertura SPL
    * `GET /api/v1/simulate/types` - Listar tipos de simulación
    * `GET /api/v1/simulate/health` - Health check
    
    ### Análisis
    * `POST /api/v1/analysis/rir` - Análisis avanzado de RIR
    * `POST /api/v1/analysis/sti/quick` - Cálculo rápido de STI
    
    ## Documentación
    
    * **Swagger UI**: `/docs`
    * **ReDoc**: `/redoc`
    * **OpenAPI Schema**: `/openapi.json`
    """,
    version="1.0.0",
    contact={
        "name": "Adhemar Claure",
        "email": "adhemarangelclaureflores@gmail.com"
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT"
    }
)

# ============================================================================
# MIDDLEWARE
# ============================================================================

# CORS - Configuración dinámica desde variables de entorno
cors_origins = get_cors_origins()

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# ROUTERS
# ============================================================================

# Incluir router principal de API v1
app.include_router(api_router, prefix="/api")

# ============================================================================
# ROOT ENDPOINT
# ============================================================================

@app.get("/", tags=["Root"])
async def root():
    """
    Endpoint raíz - Información de la API.
    
    Returns:
        Información básica y links útiles
    """
    return {
        "name": "Aspire Acoustic Simulation API",
        "version": "1.0.0",
        "status": "operational",
        "environment": os.getenv("ENVIRONMENT", "development"),
        "description": "API REST para simulaciones acústicas profesionales",
        "links": {
            "api": "/api/v1",
            "docs": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json",
            "health": "/health"
        }
    }


@app.get("/health", tags=["Health"])
async def health():
    """
    Health check global para Render y monitoreo.
    
    Render usa este endpoint para verificar que el servicio está funcionando.
    
    Returns:
        Status de la aplicación
    """
    return {
        "status": "healthy",
        "application": "aspire-acoustic-api",
        "version": "1.0.0",
        "environment": os.getenv("ENVIRONMENT", "development")
    }


# ============================================================================
# STARTUP / SHUTDOWN
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """
    Evento de inicio de la aplicación.
    
    Inicializa recursos, conexiones, simuladores, etc.
    """
    env = os.getenv("ENVIRONMENT", "development")
    port = os.getenv("PORT", "8000")
    
    print("=" * 80)
    print(f"🚀 Starting Aspire Acoustic Simulation API v1.0.0")
    print(f"🌍 Environment: {env}")
    print(f"🔌 Port: {port}")
    print("=" * 80)
    print("📊 Loading simulators...")
    
    # Importar simuladores para auto-registro
    try:
        from app.simulators import rt60, ray_tracing, coverage
        
        print("✅ RT60 Simulators loaded: Sabine, Eyring, Millington-Sette, Pyroomacoustics")
        print("✅ Ray Tracing Simulators loaded: Basic, Pyroomacoustics")
        print("✅ Coverage Simulator loaded")
        print("✅ STI Analysis Engine loaded")
        print("✅ Early Reflections Analyzer loaded")
    except Exception as e:
        print(f"⚠️  Warning loading simulators: {e}")
        print("   This is normal if running in minimal mode")
    
    print("=" * 80)
    print(f"🎯 API ready on port {port}")
    print(f"📖 Docs: /docs")
    print(f"🌐 CORS origins: {cors_origins}")
    print("=" * 80)


@app.on_event("shutdown")
async def shutdown_event():
    """
    Evento de cierre de la aplicación.
    
    Limpia recursos, cierra conexiones, etc.
    """
    print("=" * 80)
    print("👋 Shutting down Aspire Acoustic Simulation API...")
    print("=" * 80)


# ============================================================================
# EJECUCIÓN
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    # Configuración dinámica para desarrollo/producción
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    reload = os.getenv("ENVIRONMENT", "development") == "development"
    log_level = os.getenv("LOG_LEVEL", "info")
    
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload,
        log_level=log_level
    )