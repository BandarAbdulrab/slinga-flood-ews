# Master Project Execution Plan (v3 — Final, Locked): Predictive IoT Flood Early-Warning System (Desa Slinga, Purbalingga)

**Project Title:** _Perancangan dan Pengembangan Prototipe Sistem Peringatan Dini Banjir Prediktif Berbasis IoT Berbiaya Rendah untuk Desa Slinga, Purbalingga, Menggunakan ESP32, MQTT, dan Machine Learning_

**Institution:** Program Studi Informatika, Fakultas Sains dan Teknologi, UIN Prof. K.H. Saifuddin Zuhri Purwokerto

**Team:** Kelompok 5 (6 Members)

**Target Budget:** Rp460,000–Rp655,000 _(includes spare ESP32, spare HC-SR04, and spare FC-37; hard cap: Rp1,000,000)_

**Hackathon Window:** 2 Days ($8\text{ hours/day} = 16\text{ hours}$ total) + Day 3 Live Exhibition

---

## 0. Non-Negotiable Grading & Project Requirements (Anchor Checklist)

Every design choice in this plan exists to satisfy these eight mandatory constraints:

1. **Predictive ML, Not Basic Automation:** The system must forecast _future_ water levels ($t + 30\text{ s}$) using Machine Learning trained on real tank data and compare against honest baselines—not merely sound an alarm at a static height.
2. **Real-Time MQTT Telemetry:** Sensor readings and predictions must stream continuously via MQTT every $2\text{ s}$ with explicit offline/staleness protection.
3. **Raw DIY Microcontroller Hardware:** Built strictly from raw DIY modules (ESP32 DevKit V1 + Expansion Shield + individual sensors); no commercial weather stations.
4. **Total Budget Cap:** All components combined must stay strictly $\le \text{Rp1,000,000}$.
5. **Flutter Android App (`.apk`):** A working installable Flutter Android application displaying live water level, rainfall status, $+30\text{ s}$ prediction, risk badge/alerts, historical graph, and offline/edge status.
6. **Beginner-Friendly & Fully Explainable:** Every member of Kelompok 5 must understand and explain their own module live without reading from AI notes.
7. **2-Day Hackathon Build + Day 3 Interactive Demo:** Pre-planning, purchasing, code preparation, and bench testing are allowed beforehand; final assembly, official dataset collection, training, and end-to-end validation are executed cleanly during the 2-day hackathon.
8. **Real-World _Dinas_ Validation:** Backed by a real 15-minute interview with BPBD Kabupaten Purbalingga or Pemerintah Desa Slinga.

---

## 1. Team Organization: Together $\rightarrow$ Split $\rightarrow$ Merge Rhythm

To keep 6 beginners moving fast without stepping on each other's toes, follow this exact team cadence:

| Stage                                                           | Team Mode                            | Focus                                                                                                                                                                                                                                            |
| :-------------------------------------------------------------- | :----------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Stage 0A (Pre-Hackathon Kickoff)**                            | **ALL 6 TOGETHER** _(1–2 hrs)_       | Assign the 6 named roles below, review shopping links before checkout, lock the MQTT contract, and confirm a blank Flutter `.apk` builds on a real Android phone.                                                                                |
| **Stages 0B & 0C (Pre-Hackathon Prep)**                         | **SPLIT: Track A (3) & Track B (3)** | Track A creates wiring/rig blueprints, runs dry bench tests, preps the manual tank, and completes the _Dinas_ interview. Track B builds Python ML scripts, Flutter `.apk`, and Mosquitto failover.                                               |
| **Day 1 Morning (08:00–12:00)**                                 | **SPLIT: Track A (3) & Track B (3)** | Track A builds & calibrates the final hackathon rig + ESP32 firmware. Track B verifies live MQTT intake, logger, and Flutter `.apk` connection.                                                                                                  |
| **Day 1 Afternoon (13:00–14:45)**                               | **ALL 6 TOGETHER**                   | Record the official **12-cycle water-pour dataset** (pouring, timing, draining, tagging `cycle_id`, checking logs).                                                                                                                              |
| **Day 1 Afternoon (14:45–17:00) & Day 2 Morning (08:00–12:00)** | **SPLIT: Track A (3) & Track B (3)** | Track B runs `LeaveOneGroupOut` ML training in Colab, exports unscaled weights & `.pkl`, and polishes Flutter `.apk`. Track A pastes the 4 edge weights into ESP32, verifies local alerts/failsafe, and drafts _Dinas_/hardware report sections. |
| **Day 2 Afternoon (13:00–17:00)**                               | **ALL 6 TOGETHER**                   | Run timestamp-logged pass-criteria tests (Scenario A & B), 2.4 GHz hotspot failover drill, screenshot/video capture, and the **mandatory 30-minute team walkthrough**.                                                                           |
| **Day 3 (Exhibition)**                                          | **ALL 6 TOGETHER (Rotating Pairs)**  | Rotate 2 presenters (pitch & demo), 2 operators (water refill & laptop monitor), and 2 Q&A floaters.                                                                                                                                             |

### 1.1 Kelompok 5 Roster & Rebalanced Single-Owner Roles

Assign each of the 6 members to **one primary role** during Stage 0A Kickoff. Notice that the _Dinas_ interview & report coordination are placed on **Track A** so Track B's System Integrator is not overloaded.

| Roster Member              | NIM            |
| :------------------------- | :------------- |
| Abdul Hamid Hilal Kabir    | `244110601001` |
| Ariqoh Nahdif Febrians     | `244110601008` |
| Aziz Febriyanto            | `244110601011` |
| Bandar Qaid Ahmed Abdulrab | `244110601013` |
| Muhammad Faris Fadhilah    | `244110601035` |
| Rio Alwi Syahputra         | `244110601045` |

| Track       | Role Title                                    | Assigned Member | Primary Deliverable Ownership                                                                                             |
| :---------- | :-------------------------------------------- | :-------------- | :------------------------------------------------------------------------------------------------------------------------ |
| **Track A** | **1. Hardware & Wiring Lead**                 | `[Assign Name]` | Parts checkout (including spares), 30-pin shield wiring, dry bench test, electrical/water safety.                         |
| **Track A** | **2. Rig, Calibration & _Dinas_/Report Lead** | `[Assign Name]` | Two-box manual tank build, drain tuning, $15\text{ cm}$ marker, BPBD/Pemdes Slinga interview, and final report assembly.  |
| **Track A** | **3. ESP32 Firmware & Edge Lead**             | `[Assign Name]` | `sensor_test.ino`, `main_mqtt.ino`, $5\text{ s}$ keep-alive LWT, burst median, edge linear-regression fallback.           |
| **Track B** | **4. ML & Evaluation Lead**                   | `[Assign Name]` | `csv_logger.py`, Google Colab `LeaveOneGroupOut` training, baseline comparisons, `ml_predictor.py`, version pinning.      |
| **Track B** | **5. Flutter Android App Lead**               | `[Assign Name]` | Single-screen Flutter `.apk` (live MQTT TCP `1883`, dual staleness/edge banners, `+30s` card, chart, sound alerts).       |
| **Track B** | **6. System Integrator & Failover Lead**      | `[Assign Name]` | Owns the locked MQTT contract, local Mosquitto + 2.4 GHz hotspot failover, IoT MQTT Panel fallback, and `/backup_golden`. |

---

## 2. Core Framing, Scope Guardrails & Data Integrity

- **Primary User Focus:** **Desa Slinga residents living and working along Sungai Klawing** who need advance personal warnings on their phones when upstream Gunung Slamet rain triggers sudden river surges. _(Weir intake debris/log blockage monitoring at Bendung Slinga with dual sensors is explicitly scoped as a **Phase 2 extension**.)_
- **Honest Time-Scale Bridge:** Use this exact framing in presentations and reports: _"The $30\text{ s}$ prediction horizon on our $\approx 20\text{ cm}$ tabletop tank **illustrates** how rapid-rise prediction can provide advance flood warning on Sungai Klawing; because river hydraulics do not scale linearly, a real-world deployment would set its target lead time based on BPBD/Desa Slinga guidance and retrain on multi-season river hydrology."_
- **Beginner Scope Guardrails (One Clean Stack):**
  1. **ONE Custom Mobile App:** Build **only the Flutter Android `.apk`** (TCP Port `1883`—no web PWA codebase to maintain and no HTTPS/WebSocket mixed-content issues). Keep a pre-configured free generic app (**IoT MQTT Panel** on Android or **MQTT Explorer** on laptop) as a zero-code emergency fallback.
  2. **1x Primary HC-SR04 Mounted (+1 Spare):** Mount one HC-SR04 cleanly to eliminate echo cross-talk inside a small tank; keep the second unit as an instant spare.
  3. **100% Manual Water Rig (No Pump Wiring):** Pour from a pitcher through a perforated cup into the top box with a bottom drain hose into a catch bucket. Do **not** wire a $5\text{ V}$ pump to the ESP32 or share its USB adapter.
- **Data Integrity Rule:** Any synthetic CSV created in Phase 0 purely to smoke-test Colab code must be named `DEV_SYNTHETIC_ONLY.csv`, deleted before Day 1, and **never** shown as model results. During Day 1 official collection, a recorded cycle may be dropped **only for a documented hardware fault** (e.g., loose wire, sensor unplugged, tank leak)—never because of how the model scores on it.

### 2.1 Human vs. AI Responsibility Matrix

| Area                       | What AI Does (Speed & Accuracy)                                                                                                             | What the Team Must Do Physically                                                                                                    |
| :------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------ | :---------------------------------------------------------------------------------------------------------------------------------- |
| **Design & Pinout**        | Locks MQTT JSON contract, strapping-pin-safe pinout, and shopping checklist.                                                                | Verify physical parts (30-pin fit, $3.3\text{ V}/5\text{ V}$ ratings) before powering on.                                           |
| **Code Scaffolding**       | Generates `sensor_test.ino`, `main_mqtt.ino`, `fake_esp32.py`, `csv_logger.py`, Colab notebook, `ml_predictor.py`, and Flutter `.apk` code. | Flash ESP32, compile & sideload `.apk` onto 2 real Android phones, verify `sklearn.__version__`, and measure real `TANK_HEIGHT_CM`. |
| **Dataset & ML**           | Writes `LeaveOneGroupOut` evaluation, baseline comparisons, `humidity` ablation, and timestamp lead-time analysis.                          | Physically pour all **12 official cycles** on Day 1 and run logged wet verification tests on Day 2.                                 |
| **Explainability & Pitch** | Drafts Q&A cheat-card and open-ended _Dinas_ interview sheet.                                                                               | Complete the **30-minute Day 2 walkthrough** so all 6 members explain their own modules confidently.                                |

---

## 3. Locked Technical Specification (Single Source of Truth)

### 3.1 Repository Structure

```text
slinga-flood-ews/
├── docs/
│   ├── SPEC_MQTT_AND_PINOUT.md       # Locked topics, JSON format, GPIO map
│   ├── wiring_diagram.png            # Color-coded pin-by-pin diagram
│   ├── tank_rig_blueprint.png        # Tank dimensions, 15 cm line & dry zone
│   ├── dinas_interview_sheet.md      # Open-ended BPBD / Pemdes Slinga guide
│   └── citation_cheat_card.md        # Verified source URLs for Day 3 Q&A
├── firmware/
│   ├── sensor_test/                  # Individual sensor desk-check sketch
│   └── main_mqtt/                    # Production ESP32 sketch + edge fallback
├── ml_backend/
│   ├── requirements.txt              # Pinned scikit-learn, pandas, paho-mqtt versions
│   ├── fake_esp32.py                 # Simulated MQTT publisher for Phase 0 testing
│   ├── csv_logger.py                 # Logs telemetry + risk timestamps + cycle_id
│   ├── train_flood_ml.ipynb          # Leak-free LeaveOneGroupOut Colab training
│   ├── ml_predictor.py               # Live scikit-learn MQTT predictor
│   └── models/                       # model_weights.json + pinned clf_model.pkl
├── flutter_app/                      # Single-screen Flutter Android app (.apk)
└── backup_golden/                    # Frozen verified backup (2 laptops + USB)
```

### 3.2 Locked MQTT Contract, Dual Staleness Detection & Authoritative Risk Rule

- **Unique Team Topic Prefix:** `slinga_k5_244/...` (prevents collisions or interference on public HiveMQ).
- **Primary Broker:** `broker.hivemq.com`, TCP Port `1883`.
- **Offline Emergency Broker:** Local `Mosquitto` on Role 6's laptop over a dedicated **2.4 GHz phone hotspot**, TCP Port `1883` _(on iPhone hotspots, enable **"Maximize Compatibility"** so ESP32 can see 2.4 GHz)_.
- **MQTT Keep-Alive & Dual Staleness Protection (Eliminates Silent Failure):**
  1. **ESP32 Keep-Alive = $5\text{ s}$:** ESP32 sets MQTT keep-alive to $5\text{ s}$ with a Last Will (`retain=true`) publishing `"offline"` to `slinga_k5_244/flood/status` and immediately publishes `"online"` (`retain=true`) upon connecting.
  2. **Flutter App Tracks Two Timers Independently:**
     - `lastTelemetryAt` (primary detector): If `status == "offline"` **or** no telemetry arrives for $> 8\text{ s}$ $\rightarrow$ dashboard turns **Grey/Amber (`PERANGKAT OFFLINE / DATA USANG`)** and displays `"Terakhir diperbarui: Xs lalu"`. It **never** stays frozen on Green.
     - `lastRiskAt` (laptop-crash detector): If telemetry is still arriving ($< 8\text{ s}$) **but** no message arrives on `slinga_k5_244/flood/risk` for $> 6\text{ s}$ (meaning `ml_predictor.py` crashed) $\rightarrow$ Flutter automatically switches to displaying `edge_pred_30s` and `edge_risk` from the telemetry packet with a clear **`EDGE MODE (LAPTOP OFFLINE)`** amber tag.
  3. **ESP32 Local Autonomous Trigger:** ESP32 tracks `lastRiskRxMs`. Whenever **no `risk` packet arrives for $> 6\text{ s}$** (whether due to lost Wi-Fi, broker outage, or laptop crash), ESP32 immediately switches its local LEDs and buzzer to its onboard `edge_pred_30s` rule (plus the physical float switch).

| Topic                           | Flow                                | Payload Example                                                                                                                                  | Purpose                                                                 |
| :------------------------------ | :---------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------- |
| `slinga_k5_244/flood/status`    | ESP32 $\rightarrow$ App & Python    | `"online"` / `"offline"` _(retained LWT, $5\text{ s}$ keep-alive)_                                                                               | Fast disconnect signal.                                                 |
| `slinga_k5_244/flood/telemetry` | ESP32 $\rightarrow$ Python & App    | `{"water_level_now": 7.4, "rise_speed": 2.9, "rain_value": 820, "humidity": 84.5, "float_alert": 0, "edge_pred_30s": 15.8, "edge_risk": "HIGH"}` | Combined sensor JSON every $2\text{ s}$ + onboard edge fallback values. |
| `slinga_k5_244/flood/risk`      | Python ML $\rightarrow$ App & ESP32 | `{"pred_30s": 15.8, "risk": "HIGH", "label": "Merah", "dt_risk": "HIGH", "source": "python_ml"}`                                                 | Authoritative prediction & risk badge + diagnostic Decision Tree label. |

- **Single Authoritative Live Risk Rule (Zero Disagreement Between Number & Badge):**
  - Both `ml_predictor.py` and the ESP32 edge fallback compute `pred_30s` using the **exact same unscaled `LinearRegression` equation** and apply the **exact same deterministic thresholds + 2-reading confirmation + hysteresis**:
    - `LOW` (Green): $\hat{h}_{t+30} < 10.0\text{ cm}$
    - `MEDIUM` (Yellow): $10.0\text{ cm} \le \hat{h}_{t+30} < 15.0\text{ cm}$
    - `HIGH` (Red): $\hat{h}_{t+30} \ge 15.0\text{ cm}$ confirmed for **2 consecutive readings** ($4\text{ s}$ total) to block single-splash false alarms; clears from `HIGH` back to `MEDIUM` only when $\hat{h}_{t+30} < 13.5\text{ cm}$ for 2 consecutive readings (hysteresis prevents rapid flicker).
    - **Hardware Override:** `float_alert == 1` triggers `HIGH` immediately (0-second confirmation delay).
  - **Role of `DecisionTreeClassifier`:** Trained directly on raw sensor features (`[water_level_now, rise_speed, rain_value]`) without `pred_30s` leakage. Logged as `dt_risk` inside `slinga_k5_244/flood/risk` so you can report its `LeaveOneGroupOut` accuracy, confusion matrix, and **agreement rate (%)** with the authoritative regression-threshold rule without ever causing contradictory UI badges.

### 3.3 Beginner-Proof BOM With Critical Spares (Rp460,000–Rp655,000)

| Component                                                                                                            | Est. Cost (IDR)       | Qty                    | Critical Buying & Safety Notes                                                                                                            |
| :------------------------------------------------------------------------------------------------------------------- | :-------------------- | :--------------------- | :---------------------------------------------------------------------------------------------------------------------------------------- |
| **ESP32 DevKit V1 (30-Pin)** + 30-Pin Expansion Base Shield                                                          | Rp145,000–185,000     | **2 ESP32** + 1 Shield | **2nd ESP32 is your hot spare**—the only non-swappable part if a pin shorts. Confirm **30-pin** match.                                    |
| HC-SR04 Ultrasonic Sensor ($3.3\text{ V}/5\text{ V}$ compatible)                                                     | Rp30,000–65,000       | 2                      | Mount **1 primary**, keep **1 spare**. If $5\text{ V}$-only arrives, add $1\text{ k}\Omega + 2\text{ k}\Omega$ voltage divider on `ECHO`. |
| Raindrop Sensor Module (FC-37)                                                                                       | Rp25,000–40,000       | 2                      | **1 spare pad**—FC-37 corrodes fast when wet; wipe dry after each session.                                                                |
| DHT22 Module + Float Switch                                                                                          | Rp45,000–70,000       | 1 each                 | Mount DHT22 outside splash zone; mount float switch at $15.5\text{ cm}$.                                                                  |
| **3-Pin Active Buzzer Module** (onboard transistor), 3x LEDs (G/Y/R), $220\ \Omega$ Resistors, Jumper Pack (40+ pcs) | Rp30,000–45,000       | 1 set                  | Must be a **3-pin module** (`VCC`, `GND`, `I/O`) with built-in transistor so it never overloads an ESP32 GPIO.                            |
| 2x Clear Plastic Containers ($\ge 22\text{ cm}$ tall) + Silicone Drain Hose + Perforated Cup + Pitcher               | Rp110,000–150,000     | 1 set                  | 100% manual pour-and-drain rig (zero pump wiring or brownout risk).                                                                       |
| $5\text{ V}/2\text{ A}$ USB Adapter + Data USB Cable + **Power Bank (Backup)**                                       | Rp75,000–100,000      | 1 set                  | Power bank saves the demo if venue power drops. Keep power strips well away from water.                                                   |
| **TOTAL ESTIMATED BUDGET**                                                                                           | **Rp460,000–655,000** | —                      | $35\%\text{--}54\%$ **below the Rp1,000,000 hard cap.**                                                                                   |

### 3.4 Strapping-Pin-Safe ESP32 Pinout Map (`GPIO 12` Removed)

| Module                         | Pin                 | ESP32 GPIO              | Power Rail                       | Notes                                                                                 |
| :----------------------------- | :------------------ | :---------------------- | :------------------------------- | :------------------------------------------------------------------------------------ |
| **HC-SR04 #1 (Primary)**       | `TRIG` / `ECHO`     | `GPIO 13` / `GPIO 14`   | $5\text{ V}$ (or $3.3\text{ V}$) | Safe non-strapping GPIOs. Runs **5-ping burst median** inside each $2\text{ s}$ loop. |
| **HC-SR04 #2 (Spare)**         | `TRIG` / `ECHO`     | `GPIO 27` / `GPIO 26`   | $5\text{ V}$ (or $3.3\text{ V}$) | Unconnected spare unless needed later.                                                |
| **Rain Sensor FC-37**          | `A0` (Analog)       | `GPIO 34`               | $3.3\text{ V}$                   | Input-only **ADC1** pin (never conflicts with Wi-Fi).                                 |
| **DHT22**                      | `DATA`              | `GPIO 4`                | $3.3\text{ V}$                   | Hold last valid value (`75.0%` fallback) if `NaN`.                                    |
| **Float Switch**               | `SIG` / `GND`       | `GPIO 25` / `GND`       | `INPUT_PULLUP`                   | Independent hardware failsafe at $15.5\text{ cm}$.                                    |
| **Status LEDs (G / Y / R)**    | Anode (+)           | `GPIO 16` / `17` / `18` | via $220\ \Omega$                | Follows `risk` topic normally; switches to Edge Mode if silent $> 6\text{ s}$.        |
| **3-Pin Active Buzzer Module** | `I/O` (`VCC`/`GND`) | `GPIO 19`               | $3.3\text{ V}$                   | Sounds on confirmed `HIGH` or immediate float switch trip.                            |

### 3.5 Exact Sensor Filtering, `rise_speed` Buffer & Unscaled Edge Equation

- **Within-Cycle Burst Median (Zero Cross-Cycle Lag):** Every $2\text{ s}$, ESP32 fires **5 ultrasonic pings spaced $40\text{ ms}$ apart** ($\approx 200\text{ ms}$ total burst), sorts those 5 distances, and takes the median. Because all 5 pings happen _inside_ one $2\text{ s}$ cycle (never across 5 cycles), splash spikes are rejected with **zero multi-second lag**.
- **Exact $10\text{ s}$ Window (`6-Entry Ring Buffer`):** At $2\text{ s}$ sampling, store **6 consecutive values** (`buf[0]` at $t - 10\text{ s}$ through `buf[5]` at $t$) so that:
  $$\text{rise\_speed}_{10\text{s}} = h(t) - h(t - 10\text{ s}) \quad [\text{cm}/10\text{ s}]$$
- **Unscaled `LinearRegression` Edge Equation (Version-Proof):** Train `LinearRegression()` in Colab **without any feature scaler** (OLS regression does not require scaling). Save its raw coefficients to `model_weights.json` and paste the exact same raw weights into ESP32 C++:
  $$\hat{h}_{\text{edge}}(t + 30\text{ s}) = b_0 + b_1 \cdot h(t) + b_2 \cdot \text{rise\_speed}_{10\text{s}} + b_3 \cdot \text{rain\_value}$$
  _(If the Day 1 ablation test keeps `humidity`, add $+ b_4 \cdot \text{humidity}$; otherwise omit it cleanly.)_

---

## 4. Phase 0: Pre-Hackathon Preparation & Golden Backup (Days $-7$ to $-1$)

### Stage 0A: All-Team Kickoff & Procurement (ALL 6 TOGETHER — Days $-7$ to $-5$)

1. Assign all 6 named roles in Section 1.1.
2. Verify shopping cart with AI (2x 30-pin ESP32, 30-pin shield, 3-pin buzzer module, 2x FC-37, 2x HC-SR04, power bank, USB data cable) and order immediately.
3. Have AI generate `wiring_diagram.png`, `tank_rig_blueprint.png`, `SPEC_MQTT_AND_PINOUT.md`, and `citation_cheat_card.md`, then push to GitHub.
4. Verify Flutter SDK compiles a blank `.apk` and installs via USB onto your team's demo Android phone.
5. Check and pin the exact `scikit-learn` version between Google Colab and the Track B laptop (`python -c "import sklearn; print(sklearn.__version__)"`) and save it in `ml_backend/requirements.txt`.

### Stage 0B: Parallel Pre-Build & Desk Verification (SPLIT: Track A & B — Days $-4$ to $-2$)

- **Track A (Hardware, Rig & _Dinas_):**
  1. Generate `sensor_test.ino` and `main_mqtt.ino` with AI (`GPIO 13/14`, 5-ping burst median, 6-entry ring buffer, $5\text{ s}$ MQTT keep-alive + LWT, $6\text{ s}$ edge-fallback timeout, 2-reading confirmation + hysteresis, and one-line `USE_LOCAL_BROKER` toggle).
  2. Run a **30-minute dry desk bench test** as soon as parts arrive—verify _both_ ESP32 boards, _both_ HC-SR04s, _both_ FC-37 pads, DHT22, float switch, 3 LEDs, and 3-pin buzzer module.
  3. Pre-cut lid openings and drain-hose hole on the clear boxes, and verify the drain hose allows a heavy pitcher pour to rise from $3\text{ cm}$ to $15\text{ cm}$ in $\approx 45\text{--}60\text{ s}$.
- **Track B (ML, Flutter `.apk` & Failover):**
  1. Generate `fake_esp32.py`, `csv_logger.py`, `train_flood_ml.ipynb`, and `ml_predictor.py` with AI.
  2. Build the **single-screen Flutter Android `.apk`** (`mqtt_client` over TCP `1883` + `fl_chart`) with:
     - Live water level (`cm`) & rainfall status (`Kering` / `Gerimis` / `Deras`).
     - Highlighted **Predicted Water Level ($+30\text{ s}$)** card.
     - Color-coded **Risk Badge** (`Rendah` / `Sedang` / `Tinggi`) + alert sound (with $10\text{ s}$ cooldown).
     - Historical chart (last $60\text{ s}$ + dashed projection to $t + 30\text{ s}$ + $15\text{ cm}$ line).
     - **Dual Staleness Banners:** Grey/Amber **`PERANGKAT OFFLINE`** if telemetry age $> 8\text{ s}$ or LWT `"offline"`; Amber **`EDGE MODE`** using `edge_pred_30s` if `risk` age $> 6\text{ s}$.
     - Settings toggle to switch broker IP (HiveMQ vs. local Mosquitto) in 3 seconds without recompiling.
  3. Install the compiled `.apk` on **2 Android phones**, plus pre-configure free **IoT MQTT Panel** on 1 phone as your zero-code fallback. Test against `fake_esp32.py` on both public HiveMQ and local Mosquitto over a **2.4 GHz phone hotspot**.

### Stage 0C: Open-Ended _Dinas_ Interview & Dev Backup (Days $-2$ to $-1$)

1. **Conduct the 15-Minute _Dinas_ Interview (Role 2 + 1 Teammate):**
   - Visit **BPBD Kabupaten Purbalingga** or **Kantor Pemerintah Desa Slinga** with **open-ended, non-leading questions**:
     1. _"Titik sungai atau permukiman mana di sekitar Desa Slinga yang paling cepat naik airnya saat hujan deras di hulu, dan alat pemantau atau peringatan otomatis apa yang sudah terpasang di koridor Sungai Klawing saat ini?"_
     2. _"Saat debit Sungai Klawing naik mendadak, siapa pihak pertama yang mengetahui dan melalui kanal apa peringatan diteruskan ke warga?"_
     3. _"Menurut Bapak/Ibu, berapa waktu peringatan dini (lead time) minimal yang dibutuhkan warga agar benar-benar sempat menyelamatkan diri dan barang berharga?"_
   - Record photos and notes; adjust your real-world framing if _Dinas_ indicates a different ideal lead time (e.g., 30–60 minutes) or notes existing gauges.
2. **Smoke-Test Notebook & Freeze `/backup_golden`:**
   - Verify `train_flood_ml.ipynb` executes cleanly using a temporary `DEV_SYNTHETIC_ONLY.csv` (and delete that file immediately afterward so it can never be mistaken for real data).
   - Copy verified firmware, Python scripts, pinned `requirements.txt`, working Flutter `.apk`, and Mosquitto config to `/backup_golden` on **2 laptops + 1 USB drive**.

---

## 5. Phase 1: Hackathon Day 1 Morning (08:00–12:00) — Rig Assembly & Live Telemetry

_(Team Mode: **SPLIT — Track A & Track B**)_

| Time            | Track A (Hardware & Rig)                                                                                                                                                                                                                                      | Track B (Backend & Flutter `.apk`)                                                                                                                                                                                     |
| :-------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **08:00–09:30** | Assemble final manual two-box rig cleanly: seal drain hose, mount perforated rain cup above angled ($\approx 20^{\circ}$) FC-37, mark $15\text{ cm}$ danger line + cm ruler scale on the outer wall, keep dry electronics & power strip well away from water. | Verify pinned `sklearn.__version__`, test `csv_logger.py` (confirming it logs both `telemetry` and `risk` timestamps), and test local Mosquitto + 2.4 GHz hotspot inside the venue.                                    |
| **09:30–11:00** | Mount ESP32 + 30-pin shield, primary HC-SR04 #1 (`GPIO 13/14`), FC-37 (`GPIO 34`), DHT22 (`GPIO 4`), float switch (`GPIO 25`), LEDs (`16/17/18`), and 3-pin buzzer (`19`). Measure exact `TANK_HEIGHT_CM`.                                                    | Confirm Flutter `.apk` connects to `slinga_k5_244/flood/#`, displays `fake_esp32.py` cleanly, triggers **`EDGE MODE`** after $6\text{ s}$ when risk pauses, and **`OFFLINE`** after $8\text{ s}$ when telemetry stops. |
| **11:00–12:00** | Flash `main_mqtt.ino` onto ESP32 #1 (and flash identical copy onto spare ESP32 #2 as hot standby). Run a 2-minute wet check to verify 5-ping burst median rejects splash noise cleanly.                                                                       | Switch Flutter `.apk` and `csv_logger.py` to live ESP32 packets; calibrate dry/light/heavy thresholds for `rain_value`.                                                                                                |

- **Checkpoint 12:00:** Leak-free manual rig, live ESP32 telemetry every $2\text{ s}$ with $5\text{ s}$ keep-alive LWT, spare ESP32 flashed, and Flutter `.apk` updating cleanly.

---

## 6. Phase 2: Hackathon Day 1 Afternoon (13:00–17:00) — Official 12-Cycle Dataset & Honest ML

### 6.1 Official 12-Cycle Data Collection (**ALL 6 TOGETHER** — 13:00–14:45)

Budget a realistic **90–105 minutes** (including pouring, draining, and resetting between cycles) to collect **12 clean cycles** ($\approx 70\text{--}90\text{ s}$ each, $\approx 420\text{--}540$ raw rows; $\approx 240\text{--}360$ valid rows after `shift(-15)`), skewed toward heavy surges and anti-false-alarm steady-high runs:

- **Cycles 1–2 (Drizzle / Low):** Gentle trickle; water stays well below $10\text{ cm}$.
- **Cycles 3–4 (Medium Rain):** Moderate pour; water rises steadily to $10\text{--}13\text{ cm}$.
- **Cycles 5–9 (5x Heavy & Varied Surges — Scenario B):**
  - 3 steady heavy pours driving water past $15\text{ cm}$.
  - 2 irregular pours (**slow-then-fast** and **pause-then-surge**, poured by a _different_ teammate to mimic unpredictable Day 3 visitors).
- **Cycles 10–12 (3x Stable High — Scenario A Anti-False-Alarm):** Fill tank to $\approx 11\text{--}12\text{ cm}$, stop pouring rain (or tiny trickle matching drain speed), and hold steady for $75\text{--}85\text{ s}$ (`rise_speed` $\approx 0$). Recording **3 full Scenario A cycles** ensures plenty of anti-false-alarm training/test rows survive `shift(-15)`.

> **Drop Policy (Locked):** Log any hardware glitch immediately in a `notes` column. A cycle may be excluded **only for a documented hardware fault** (e.g., loose jumper or sensor disconnect), never to improve ML scores.

### 6.2 Leak-Free `LeaveOneGroupOut` Training & Honest Baselines (**SPLIT: Track B Leads, Track A Preps Report/Rig** — 14:45–17:00)

Run `train_flood_ml.ipynb` in Google Colab (matching laptop `sklearn.__version__`) on `slinga_dataset_official.csv`:

1. **Shift Safely Within Each Cycle:** Compute `target_level_t30 = df.groupby("cycle_id")["water_level_now"].shift(-15)` and drop trailing `NaN` rows. Label ground truth from `target_level_t30`: `LOW` ($< 10.0\text{ cm}$), `MEDIUM` ($10.0\text{--}14.9\text{ cm}$), `HIGH` ($\ge 15.0\text{ cm}$).
2. **`LeaveOneGroupOut()` Cross-Validation (Zero Leakage):** Evaluate across all 12 held-out cycles using `LeaveOneGroupOut()` grouped by `cycle_id`, reporting **`mean $\pm$ SD`** for MAE (cm), RMSE (cm), and risk classification accuracy (%).
3. **Train Unscaled Authoritative Model + Comparative Classifier:**
   - **Authoritative Regression (`LinearRegression()`, no scaler):** Trained on `[water_level_now, rise_speed, rain_value]` $\rightarrow$ predicts `target_level_t30`. Apply the authoritative risk thresholds ($<10 / 10\text{--}14.9 / \ge 15\text{ cm}$) to get live risk tiers.
   - **Comparative Classifier (`DecisionTreeClassifier(max_depth=4)`):** Trained directly on raw features `[water_level_now, rise_speed, rain_value]` (no `pred_30s` input). Report its LOGO accuracy, confusion matrix, and **agreement rate (%)** with the authoritative regression-threshold rule.
4. **Honest `humidity` Ablation Check:** Compare LOGO MAE _with_ vs. _without_ `humidity`. If indoor humidity fails to improve MAE on the tabletop, **drop it from the active model features** (keep DHT22 displayed on the app for Phase 2 weather context and report the ablation result transparently).
5. **Print 3 Honest Baselines Across the Same LOGO Folds (`mean $\pm$ SD`):**
   - **Baseline 1 (No-Change):** $\hat{h}_{t+30} = h(t)$.
   - **Baseline 2 (Linear Extrapolation):** $\hat{h}_{t+30} = h(t) + 3 \times \text{rise\_speed}_{10\text{s}}$.
   - **Baseline 3 (Rate-of-Rise Rule vs. Static $15\text{ cm}$ Alarm):** Compare risk precision/recall and false-alarm rate against both a static $15\text{ cm}$ threshold and a simple rate-of-rise rule.
6. **Final Refit & Export:** Refit both models on all 12 official cycles, export raw unscaled coefficients to `model_weights.json` (plus C++ `#define` lines for Track A), export pinned `clf_model.pkl`, and save all evaluation plots (baseline bar chart, Confusion Matrix, Actual vs. Predicted curve).

- **Checkpoint 17:00:** `LeaveOneGroupOut` (`mean $\pm$ SD`) results saved, `model_weights.json` & `clf_model.pkl` exported, and the 4 unscaled C++ weights handed to Track A.

---

## 7. Phase 3: Hackathon Day 2 Morning (08:00–12:00) — Edge Fallback, Live Predictor & Flutter Polish

_(Team Mode: **SPLIT — Track A & Track B**)_

| Time            | Track A (ESP32 Edge Fallback & Report Prep)                                                                                                                                                                                                                                               | Track B (Live Predictor & Flutter `.apk`)                                                                                                                                                                                       |
| :-------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **08:00–10:00** | Paste the 4 unscaled regression weights (`b0, b1, b2, b3`) into `main_mqtt.ino` on **both** ESP32 #1 and spare ESP32 #2. Verify ESP32 switches local LEDs/buzzer to `edge_pred_30s` whenever `risk` goes silent $> 6\text{ s}$ (test by killing `ml_predictor.py` while Wi-Fi stays on!). | Load `model_weights.json` & `clf_model.pkl` into `ml_predictor.py` (confirming identical `sklearn.__version__`). Verify 2-reading confirmation + hysteresis ($13.5\text{ cm}$ clear) and `float_alert == 1` immediate override. |
| **10:00–12:00** | Tidy jumper wires with tape/zip-ties, label LEDs (`AMAN`, `SIAGA`, `BAHAYA`), test ESP32 running off the **backup power bank**, and begin inserting _Dinas_ findings + hardware photos into the final report.                                                                             | Finalize Flutter `.apk` UI, verify dual staleness banners (`EDGE MODE` at $> 6\text{ s}$ risk silence; `OFFLINE` at $> 8\text{ s}$ telemetry silence), build final release `.apk`, and install on **2 Android phones**.         |

- **Checkpoint 12:00:** Final `.apk` installed on 2 phones, `ml_predictor.py` & ESP32 edge fallback agree $100\%$ on live predictions, and zero-code IoT MQTT Panel fallback verified.

---

## 8. Phase 4: Hackathon Day 2 Afternoon (13:00–17:00) — Logged Pass-Criteria Tests & Walkthrough

_(Team Mode: **ALL 6 TOGETHER**)_

### 8.1 Timestamp-Logged Quantitative Pass Criteria (13:00–14:30)

Record every verification run automatically with `csv_logger.py` and compute metrics strictly from **logged timestamps** (never a manual stopwatch). Do **not** assume a hard-coded trigger height—record the actual measured water height at first `HIGH` trigger!

| Test Suite                                                | Runs Required                                                                          | How Measured & Pass Criterion                                                                                                                                                                                                                                                                                                                                        |
| :-------------------------------------------------------- | :------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Scenario B (Varied Heavy Surges)**                      | **4–5 logged runs** _(at least 1 poured by a teammate who did not pour training data)_ | Compute lead time from logs: $\Delta t_{\text{lead}} = t_{\text{cross } 15\text{ cm}} - t_{\text{first HIGH}}$. **Pass:** Mean lead time $\ge 20\text{ s}$ (report `mean`, `min–max` spread, and actual measured trigger height in cm). _Rule:_ If a run triggers `HIGH` but never crosses $15\text{ cm}$, count it as a **false alarm**, not a valid lead-time run. |
| **Scenario A (Stable High at $11\text{--}12\text{ cm}$)** | **3 logged runs** ($60\text{ s}$ each)                                                 | **Pass:** $0$ false `HIGH` alarms across all 3 runs (stays `LOW` / Green).                                                                                                                                                                                                                                                                                           |
| **Laptop Crash & Edge Autonomy**                          | **2 runs**                                                                             | (1) Kill `ml_predictor.py` mid-pour (keep Wi-Fi on) $\rightarrow$ within $6\text{ s}$, Flutter shows **`EDGE MODE`** with `edge_pred_30s` and ESP32 LEDs/buzzer still warn early. (2) Lift float switch $\rightarrow$ instant buzzer + `HIGH`.                                                                                                                       |
| **Device Offline / Staleness**                            | **1 run**                                                                              | Unplug ESP32 USB power $\rightarrow$ Flutter switches from Green to **Grey/Amber (`PERANGKAT OFFLINE`)** within $8\text{ s}$.                                                                                                                                                                                                                                        |

### 8.2 Offline 2.4 GHz Hotspot Drill & Artifact Capture (14:30–16:00)

1. **Hotspot Failover Drill:** Turn off campus Wi-Fi; connect ESP32, Integrator laptop (`Mosquitto` + `ml_predictor.py`), and Android demo phone to your **2.4 GHz phone hotspot**; tap the broker toggle inside Flutter $\rightarrow$ confirm full live recovery in $< 60\text{ s}$.
2. **Capture Final Report Artifacts:** Rig photos, Flutter screenshots (`Green`, `Red Early Warning`, `Amber EDGE MODE`, `Grey OFFLINE`), Colab `LeaveOneGroupOut` tables/charts, and **one 30-second video** of Scenario B triggering early (narrating your _actual measured_ trigger height and logged lead time).
3. **Update `/backup_golden`:** Save final `model_weights.json`, `clf_model.pkl`, final `main_mqtt.ino` (with weights), final `.apk`, and the 30-second demo video onto **2 laptops + 1 USB drive**.

### 8.3 Mandatory 30-Minute Team Walkthrough (16:00–16:30)

- **5 minutes per member:** Each of the 6 members explains their own module aloud without reading AI notes—pinout/burst median, tank calibration/_Dinas_ findings, ESP32 ring buffer & edge fallback, `LeaveOneGroupOut` & baselines, Flutter dual staleness UI, and Mosquitto failover.
- Clarify any shaky explanation right away so every member is Q&A-ready for Day 3.

---

## 9. Phase 5: Day 3 Exhibition, Citation Cheat-Card & Final Report

### 9.1 Aligned 60-Second Exhibition Pitch (Resident-First Story)

1. **Resident-Focused Hook (10 s):** _"Residents along Sungai Klawing in Desa Slinga and Kecamatan Kaligondang face sudden upstream surges from Gunung Slamet—such as two fishermen trapped in Desa Slinga in June 2020 and a fatal sudden surge in nearby Penaruban in August 2025."_ _(Keep Bendung Slinga's $5{,}000\text{--}6{,}000\text{ ha}$ role and January 2026's $425\text{ ha}$ blockage as supporting regional context / Phase 2 scope.)_
2. **Static vs. Predictive & Honest Scaling (10 s):** Point to the $15\text{ cm}$ red line ("a static alarm waits until here"). State clearly that our $30\text{ s}$ tabletop horizon _illustrates_ how rapid-rise prediction supports advance warnings on Sungai Klawing, with real-world horizon and retraining tailored to _Dinas_ needs.
3. **Interactive Pour (25 s):** Hand the visitor the pitcher to pour simulated rain. Watch the Flutter `.apk` display the live level, $+30\text{ s}$ prediction crossing $15\text{ cm}$, confirmed Red alert, and local LED/buzzer firing ahead of the $15\text{ cm}$ mark.
4. **Engineering Resilience & _Dinas_ Validation (15 s):** Highlight the onboard ESP32 edge fallback, dual staleness/offline detection, real BPBD/Pemdes Slinga interview takeaways, and Phase 2 upgrades (JSN-SR04T/radar, LoRa/4G, dual-sensor intake blockage, multi-season BBWS calibration).

### 9.2 Verified Citation Cheat-Card (Print 1 Page for Day 3 Q&A)

| Claim / Figure                                                                                                                 | Verified Source                                      | Reference Link / Document                                                                                                                                               |
| :----------------------------------------------------------------------------------------------------------------------------- | :--------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Bendung Slinga: $6.5\text{ m} \times 97.2\text{ m}$, $5{,}000\text{--}6{,}000\text{ ha}$ irrigation, $600\text{ L/s}$ Purbamas | BBWS Serayu Opak — Ditjen SDA, Kementerian PU (2026) | `https://sda.pu.go.id/balai/bbwsserayuopak/informasi-publik/infrastruktur/bendung/bendung-slinga`                                                                       |
| $12{,}345\text{ ha}$ flood-prone zone (10 districts incl. Kaligondang); 73 disasters (Jan–Oct 2025)                            | Pemkab & BPBD Purbalingga (2024–2029; 2025)          | `https://purbalinggakab.go.id` & `https://setda.purbalinggakab.go.id`                                                                                                   |
| Jun 17, 2020: 2 fishermen trapped 2 hrs in Desa Slinga; Dec 11, 2024 high flow; Jan 2026 $425\text{ ha}$ intake blockage       | Radar Banyumas (2020, 2024, Jan 28, 2026)            | `https://radarbanyumas.disway.id/purbalingga/read/149561/banjir-bandang-karangreja-purbalingga-bendung-sipetel-dan-slinga-sempat-tersumbat-lumpur-dan-kayu-gelondongan` |
| Aug 3–7, 2025: Fatal Sungai Klawing sudden surge in Penaruban, Kaligondang (6 workers trapped)                                 | Detik Jateng (Aug 4–5, 2025)                         | `https://www.detik.com/jateng/berita/d-8043668/banjir-bandang-terjang-sungai-klawing-purbalingga-3-pekerja-proyek-hilang`                                               |
| Jun 2026 elderly resident drowning & Apr–Jul 2026 chronic garbage blockage at Bendung Slinga                                   | RRI Purwokerto (Jun 15 & Jul 21, 2026)               | `https://rri.co.id/purbalingga` (`.../2492961/...` & `.../2583250/...`)                                                                                                 |
| Complementary IoT landslide EWS in Desa Slinga (confirming lack of automated stations)                                         | LPPM Unsoed — Apriyono dkk. (Nov 2025 & Aug 2026)    | `https://www.kompasiana.com/arwanapriyono11711/...`                                                                                                                     |
| Bendung Slinga inflow fluctuation $0.00\text{--}33.14\text{ m}^3/\text{s}$ (avg $6.88\text{ m}^3/\text{s}$)                    | Skripsi Universitas Wijayakusuma (2026)              | Repositori Universitas Wijayakusuma (F.J. Mock study)                                                                                                                   |

### 9.3 Final Report (_Laporan Akhir_) Required Limitations Section

Include a dedicated **Keterbatasan Penelitian (Limitations)** subsection covering:

1. Single indoor plastic tank with simplified geometry vs. real Sungai Klawing bathymetry.
2. Small 12-cycle dataset collected by a limited number of operators.
3. Time-scaled $30\text{ s}$ horizon vs. real-world river warning horizon requiring multi-season hydrological retraining.
4. Non-waterproof indoor prototype sensors (HC-SR04, FC-37) requiring IP65 weatherproof upgrades in Phase 2.

---

## 10. Emergency Recovery Playbook ($< 5\text{ Minutes}$)

| Failure Mode                                    | Immediate Recovery                                                                                                                                                                                                         |
| :---------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Campus Wi-Fi drops or blocks Port `1883`**    | Switch ESP32 (`USE_LOCAL_BROKER`), laptop (`Mosquitto` + `ml_predictor.py`), and Flutter app toggle to the **2.4 GHz phone hotspot**.                                                                                      |
| **Venue power trips**                           | Plug ESP32 USB directly into the **backup power bank**; laptops and Android phones run on battery.                                                                                                                         |
| **Laptop / `ml_predictor.py` crashes mid-demo** | Within $6\text{ s}$, ESP32 automatically runs local **Edge Autonomous Mode** (LEDs & buzzer stay predictive) and Flutter switches to **`EDGE MODE`** using `edge_pred_30s` while the backup laptop boots `/backup_golden`. |
| **Flutter `.apk` crashes on demo phone**        | Switch to the second Android phone; if both fail, open pre-configured **IoT MQTT Panel** (or **MQTT Explorer** on laptop) subscribed to `slinga_k5_244/flood/#`.                                                           |
| **ESP32 shorts or dies**                        | Unplug dead board from the 30-pin shield and drop in pre-flashed **spare ESP32 #2** ($< 60\text{ s}$ swap).                                                                                                                |
| **FC-37 corrodes or sticks wet**                | Wipe pad dry; if faulty, swap in **spare FC-37 pad** ($30\text{ s}$).                                                                                                                                                      |
| **HC-SR04 spikes from water splash**            | Shift perforated rain cup slightly off-center from ultrasonic cone; swap in **spare HC-SR04 #2** if faulty.                                                                                                                |
| **Catastrophic water spill on electronics**     | Unplug power immediately, dry rig, and show your Day 2 30-second wet-test video + `fake_esp32.py` live stream while hardware dries.                                                                                        |

---

## 11. Master Readiness Checklist

### Phase 0 (Before Hackathon)

- [ ] All 6 rebalanced single-owner roles assigned to named Kelompok 5 members.
- [ ] All DIY parts delivered and verified (**2x 30-pin ESP32**, 30-pin shield, 2x HC-SR04, 2x FC-37, DHT22, float switch, 3-pin buzzer module, 3 LEDs, power bank, USB data cable).
- [ ] `wiring_diagram.png`, `tank_rig_blueprint.png`, `SPEC_MQTT_AND_PINOUT.md`, and `citation_cheat_card.md` pushed to GitHub.
- [ ] `sklearn.__version__` matched and pinned between Google Colab and laptop (`requirements.txt`).
- [ ] Dry desk `sensor_test.ino` passes on every sensor and both ESP32s (`GPIO 12` unused).
- [ ] Flutter `.apk` installs on **2 Android phones**, connects over TCP `1883`, and verifies both **`EDGE MODE` ($> 6\text{ s}$)** and **`OFFLINE` ($> 8\text{ s}$)** banners; **IoT MQTT Panel** fallback configured.
- [ ] Local Mosquitto + **2.4 GHz phone hotspot** failover tested once.
- [ ] Open-ended 15-minute BPBD / Pemdes Slinga _Dinas_ interview completed with notes & photos.
- [ ] `/backup_golden` copied to 2 laptops + 1 USB drive (`DEV_SYNTHETIC_ONLY.csv` deleted).

### Days 1–2 (Hackathon)

- [ ] Manual two-box rig assembled, leak-tested, marked at $15\text{ cm}$; power strip well away from water; spare ESP32 #2 flashed.
- [ ] Official **12-cycle dataset** recorded (2 Drizzle, 2 Medium, 5 Heavy/Varied Surges, 3 Scenario A Stable High) under locked drop policy.
- [ ] Leak-free **`LeaveOneGroupOut`** Colab training completed (`mean $\pm$ SD`); 3 baselines, `humidity` ablation, and `DecisionTree` agreement rate logged.
- [ ] Unscaled regression weights saved to `model_weights.json` and pasted into both ESP32s; edge autonomy verified when `ml_predictor.py` is killed.
- [ ] Timestamp-logged pass criteria verified wet: 4–5 Scenario B runs (mean lead time $\ge 20\text{ s}$, measured trigger height recorded), 3 Scenario A runs ($0$ false alarms), dual staleness checks, and 2.4 GHz hotspot drill.
- [ ] Final screenshots, rig photos, and 30-second video captured; `/backup_golden` updated.
- [ ] **30-minute Team Walkthrough** completed—all 6 members can explain their modules live.

### Day 3 (Exhibition Kit)

- [ ] Tabletop rig, pitcher, perforated cup, towels, spare ESP32 #2, spare FC-37, spare HC-SR04, spare jumpers, power bank, power strip, 2 charged laptops, 2 Android phones with `.apk` + IoT MQTT Panel, printed citation cheat-card.
