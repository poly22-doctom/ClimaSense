"""Tratamento de dados: outliers (mediana + MAD), média móvel, chuva e ingestão via MQTT."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import processing
from app.services.mqtt_subscriber import handle_message
from tests.conftest import make_settings, payload


# ---------- funções puras ----------
def test_mad_basico():
    assert processing.mad([1, 2, 3, 4, 100]) == 1  # mediana 3; desvios 2,1,0,1,97 -> mediana 1


def test_outlier_detecta_pico_e_ignora_variacao_normal():
    hist = [25.0, 25.2, 25.1, 25.3, 25.2, 25.1]
    assert processing.is_outlier(79.0, hist, min_abs_delta=8.0)
    assert not processing.is_outlier(26.5, hist, min_abs_delta=8.0)


def test_outlier_sem_historico_suficiente_nao_descarta():
    assert not processing.is_outlier(79.0, [25.0, 25.1], min_abs_delta=8.0, min_history=5)


def test_outlier_serie_perfeitamente_estavel_usa_variacao_minima():
    hist = [60.0] * 8  # MAD = 0: sem a variação mínima qualquer mudança seria "outlier"
    assert not processing.is_outlier(65.0, hist, min_abs_delta=25.0)
    assert processing.is_outlier(95.0, hist, min_abs_delta=25.0)


def test_media_movel_e_none():
    assert processing.moving_average([1, 2, 3, 4, 5], 3) == [1.0, 1.5, 2.0, 3.0, 4.0]
    assert processing.moving_average([1, None, 3], 2) == [1.0, None, 3.0]
    with pytest.raises(ValueError):
        processing.moving_average([1, 2], 0)


# ---------- via API ----------
def _seed(client, auth, n=6, **over):
    for i in range(n, 0, -1):
        r = client.post("/api/readings", json=payload(minutes_ago=i * 5, **over), headers=auth)
        assert r.status_code == 201


def test_api_descarta_outlier_e_mantem_demais_campos(client, auth):
    _seed(client, auth)
    r = client.post("/api/readings", json=payload(temperature_c=79.0), headers=auth)
    assert r.status_code == 201
    rd = r.json()["reading"]
    assert rd["temperature_c"] is None          # pico descartado
    assert rd["humidity_pct"] == 67.2           # o resto da leitura é preservado


def test_api_nao_descarta_sem_historico(client, auth):
    r = client.post("/api/readings", json=payload(temperature_c=79.0), headers=auth)
    assert r.json()["reading"]["temperature_c"] == 79.0


def test_filtro_pode_ser_desligado(tmp_path, auth):
    with TestClient(create_app(make_settings(tmp_path, outlier_filter_enabled=False))) as c:
        _seed(c, auth)
        r = c.post("/api/readings", json=payload(temperature_c=79.0), headers=auth)
        assert r.json()["reading"]["temperature_c"] == 79.0


def test_media_movel_endpoint(client, auth):
    for i, t in enumerate([20, 22, 24, 26]):
        client.post("/api/readings", json=payload(minutes_ago=(4 - i) * 5, temperature_c=t), headers=auth)
    d = client.get("/api/readings/moving-average", params={"window": 2}).json()
    assert [p["temperature_c"] for p in d["points"]] == [20.0, 21.0, 23.0, 25.0]


def test_chuva_acumulada(client, auth):
    for i in range(3):
        client.post("/api/readings", json=payload(minutes_ago=i * 2, rain_mm=0.28), headers=auth)
    d = client.get("/api/readings/rain").json()
    assert d["total_mm"] == 0.84 and d["readings"] == 3
    assert client.post("/api/readings", json=payload(rain_mm=-1), headers=auth).status_code == 422


def test_rain_em_sensor_errors_exige_ausencia_de_valor(client, auth):
    r = client.post("/api/readings", json=payload(rain_mm=0.2, sensor_errors=["rain"]), headers=auth)
    assert r.status_code == 422


# ---------- MQTT (lógica do subscriber, sem broker) ----------
def _mq(tmp_path):
    settings = make_settings(tmp_path)
    app = create_app(settings)
    return app, settings


def test_mqtt_mensagem_valida_invalida_e_duplicada(tmp_path):
    app, settings = _mq(tmp_path)
    with TestClient(app) as c:  # sobe o app (cria tabelas e a estação)
        sf = app.state.session_factory
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        msg = json.dumps({"station_id": "estacao_01", "timestamp": ts, "temperature_c": 24.0,
                          "humidity_pct": 55.0, "rain_mm": 0.28}).encode()
        assert handle_message(sf, settings, msg) == "created"
        assert handle_message(sf, settings, msg) == "duplicate"                     # reenvio idempotente
        assert handle_message(sf, settings, b"{nao e json") == "invalid"
        assert handle_message(sf, settings, b'{"station_id":"estacao_01","humidity_pct":150}') == "invalid"
        assert handle_message(sf, settings, b'{"station_id":"outra","temperature_c":20}') == "unknown_station"
        assert c.get("/api/readings", params={"source": "hardware"}).json()["total"] == 1
