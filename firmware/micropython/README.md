# Firmware MicroPython (ESP32) — passo a passo

Lê DHT22, BMP280, MQ-135, LDR e pluviômetro e publica um JSON por **MQTT**.

## 1. Instalar o MicroPython no ESP32 (uma vez)

1. Instale o **Thonny** (https://thonny.org).
2. Conecte o ESP32 por USB. Em **Tools → Options → Interpreter** escolha **MicroPython (ESP32)** e a porta COM da placa
   (no Gerenciador de Dispositivos, o chip CH340/CH9102/CP210x).
3. Clique em **Install or update MicroPython (esptool)**, escolha a família **ESP32**, a última versão estável e **Install**.
   (Isso apaga o firmware C++ que estava na placa; dá para regravar depois pelo Arduino IDE.)
4. Reinicie e confira que o Shell do Thonny mostra o prompt `>>>`.

## 2. Instalar a biblioteca MQTT

No Shell do Thonny (a placa precisa estar com Wi-Fi), ou em **Tools → Manage packages** procurando `micropython-umqtt.simple`:

```python
import network, time
w = network.WLAN(network.STA_IF); w.active(True); w.connect("SUA_REDE", "SUA_SENHA"); time.sleep(8)
import mip
mip.install("umqtt.simple")
```

## 3. Configurar e enviar os arquivos

1. Copie `config.example.py` para **`config.py`** e preencha Wi-Fi, `MQTT_TOPIC` (único para o seu grupo) e `STATION_ID`.
   O `config.py` está no `.gitignore` e **não** deve ir para o GitHub.
2. No Thonny, **View → Files**. Selecione os arquivos no painel do computador, clique com o botão direito e **Upload to /**:
   `main.py`, `bmp280.py` e `config.py`.
3. Reinicie a placa (botão EN) ou clique em **Run** com o `main.py` aberto.

## 4. O que aparece no Shell (use no vídeo)

```
I2C scan: ['0x76']
BMP280: ok
Conectando ao Wi-Fi ...
Wi-Fi conectado. IP: 192.168.x.x
MQTT conectado a broker.hivemq.com topico climasense/grupo-xyz/telemetry
MQ135 raw=1800 (AO ~ 2.42 V no sensor)
Publicando: {"station_id": "estacao_01", "source": "hardware", "temperature_c": 27.9, ...}
OK: publicado.
```

## 5. Servidor

No `.env` do backend: `MQTT_ENABLED=true`, `MQTT_HOST=broker.hivemq.com`, `MQTT_PORT=1883` e o **mesmo `MQTT_TOPIC`** do `config.py`.
Suba com `uvicorn app.main:app --port 8000`. No log deve aparecer `MQTT conectado ... assinando '<tópico>'` e, a cada publicação, `MQTT: leitura created`.

## Pluviômetro

Ligue um terminal do reed switch ao **GPIO27** e o outro ao **GND** (pull-up interno). Cada basculada vale `MM_POR_BASCULADA` mm
(0,28 por padrão; confira o datasheet do seu pluviômetro). Sem o sensor real, encostar dois fios (ou apertar um botão) simula uma basculada.

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| `ImportError: no module named 'umqtt'` | Faltou o passo 2 |
| `ImportError: no module named 'config'` | Faltou enviar `config.py` para a placa |
| `I2C scan: []` | SDA/SCL trocados ou BMP280 sem alimentação 3,3 V |
| `MQTT ... Erro` | Sem internet no Wi-Fi/hotspot, ou porta 1883 bloqueada na rede |
| O painel não atualiza | Tópico diferente entre `config.py` e `.env`, ou `MQTT_ENABLED=false` |
