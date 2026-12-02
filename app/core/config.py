"""Configuração da aplicação, lida de variáveis de ambiente / arquivo .env."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True)

    app_env: str = "development"
    database_url: str = "sqlite:///./weather.db"

    station_id: str = "estacao_01"
    station_name: str = "Estação Meteorológica e Ambiental"
    station_location: str = "Localização não configurada"
    timezone: str = "America/Sao_Paulo"
    # Posição da estação (graus decimais, WGS84). Vazio = mapa desativado.
    station_latitude: float | None = Field(default=None, ge=-90, le=90)
    station_longitude: float | None = Field(default=None, ge=-180, le=180)
    station_coverage_km: float = Field(default=5.0, gt=0, le=500)  # raio da área de cobertura

    station_api_key: str = ""
    admin_api_key: str = ""
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"

    demo_mode: bool = True
    simulation_interval_seconds: int = 300
    simulation_backfill_days: int = 30
    refresh_seconds: int = 30

    # --- MQTT (o ESP32 publica; o backend assina e grava no banco) ---
    mqtt_enabled: bool = False
    mqtt_host: str = "broker.hivemq.com"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_tls: bool = False
    # Broker público é aberto: use um prefixo único no tópico (ex.: climasense/<seu-grupo>/telemetry).
    mqtt_topic: str = "climasense/estacao_01/telemetry"

    # --- Tratamento de dados (outliers) ---
    outlier_filter_enabled: bool = True
    outlier_window: int = 10        # nº de leituras anteriores usadas como referência
    outlier_min_history: int = 5    # sem histórico suficiente nada é descartado
    outlier_mad_k: float = 4.0      # limite = k * MAD robusto (desvio absoluto mediano)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
