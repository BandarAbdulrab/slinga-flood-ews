"""
Desa Slinga Flood EWS (Kelompok 5) — Phase 0 Simulated ESP32 Publisher
Matches SPEC_MQTT_AND_PINOUT.md (v3 Locked) 1:1 for Track B testing.
"""

import argparse
import json
import math
import random
import threading
import time
from collections import deque

import paho.mqtt.client as mqtt

TOPIC_STATUS = "slinga_k5_244/flood/status"
TOPIC_TELEMETRY = "slinga_k5_244/flood/telemetry"

THRESH_MEDIUM = 10.0
THRESH_HIGH = 15.0
THRESH_CLEAR = 13.5
CONFIRM_READINGS = 2


class AuthoritativeRiskMachine:
    """Identical state machine to main_mqtt.ino and ml_predictor.py."""

    def __init__(self):
        self.state = "LOW"
        self.high_count = 0
        self.clear_count = 0

    def update(self, pred_30s: float, float_alert: int) -> str:
        if float_alert == 1:
            self.state = "HIGH"
            self.high_count = CONFIRM_READINGS
            self.clear_count = 0
            return self.state

        if self.state == "HIGH":
            if pred_30s < THRESH_CLEAR:
                self.clear_count += 1
                if self.clear_count >= CONFIRM_READINGS:
                    self.state = "LOW" if pred_30s < THRESH_MEDIUM else "MEDIUM"
                    self.clear_count = 0
                    self.high_count = 0
            else:
                self.clear_count = 0
        else:
            if pred_30s >= THRESH_HIGH:
                self.high_count += 1
                if self.high_count >= CONFIRM_READINGS:
                    self.state = "HIGH"
                    self.high_count = 0
                else:
                    self.state = "MEDIUM"
            else:
                self.high_count = 0
                self.state = "LOW" if pred_30s < THRESH_MEDIUM else "MEDIUM"
        return self.state


def next_sample(scenario: str, tick: int) -> tuple[float, int, float, int]:
    """Returns (water_level_now, rain_value, humidity, float_alert)."""
    t = tick * 2
    noise = random.uniform(-0.15, 0.15)

    if scenario == "drizzle":
        level = max(1.5, min(6.5, 3.0 + 1.5 * math.sin(t / 25.0) + noise))
        rain = random.randint(2600, 3200)
        return round(level, 1), rain, round(78.0 + noise, 1), 0

    if scenario == "stable_high":
        level = max(10.8, min(12.2, 11.5 + noise))
        rain = random.randint(3600, 4050)
        return round(level, 1), rain, round(80.0 + noise, 1), 0

    if scenario == "float_override":
        level = round(4.0 + noise, 1)
        float_alert = 1 if 12 <= (t % 30) < 22 else 0
        return level, 3900, 77.0, float_alert

    if scenario == "surge":
        phase = t % 80
        if phase <= 52:
            level = 3.0 + (14.0 * phase / 52.0) + noise
            rain = random.randint(900, 1500)
        else:
            level = 17.0 - (14.0 * (phase - 52) / 28.0) + noise
            rain = random.randint(3200, 3900)
        level = max(0.0, min(21.8, level))
        float_alert = 1 if level >= 15.5 else 0
        return round(level, 1), rain, round(84.0 + noise, 1), float_alert

    phase = t % 120
    if phase < 24:
        level = 3.5 + noise
        rain = random.randint(3700, 4050)
    elif phase < 54:
        level = 11.4 + noise
        rain = random.randint(3200, 3700)
    elif phase < 96:
        progress = (phase - 54) / 42.0
        level = 4.0 + 13.5 * progress + noise
        rain = random.randint(850, 1400)
    else:
        progress = (phase - 96) / 24.0
        level = 17.5 - 14.0 * progress + noise
        rain = random.randint(3300, 3900)

    level = max(0.0, min(21.8, level))
    float_alert = 1 if level >= 15.5 else 0
    return round(level, 1), rain, round(83.5 + noise, 1), float_alert


def main():
    parser = argparse.ArgumentParser(description="Simulated ESP32 MQTT publisher (v3)")
    parser.add_argument("--broker", default="broker.hivemq.com", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--keepalive", type=int, default=15, help="MQTT keep-alive seconds")
    parser.add_argument(
        "--scenario",
        choices=["demo_loop", "surge", "stable_high", "drizzle", "float_override"],
        default="demo_loop",
    )
    args = parser.parse_args()

    connected_evt = threading.Event()

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"slinga_k5_fake_esp32_{random.randint(1000, 9999)}",
    )
    client.will_set(TOPIC_STATUS, payload="offline", qos=1, retain=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print(f"[FAKE_ESP32] Connected to {args.broker}:{args.port} (scenario={args.scenario})")
            c.publish(TOPIC_STATUS, payload="online", qos=1, retain=True)
            connected_evt.set()
        else:
            print(f"[FAKE_ESP32] Connection failed: {reason_code}")

    def on_disconnect(c, userdata, disconnect_flags, reason_code, properties):
        connected_evt.clear()
        print(f"[FAKE_ESP32] Disconnected (reason={reason_code})")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    print(f"[FAKE_ESP32] Connecting to {args.broker}:{args.port}...")
    client.connect(args.broker, args.port, keepalive=args.keepalive)
    client.loop_start()

    if not connected_evt.wait(timeout=10.0):
        print("[FAKE_ESP32] Timed out waiting for CONNACK. Check internet/firewall on port 1883.")
        client.loop_stop()
        client.disconnect()
        return

    ring = deque(maxlen=6)
    risk_machine = AuthoritativeRiskMachine()
    tick = 0

    try:
        while True:
            water_level, rain_val, humidity, float_alert = next_sample(args.scenario, tick)
            if not ring:
                for _ in range(6):
                    ring.append(water_level)
            else:
                ring.append(water_level)

            rise_speed = round(ring[-1] - ring[0], 1)
            edge_pred = round(max(0.0, water_level + 3.0 * rise_speed), 1)
            edge_risk = risk_machine.update(edge_pred, float_alert)

            payload = {
                "water_level_now": water_level,
                "rise_speed": rise_speed,
                "rain_value": rain_val,
                "humidity": humidity,
                "float_alert": float_alert,
                "edge_pred_30s": edge_pred,
                "edge_risk": edge_risk,
            }
            msg = json.dumps(payload)
            info = client.publish(TOPIC_TELEMETRY, payload=msg, qos=0, retain=False)
            if info.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"[TX t={tick*2:3d}s] {msg}")
            else:
                print(f"[WARN t={tick*2:3d}s] Publish skipped (rc={info.rc})")

            tick += 1
            time.sleep(2.0)
    except KeyboardInterrupt:
        print("\n[FAKE_ESP32] Stopping cleanly (publishing retained 'offline')...")
        client.publish(TOPIC_STATUS, payload="offline", qos=1, retain=True)
        time.sleep(0.3)
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()