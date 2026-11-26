# SPEC_MQTT_AND_PINOUT.md — Desa Slinga Predictive Flood EWS (v3 Locked)

**Project:** Low-Cost Predictive IoT Flood Early-Warning System Prototype (Desa Slinga / Bendung Slinga, Purbalingga)
**Team:** Kelompok 5 — Informatika, FST, UIN Prof. K.H. Saifuddin Zuhri Purwokerto
**Status:** Locked Single Source of Truth (Phase 0 — Stage 0A)

---

## 1. Team Ownership (Collaborative Mode)

| Track   | Role                                    | Primary Owner                       | NIM          | Primary Focus                                                                      |
| :------ | :-------------------------------------- | :---------------------------------- | :----------- | :--------------------------------------------------------------------------------- |
| Track A | 1. Hardware & Wiring Lead               | Rio Alwi Syahputra (Alwi)           | 244110601045 | Parts, 30-pin shield wiring, bench test, electrical safety                         |
| Track A | 2. Rig, Calibration & Dinas/Report Lead | Aziz Febriyanto (Aziz)              | 244110601011 | 15×15×22 cm tank rig, drain tuning, 15 cm mark, report                             |
| Track A | 3. ESP32 Firmware & Edge Lead           | Ariqoh Nahdif Febrians (Ariqoh)     | 244110601008 | `sensor_test.ino`, `main_mqtt.ino`, burst median, edge fallback                    |
| Track B | 4. ML & Evaluation Lead                 | Abdulhamid Hilal Kabir (Abdulhamid) | 244110601001 | `csv_logger.py`, Colab LOGO ML, baselines, `ml_predictor.py`                       |
| Track B | 5. Flutter Android App Lead             | Muhammad Faris Fadhilah (Faris)     | 244110601035 | Flutter `.apk` (TCP 1883, dual staleness, chart, alerts)                           |
| Track B | 6. System Integrator & Failover Lead    | Bandar Qaid Ahmed Abdulrab (Bandar) | 244110601013 | MQTT contract, Mosquitto + 2.4 GHz failover, `/backup_golden`, cross-track support |

---

## 2. Conflict-Free ESP32 Pinout Map (Purchased Hardware Match)

- **Board:** ESP32 DevKit V1 (30-Pin, CP2102, Micro-USB) + 30-Pin Expansion Base Shield (+1 identical hot-spare ESP32)
- **Power:** 5V/2A USB Adapter (USB-C port on Expansion Shield) or UGREEN 145W Power Bank (Micro-USB on ESP32; enable Low-Current Mode if needed)
- **STRICT RULE:** **NEVER use `GPIO 12`** (boot strapping pin — causes boot failure if pulled HIGH).

| Module (Purchased Model)                 | Module Pin            | ESP32 GPIO            | Power Rail      | Firmware / Hardware Notes                                                                                                       |
| :--------------------------------------- | :-------------------- | :-------------------- | :-------------- | :------------------------------------------------------------------------------------------------------------------------------ |
| **HC-SR04-P #1 (Primary, RCWL-9610A)**   | `TRIG`                | `GPIO 13`             | `3.3V`          | Native 3–5.5V chip — **no voltage divider needed on `ECHO`**.                                                                   |
| **HC-SR04-P #1 (Primary, RCWL-9610A)**   | `ECHO`                | `GPIO 14`             | `3.3V`          | 5-ping burst median (40 ms apart) inside each 2 s loop.                                                                         |
| **HC-SR04-P #2 (Hot Spare)**             | `TRIG` / `ECHO`       | `GPIO 27` / `GPIO 26` | `3.3V`          | Reserved pins; keep unconnected unless swapping spare.                                                                          |
| **FC-37 Rain Sensor Module**             | `A0` (Analog)         | `GPIO 34`             | `3.3V`          | Input-only **ADC1** pin (safe alongside Wi-Fi). Wipe dry after runs.                                                            |
| **DHT22 AM2302 (3-Pin Module)**          | `DATA` (`OUT`)        | `GPIO 4`              | `3.3V`          | Built-in pull-up on module. Hold last valid value (`75.0%` fallback) on `NaN`.                                                  |
| **Horizontal Float Switch**              | `Wire 1` / `Wire 2`   | `GPIO 25` / `GND`     | `INPUT_PULLUP`  | Mounted at `15.5 cm` with Neutral Silicone Sealant. Independent failsafe.                                                       |
| **Green LED (AMAN / LOW)**               | Anode (+) via `220 Ω` | `GPIO 16`             | `GND` cathode   | Mounted on 400P mini breadboard.                                                                                                |
| **Yellow LED (SIAGA / MEDIUM)**          | Anode (+) via `220 Ω` | `GPIO 17`             | `GND` cathode   | Mounted on 400P mini breadboard.                                                                                                |
| **Red LED (BAHAYA / HIGH)**              | Anode (+) via `220 Ω` | `GPIO 18`             | `GND` cathode   | Mounted on 400P mini breadboard.                                                                                                |
| **Blue 3-Pin Active Buzzer (Low-Level)** | `I/O` (`VCC` / `GND`) | `GPIO 19`             | **`3.3V` ONLY** | **CRITICAL:** Wire `VCC` strictly to `3.3V` (NOT `5V`) so `HIGH` turns it off cleanly. Logic: **`LOW = ON`**, **`HIGH = OFF`**. |

---

## 3. Edge Signal Processing & Unscaled Regression Equation

1. **Tank Height Calibration (`TANK_HEIGHT_CM`):** Measure exact vertical distance from the HC-SR04-P transducer face (flush on top lid) to the empty interior floor of the `15 × 15 × 22 cm` tank (expected `~21.5–22.0 cm`).
   - `water_level_now = clamp(TANK_HEIGHT_CM - median_distance_cm, 0.0, TANK_HEIGHT_CM)`
2. **Within-Cycle Burst Median (Zero Cross-Cycle Lag):**
   - Every `2000 ms` loop, fire **5 pings spaced `40 ms` apart** (`~200 ms` total), sort the 5 readings, and use the middle (`[2]`) value.
3. **Exact 10-Second Rise Speed (`6-Entry Ring Buffer`):**
   - Store 6 consecutive `water_level_now` samples at 2 s intervals (`buf[0]` = `t-10s` ... `buf[5]` = `t`).
   - `rise_speed = h(t) - h(t - 10s)` (units: `cm / 10s`).
4. **Unscaled Edge Prediction Equation (Mirrors Python 100%):**
   - Trained in Colab using `LinearRegression()` **without feature scaling**; raw coefficients exported to `model_weights.json` and pasted verbatim into `main_mqtt.ino`:
   - `edge_pred_30s = b0 + (b1 * water_level_now) + (b2 * rise_speed) + (b3 * rain_value)` _(+ `b4 _ humidity` only if Day 1 ablation proves it improves LOGO MAE)\*.

---

## 4. Locked MQTT Contract & Failover Configuration

- **Unique Team Topic Prefix:** `slinga_k5_244/flood/...`
- **Primary Broker:** `broker.hivemq.com`, TCP Port `1883`
- **Emergency Local Broker:** Local `Mosquitto` on Role 6's laptop over a **2.4 GHz phone hotspot**, TCP Port `1883` _(on iPhone hotspots, enable "Maximize Compatibility")_.
- **Keep-Alive & LWT:** ESP32 connects with `keepAlive = 5 s` and Last Will & Testament (`retain = true`) publishing `"offline"` to `slinga_k5_244/flood/status`. Upon connect, ESP32 immediately publishes `"online"` (`retain = true`).

### Topics & Exact JSON Payloads

| Topic                           | Publisher -> Subscribers     | Retain  | Payload Format                                                                                                                                   |
| :------------------------------ | :--------------------------- | :-----: | :----------------------------------------------------------------------------------------------------------------------------------------------- |
| `slinga_k5_244/flood/status`    | ESP32 -> Python & Flutter    | `true`  | `"online"` or `"offline"`                                                                                                                        |
| `slinga_k5_244/flood/telemetry` | ESP32 -> Python & Flutter    | `false` | `{"water_level_now": 7.4, "rise_speed": 2.9, "rain_value": 820, "humidity": 84.5, "float_alert": 0, "edge_pred_30s": 15.8, "edge_risk": "HIGH"}` |
| `slinga_k5_244/flood/risk`      | Python ML -> Flutter & ESP32 | `false` | `{"pred_30s": 15.8, "risk": "HIGH", "label": "Merah", "dt_risk": "HIGH", "source": "python_ml"}`                                                 |

---

## 5. Authoritative Risk Rule & Dual Staleness Protection

### Authoritative Risk Rule (Identical on Python & ESP32)

- `LOW` (`Hijau`): `pred_30s < 10.0 cm`
- `MEDIUM` (`Kuning`): `10.0 cm <= pred_30s < 15.0 cm`
- `HIGH` (`Merah`): `pred_30s >= 15.0 cm` confirmed for **2 consecutive readings (`4 s`)**
- **Clear Hysteresis:** Once in `HIGH`, downgrade to `MEDIUM` only when `pred_30s < 13.5 cm` for **2 consecutive readings (`4 s`)**
- **Hardware Failsafe Override:** `float_alert == 1` triggers `HIGH` immediately (`0 s` delay)
- **Decision Tree (`dt_risk`):** Trained directly on raw features `[water_level_now, rise_speed, rain_value]` (zero `pred_30s` leakage); logged for comparative reporting only so UI numbers and badges never contradict each other.

### Dual Staleness & Autonomous Edge Rules

1. **Flutter — Device Offline (`lastTelemetryAt`):** If `status == "offline"` OR no `telemetry` message arrives for **`> 8 s`** -> UI switches to **Grey/Amber (`PERANGKAT OFFLINE / DATA USANG`)** with `"Terakhir diperbarui: Xs lalu"`. Never freezes on Green.
2. **Flutter — Laptop Crash (`lastRiskAt`):** If `telemetry` is fresh (`<= 8 s`) BUT no `risk` message arrives for **`> 6 s`** -> UI switches seamlessly to displaying `edge_pred_30s` and `edge_risk` with an amber **`EDGE MODE (LAPTOP OFFLINE)`** banner.
3. **ESP32 — Local Autonomy (`lastRiskRxMs`):** If no `risk` message arrives for **`> 6 s`** (Wi-Fi loss, broker outage, or laptop crash) -> ESP32 drives LEDs and buzzer directly from `edge_risk` + `float_alert`.
