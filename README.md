<p align="center">
  <img src="https://github.com/user-attachments/assets/ed8a1d92-3b4a-461e-a0e8-d030c258701d" alt="ClimaSense" width="80%">
</p>

<h1 align="center">🌱 ClimaSense</h1>

<p align="center">
  <b>Monitoramento Meteorológico e Ambiental com IoT</b><br>
  <i>Dados ambientais ao alcance de todos 🌎</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-2F7A5E?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-API-7C5CC4?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/ESP32-IoT-2F7A5E?style=for-the-badge&logo=espressif&logoColor=white" alt="ESP32">
  <img src="https://img.shields.io/badge/Projeto-Acadêmico-7C5CC4?style=for-the-badge" alt="Projeto acadêmico">
</p>

---

<p align="center">
  🎥 <b>Vídeo de demonstração (não listado):</b> <a href="COLE_AQUI_O_LINK_DO_VIDEO">https://drive.google.com/drive/folders/1s4QHgrylRnDLKcmJUWTto6gFSZ0oyyaw</a>
</p>

Monitoramento Meteorológico e Ambiental com IoT

O ClimaSense é um projeto de monitoramento meteorológico e ambiental que utiliza sensores conectados a um ESP32 para coletar dados do ambiente e disponibilizá-los em um dashboard web intuitivo e responsivo.

A proposta é transformar dados ambientais em informações acessíveis para a população, facilitando o acompanhamento das condições do ambiente por meio de indicadores, gráficos, histórico de medições e alertas.

## ✨ Funcionalidades

- Monitoramento de temperatura e umidade relativa do ar.
- Acompanhamento da pressão atmosférica.
- Monitoramento indicativo da resposta a gases.
- Medição relativa da intensidade luminosa.
- Medição de chuva com pluviômetro de báscula (interrupção externa e debounce).
- Dashboard com indicadores, gráficos e histórico de medições.
- Alertas para condições ambientais configuradas.
- Interface responsiva para computadores, tablets e celulares.
- Integração entre sensores, ESP32, API REST e banco de dados.
- Telemetria por MQTT (ESP32 em MicroPython publica; o backend assina e grava no banco).
- Recebimento de medições via HTTP/JSON com autenticação por chave de API.
- Tratamento de dados: descarte de outliers (mediana + MAD) e média móvel.
- Modo de demonstração com dados simulados, identificados como demonstração.
- Testes automatizados para verificar o funcionamento da aplicação.

## 🛠️ Tecnologias

| Tecnologia | Aplicação |
|---|---|
| Python | Backend e processamento de dados |
| FastAPI | API REST e documentação dos endpoints |
| ESP32 + MicroPython | Coleta dos sensores e publicação da telemetria (firmware no Thonny) |
| MQTT (paho-mqtt) | Protocolo de telemetria: ESP32 publica, backend assina (subscriber) |
| DHT22 | Medição de temperatura e umidade relativa do ar |
| BMP280 | Medição da pressão atmosférica |
| MQ-135 | Leitura analógica da resposta a gases |
| LDR | Medição relativa da intensidade luminosa |
| Pluviômetro de báscula | Chuva em mm, por interrupção externa com debounce |
| SQLite / MySQL | Armazenamento de dados |
| SQLAlchemy | Mapeamento objeto-relacional e acesso ao banco |
| Pydantic | Validação e estruturação dos dados da API |
| HTML, CSS e JavaScript | Interface web |
| Chart.js | Visualização de dados em gráficos |
| Pytest | Testes automatizados |

## 🏗️ Arquitetura

O sistema conecta a coleta de dados físicos à visualização das informações em uma aplicação web.

```mermaid
flowchart LR
    S["5 sensores<br/>DHT22 · BMP280 · MQ-135<br/>LDR · Pluviômetro"] --> E["ESP32<br/>MicroPython"]
    E -- "MQTT (JSON)" --> B(("Broker MQTT"))
    B --> SUB["Subscriber Python<br/>(FastAPI)"]
    SUB --> V["Validação (Pydantic)<br/>+ descarte de outliers"]
    V --> DB[("Banco relacional<br/>SQLite / MySQL")]
    DB --> API["API REST"] --> D["Dashboard web<br/>mapa · gráficos · alertas"]
```

A API também aceita as mesmas medições por HTTP (`POST /api/readings`, com chave `X-API-Key`), usado pelo firmware alternativo em C++ (`firmware/esp32_integration/`). Os dois caminhos usam a mesma validação e o mesmo tratamento de dados.

A aplicação utiliza uma arquitetura organizada em rotas HTTP, serviços, repositórios, modelos e esquemas de validação, separando as responsabilidades de cada camada.

O desenvolvimento do dashboard pode ocorrer antes da montagem do hardware, utilizando dados simulados para testar as funcionalidades e a interface. Nesse modo, as medições são identificadas como demonstração.

### Sensores e medições

| Sensor | Medição | Observação |
|---|---|---|
| DHT22 | Temperatura e umidade relativa do ar | Fonte principal da temperatura exibida no painel |
| BMP280 | Pressão atmosférica | Também fornece uma leitura auxiliar de temperatura, sem substituir a do DHT22 |
| MQ-135 | Resposta analógica a gases | Sem calibração, não determina concentração de gases nem índice oficial de qualidade do ar |
| LDR | Intensidade luminosa relativa | A leitura não representa lux e depende do circuito utilizado |
| Pluviômetro de báscula | Chuva acumulada (mm) | Cada basculada fecha um reed switch (interrupção externa); o firmware faz debounce de 200 ms e converte pulsos em mm |

Quando um sensor apresenta falha, o sistema exibe “Sem leitura”, sem inventar valores.

## 🎯 Objetivo

Desenvolver uma solução acessível de monitoramento meteorológico e ambiental, integrando Internet das Coisas (IoT), desenvolvimento web, armazenamento de dados e visualização de informações para facilitar o acompanhamento das condições ambientais.

## ⚙️ Como Executar

### Pré-requisitos

- Windows 10/11.
- Python 3.11 ou superior.
- PowerShell.

### Instalação

```powershell
cd ClimaSense-main   # (ou o nome da pasta onde o projeto foi extraído)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Se o PowerShell bloquear a ativação do ambiente virtual, execute:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Configuração

Configure as variáveis de ambiente no arquivo `.env`, incluindo as chaves de API e as opções de banco de dados. Esse arquivo contém configurações locais e não deve ser enviado ao GitHub.

Para gerar uma chave segura, execute o comando abaixo duas vezes, uma para cada chave:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

- `STATION_API_KEY`: chave enviada pelo ESP32 no cabeçalho `X-API-Key`. Se estiver vazia, o recebimento de medições fica desativado.
- `ADMIN_API_KEY`: chave para alterações nas configurações de alertas.
- `DATABASE_URL`: define o banco utilizado. O padrão é SQLite, com possibilidade de configuração para MySQL.
- `DEMO_MODE`: ativa ou desativa o simulador de dados.
- `MQTT_ENABLED`, `MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC` (e `MQTT_USERNAME`/`MQTT_PASSWORD`/`MQTT_TLS`, se o broker exigir): ativam o subscriber MQTT. O tópico deve ser igual ao `MQTT_TOPIC` do firmware.
- `OUTLIER_FILTER_ENABLED`, `OUTLIER_WINDOW`, `OUTLIER_MIN_HISTORY`, `OUTLIER_MAD_K`: parâmetros do descarte de outliers.
- `STATION_ID`, `STATION_NAME`, `STATION_LOCATION` e `TIMEZONE`: identificam e configuram a estação.
- `STATION_LATITUDE`, `STATION_LONGITUDE` e `STATION_COVERAGE_KM`: posição da estação (graus decimais) e raio da área de cobertura, em km. Sem latitude/longitude, o mapa fica desativado. Os valores de exemplo do `.env.example` devem ser trocados pelos reais.

### Executar a aplicação

```powershell
uvicorn app.main:app --reload --port 8000
```

- Painel: http://localhost:8000
- Swagger (documentação da API): http://localhost:8000/docs
- Mapa e geolocalização: seção "Localização da estação" do painel (os blocos do mapa vêm do OpenStreetMap e exigem internet).

A interface utiliza o Chart.js localmente. A documentação Swagger pode precisar de conexão com a internet para carregar recursos externos.

## 🔌 Hardware e esquema elétrico

<p align="center">
  <img src="docs/img/esquema_ligacao.svg" alt="Esquema de ligação do ESP32 com os 5 sensores" width="90%">
</p>

| Sensor | Pino do sensor | ESP32 | Tensão |
|---|---|---|---|
| DHT22 | DATA | GPIO4 | 3,3 V |
| BMP280 (I²C, 0x76) | SDA / SCL | GPIO21 / GPIO22 | 3,3 V |
| MQ-135 | AO (via divisor) | GPIO34 (ADC1) | **5 V** (aquecedor) |
| LDR (LM393) | AO | GPIO35 (ADC1) | 3,3 V |
| Pluviômetro | reed switch | GPIO27 (interrupção) | pull-up interno |

**Separação das linhas de alimentação:** a lógica do ESP32 e os sensores digitais/analógicos simples usam 3,3 V; apenas o MQ-135 (cujo aquecedor exige 5 V) usa a linha de 5 V. Todos os GND são comuns.

**Divisor de tensão do MQ-135.** A saída AO pode chegar a 5 V, mas o ADC do ESP32 suporta no máximo 3,3 V. Com R1 = 10 kΩ (AO → nó) e R2 = 15 kΩ (nó → GND):

`Vout = Vin × R2 / (R1 + R2) = 5 × 15 / (10 + 15) = 3,0 V`

Os GPIOs 34 e 35 pertencem ao ADC1, que continua funcionando com o Wi-Fi ligado (o ADC2 não).

<p align="center">
  <img src="docs/img/prototipo_fiacao.jpg" alt="Protótipo na protoboard (vista da fiação)" width="48%">
  <img src="docs/img/prototipo_lateral.jpg" alt="Protótipo na protoboard (vista lateral)" width="48%">
</p>

## 📡 Firmware MicroPython e telemetria MQTT

O firmware está em `firmware/micropython/` (`main.py`, `bmp280.py`, `config.example.py`) e é executado pelo Thonny IDE. Passo a passo completo em [`firmware/micropython/README.md`](firmware/micropython/README.md).

- **Interrupção externa + debounce** no pluviômetro: a rotina de interrupção apenas conta pulsos separados por mais de 200 ms; o laço principal lê e zera o contador a cada envio.
- **Payload JSON** (a cada `INTERVAL_S` segundos) publicado em `MQTT_TOPIC`:

```json
{"station_id": "estacao_01", "source": "hardware", "temperature_c": 27.9, "humidity_pct": 75.4,
 "pressure_hpa": 1006.5, "bmp280_temperature_c": 25.1, "mq135_raw": 1800, "ldr_raw": 1800,
 "rain_mm": 0.28, "sensor_errors": []}
```

- Sensor com falha **não envia valores** e aparece em `sensor_errors`; o painel mostra "Sem leitura" (nada é inventado).
- Para ativar o subscriber no servidor, configure `MQTT_ENABLED=true`, `MQTT_HOST`, `MQTT_PORT` e `MQTT_TOPIC` no `.env` (o mesmo tópico do firmware). O servidor assina o tópico ao iniciar e reconecta sozinho se o broker cair.

## 🧹 Tratamento de dados (backend)

Implementado em `app/services/processing.py` e aplicado a cada leitura recebida (MQTT ou HTTP):

1. **Validação de faixa** (Pydantic): valores fisicamente impossíveis são recusados (ex.: umidade 150 %).
2. **Exclusão de outliers**: um valor é descartado se estiver longe demais da **mediana das últimas 10 leituras**. A distância é medida em MAD (desvio absoluto mediano): `|x − mediana| > max(4 × 1,4826 × MAD, variação mínima da grandeza)`. A variação mínima evita descartar flutuações normais quando a série está muito estável. Com menos de 5 leituras de histórico nada é descartado. O campo descartado fica sem leitura e o restante da medição é preservado.
3. **Média móvel**: `GET /api/readings/moving-average?window=5` devolve a série suavizada (a leitura bruta continua no banco).

| Endpoint | Função |
|---|---|
| `GET /api/readings/moving-average?window=5&period=24h` | Série com média móvel por grandeza |
| `GET /api/readings/rain?period=24h` | Chuva total (mm) e acumulado por hora |

## 🗺️ Mapa, geolocalização e geometria analítica

O painel mostra a estação no mapa (Leaflet + OpenStreetMap) com sua área de cobertura. O visitante pode usar a própria localização (ou digitar coordenadas) para ver a distância até a estação, a direção, se está dentro da cobertura e as equações da circunferência e da reta estação–visitante. Cada gráfico também mostra a reta de tendência (regressão linear, y = ax + b). Detalhes das fórmulas: `docs/GEOMETRIA_ANALITICA.md`.

| Endpoint | Função |
|---|---|
| `GET /api/geo/proximity?lat=&lon=` | Distância, direção, dentro/fora da cobertura e equações |
| `GET /api/trendline?period=24h` | Coeficientes a, b e R² de cada grandeza |

## 🗄️ Documentação do banco e provas

- `docs/MODELAGEM_BANCO.md`: DER, modelo lógico, modelo físico e dicionário de dados (`docs/der.png`, `docs/modelo_fisico_*.sql`).
- `firmware/micropython/`: firmware principal (MicroPython + MQTT).
- `firmware/esp32_integration/`: firmware alternativo em C++/Arduino, via HTTP (LDR no GPIO35, pino do ADC1).

Bancos criados antes da inclusão do mapa ou do pluviômetro são atualizados automaticamente na inicialização (colunas de latitude/longitude/raio e `rain_mm`).

## 🧪 Testes

Para executar os testes automatizados:

```powershell
python -m pytest -q
```

## 👩‍💻 Desenvolvido por

- Bianca
- Emanuelly
- Joab
- Polianny Santos
- Pedro

<p align="center">
  <img src="https://github.com/user-attachments/assets/ed8a1d92-3b4a-461e-a0e8-d030c258701d" alt="ClimaSense - dados ambientais ao alcance de todos" width="85%">
</p>

Projeto acadêmico de tecnologia, IoT e monitoramento ambiental.
Projeto acadêmico de tecnologia, IoT e monitoramento ambiental.
ClimaSense — Dados ambientais ao alcance de todos.🌎
