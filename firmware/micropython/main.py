"""ClimaSense — firmware MicroPython (ESP32). Lê 5 sensores e publica JSON por MQTT.

Sensores: DHT22 (temp/umidade), BMP280 (pressão, I2C), MQ-135 (gases, ADC + divisor de tensão),
LDR (luminosidade, ADC) e pluviômetro de báscula (interrupção externa + debounce).
Alimentação: lógica e sensores 3,3 V; MQ-135 (aquecedor) em 5 V, com divisor de tensão na saída AO.
"""
import time

import dht
import machine
import network
import ujson
from machine import ADC, I2C, Pin
from umqtt.simple import MQTTClient

import config
from bmp280 import BMP280

# ---------------- Pluviômetro: interrupção externa + debounce ----------------
_tips = 0
_last_tip_ms = 0


def _on_tip(pin):
    """Rotina de interrupção (ISR): curta e sem alocar memória. Conta uma basculada por pulso válido."""
    global _tips, _last_tip_ms
    now = time.ticks_ms()
    if time.ticks_diff(now, _last_tip_ms) > config.DEBOUNCE_MS:  # debounce: ignora repique do contato
        _tips += 1
        _last_tip_ms = now


def take_rain_mm():
    """Devolve a chuva (mm) desde a última chamada e zera o contador (com interrupções desligadas)."""
    global _tips
    state = machine.disable_irq()
    n, _tips = _tips, 0
    machine.enable_irq(state)
    return round(n * config.MM_POR_BASCULADA, 2)


rain_pin = Pin(config.PIN_RAIN, Pin.IN, Pin.PULL_UP)
rain_pin.irq(trigger=Pin.IRQ_FALLING, handler=_on_tip)

# ---------------- Sensores ----------------
dht_sensor = dht.DHT22(Pin(config.PIN_DHT))


def _adc(pin_no):
    adc = ADC(Pin(pin_no))
    adc.atten(ADC.ATTN_11DB)      # faixa ~0–3,3 V
    adc.width(ADC.WIDTH_12BIT)    # 0..4095
    return adc


mq135_adc = _adc(config.PIN_MQ135)
ldr_adc = _adc(config.PIN_LDR)


def read_adc_avg(adc, samples=16):
    """Média de várias amostras: reduz o ruído do ADC do ESP32."""
    total = 0
    for _ in range(samples):
        total += adc.read()
        time.sleep_ms(5)
    return total // samples


def init_bmp280():
    try:
        i2c = I2C(0, scl=Pin(config.PIN_SCL), sda=Pin(config.PIN_SDA), freq=100000)
        found = i2c.scan()
        print("I2C scan:", [hex(a) for a in found])
        for addr in (0x76, 0x77):
            if addr in found:
                return BMP280(i2c, addr)
    except Exception as e:
        print("BMP280 erro:", e)
    return None


bmp = init_bmp280()
print("BMP280:", "ok" if bmp else "NAO encontrado")


def mq135_pin_to_ao_volts(raw):
    """Estima a tensão na saída AO do MQ-135 desfazendo o divisor: Vao = Vadc * (R1 + R2) / R2."""
    v_adc = raw / 4095 * 3.3
    return v_adc * (config.MQ135_R1 + config.MQ135_R2) / config.MQ135_R2


def build_payload():
    """Lê todos os sensores e monta o dicionário que será enviado em JSON.
    Sensor com falha NÃO envia valores e é listado em sensor_errors."""
    errors = []
    data = {"station_id": config.STATION_ID, "source": "hardware"}

    try:  # DHT22
        dht_sensor.measure()
        t, h = dht_sensor.temperature(), dht_sensor.humidity()
        if not (-40 <= t <= 80 and 0 <= h <= 100):
            raise ValueError("fora da faixa")
        data["temperature_c"], data["humidity_pct"] = round(t, 1), round(h, 1)
    except Exception as e:
        print("DHT22 falhou:", e)
        errors.append("dht22")

    try:  # BMP280
        if bmp is None:
            raise OSError("nao inicializado")
        bt, bp = bmp.read()
        if not (300 <= bp <= 1100 and -40 <= bt <= 85):
            raise ValueError("fora da faixa")
        data["pressure_hpa"], data["bmp280_temperature_c"] = round(bp, 1), round(bt, 1)
    except Exception as e:
        print("BMP280 falhou:", e)
        errors.append("bmp280")

    mq = read_adc_avg(mq135_adc)
    data["mq135_raw"] = mq
    ldr = read_adc_avg(ldr_adc)
    data["ldr_raw"] = 4095 - ldr if config.LDR_INVERTIDO else ldr
    data["rain_mm"] = take_rain_mm()
    data["sensor_errors"] = errors
    print("MQ135 raw=%d (AO ~ %.2f V no sensor)" % (mq, mq135_pin_to_ao_volts(mq)))
    return data


# ---------------- Wi-Fi e MQTT ----------------
wlan = network.WLAN(network.STA_IF)


def connect_wifi(timeout_s=20):
    wlan.active(True)
    if wlan.isconnected():
        return True
    print("Conectando ao Wi-Fi", config.WIFI_SSID, "...")
    wlan.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
    t0 = time.time()
    while not wlan.isconnected() and time.time() - t0 < timeout_s:
        time.sleep_ms(500)
    if wlan.isconnected():
        print("Wi-Fi conectado. IP:", wlan.ifconfig()[0])
        return True
    print("Falha no Wi-Fi.")
    return False


def connect_mqtt():
    client_id = b"climasense-" + machine.unique_id().hex().encode()
    client = MQTTClient(client_id, config.MQTT_HOST, port=config.MQTT_PORT,
                        user=config.MQTT_USER or None, password=config.MQTT_PASSWORD or None, keepalive=60)
    client.connect()
    print("MQTT conectado a", config.MQTT_HOST, "topico", config.MQTT_TOPIC)
    return client


def main():
    client = None
    failures = 0
    while True:
        try:
            if not connect_wifi():
                raise OSError("sem Wi-Fi")
            if client is None:
                client = connect_mqtt()
            payload = ujson.dumps(build_payload())
            print("Publicando:", payload)
            client.publish(config.MQTT_TOPIC, payload, qos=1)
            print("OK: publicado.")
            failures = 0
        except Exception as e:
            failures += 1
            print("Erro (%d):" % failures, e)
            try:
                if client:
                    client.disconnect()
            except Exception:
                pass
            client = None
            if failures >= 10:  # travou de vez: reinicia a placa
                machine.reset()
        time.sleep(config.INTERVAL_S)


main()
