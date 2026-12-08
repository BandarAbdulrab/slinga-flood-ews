#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// ============================================================================
// Desa Slinga Predictive Flood EWS — Production Firmware (v3 Locked)
// Kelompok 5 — Informatika, FST, UIN Prof. K.H. Saifuddin Zuhri Purwokerto
// ============================================================================

// --------------------- 1. ONE-LINE MODE TOGGLES -----------------------------
#define WOKWI_SIM 0 // 1 = Wokwi simulator (Wokwi-GUEST + piezo tone)
                    // 0 = Real hardware   (Real Wi-Fi + 3.3V LOW-trigger buzzer)

#define USE_LOCAL_BROKER 0 // 0 = Public HiveMQ (broker.hivemq.com)
                           // 1 = Local Mosquitto on Role 6's laptop (2.4 GHz hotspot)

// --------------------- 2. NETWORK & MQTT CONFIG -----------------------------
#if WOKWI_SIM
const char *WIFI_SSID = "Wokwi-GUEST";
const char *WIFI_PASS = "";
#else
const char *WIFI_SSID = "Xiaomi 14T Pro (Bandar)";
const char *WIFI_PASS = "Bandargmail";
#endif

#if USE_LOCAL_BROKER
const char *MQTT_BROKER = "192.168.43.100"; // Update to Role 6's laptop IP on hotspot
#else
const char *MQTT_BROKER = "broker.hivemq.com";
#endif
constexpr uint16_t MQTT_PORT = 1883;

// Locked Team Topic Prefix (SPEC_MQTT_AND_PINOUT.md)
const char *TOPIC_STATUS = "slinga_k5_244/flood/status";
const char *TOPIC_TELEMETRY = "slinga_k5_244/flood/telemetry";
const char *TOPIC_RISK = "slinga_k5_244/flood/risk";

// --------------------- 3. LOCKED GPIO PINOUT (NO GPIO 12!) ------------------
constexpr uint8_t PIN_TRIG = 13;   // HC-SR04-P #1 TRIG (3.3V)
constexpr uint8_t PIN_ECHO = 14;   // HC-SR04-P #1 ECHO (3.3V)
constexpr uint8_t PIN_RAIN = 34;   // FC-37 Rain Sensor A0 (ADC1)
constexpr uint8_t PIN_DHT = 4;     // DHT22 DATA
constexpr uint8_t PIN_FLOAT = 25;  // Horizontal Float Switch (INPUT_PULLUP)
constexpr uint8_t PIN_LED_G = 16;  // Green LED  (LOW / AMAN)
constexpr uint8_t PIN_LED_Y = 17;  // Yellow LED (MEDIUM / SIAGA)
constexpr uint8_t PIN_LED_R = 18;  // Red LED    (HIGH / BAHAYA)
constexpr uint8_t PIN_BUZZER = 19; // Blue 3-Pin Active Buzzer (3.3V, LOW=ON)

// Match physical float switch orientation verified in sensor_test.ino Mode [4]
#define FLOAT_TRIGGER_STATE LOW

// --------------------- 4. TANK & TIMING CALIBRATION -------------------------
// Measure exact distance from HC-SR04-P transducer face to empty tank floor on Day 1
constexpr float TANK_HEIGHT_CM = 21.8f; // Expected ~21.5-22.0 cm
constexpr unsigned long LOOP_INTERVAL_MS = 2000UL;
constexpr unsigned long RISK_TIMEOUT_MS = 6000UL; // Switch to Edge Mode if risk silent > 6s
constexpr unsigned long RECONNECT_MS = 15000UL;

// --------------------- 5. UNSCALED LINEAR REGRESSION WEIGHTS ----------------
// Official Day 1 trained weights (15 cycles, sklearn==1.6.1, LOGO MAE 1.38 cm)
constexpr float B0_INTERCEPT  = 4.162423f;
constexpr float B1_WATER_LVL  = 0.819895f;
constexpr float B2_RISE_SPEED = 0.663146f;
constexpr float B3_RAIN_VAL   = -0.000280f;

// Ablation proved dropping humidity improved LOGO MAE (1.38 vs 1.47 cm)
#define USE_HUMIDITY_FEATURE 0
constexpr float B4_HUMIDITY   = 0.000000f;

// --------------------- 6. AUTHORITATIVE RISK THRESHOLDS ---------------------
constexpr float THRESH_MEDIUM_CM = 10.0f;
constexpr float THRESH_HIGH_CM = 15.0f;
constexpr float THRESH_HIGH_CLEAR_CM = 13.5f; // Hysteresis to prevent flicker
constexpr uint8_t CONFIRM_READINGS = 2;       // 2 consecutive readings = 4 seconds

enum RiskLevel : uint8_t
{
    RISK_LOW = 0,
    RISK_MEDIUM = 1,
    RISK_HIGH = 2
};

// --------------------- 7. GLOBAL OBJECTS & STATE ----------------------------
#define DHTTYPE DHT22
DHT dht(PIN_DHT, DHTTYPE);
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

// 6-entry ring buffer for exact 10-second rise speed at 2s sampling:
// index 0 = t-10s ... index 5 = t
constexpr uint8_t RING_SIZE = 6;
float levelRing[RING_SIZE];
bool ringInitialized = false;

float lastValidWaterLevel = 0.0f;
float lastValidHumidity = 75.0f; // Locked fallback when DHT22 returns NaN

// Edge state machine variables
RiskLevel edgeRiskState = RISK_LOW;
uint8_t highConfirmCount = 0;
uint8_t clearConfirmCount = 0;

// Remote Python ML state & staleness tracking
RiskLevel remoteRiskState = RISK_LOW;
bool hasReceivedRemoteRisk = false;
unsigned long lastRiskRxMs = 0;
unsigned long lastLoopMs = 0;
unsigned long lastReconnectMs = 0;

// --------------------- 8. HELPER FUNCTIONS ----------------------------------
const char *riskToStr(RiskLevel r)
{
    switch (r)
    {
    case RISK_HIGH:
        return "HIGH";
    case RISK_MEDIUM:
        return "MEDIUM";
    default:
        return "LOW";
    }
}

float round1(float v)
{
    return roundf(v * 10.0f) / 10.0f;
}

void buzzerSet(bool on)
{
#if WOKWI_SIM
    static bool toneActive = false;
    if (on && !toneActive)
    {
        tone(PIN_BUZZER, 1200);
        toneActive = true;
    }
    else if (!on && toneActive)
    {
        noTone(PIN_BUZZER);
        toneActive = false;
    }
#else
    // Physical blue 3-pin active buzzer wired to 3.3V: LOW = ON, HIGH = OFF
    digitalWrite(PIN_BUZZER, on ? LOW : HIGH);
#endif
}

void updateActuators(RiskLevel activeRisk)
{
    digitalWrite(PIN_LED_G, activeRisk == RISK_LOW ? HIGH : LOW);
    digitalWrite(PIN_LED_Y, activeRisk == RISK_MEDIUM ? HIGH : LOW);
    digitalWrite(PIN_LED_R, activeRisk == RISK_HIGH ? HIGH : LOW);
    buzzerSet(activeRisk == RISK_HIGH);
}

// Single ultrasonic ping (cm), returns -1.0f on timeout/out-of-range
float singlePingCm()
{
    digitalWrite(PIN_TRIG, LOW);
    delayMicroseconds(2);
    digitalWrite(PIN_TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(PIN_TRIG, LOW);

    unsigned long duration = pulseIn(PIN_ECHO, HIGH, 30000UL);
    if (duration == 0)
        return -1.0f;
    float cm = (duration * 0.0343f) / 2.0f;
    if (cm < 2.0f || cm > 400.0f)
        return -1.0f;
    return cm;
}

// 5-ping within-cycle burst median (40 ms spacing, ~200 ms total, zero cross-cycle lag)
float readWaterLevelBurstMedian()
{
    constexpr uint8_t BURST_N = 5;
    float samples[BURST_N];
    uint8_t validCount = 0;

    for (uint8_t i = 0; i < BURST_N; i++)
    {
        float cm = singlePingCm();
        if (cm > 0.0f)
        {
            samples[validCount++] = cm;
        }
        if (i < BURST_N - 1)
            delay(40);
    }

    if (validCount == 0)
    {
        // Hold last valid water level if all 5 pings fail
        return lastValidWaterLevel;
    }

    // Insertion sort on valid samples (max 5 elements)
    for (uint8_t i = 1; i < validCount; i++)
    {
        float key = samples[i];
        int8_t j = i - 1;
        while (j >= 0 && samples[j] > key)
        {
            samples[j + 1] = samples[j];
            j--;
        }
        samples[j + 1] = key;
    }

    float medianDistCm = samples[validCount / 2];
    float waterLevel = TANK_HEIGHT_CM - medianDistCm;
    if (waterLevel < 0.0f)
        waterLevel = 0.0f;
    if (waterLevel > TANK_HEIGHT_CM)
        waterLevel = TANK_HEIGHT_CM;

    lastValidWaterLevel = waterLevel;
    return waterLevel;
}

// Shift 6-entry ring buffer and return exact 10s rise_speed = h(t) - h(t - 10s)
float updateRingAndRiseSpeed(float currentLevel)
{
    if (!ringInitialized)
    {
        for (uint8_t i = 0; i < RING_SIZE; i++)
        {
            levelRing[i] = currentLevel;
        }
        ringInitialized = true;
        return 0.0f;
    }

    for (uint8_t i = 0; i < RING_SIZE - 1; i++)
    {
        levelRing[i] = levelRing[i + 1];
    }
    levelRing[RING_SIZE - 1] = currentLevel;

    return levelRing[RING_SIZE - 1] - levelRing[0];
}

int readRainSensorAveraged()
{
    long sum = 0;
    for (uint8_t i = 0; i < 4; i++)
    {
        sum += analogRead(PIN_RAIN);
        delay(2);
    }
    return static_cast<int>(sum / 4);
}

float readHumiditySafe()
{
    float h = dht.readHumidity();
    if (!isnan(h) && h >= 0.0f && h <= 100.0f)
    {
        lastValidHumidity = h;
    }
    return lastValidHumidity;
}

// Authoritative Risk State Machine (2-reading confirmation + hysteresis + 0s float override)
RiskLevel updateEdgeRiskState(float pred30s, uint8_t floatAlert)
{
    if (floatAlert == 1)
    {
        edgeRiskState = RISK_HIGH;
        highConfirmCount = CONFIRM_READINGS;
        clearConfirmCount = 0;
        return edgeRiskState;
    }

    if (edgeRiskState == RISK_HIGH)
    {
        if (pred30s < THRESH_HIGH_CLEAR_CM)
        {
            clearConfirmCount++;
            if (clearConfirmCount >= CONFIRM_READINGS)
            {
                edgeRiskState = (pred30s < THRESH_MEDIUM_CM) ? RISK_LOW : RISK_MEDIUM;
                clearConfirmCount = 0;
                highConfirmCount = 0;
            }
        }
        else
        {
            clearConfirmCount = 0;
        }
    }
    else
    {
        if (pred30s >= THRESH_HIGH_CM)
        {
            highConfirmCount++;
            if (highConfirmCount >= CONFIRM_READINGS)
            {
                edgeRiskState = RISK_HIGH;
                highConfirmCount = 0;
            }
            else
            {
                // Pending 2nd confirmation reading: stay at least MEDIUM
                edgeRiskState = RISK_MEDIUM;
            }
        }
        else
        {
            highConfirmCount = 0;
            edgeRiskState = (pred30s < THRESH_MEDIUM_CM) ? RISK_LOW : RISK_MEDIUM;
        }
    }

    return edgeRiskState;
}

// --------------------- 9. MQTT CALLBACK & RECONNECT -------------------------
void onMqttMessage(char *topic, byte *payload, unsigned int length)
{
    if (strcmp(topic, TOPIC_RISK) != 0)
        return;

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, payload, length);
    if (err)
    {
        Serial.printf("[MQTT] JSON parse error on risk topic: %s\n", err.c_str());
        return;
    }

    const char *riskStr = doc["risk"] | "";
    if (strcmp(riskStr, "HIGH") == 0)
    {
        remoteRiskState = RISK_HIGH;
    }
    else if (strcmp(riskStr, "MEDIUM") == 0)
    {
        remoteRiskState = RISK_MEDIUM;
    }
    else if (strcmp(riskStr, "LOW") == 0)
    {
        remoteRiskState = RISK_LOW;
    }
    else
    {
        return;
    }

    hasReceivedRemoteRisk = true;
    lastRiskRxMs = millis();
}

void maintainConnectivityNonBlocking()
{
    unsigned long now = millis();
    if (WiFi.status() == WL_CONNECTED && mqtt.connected())
        return;
    if (now - lastReconnectMs < RECONNECT_MS)
        return;
    lastReconnectMs = now;

    if (WiFi.status() != WL_CONNECTED)
    {
        Serial.printf("[WIFI] Status=%d | Reconnecting to %s...\n", WiFi.status(), WIFI_SSID);
        WiFi.setAutoReconnect(false);
        WiFi.disconnect(false);
        delay(100);
#if WOKWI_SIM
        WiFi.begin(WIFI_SSID, WIFI_PASS, 6);
#else
        WiFi.begin(WIFI_SSID, WIFI_PASS);
#endif
        return; // Non-blocking: let sensor loop continue while Wi-Fi associates
    }

    // Wi-Fi is connected -> attempt MQTT connect with 5s keep-alive + retained LWT
    String clientId = "slinga_k5_esp32_" + String((uint32_t)ESP.getEfuseMac(), HEX);
    Serial.printf("[MQTT] Connecting to %s:%u as %s...\n", MQTT_BROKER, MQTT_PORT, clientId.c_str());

    bool ok = mqtt.connect(
        clientId.c_str(),
        nullptr, nullptr,
        TOPIC_STATUS,
        1,        // LWT QoS
        true,     // LWT Retain = true
        "offline" // LWT Payload
    );

    if (ok)
    {
        Serial.println(F("[MQTT] Connected! Publishing retained 'online' & subscribing to risk."));
        mqtt.publish(TOPIC_STATUS, "online", true);
        mqtt.subscribe(TOPIC_RISK);
    }
    else
    {
        Serial.printf("[MQTT] Failed (rc=%d). Running Edge Autonomous Mode.\n", mqtt.state());
    }
}

// --------------------- 10. SETUP & MAIN 2s LOOP -----------------------------
void setup()
{
#if WOKWI_SIM
    mqtt.setKeepAlive(15); // Wokwi runs slower than real-time wall clock
#else
    mqtt.setKeepAlive(5); // Locked v3 requirement on real ESP32 hardware
#endif

    Serial.begin(115200);
    delay(300);

    // Prevent buzzer boot chirp (LOW = ON on real hardware)
    digitalWrite(PIN_BUZZER, HIGH);
    pinMode(PIN_BUZZER, OUTPUT);
    buzzerSet(false);

    pinMode(PIN_TRIG, OUTPUT);
    pinMode(PIN_ECHO, INPUT);
    pinMode(PIN_RAIN, INPUT);
    pinMode(PIN_FLOAT, INPUT_PULLUP);

    pinMode(PIN_LED_G, OUTPUT);
    pinMode(PIN_LED_Y, OUTPUT);
    pinMode(PIN_LED_R, OUTPUT);
    updateActuators(RISK_LOW);

    dht.begin();

    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.disconnect(false);
    delay(100);
#if WOKWI_SIM
    WiFi.begin(WIFI_SSID, WIFI_PASS, 6);
#else
    WiFi.begin(WIFI_SSID, WIFI_PASS);
#endif

    mqtt.setServer(MQTT_BROKER, MQTT_PORT);
    mqtt.setCallback(onMqttMessage);
    mqtt.setKeepAlive(5);    // Locked v3 requirement: 5s keep-alive for fast LWT
    mqtt.setBufferSize(512); // Safe headroom for JSON payloads

    Serial.println(F("=== Desa Slinga Flood EWS (v3) Booted ==="));
}

void loop()
{
    maintainConnectivityNonBlocking();
    if (mqtt.connected())
    {
        mqtt.loop();
    }

    unsigned long now = millis();
    if (now - lastLoopMs < LOOP_INTERVAL_MS)
        return;
    lastLoopMs = now;

    // 1. Acquire sensors (5-ping burst median + 10s ring buffer + rain + DHT22 + float)
    float waterLevel = readWaterLevelBurstMedian();
    float riseSpeed = updateRingAndRiseSpeed(waterLevel);
    int rainValue = readRainSensorAveraged();
    float humidity = readHumiditySafe();
    uint8_t floatAlert = (digitalRead(PIN_FLOAT) == FLOAT_TRIGGER_STATE) ? 1 : 0;

    // 2. Compute unscaled onboard linear regression prediction (t + 30s)
    float edgePred30s = B0_INTERCEPT + (B1_WATER_LVL * waterLevel) + (B2_RISE_SPEED * riseSpeed) + (B3_RAIN_VAL * static_cast<float>(rainValue));
#if USE_HUMIDITY_FEATURE
    edgePred30s += (B4_HUMIDITY * humidity);
#endif
    if (edgePred30s < 0.0f)
        edgePred30s = 0.0f;

    // 3. Apply authoritative risk state machine on edge prediction
    RiskLevel edgeRisk = updateEdgeRiskState(edgePred30s, floatAlert);

    // 4. Determine active control source (> 6000 ms risk silence -> Edge Autonomous Mode)
    bool riskTimedOut = (!hasReceivedRemoteRisk) || ((now - lastRiskRxMs) > RISK_TIMEOUT_MS);
    bool edgeMode = (!mqtt.connected()) || riskTimedOut;

    RiskLevel activeRisk = edgeMode ? edgeRisk : remoteRiskState;
    if (floatAlert == 1)
    {
        activeRisk = RISK_HIGH; // Hardware failsafe always overrides immediately (0s delay)
    }
    updateActuators(activeRisk);

    // 5. Serialize and publish locked telemetry JSON
    JsonDocument doc;
    doc["water_level_now"] = round1(waterLevel);
    doc["rise_speed"] = round1(riseSpeed);
    doc["rain_value"] = rainValue;
    doc["humidity"] = round1(humidity);
    doc["float_alert"] = floatAlert;
    doc["edge_pred_30s"] = round1(edgePred30s);
    doc["edge_risk"] = riskToStr(edgeRisk);

    char payload[256];
    serializeJson(doc, payload, sizeof(payload));

    if (mqtt.connected())
    {
        mqtt.publish(TOPIC_TELEMETRY, payload, false);
    }

    Serial.printf("[%s] %s | active=%s\n",
                  edgeMode ? "EDGE_MODE" : "REMOTE_ML",
                  payload,
                  riskToStr(activeRisk));
}