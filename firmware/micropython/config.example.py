# Copie este arquivo para "config.py" (no ESP32) e preencha. config.py NÃO vai para o GitHub.

WIFI_SSID = "NOME_DA_REDE"
WIFI_PASSWORD = "SENHA_DA_REDE"

# Broker MQTT. O público HiveMQ não precisa de conta (e funciona com o hotspot do celular, sem depender de IP do PC).
MQTT_HOST = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_USER = ""
MQTT_PASSWORD = ""
# Broker público é aberto a todos: troque "grupo-xyz" por algo único e use o MESMO valor em MQTT_TOPIC no .env do servidor.
MQTT_TOPIC = "climasense/grupo-xyz/telemetry"

STATION_ID = "estacao_01"        # igual ao STATION_ID do .env do servidor
INTERVAL_S = 30                  # intervalo entre publicações

# --- Pinos (ESP32 DevKit) ---
PIN_DHT = 4
PIN_SDA = 21
PIN_SCL = 22
PIN_MQ135 = 34                   # ADC1, somente entrada
PIN_LDR = 35                     # ADC1, somente entrada
PIN_RAIN = 27                    # reed switch do pluviômetro (outro lado no GND; pull-up interno)

# --- MQ-135: divisor de tensão (AO -> R1 -> GPIO34 -> R2 -> GND) ---
# Vout = Vin * R2 / (R1 + R2). Com Vin = 5 V (máx. do AO), R1 = 10 kΩ e R2 = 15 kΩ: 5 * 15/25 = 3,0 V (< 3,3 V do ESP32).
MQ135_R1 = 10000
MQ135_R2 = 15000

LDR_INVERTIDO = False            # True se o módulo der valor ALTO no escuro

# --- Pluviômetro de báscula ---
MM_POR_BASCULADA = 0.28          # mm de chuva por basculada (confira o datasheet do seu pluviômetro)
DEBOUNCE_MS = 200                # ignora pulsos mais próximos que isso (repique do contato)
