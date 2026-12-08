#include <Arduino.h>
#include <DHT.h>

// ============================================================================
// Desa Slinga Flood EWS (Kelompok 5) — Stage 0B Dry Desk Hardware Test
// Locked Pinout: NEVER use GPIO 12 (strapping pin)
// ============================================================================

// Toggle to 1 ONLY when running inside Wokwi simulator (buzzer uses tone())
#define WOKWI_SIM 0

// Locked GPIO Assignments (SPEC_MQTT_AND_PINOUT.md v3)
constexpr uint8_t PIN_TRIG = 13;   // HC-SR04-P #1 TRIG (3.3V native)
constexpr uint8_t PIN_ECHO = 14;   // HC-SR04-P #1 ECHO (3.3V native)
constexpr uint8_t PIN_RAIN = 34;   // FC-37 A0 (ADC1 input-only)
constexpr uint8_t PIN_DHT = 4;     // DHT22 AM2302 DATA
constexpr uint8_t PIN_FLOAT = 25;  // Horizontal Float Switch (INPUT_PULLUP)
constexpr uint8_t PIN_LED_G = 16;  // Green LED  (AMAN)
constexpr uint8_t PIN_LED_Y = 17;  // Yellow LED (SIAGA)
constexpr uint8_t PIN_LED_R = 18;  // Red LED    (BAHAYA)
constexpr uint8_t PIN_BUZZER = 19; // Blue 3-Pin Active Buzzer (3.3V, LOW=ON)

#define DHTTYPE DHT22
DHT dht(PIN_DHT, DHTTYPE);

char activeMode = '0';
unsigned long lastPrintMs = 0;

void buzzerSet(bool on)
{
#if WOKWI_SIM
    if (on)
        tone(PIN_BUZZER, 1200);
    else
        noTone(PIN_BUZZER);
#else
    // CRITICAL: Physical blue 3-pin active buzzer is LOW-LEVEL TRIGGER
    digitalWrite(PIN_BUZZER, on ? LOW : HIGH);
#endif
}

float readUltrasonicCm()
{
    digitalWrite(PIN_TRIG, LOW);
    delayMicroseconds(2);
    digitalWrite(PIN_TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(PIN_TRIG, LOW);

    unsigned long duration = pulseIn(PIN_ECHO, HIGH, 30000UL);
    if (duration == 0)
        return -1.0f;
    return (duration * 0.0343f) / 2.0f;
}

void printMenu()
{
    Serial.println(F("\n=========================================="));
    Serial.println(F(" SLINGA FLOOD EWS — DRY DESK HARDWARE TEST"));
    Serial.println(F("=========================================="));
    Serial.println(F(" [0] Live All-Sensor Dashboard (every 1s)"));
    Serial.println(F(" [1] Test HC-SR04-P Ultrasonic (GPIO 13/14)"));
    Serial.println(F(" [2] Test FC-37 Rain Sensor    (GPIO 34)"));
    Serial.println(F(" [3] Test DHT22 Humidity/Temp  (GPIO 4)"));
    Serial.println(F(" [4] Test Float Switch State   (GPIO 25)"));
    Serial.println(F(" [5] Test LEDs Sequence        (GPIO 16/17/18)"));
    Serial.println(F(" [6] Test Low-Level Buzzer     (GPIO 19, 3.3V)"));
    Serial.println(F(" [m] Show Menu"));
    Serial.println(F("=========================================="));
}

void runLedSequence()
{
    Serial.println(F("[LED TEST] Green -> Yellow -> Red -> All OFF"));
    digitalWrite(PIN_LED_G, HIGH);
    delay(600);
    digitalWrite(PIN_LED_G, LOW);
    digitalWrite(PIN_LED_Y, HIGH);
    delay(600);
    digitalWrite(PIN_LED_Y, LOW);
    digitalWrite(PIN_LED_R, HIGH);
    delay(600);
    digitalWrite(PIN_LED_R, LOW);
    Serial.println(F("[LED TEST] Done."));
}

void runBuzzerTest()
{
    Serial.println(F("[BUZZER TEST] Beeping 2x (LOW = ON, HIGH = OFF)..."));
    for (int i = 0; i < 2; i++)
    {
        buzzerSet(true);
        delay(250);
        buzzerSet(false);
        delay(250);
    }
    Serial.println(F("[BUZZER TEST] Done. Confirm buzzer is 100% SILENT now (verify VCC is on 3.3V, NOT 5V)."));
}

void setup()
{
    Serial.begin(115200);
    delay(500);

    // Set buzzer HIGH BEFORE pinMode OUTPUT to prevent a boot-up chirp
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
    digitalWrite(PIN_LED_G, LOW);
    digitalWrite(PIN_LED_Y, LOW);
    digitalWrite(PIN_LED_R, LOW);

    dht.begin();
    printMenu();
}

void loop()
{
    if (Serial.available())
    {
        char c = Serial.read();
        if (c == '\n' || c == '\r')
            return;

        if (c == 'm' || c == 'M')
        {
            printMenu();
            return;
        }
        else if (c == '5')
        {
            runLedSequence();
            return;
        }
        else if (c == '6')
        {
            runBuzzerTest();
            return;
        }
        else if (c >= '0' && c <= '4')
        {
            activeMode = c;
            Serial.printf("\n>>> Switched to Mode [%c]\n", activeMode);
        }
    }

    unsigned long now = millis();
    if (now - lastPrintMs < 1000UL)
        return;
    lastPrintMs = now;

    if (activeMode == '0')
    {
        float dist = readUltrasonicCm();
        int rainRaw = analogRead(PIN_RAIN);
        float hum = dht.readHumidity();
        float temp = dht.readTemperature();
        int floatRaw = digitalRead(PIN_FLOAT);

        Serial.printf("DIST: %6.2f cm | RAIN_ADC: %4d | HUM: %5.1f%% | TEMP: %4.1fC | FLOAT_PIN: %s\n",
                      dist, rainRaw, isnan(hum) ? -1.0f : hum, isnan(temp) ? -1.0f : temp,
                      floatRaw == LOW ? "LOW (CLOSED)" : "HIGH (OPEN)");
    }
    else if (activeMode == '1')
    {
        float dist = readUltrasonicCm();
        Serial.printf("[HC-SR04-P] Distance = %.2f cm (move hand 5-25 cm above sensor)\n", dist);
    }
    else if (activeMode == '2')
    {
        int rainRaw = analogRead(PIN_RAIN);
        Serial.printf("[FC-37] Raw ADC = %d / 4095 (dry ~3800-4095, wet drops lower)\n", rainRaw);
    }
    else if (activeMode == '3')
    {
        float hum = dht.readHumidity();
        float temp = dht.readTemperature();
        if (isnan(hum) || isnan(temp))
        {
            Serial.println(F("[DHT22] NaN — check 3.3V, GND, and DATA on GPIO 4"));
        }
        else
        {
            Serial.printf("[DHT22] Humidity = %.1f%% | Temp = %.1f C\n", hum, temp);
        }
    }
    else if (activeMode == '4')
    {
        int floatRaw = digitalRead(PIN_FLOAT);
        Serial.printf("[FLOAT] GPIO 25 = %s -> Lift float arm UP and note whether it reads LOW or HIGH for FLOAT_TRIGGER_STATE\n",
                      floatRaw == LOW ? "LOW" : "HIGH");
    }
}