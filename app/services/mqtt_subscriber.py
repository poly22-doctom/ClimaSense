"""Subscriber MQTT: recebe a telemetria publicada pelo ESP32 e grava no banco.

Fluxo: ESP32 --(MQTT, JSON)--> broker --> este subscriber --> validação (Pydantic) --> filtro de
outliers --> banco relacional. A mesma validação e o mesmo `ingest()` da API HTTP são reutilizados,
então os dois caminhos (HTTP e MQTT) seguem as mesmas regras.
"""
import json
import logging
from typing import Callable

from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.schemas.reading import ReadingIn
from app.services import readings as svc

log = logging.getLogger("app.mqtt")
# O uvicorn só mostra logs de nível WARNING para cima dos nossos módulos. Este logger próprio exibe também
# as confirmações de gravação ("leitura gravada"), úteis para acompanhar (e mostrar no vídeo) o fluxo MQTT -> banco.
if not log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False


def handle_message(session_factory: Callable[[], Session], settings: Settings, payload: bytes) -> str:
    """Processa uma mensagem. Devolve: 'created' | 'duplicate' | 'invalid' | 'unknown_station'.
    Nunca levanta exceção: uma mensagem ruim não pode derrubar o subscriber."""
    try:
        data = json.loads(payload.decode("utf-8"))
        reading_in = ReadingIn.model_validate(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        log.warning("MQTT: mensagem descartada (JSON inválido).")
        return "invalid"
    except ValidationError as exc:
        campos = ", ".join(".".join(str(x) for x in e["loc"]) for e in exc.errors())
        log.warning("MQTT: mensagem descartada (validação falhou em: %s).", campos)
        return "invalid"
    try:
        with session_factory() as db:
            _, created = svc.ingest(db, reading_in, settings)
    except svc.UnknownStation:
        log.warning("MQTT: estação '%s' não cadastrada.", reading_in.station_id)
        return "unknown_station"
    except Exception:  # erro de banco etc.: registra e segue assinando
        log.exception("MQTT: falha ao gravar a leitura.")
        return "invalid"
    status = "created" if created else "duplicate"
    log.info("MQTT: leitura %s no banco (estação %s).", "gravada" if created else "duplicada (ignorada)", reading_in.station_id)
    return status


def start_subscriber(session_factory: sessionmaker, settings: Settings):
    """Conecta ao broker e assina o tópico em uma thread de fundo. Devolve o client (ou None)."""
    try:
        import paho.mqtt.client as mqtt
    except ImportError:  # pragma: no cover
        log.error("MQTT_ENABLED=true mas 'paho-mqtt' não está instalado (pip install paho-mqtt).")
        return None

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if settings.mqtt_username:
        client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
    if settings.mqtt_tls:
        client.tls_set()

    def on_connect(c, userdata, flags, reason_code, properties=None):
        if reason_code == 0:
            c.subscribe(settings.mqtt_topic, qos=1)  # reassina a cada reconexão
            log.warning("MQTT conectado a %s:%s, assinando '%s'.", settings.mqtt_host, settings.mqtt_port,
                        settings.mqtt_topic)
        else:
            log.error("MQTT: conexão recusada (%s).", reason_code)

    def on_message(c, userdata, msg):
        handle_message(session_factory, settings, msg.payload)

    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    try:
        client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=60)
        client.loop_start()
    except Exception:
        log.exception("MQTT: não foi possível iniciar a conexão.")
        return None
    return client


def stop_subscriber(client) -> None:
    if client is not None:
        client.loop_stop()
        client.disconnect()