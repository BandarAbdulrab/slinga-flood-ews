# Citation & Q&A Cheat-Card — Desa Slinga Predictive Flood EWS (Kelompok 5)

**Print 1 copy for Day 3 Exhibition Table**

---

## 1. Core Framing Statement (Read Verbatim If Asked About Time-Scaling)

> "The 30-second prediction horizon on our ~22 cm tabletop tank **illustrates** how rapid-rise prediction can provide advance flood warning on Sungai Klawing; because river hydraulics do not scale linearly, a real-world deployment would set its target lead time based on BPBD/Desa Slinga guidance and retrain on multi-season river hydrology."

- **Primary User (Phase 1):** Desa Slinga residents living/working along Sungai Klawing facing rapid upstream Gunung Slamet surges.
- **Phase 2 Scope:** Dual-sensor weir intake debris/log blockage monitoring at Bendung Slinga, IP65 waterproof sensors (JSN-SR04T / radar), LoRa/4G telemetry, and multi-season BBWS calibration.

---

## 2. Verified Regional & Field Sources

| Claim / Fact                                                                                                                                         | Verified Source                                             | Reference Link / Document                                                                                                                                               |
| :--------------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Field Observation Permit (Desa Slinga)**                                                                                                           | FST UIN Prof. K.H. Saifuddin Zuhri Purwokerto (18 Nov 2026) | `No. B.1024/Un.19/WD.1.SAINTEK/KM.00.1/11/2026` — Kepala Desa Slinga, Dusun III, Kec. Kaligondang                                                                       |
| **Bendung Slinga Specs:** 6.5 m × 97.2 m, 5,000–6,000 ha irrigation, 600 L/s Purbamas                                                                | BBWS Serayu Opak — Ditjen SDA, Kementerian PU (2026)        | `https://sda.pu.go.id/balai/bbwsserayuopak/informasi-publik/infrastruktur/bendung/bendung-slinga`                                                                       |
| **Regional Flood Risk:** 12,345 ha flood-prone zone (10 districts incl. Kaligondang); 73 disasters (Jan–Oct 2025)                                    | Pemkab & BPBD Purbalingga (2024–2029; 2025)                 | `https://purbalinggakab.go.id` & `https://setda.purbalinggakab.go.id`                                                                                                   |
| **Desa Slinga & Weir Incidents:** Jun 17, 2020 (2 fishermen trapped 2 hrs in Desa Slinga); Dec 11, 2024 high flow; Jan 2026 (425 ha intake blockage) | Radar Banyumas (2020, 2024, Jan 28, 2026)                   | `https://radarbanyumas.disway.id/purbalingga/read/149561/banjir-bandang-karangreja-purbalingga-bendung-sipetel-dan-slinga-sempat-tersumbat-lumpur-dan-kayu-gelondongan` |
| **Fatal Sungai Klawing Surge:** Aug 3–7, 2025 in Penaruban, Kaligondang (6 project workers trapped)                                                  | Detik Jateng (Aug 4–5, 2025)                                | `https://www.detik.com/jateng/berita/d-8043668/banjir-bandang-terjang-sungai-klawing-purbalingga-3-pekerja-proyek-hilang`                                               |
| **2026 Incidents:** Jun 2026 elderly resident drowning & Apr–Jul 2026 chronic garbage blockage at Bendung Slinga                                     | RRI Purwokerto (Jun 15 & Jul 21, 2026)                      | `https://rri.co.id/purbalingga` (`.../2492961/...` & `.../2583250/...`)                                                                                                 |
| **Lack of Automated Stations:** Complementary IoT landslide EWS installed in Desa Slinga                                                             | LPPM Unsoed — Apriyono dkk. (Nov 2025 & Aug 2026)           | `https://www.kompasiana.com/arwanapriyono11711/...`                                                                                                                     |
| **Inflow Fluctuation:** Bendung Slinga 0.00–33.14 m³/s (avg 6.88 m³/s)                                                                               | Skripsi Universitas Wijayakusuma (2026)                     | Repositori Universitas Wijayakusuma (F.J. Mock study)                                                                                                                   |

---

## 3. Quick Technical Q&A Defense (1-Line Answers)

- **Why not just use a static 15 cm alarm?** Static alarms fire only _after_ danger is reached; our unscaled `LinearRegression` forecasts `t+30s` using level, 10 s rise speed, and rainfall so residents get advance lead time, while keeping 0 false alarms during steady-high water (Scenario A).
- **Why `LeaveOneGroupOut()` instead of random train/test split?** Time-series rows 2 seconds apart are nearly identical; random splitting leaks future frames into training. Grouping by `cycle_id` tests the model strictly on unseen water pours.
- **What happens if Wi-Fi or the laptop dies during a flood?** After 6 s of silent `risk` packets, ESP32 runs identical unscaled regression weights locally (LEDs + buzzer), Flutter switches to `EDGE MODE`, and the physical float switch at 15.5 cm acts as a zero-code hardware backup.
- **Why no `GPIO 12` and why `GPIO 34` for rain?** `GPIO 12` is an ESP32 boot strapping pin; `GPIO 34` is on `ADC1` so analog reads never conflict with Wi-Fi (unlike `ADC2`).

````[cite: 1, 46]

---

## 5. Quick Repo Scaffold (Run in VS Code Terminal)

Initialize the exact folder structure from Section 3.1 so your team can push Step 3 to GitHub right away:

```bash
mkdir -p slinga-flood-ews/{docs,firmware/sensor_test,firmware/main_mqtt,ml_backend/models,flutter_app,backup_golden}
cd slinga-flood-ews && git init
````
