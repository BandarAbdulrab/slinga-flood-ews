# Slinga Flood EWS — Predictive IoT Flood Early-Warning System

[![Platform](https://img.shields.io/badge/Hardware-ESP32%20DevKit%20V1-blue)](#hardware--gpio-pinout)
[![ML](https://img.shields.io/badge/ML-scikit--learn%201.6.1-orange)](#machine-learning-pipeline--evaluation)
[![App](https://img.shields.io/badge/Mobile-Flutter%20Android-02569B)](#flutter-android-app)
[![Protocol](https://img.shields.io/badge/Telemetry-MQTT%20TCP%201883-green)](#mqtt-contract--authoritative-risk-engine)

A low-cost, end-to-end **predictive IoT Flood Early-Warning System (EWS)** prototype built for **Desa Slinga** along the **Klawing River corridor and Bendung Slinga** (Kaligondang, Purbalingga, Central Java, Indonesia).

Unlike conventional static-threshold water alarms that only trigger *after* water crosses the danger line, **Slinga Flood EWS** streams multi-sensor telemetry every 2 seconds over MQTT, forecasts water level **30 seconds ahead (`pred_30s`)** using an unscaled Ordinary Least Squares (OLS) Linear Regression model deployed identically on both the Python backend and the ESP32 microcontroller, and alerts citizens on an Android Flutter dashboard with three-layer fault resilience.

> **Academic Context:** Developed by **Kelompok 5 (Informatics, Semester 5)**, Faculty of Science and Technology, **UIN Prof. K.H. Saifuddin Zuhri Purwokerto** (2026), following an official field observation visit to the Desa Slinga Village Government (`Surat Izin No. B.1024/Un.19/WD.1.SAINTEK/KM.00.1/11/2026`).

---

## Key Verified Results

| Metric | Verified Result | Notes |
| :--- | :--- | :--- |
| **Dataset Integrity** | **100% real physical tank data** (`0%` synthetic) | 16 recorded cycles → Cycle 7 splash anomaly excluded & archived → **15 clean cycles**, 892 telemetry rows, **667** leak-free `+30 s` shifted rows |
| **Forecast Error (15-Fold LOGO CV)** | **MAE `1.38 ± 0.60 cm`** \| **RMSE `1.61 ± 0.61 cm`** | Pooled OOF: MAE `1.37 cm`, RMSE `1.71 cm`, **R² = `0.8306`**, Mean Bias `+0.08 cm` |
| **Baseline Reduction** | **`-39.1%` MAE** vs. Persistence (`2.27 ± 1.52 cm`) | **`-19.1%` to `-20.8%` MAE** vs. 3× Linear Extrapolation (`1.71`–`1.74 cm` depending on clipping bound) |
| **Humidity Feature Ablation** | **Dropped honestly (`+0.09 cm` worse MAE)** | Adding DHT22 humidity worsened MAE to `1.47 ± 0.77 cm`; retained for UI weather context only |
| **3-Class Risk Accuracy** | **LR-Threshold: `80.7% ± 18.3%`** (Pooled `78.7%`) | Diagnostic `DecisionTreeClassifier` (`max_depth=4`): `78.5% ± 25.8%` (Pooled `79.9%`); Agreement `83.2%` fold-avg / `85.9%` pooled |
| **Safety-Critical Record** | **`0` Critical Misses** \| **`0` Extreme False Alarms** | Across all 667 OOF rows, `True HIGH → Pred LOW = 0` and `True LOW → Pred HIGH = 0` on both models |
| **Operational Replay Lead Time** | **`6.6 s` average early warning** (`2.5–12.1 s`) | Triggers at average `13.9 cm` (before `15.0 cm` danger line); identical under full-model and out-of-fold weights; `0` false alarms on dry stable-high cycles |
| **Prototype BOM Cost** | **~Rp 530,000 – Rp 570,000** (incl. hot-spares) | >40% under the Rp 1,000,000 budget cap (extra ESP32, ultrasonic, and rain sensor included) |

---

## System Architecture (v3 Locked)

The system separates physical sensing, edge processing, MQTT messaging, ML inference, and mobile alerting across **four layers**, with **no single point of failure**:

```mermaid
flowchart LR
    subgraph L1["1. Physical Tank Rig (3.3V)"]
        S1["HC-SR04-P Ultrasonic\n(5-ping burst median)"]
        S2["FC-37 Rain Sensor\n(ADC1 GPIO 34)"]
        S3["DHT22 Humidity\n(UI Context)"]
        S4["Horizontal Float Switch\n(15.5 cm Failsafe)"]
    end

    subgraph L2["2. ESP32 Edge Node (main_mqtt.ino)"]
        E1["6-Entry Ring Buffer\nrise_speed = h(t) - h(t-10s)"]
        E2["Onboard Unscaled OLS\nedge_pred_30s & edge_risk"]
        E3["LEDs (G/Y/R) + Buzzer\n+ 0s Float Override"]
    end

    subgraph L3["3. Dual MQTT Broker (TCP 1883)"]
        B1["Primary: broker.hivemq.com\nFailover: Local Mosquitto (<60s)"]
    end

    subgraph L4["4. Backend ML & Mobile App"]
        M1["Python ml_predictor.py\nUnscaled LR + Diagnostic DT"]
        A1["Flutter Android App\nChart, Alerts & Dual Staleness"]
    end

    S1 & S2 & S3 & S4 --> E1 --> E2 --> E3
    E2 -- "telemetry (2s) & LWT status (5s)" --> B1
    B1 -- "telemetry" --> M1
    M1 -- "risk (pred_30s, risk, dt_risk)" --> B1
    B1 -- "risk (Edge Mode if silent >6s)" --> E3
    B1 -- "status + telemetry + risk" --> A1
```

### Three-Layer Fault Resilience
1. **ESP32 Local Autonomy (`> 6 s` risk silence):** If Wi-Fi drops, the broker fails, or the ML laptop stops sending `risk` messages for `> 6 s`, the ESP32 automatically drives the local LEDs and buzzer using its identical onboard unscaled regression weights (`edge_pred_30s` / `edge_risk`).
2. **Flutter Dual Staleness Detection (`> 6 s` / `> 8 s`):**
   - Telemetry fresh (`≤ 8 s`), risk silent (`> 6 s`) → switches seamlessly to `edge_pred_30s` / `edge_risk` with an amber **`EDGE MODE (LAPTOP OFFLINE)`** banner.
   - Telemetry silent (`> 8 s`) or MQTT LWT `"offline"` → displays grey **`PERANGKAT OFFLINE / DATA USANG`** with elapsed seconds (never freezes on Green).
3. **Hardware Failsafe & Broker Failover:** A mechanical float switch at `15.5 cm` forces `HIGH` with **`0 s` delay** regardless of software or network state. A preconfigured local Eclipse Mosquitto broker (`ml_backend/mosquitto_slinga.conf`) provides `< 60 s` failover over a 2.4 GHz hotspot.

---

## Hardware & GPIO Pinout

The tabletop test rig uses a transparent `15 × 15 × 22 cm` manual pour/drain water tank (calibrated transducer-to-floor height `TANK_HEIGHT_CM = 21.8 cm`) mounted over an 18 L catch bucket, keeping all electronics isolated on a dry deck.

![Tabletop Tank Rig Blueprint](docs/tank_rig_blueprint.png)

### Locked ESP32 DevKit V1 (30-Pin) Pinout

> **Safety Rules:** Keep the 30-pin Expansion Base Shield jumper strictly on **`V–3.3V`**. **Never use `GPIO 12`** (boot strapping pin). Power the 3-pin active buzzer from **`3.3V` only** so `HIGH` silences it cleanly (`LOW = ON`, `HIGH = OFF`).

| Component | Module Pin | ESP32 GPIO | Power Rail | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **HC-SR04-P #1 (Primary, RCWL-9610A)** | `TRIG` / `ECHO` | `GPIO 13` / `GPIO 14` | `3.3V` | Native 3–5.5V chip (no voltage divider needed); 5-ping burst median (40 ms spacing) |
| **HC-SR04-P #2 (Hot Spare)** | `TRIG` / `ECHO` | `GPIO 27` / `GPIO 26` | `3.3V` | Reserved spare pins |
| **FC-37 Rain Sensor** | `A0` (Analog) | `GPIO 34` | `3.3V` | Input-only **ADC1** (safe with Wi-Fi); inverted scale (~4095 dry, <1800 heavy rain) |
| **DHT22 (AM2302)** | `DATA` | `GPIO 4` | `3.3V` | UI weather context; holds last valid reading (`75.0%` fallback on `NaN`) |
| **Horizontal Float Switch** | `SIG` / `GND` | `GPIO 25` / `GND` | `INPUT_PULLUP` | Sealed at `15.5 cm` with neutral silicone (`LOW = triggered / WET`) |
| **Status LEDs (Green / Yellow / Red)** | Anode via `220 Ω` | `GPIO 16` / `17` / `18` | `3.3V` / `GND` | `LOW` (Green), `MEDIUM` (Yellow), `HIGH` (Red) |
| **Blue 3-Pin Active Buzzer** | `I/O` | `GPIO 19` | **`3.3V` ONLY** | Low-level trigger (`LOW = ON`, `HIGH = OFF`) |

Full breadboard coordinates are documented in [`docs/Connections.txt`](docs/Connections.txt) and [`docs/SPEC_MQTT_AND_PINOUT.md`](docs/SPEC_MQTT_AND_PINOUT.md).

---

## MQTT Contract & Authoritative Risk Engine

- **Primary Broker:** `broker.hivemq.com:1883` | **Failover Broker:** Local Mosquitto (`1883`)
- **Keep-Alive & LWT:** `5 s` keep-alive; retained Last Will & Testament publishes `"offline"` on unexpected power loss.

| Topic | Direction | Retain | Payload Example |
| :--- | :--- | :---: | :--- |
| `slinga_k5_244/flood/status` | ESP32 → Python & App | `true` | `"online"` or `"offline"` |
| `slinga_k5_244/flood/telemetry` | ESP32 → Python & App | `false` | `{"water_level_now": 7.4, "rise_speed": 2.9, "rain_value": 820, "humidity": 84.5, "float_alert": 0, "edge_pred_30s": 15.8, "edge_risk": "HIGH"}` |
| `slinga_k5_244/flood/risk` | Python ML → App & ESP32 | `false` | `{"pred_30s": 15.8, "risk": "HIGH", "label": "Merah", "dt_risk": "HIGH", "source": "python_ml"}` |

### Authoritative Risk State Machine (Identical on Python & ESP32)
- **`LOW` (Aman / Green):** `pred_30s < 10.0 cm`
- **`MEDIUM` (Siaga / Yellow):** `10.0 cm ≤ pred_30s < 15.0 cm` (also held during the 1st reading `≥ 15.0 cm` while awaiting confirmation)
- **`HIGH` (Bahaya / Red — Anti-Splash):** `pred_30s ≥ 15.0 cm` for **2 consecutive readings (`4 s`)**
- **Clear Hysteresis (Anti-Flicker):** Downgrades from `HIGH` only when `pred_30s < 13.5 cm` for **2 consecutive readings (`4 s`)**
- **Hardware Override:** `float_alert == 1` forces `HIGH` immediately (**`0 s`** delay)

---

## Machine Learning Pipeline & Evaluation

### 1. Dataset & Data Cleansing Audit
- **Raw Archive:** [`ml_backend/slinga_dataset_raw_with_faulty_c7.csv`](ml_backend/slinga_dataset_raw_with_faulty_c7.csv) — 16 real pouring cycles covering 6 hydrological patterns (`drizzle`, `medium`, `heavy_steady`, `heavy_slow_fast`, `heavy_pause_surge`, `stable_high`).
- **Transparent Cycle 7 Exclusion:** During data auditing, **Cycle 7** showed a hardware splash fault where ultrasonic readings jumped impossibly from `6.8 cm → 18.6 cm` (`+12.8 cm`) and repeatedly dropped to `0.0 cm` (`-13.1 cm`) while the mechanical float switch at `15.5 cm` remained dry (`0`). Cycle 7 was excluded from training and preserved in the raw archive for auditability.
- **Official Clean Dataset:** [`ml_backend/slinga_dataset_official.csv`](ml_backend/slinga_dataset_official.csv) — **15 clean cycles** (Cycles 1–6, 8–16), 892 telemetry rows → **667 valid rows** after strictly within-cycle target shifting (`groupby('cycle_id').shift(-15)`, `+30 s` at 2 s intervals).
- **Target Class Distribution (`n = 667`):** `LOW = 208 (31.2%)`, `MEDIUM = 341 (51.1%)`, `HIGH = 118 (17.7%)`.

![Cycle 7 Sensor Anomaly Audit](ml_backend/journal_outputs/fig6_cycle7_anomaly.png)

### 2. Deployed Unscaled Linear Regression Equation
Features are intentionally left **unscaled** so the exact 4 coefficients run identically in Python (`ml_backend/models/model_weights.json`) and C++ on the ESP32 (`firmware/main_mqtt/main_mqtt.ino`):

```text
pred_30s = 4.162423 + (0.819895 * water_level_now) + (0.663146 * rise_speed) - (0.000280 * rain_value)
```

- **`+0.819895 * water_level_now`**: Anchors the 30-second forecast to current water height.
- **`+0.663146 * rise_speed`**: Captures 10-second upward momentum (`cm / 10 s`) while naturally damping ripple noise compared to naive `3.0×` linear extrapolation.
- **`-0.000280 * rain_value`**: Physically consistent with the **inverted FC-37 ADC scale** (dry `~4095`, heavy rain `~900`); heavy rainfall lowers the ADC value and adds up to `+0.9 cm` to the forecast.

### 3. Validation Strategy & Benchmark Results (15-Fold LOGO CV)
Standard random `80/20` splitting was rejected to prevent temporal leakage across adjacent 2-second samples. All models were evaluated via **15-Fold Leave-One-Group-Out Cross-Validation (LOGO CV)** grouped by `cycle_id` (train on 14 complete cycles, test on 1 unseen cycle).

| Model / Method | Fold MAE (cm) | Pooled RMSE (cm) | Pooled R² | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Baseline 1: Persistence (`h(t)`)** | `2.27 ± 1.52` | `2.88` | `0.5195` | Lags severely during rapid surges |
| **Baseline 2: 3× Linear Extrap. (`h(t) + 3·rise`)** | `1.71 ± 0.77`* | `2.45`* | `0.6514`* | Sensitive to surface ripples & overshoots |
| **Ablation: Unscaled LR + Humidity (4 features)** | `1.47 ± 0.77` | — | `0.8126` | Worsens MAE by `+0.09 cm` → **humidity dropped** |
| **Main Model: Unscaled OLS LR (3 features)** | **`1.38 ± 0.60`** | **`1.71`** *(Fold `1.61 ± 0.61`)* | **`0.8306`** | **Best overall (`-39.1%` MAE vs. Persistence)** |

<sub>*Baseline 2 clipped to physical tank height `[0, 21.8]` cm in `generate_ml_uas_report.py` (`1.71 ± 0.77 cm`, `-19.1%` LR reduction). In `train_flood_ml.py` with `[0, 25.0]` cm clipping, Baseline 2 MAE is `1.74 ± 0.80 cm` (`-20.8%` LR reduction); unclipped is `1.77 ± 0.84 cm` (`R² = 0.5756`). Unscaled LR predictions remain within `[1.38, 20.30]` cm and are identical across all variants.</sub>

| Baseline & Humidity Ablation | Predicted vs. Actual & Residuals |
| :---: | :---: |
| ![Baseline & Ablation MAE](ml_backend/journal_outputs/fig2_baseline_ablation.png) | ![Actual vs Predicted Scatter](ml_backend/journal_outputs/fig3_actual_vs_predicted_scatter.png) |

### 4. Classification Safety, Fold Variance & Hyperparameter Study
A secondary `DecisionTreeClassifier` (`max_depth=4`, trained strictly on raw sensor features without `pred_30s` leakage) is evaluated alongside the authoritative `LR-Threshold` rule:

- **Zero Safety-Critical Errors:** Both models achieve **`0` critical misses** (`True HIGH → Pred LOW = 0`) and **`0` extreme false alarms** (`True LOW → Pred HIGH = 0`). 100% of misclassifications occur only between adjacent classes (`LOW↔MEDIUM` or `MEDIUM↔HIGH`).
- **Why LR-Threshold Remains Authoritative over Decision Tree:** While `DT (depth=4)` achieves slightly higher pooled accuracy (`79.9%` vs. `78.7%`) and HIGH recall (`83.9%` vs. `66.9%`), it triggers substantially more `MEDIUM→HIGH` false alarms (`69` rows / `20.2%` vs. `49` rows / `14.4%`), relies `92.0%` on `water_level_now` alone, lacks continuous centimeter predictions for the Flutter chart and `13.5 cm` hysteresis, and failed (`0.0%`) on Cycle 10.
- **Explaining Fold Variance (Cycle 10):** 14 of 15 cycles perform strongly (including `100%` accuracy on dry `stable_high` Cycles 11 and 12). Cycle 10 (`stable_high`, `13.8 cm` with a still-wet rain pad at ADC `1817`) sits right at the `15 cm` boundary (`LR: 27.4%`, `DT: 0.0%`). Excluding Fold 10 from the 15-fold evaluation average lifts fold accuracy from `80.7% ± 18.3%` to `84.5% ± 11.9%` (LR) and `78.5% ± 25.8%` to `84.1% ± 15.5%` (DT).
- **Decision Tree `max_depth` Study:** Leaving `max_depth=None` severely overfits (pooled accuracy drops to `61.0%` with `2` critical misses and `1` extreme false alarm), whereas shallower trees (`max_depth=2`–`3`) generalize best (`85.5%` / `85.0%` pooled accuracy, `0` critical misses).

| 3×3 Out-of-Fold Confusion Matrices | Held-Out Flood Cycle Overlay (Cycle 14) |
| :---: | :---: |
| ![Confusion Matrices](ml_backend/journal_outputs/fig1_confusion_matrices.png) | ![Held-Out Cycle 14 Time-Series](ml_backend/journal_outputs/fig4_timeseries_flood_cycle.png) |

Full text & per-cycle reports are available in [`ml_backend/journal_outputs/ml_uas_evaluation_report.txt`](ml_backend/journal_outputs/ml_uas_evaluation_report.txt), [`ml_backend/journal_outputs/per_cycle_logo_metrics.csv`](ml_backend/journal_outputs/per_cycle_logo_metrics.csv), and [`ml_backend/journal_outputs/fig5_decision_tree.png`](ml_backend/journal_outputs/fig5_decision_tree.png).

---

## Repository Structure

```text
slinga-flood-ews/
├── firmware/
│   ├── main_mqtt/                 # Production ESP32 firmware (v3), Wokwi sim & PlatformIO config
│   │   ├── main_mqtt.ino          # 5-ping median, 10s ring buffer, embedded OLS weights, MQTT + Edge Mode
│   │   ├── platformio.ini         # PlatformIO dependencies (PubSubClient, ArduinoJson, DHT)
│   │   ├── diagram.json           # Wokwi circuit definition
│   │   └── wokwi.toml             # Wokwi simulator config
│   └── sensor_test/               # Bench calibration utility (tank height, rain ADC, float orientation)
│       └── sensor_test.ino
├── ml_backend/
│   ├── train_flood_ml.py          # Official leak-free 15-fold LOGO trainer, ablation & weight exporter
│   ├── train_flood_ml.ipynb       # Matching Google Colab notebook (pinned scikit-learn==1.6.1)
│   ├── generate_ml_uas_report.py  # Publication-grade 300-DPI figure & full UAS/journal report generator
│   ├── ml_predictor.py            # Live MQTT predictor (unscaled OLS + diagnostic DT + state machine)
│   ├── csv_logger.py              # Interactive MQTT telemetry/risk CSV logger with cycle & note tagging
│   ├── fake_esp32.py              # Simulated ESP32 MQTT publisher for hardware-free testing
│   ├── mosquitto_slinga.conf      # Emergency local Mosquitto broker config (TCP 1883)
│   ├── requirements.txt           # Pinned Python dependencies
│   ├── slinga_dataset_official.csv            # Official 15-cycle clean dataset (892 telemetry / 667 shifted)
│   ├── slinga_dataset_raw_with_faulty_c7.csv  # Unmodified 16-cycle archive retaining faulty Cycle 7
│   ├── models/                    # Exported model_weights.json, clf_model.pkl, and training charts
│   └── journal_outputs/           # 300-DPI figures (fig1–fig6), per_cycle_logo_metrics.csv, text report
├── flutter_app/                   # Android/cross-platform Flutter app (id.uinsaizu.k5.slinga_flood_ews)
│   ├── lib/main.dart              # Single-screen dashboard, 60s+30s chart, broker switcher, dual staleness
│   ├── android/.../MainActivity.kt # Native Android ToneGenerator MethodChannel alarm
│   └── pubspec.yaml               # mqtt_client, fl_chart, shared_preferences
├── docs/                          # Reports, UAS ML guide, specs, blueprints, observation permit & photos
│   ├── SPEC_MQTT_AND_PINOUT.md    # Locked single source of truth for pinout, MQTT & risk rules
│   ├── Connections.txt            # Exact 400-point breadboard wiring coordinates
│   ├── Laporan_Akhir_Proyek_IoT_Slinga_Flood_EWS_Kelompok5.docx
│   ├── Panduan_Lengkap_ML_UAS_dan_Jurnal_Slinga_Flood_EWS.docx
│   └── Buku_Panduan_Pameran_Slinga_Flood_EWS.docx
└── backup_golden/                 # Frozen exhibition recovery bundle (APK, firmware, ML models, docs)
```

---

## Quick Start

### 1. Python ML Backend & Evaluation

```bash
cd ml_backend
python -m venv .venv

# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

**Reproduce official training & export `models/model_weights.json` + `models/clf_model.pkl`:**
```bash
python train_flood_ml.py --csv slinga_dataset_official.csv --out-dir models
```

**Regenerate full evaluation report & 300-DPI figures in `journal_outputs/`** *(requires `matplotlib`)*:
```bash
pip install matplotlib
python generate_ml_uas_report.py
```

**Run live MQTT ML predictor:**
```bash
# Public HiveMQ broker (default)
python ml_predictor.py

# Or local Mosquitto failover broker
mosquitto -c mosquitto_slinga.conf -v
python ml_predictor.py --broker 127.0.0.1
```

**Test without physical hardware (simulated ESP32 publisher — scenarios: `demo_loop`, `surge`, `stable_high`, `drizzle`, `float_override`):**
```bash
python fake_esp32.py --scenario surge
```

### 2. ESP32 Firmware

1. Open `firmware/main_mqtt/main_mqtt.ino` in **Arduino IDE** (ESP32 Core 3.x) or build via **PlatformIO** (`pio run -t upload` inside `firmware/main_mqtt`).
2. Update `WIFI_SSID` / `WIFI_PASS` (and toggle `WOKWI_SIM` / `USE_LOCAL_BROKER` at the top of `main_mqtt.ino` as needed).
3. Before wet calibration on a new tank, flash `firmware/sensor_test/sensor_test.ino` to verify `TANK_HEIGHT_CM`, FC-37 ADC range, and `FLOAT_TRIGGER_STATE`.

### 3. Flutter Android App

```bash
cd flutter_app
flutter pub get

# Run on a connected Android device / emulator
flutter run

# Build release APK
flutter build apk --release
```

Inside the app, tap the broker settings icon to switch between `broker.hivemq.com` and a local Mosquitto IP in seconds without recompiling.

---

## Scientific Honesty, Limitations & Phase 2 Field Roadmap

> **Honest Time-Scale Bridge:** The `+30 s` horizon on a `21.8 cm` tabletop tank validates the end-to-end rate-of-rise predictive architecture and edge failover pipeline. Because open-channel river hydraulics in the Klawing River do **not** scale linearly from a tabletop box, Phase 2 field deployment must **not** simply multiply 30 seconds into minutes—it requires retraining on multi-season hydrological records from **BBWS Serayu Opak** and the **Slinga Rain Station (Desa Arenan)** alongside upstream river nodes to achieve operational warning lead times of tens of minutes to hours.

| System Aspect | Phase 1 (Current Tabletop Prototype) | Phase 2 (Klawing River Field Deployment) |
| :--- | :--- | :--- |
| **Water-Level Sensor** | HC-SR04-P (`3.3V`, indoor, 2–400 cm) | Waterproof JSN-SR04T or 24/60 GHz Radar level sensor |
| **Rainfall Sensor** | Resistive FC-37 analog plate | Calibrated Tipping-Bucket Rain Gauge (mm/hr, BMKG/BBWS standard) |
| **Enclosure & Power** | Open breadboard; 5V/2A USB / Power Bank | IP65/IP67 weatherproof enclosure + surge protection; 20–50 Wp Solar + MPPT + LiFePO4 |
| **Backhaul Network** | 2.4 GHz Wi-Fi + Local Mosquitto failover | LoRaWAN long-range link or 4G LTE cellular modem + external antenna |
| **Weir Monitoring** | Single level sensor + `15.5 cm` float failsafe | Dual upstream–downstream sensors across Bendung Slinga intake (`Δh` head-loss blockage detection) |
| **ML Dataset & Model** | 15 manual tank cycles (`667` rows, `+30 s`) | Multi-season BBWS/BPBD records + upstream nodes (Karangreja/Mrebet) + pruned DT (`max_depth=2–3`) |

---

## Exhibition Demo & Team (Kelompok 5)

![IoT Exhibition Demo — Kelompok 5](docs/b8b7ae06-f196-465b-a4b9-45d6584bd85a.jpg)

| Track | Member | Student ID (NIM) | Primary Role |
| :--- | :--- | :--- | :--- |
| **Track A** | Rio Alwi Syahputra | `244110601045` | Hardware & Wiring Lead (30-Pin Shield, Electrical Safety) |
| **Track A** | Aziz Febriyanto | `244110601011` | Tank Rig, Calibration, Desa Slinga Field Observation & Report Lead |
| **Track A** | Ariqoh Nahdif Febrians | `244110601008` | ESP32 Firmware, 5-Ping Burst Median & Edge Autonomy Lead |
| **Track B** | Abdulhamid Hilal Kabir | `244110601001` | Dataset Logger, LOGO CV ML Training & Baseline Evaluation Lead |
| **Track B** | Muhammad Faris Fadhilah | `244110601035` | Flutter Android App Lead (TCP 1883, Charts, Alarms & Staleness) |
| **Track B** | Bandar Qaid Ahmed Abdulrab | `244110601013` | System Integrator, MQTT Contract & Mosquitto Failover Lead |

---

## Documentation Index

- **[`docs/SPEC_MQTT_AND_PINOUT.md`](docs/SPEC_MQTT_AND_PINOUT.md)** — Locked v3 pinout, MQTT topics, payloads, and risk rules
- **[`docs/Laporan_Akhir_Proyek_IoT_Slinga_Flood_EWS_Kelompok5.docx`](docs/Laporan_Akhir_Proyek_IoT_Slinga_Flood_EWS_Kelompok5.docx)** — Full IoT Final Project Report
- **[`docs/Panduan_Lengkap_ML_UAS_dan_Jurnal_Slinga_Flood_EWS.docx`](docs/Panduan_Lengkap_ML_UAS_dan_Jurnal_Slinga_Flood_EWS.docx)** — Complete Machine Learning Evaluation, Viva Q&A, and IMRaD Journal Guide
- **[`docs/Buku_Panduan_Pameran_Slinga_Flood_EWS.docx`](docs/Buku_Panduan_Pameran_Slinga_Flood_EWS.docx)** — Exhibition Handbook
- **[`docs/Surat Observasi Matakuliah.pdf`](docs/Surat%20Observasi%20Matakuliah.pdf)** — Official Desa Slinga Observation Permit
