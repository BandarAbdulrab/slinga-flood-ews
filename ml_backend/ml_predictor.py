"""
Desa Slinga Flood EWS (Kelompok 5) — Live ML MQTT Predictor (v3 Locked)
- Computes authoritative pred_30s from unscaled model_weights.json (100% identical to ESP32)
- Applies authoritative risk rule (2-reading confirm + 13.5cm clear hysteresis + 0s float override)
- Runs comparative DecisionTreeClassifier (clf_model.pkl) on raw features -> dt_risk (zero leakage)
"""

import argparse
import json
import os
import random

import joblib
import paho.mqtt.client as mqtt
import pandas as pd
import sklearn

TOPIC_TELEMETRY = "slinga_k5_244/flood/telemetry"
TOPIC_RISK = "slinga_k5_244/flood/risk"

THRESH_MEDIUM = 10.0
THRESH_HIGH = 15.0
THRESH_CLEAR = 13.5
CONFIRM_READINGS = 2

RISK_LABELS_ID = {
    "LOW": "Hijau",
    "MEDIUM": "Kuning",
    "HIGH": "Merah",
}


class AuthoritativeRiskMachine:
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


def load_weights(path: str) -> dict:
    with open(path, "r", encoding="utf-8-sig") as f:
        weights = json.load(f)
    print(
        f"[ML] Loaded weights ({weights.get('status', 'trained')}): "
        f"b0={weights['b0']}, b1={weights['b1']}, b2={weights['b2']}, "
        f"b3={weights['b3']}, use_humidity={weights.get('use_humidity', False)}"
    )
    return weights


def load_classifier(path: str):
    if not os.path.isfile(path):
        print(f"[ML] Notice: {path} not found yet (Phase 0). dt_risk will publish 'UNLOADED'.")
        return None
    clf = joblib.load(path)
    print(f"[ML] Loaded comparative DecisionTreeClassifier from {path}")
    return clf


def main():
    parser = argparse.ArgumentParser(description="Live scikit-learn MQTT Flood Predictor (v3)")
    parser.add_argument("--broker", default="broker.hivemq.com", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--weights", default="models/model_weights.json", help="Path to unscaled LR weights JSON")
    parser.add_argument("--clf", default="models/clf_model.pkl", help="Path to DecisionTree .pkl")
    args = parser.parse_args()

    print(f"[ML] scikit-learn version: {sklearn.__version__}")
    weights = load_weights(args.weights)
    clf = load_classifier(args.clf)
    risk_machine = AuthoritativeRiskMachine()

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print(f"[ML] Connected to {args.broker}:{args.port} -> subscribed to {TOPIC_TELEMETRY}")
            client.subscribe(TOPIC_TELEMETRY, qos=0)
        else:
            print(f"[ML] Connect failed: {reason_code}")

    def on_message(client, userdata, msg):
        try:
            tel = json.loads(msg.payload.decode("utf-8"))
        except json.JSONDecodeError:
            return

        h_now = float(tel.get("water_level_now", 0.0))
        rise = float(tel.get("rise_speed", 0.0))
        rain = float(tel.get("rain_value", 4095))
        humidity = float(tel.get("humidity", 75.0))
        float_alert = int(tel.get("float_alert", 0))

        # 1. Exact same unscaled linear regression equation as ESP32
        pred_30s = (
            weights["b0"]
            + weights["b1"] * h_now
            + weights["b2"] * rise
            + weights["b3"] * rain
        )
        if weights.get("use_humidity", False):
            pred_30s += weights.get("b4", 0.0) * humidity
        pred_30s = round(max(0.0, pred_30s), 1)

        # 2. Authoritative risk badge (zero disagreement with pred_30s)
        risk = risk_machine.update(pred_30s, float_alert)
        label = RISK_LABELS_ID[risk]

        # 3. Comparative Decision Tree on raw features (no pred_30s leakage)
        if clf is not None:
            feat_cols = weights.get("features", ["water_level_now", "rise_speed", "rain_value"])
            row_map = {
                "water_level_now": h_now,
                "rise_speed": rise,
                "rain_value": rain,
                "humidity": humidity,
            }
            x_df = pd.DataFrame([[row_map[c] for c in feat_cols]], columns=feat_cols)
            dt_risk = str(clf.predict(x_df)[0])
        else:
            dt_risk = "UNLOADED"

        out_payload = {
            "pred_30s": pred_30s,
            "risk": risk,
            "label": label,
            "dt_risk": dt_risk,
            "source": "python_ml",
        }
        client.publish(TOPIC_RISK, payload=json.dumps(out_payload), qos=0, retain=False)
        print(
            f"[PRED] h={h_now:4.1f} rise={rise:+4.1f} rain={int(rain):4d} float={float_alert} "
            f"-> pred_30s={pred_30s:4.1f}cm risk={risk:6s} ({label}) dt={dt_risk}"
        )

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"slinga_k5_ml_{random.randint(1000, 9999)}",
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=15)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\n[ML] Predictor stopped cleanly.")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()