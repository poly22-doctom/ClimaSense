"""Tratamento de dados: exclusão de outliers (mediana + MAD) e médias móveis.

Funções puras (sem banco), fáceis de testar e de explicar:

* Outlier: um valor é descartado se estiver muito longe da mediana das últimas leituras.
  A distância é medida em "MADs" (desvio absoluto mediano), que, ao contrário do desvio-padrão,
  não é distorcido pelo próprio pico que queremos detectar. Há também uma variação mínima absoluta
  por grandeza, para não descartar flutuações normais quando a série está muito estável (MAD ≈ 0).
* Média móvel: média simples das últimas `window` leituras (suaviza o ruído do ADC e do DHT22).
"""
from statistics import median

MAD_TO_SIGMA = 1.4826  # converte MAD em "equivalente a desvio-padrão" para dados normais

# Variação mínima (em relação à mediana) para um valor poder ser considerado outlier.
MIN_ABS_DELTA: dict[str, float] = {
    "temperature_c": 8.0,
    "humidity_pct": 25.0,
    "pressure_hpa": 15.0,
    "bmp280_temperature_c": 8.0,
    "mq135_raw": 1500.0,
    "ldr_raw": 2500.0,
}
# Sensor responsável por cada grandeza (para registrar a falha em `sensor_errors`).
FIELD_SENSOR: dict[str, str] = {
    "temperature_c": "dht22", "humidity_pct": "dht22",
    "pressure_hpa": "bmp280", "bmp280_temperature_c": "bmp280",
    "mq135_raw": "mq135", "ldr_raw": "ldr",
}
SENSOR_FIELDS: dict[str, tuple[str, ...]] = {
    "dht22": ("temperature_c", "humidity_pct"),
    "bmp280": ("pressure_hpa", "bmp280_temperature_c"),
    "mq135": ("mq135_raw",),
    "ldr": ("ldr_raw",),
}


def mad(values: list[float]) -> float:
    """Desvio absoluto mediano: mediana de |x - mediana(x)|."""
    m = median(values)
    return median(abs(v - m) for v in values)


def is_outlier(value: float, history: list[float], min_abs_delta: float, k: float = 4.0,
               min_history: int = 5) -> bool:
    """True se `value` destoa do histórico. Com histórico curto nunca descarta (não há referência)."""
    if len(history) < min_history:
        return False
    limit = max(k * MAD_TO_SIGMA * mad(history), min_abs_delta)
    return abs(value - median(history)) > limit


def moving_average(values: list[float | None], window: int) -> list[float | None]:
    """Média móvel simples. Posições sem leitura (None) continuam None; nada é inventado."""
    if window < 1:
        raise ValueError("window deve ser >= 1")
    out: list[float | None] = []
    for i, v in enumerate(values):
        if v is None:
            out.append(None)
            continue
        part = [x for x in values[max(0, i - window + 1): i + 1] if x is not None]
        out.append(round(sum(part) / len(part), 2))
    return out


def filter_outliers(values: dict[str, float | None], history: dict[str, list[float]], k: float,
                    min_history: int) -> tuple[dict[str, float | None], list[str]]:
    """Devolve (valores filtrados, campos descartados). Campo descartado vira None."""
    cleaned = dict(values)
    dropped: list[str] = []
    for field, delta in MIN_ABS_DELTA.items():
        v = values.get(field)
        if v is not None and is_outlier(v, history.get(field, []), delta, k, min_history):
            cleaned[field] = None
            dropped.append(field)
    return cleaned, dropped
