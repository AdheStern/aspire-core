# app/config.py

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_name: str = "ASPIRE Simulation API"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    
    # Configuración acústica
    default_temperature: float = 20.0
    default_humidity: float = 50.0
    frequency_bands: str = "125,250,500,1000,2000,4000"
    
    # Configuración pyroomacoustics
    fs: int = 16000  # Sample rate
    max_order: int = 10  # Máximo orden de reflexiones
    
    class Config:
        env_file = ".env"

settings = Settings()