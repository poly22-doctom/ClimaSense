
#include <WiFi.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_BMP280.h>
#include <DHT.h>

// ======================= CONFIGURAÇÃO (EDITE) =======================

// 1 = MQTT | 2 = HTTP
#define TRANSPORTE 1

// ---- Wi-Fi ----
const char* WIFI_SSID     = "NOME_DA_REDE";
const char* WIFI_PASSWORD = "SENHA_DA_REDE";

// ---- Identificação da estação (igual ao STATION_ID do .env do servidor) ----
const char* STATION_ID = "estacao_01";


const char* MQTT_HOST     = "broker.hivemq.com";
const uint16_t MQTT_PORT  = 1883;
const char* MQTT_USER     = "";   
const char* MQTT_PASSWORD = "";
const char* MQTT_TOPIC    = "climasense/grupo-xyz/telemetry";

// ---- Modo HTTP ----
// Local:  "http://192.168.0.10:8000/api/readings"  (IP do PC)
// Nuvem:  "https://SEU-SERVIDOR.onrender.com/api/readings"
const char* API_URL = "http://192.168.0.10:8000/api/readings";
const char* API_KEY = "STATION_API_KEY";   // = STATION_API_KEY do .env

// ---- Intervalo entre envios ----
const unsigned long INTERVALO_MS = 30000;

// ---- Pinos ----
#define PIN_DHT    4
#define PIN_SDA    21
#define PIN_SCL    22
#define PIN_MQ135  34   // ADC1, somente entrada
#define PIN_LDR    35   // ADC1, somente entrada
#define PIN_RAIN   27   // reed switch do pluviômetro

#define DHT_TYPE   DHT22

// ---- MQ-135: divisor de tensão (AO -> R1 -> GPIO34 -> R2 -> GND) ----
const float MQ135_R1 = 10000.0f;
const float MQ135_R2 = 15000.0f;

// true se o módulo LDR der valor ALTO no escuro
const bool LDR_INVERTIDO = false;

// ---- Pluviômetro de báscula ----
const float         MM_POR_BASCULADA = 0.28f;  // confira o datasheet do seu pluviômetro
const unsigned long DEBOUNCE_MS      = 200;    // ignora pulsos mais próximos que isso

// ====================================================================

#if TRANSPORTE == 1
  #include <PubSubClient.h>
  WiFiClient netClient;
  PubSubClient mqtt(netClient);
#else
  #include <WiFiClientSecure.h>
  #include <HTTPClient.h>
  WiFiClientSecure secureClient;
  const int HTTP_TIMEOUT_MS = 30000;  // servidores gratuitos podem demorar a "acordar"
#endif

const unsigned long WIFI_TIMEOUT_MS = 20000;
const uint8_t       MAX_FALHAS      = 10;  // após N falhas seguidas, reinicia a placa

DHT dht(PIN_DHT, DHT_TYPE);
Adafruit_BMP280 bmp;
bool bmpOk = false;

unsigned long ultimoEnvio = 0;
bool primeiraVez = true;
uint8_t falhasSeguidas = 0;

// ---------------- Pluviômetro: interrupção externa + debounce ----------------
volatile uint32_t rainTips = 0;
volatile unsigned long rainLastTipMs = 0;
portMUX_TYPE rainMux = portMUX_INITIALIZER_UNLOCKED;

// ISR: curta, sem alocar memória nem usar Serial. Conta uma basculada por pulso válido.
void IRAM_ATTR onRainTip() {
  unsigned long agora = millis();
  portENTER_CRITICAL_ISR(&rainMux);
  if (agora - rainLastTipMs > DEBOUNCE_MS) {  // debounce: ignora repique do contato
    rainTips++;
    rainLastTipMs = agora;
  }
  portEXIT_CRITICAL_ISR(&rainMux);
}

// Lê (sem zerar) o número de basculadas acumuladas.
uint32_t lerBasculadas() {
  portENTER_CRITICAL(&rainMux);
  uint32_t n = rainTips;
  portEXIT_CRITICAL(&rainMux);
  return n;
}

// Desconta basculadas já enviadas com sucesso (não perde as que ocorreram durante o envio).
void descontarBasculadas(uint32_t enviadas) {
  portENTER_CRITICAL(&rainMux);
  rainTips = (rainTips >= enviadas) ? rainTips - enviadas : 0;
  portEXIT_CRITICAL(&rainMux);
}

// ---------------- Utilitários ----------------
int lerAdcMedia(uint8_t pino, int amostras = 16) {
  long soma = 0;
  for (int i = 0; i < amostras; i++) {
    soma += analogRead(pino);
    delay(5);
  }
  return (int)(soma / amostras);
}

float arredondar1(float v) { return roundf(v * 10.0f) / 10.0f; }

bool conectarWifi() {
  if (WiFi.status() == WL_CONNECTED) return true;
  Serial.printf("Conectando ao Wi-Fi \"%s\"", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long inicio = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - inicio < WIFI_TIMEOUT_MS) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("Wi-Fi conectado. IP: ");
    Serial.println(WiFi.localIP());
    return true;
  }
  Serial.println("Falha ao conectar no Wi-Fi.");
  return false;
}

// Monta o JSON com todas as leituras. Devolve em 'basculadas' quantas basculadas entraram no payload.
String montarPayload(uint32_t &basculadas) {
  // --- DHT22 ---
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  bool dhtOk = !isnan(t) && !isnan(h) && t >= -40 && t <= 80 && h >= 0 && h <= 100;

  // --- BMP280 ---
  float pressao = NAN, tempBmp = NAN;
  bool bmpValido = false;
  if (bmpOk) {
    tempBmp = bmp.readTemperature();
    pressao = bmp.readPressure() / 100.0f;  // Pa -> hPa
    bmpValido = !isnan(tempBmp) && !isnan(pressao) &&
                pressao >= 300 && pressao <= 1100 && tempBmp >= -40 && tempBmp <= 85;
  }

  // --- Analógicos ---
  int mq135 = lerAdcMedia(PIN_MQ135);
  int ldr   = lerAdcMedia(PIN_LDR);
  if (LDR_INVERTIDO) ldr = 4095 - ldr;

  float vAdc = mq135 / 4095.0f * 3.3f;
  float vAo  = vAdc * (MQ135_R1 + MQ135_R2) / MQ135_R2;
  Serial.printf("MQ135 raw=%d (AO ~ %.2f V no sensor) | LDR raw=%d\n", mq135, vAo, ldr);

  // --- Chuva ---
  basculadas = lerBasculadas();
  float chuvaMm = roundf(basculadas * MM_POR_BASCULADA * 100.0f) / 100.0f;

  // --- JSON ---
  JsonDocument doc;
  doc["station_id"] = STATION_ID;
  doc["source"] = "hardware";
  JsonArray erros = doc["sensor_errors"].to<JsonArray>();

  if (dhtOk) {
    doc["temperature_c"] = arredondar1(t);
    doc["humidity_pct"]  = arredondar1(h);
  } else {
    erros.add("dht22");
  }
  if (bmpValido) {
    doc["pressure_hpa"]         = arredondar1(pressao);
    doc["bmp280_temperature_c"] = arredondar1(tempBmp);
  } else {
    erros.add("bmp280");
  }
  doc["mq135_raw"] = mq135;
  doc["ldr_raw"]   = ldr;
  doc["rain_mm"]   = chuvaMm;

  String corpo;
  serializeJson(doc, corpo);
  return corpo;
}

// ---------------- Envio ----------------
#if TRANSPORTE == 1

bool conectarMqtt() {
  if (mqtt.connected()) return true;
  String clientId = "climasense-" + String((uint32_t)(ESP.getEfuseMac() & 0xFFFFFF), HEX);
  Serial.printf("Conectando ao MQTT %s:%u ... ", MQTT_HOST, MQTT_PORT);
  bool ok;
  if (strlen(MQTT_USER) > 0) ok = mqtt.connect(clientId.c_str(), MQTT_USER, MQTT_PASSWORD);
  else                       ok = mqtt.connect(clientId.c_str());
  if (ok) {
    Serial.printf("ok (tópico %s)\n", MQTT_TOPIC);
  } else {
    Serial.printf("falhou (estado=%d)\n", mqtt.state());
  }
  return ok;
}

bool enviarLeitura() {
  if (!conectarWifi()) return false;
  if (!conectarMqtt()) return false;

  uint32_t basculadas = 0;
  String corpo = montarPayload(basculadas);
  Serial.println("Publicando: " + corpo);

  bool ok = mqtt.publish(MQTT_TOPIC, corpo.c_str());
  if (ok) {
    descontarBasculadas(basculadas);
    Serial.println("OK: publicado.");
  } else {
    Serial.println("ERRO: falha ao publicar (as basculadas serão reenviadas na próxima).");
  }
  return ok;
}

#else  // TRANSPORTE == 2 (HTTP)

bool enviarLeitura() {
  if (!conectarWifi()) return false;

  uint32_t basculadas = 0;
  String corpo = montarPayload(basculadas);
  Serial.println("Enviando: " + corpo);

  HTTPClient http;
  bool https = String(API_URL).startsWith("https://");
  bool iniciou;
  if (https) {
    secureClient.setInsecure();  // sem validar certificado (projeto acadêmico). Em produção use setCACert().
    iniciou = http.begin(secureClient, API_URL);
  } else {
    iniciou = http.begin(API_URL);
  }
  if (!iniciou) {
    Serial.println("URL da API inválida.");
    return false;
  }
  http.setTimeout(HTTP_TIMEOUT_MS);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", API_KEY);

  int codigo = http.POST(corpo);
  bool ok = false;
  if (codigo > 0) {
    Serial.printf("Resposta HTTP %d\n", codigo);
    if (codigo == 201)      { Serial.println("OK: leitura gravada.");                       ok = true; }
    else if (codigo == 200) { Serial.println("OK: leitura já existia (reenvio).");          ok = true; }
    else if (codigo == 401) Serial.println("ERRO: chave de API ausente/errada (confira API_KEY).");
    else if (codigo == 503) Serial.println("ERRO: STATION_API_KEY não configurada no servidor.");
    else if (codigo == 404) Serial.println("ERRO: STATION_ID não cadastrado no servidor.");
    else if (codigo == 422) Serial.println("ERRO: dados inválidos (veja o detalhe abaixo).");
    if (codigo >= 400) Serial.println(http.getString());
  } else {
    Serial.printf("Falha na conexão com a API: %s\n", http.errorToString(codigo).c_str());
  }
  http.end();

  if (ok) descontarBasculadas(basculadas);
  return ok;
}

#endif

// ---------------- Arduino ----------------
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\nClimaSense — iniciando...");

  // ADC: 12 bits (0..4095) e faixa até ~3,3 V
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_MQ135, ADC_11db);
  analogSetPinAttenuation(PIN_LDR, ADC_11db);

  // Pluviômetro
  pinMode(PIN_RAIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_RAIN), onRainTip, FALLING);

  // DHT22 e BMP280
  dht.begin();
  Wire.begin(PIN_SDA, PIN_SCL);
  bmpOk = bmp.begin(0x76) || bmp.begin(0x77);
  Serial.println(bmpOk ? "BMP280 encontrado." : "BMP280 NÃO encontrado (será enviado como falha).");

#if TRANSPORTE == 1
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(512);   // o padrão (256 B) é pequeno para o JSON
  mqtt.setKeepAlive(60);
#endif

  conectarWifi();
}

void loop() {
#if TRANSPORTE == 1
  if (mqtt.connected()) mqtt.loop();
#endif

  if (primeiraVez || millis() - ultimoEnvio >= INTERVALO_MS) {
    primeiraVez = false;
    ultimoEnvio = millis();

    if (enviarLeitura()) {
      falhasSeguidas = 0;
    } else {
      falhasSeguidas++;
      Serial.printf("Falha de envio (%u/%u).\n", falhasSeguidas, MAX_FALHAS);
      if (falhasSeguidas >= MAX_FALHAS) {
        Serial.println("Muitas falhas seguidas: reiniciando a placa...");
        delay(500);
        ESP.restart();
      }
    }
  }
  delay(20);
}