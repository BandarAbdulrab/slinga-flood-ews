"""
Desa Slinga Flood EWS (Kelompok 5) — Live MQTT CSV Logger (v3 Locked)
Records telemetry + risk timestamps + cycle_id + hardware-fault notes.

Interactive commands while running:
  cycle <id> <scenario>   e.g. cycle 5 heavy_surge
  note <text>             Log hardware fault note (locked drop policy)
  pause / resume          Pause or resume writing rows
  status                  Print current cycle & row count
  quit                    Close CSV cleanly
"""

import argparse
import csv
import json
import os
import random
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

TOPIC_TELEMETRY = "slinga_k5_244/flood/telemetry"
TOPIC_RISK = "slinga_k5_244/flood/risk"
TOPIC_STATUS = "slinga_k5_244/flood/status"

CSV_COLUMNS = [
    "timestamp_iso",
    "timestamp_epoch",
    "event_type",
    "cycle_id",
    "scenario",
    "water_level_now",
    "rise_speed",
    "rain_value",
    "humidity",
    "float_alert",
    "edge_pred_30s",
    "edge_risk",
    "pred_30s",
    "risk",
    "label",
    "dt_risk",
    "source",
    "device_status",
    "notes",
]


def main():
    parser = argparse.ArgumentParser(description="MQTT CSV Logger for Day 1 dataset & Day 2 verification")
    parser.add_argument("--broker", default="broker.hivemq.com", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--out", default="slinga_log.csv", help="Output CSV path")
    parser.add_argument("--cycle", type=int, default=1, help="Initial cycle_id")
    parser.add_argument("--scenario", default="test", help="Initial scenario tag")
    args = parser.parse_args()

    state_lock = threading.Lock()
    state = {
        "cycle_id": args.cycle,
        "scenario": args.scenario,
        "paused": False,
        "pending_note": "",
        "rows_written": 0,
        "device_status": "unknown",
    }

    file_exists = os.path.isfile(args.out) and os.path.getsize(args.out) > 0
    csv_file = open(args.out, mode="a", newline="", encoding="utf-8")
    writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
    if not file_exists:
        writer.writeheader()
        csv_file.flush()

    def write_row(event_type: str, data: dict):
        with state_lock:
            if state["paused"]:
                return
            now_epoch = time.time()
            now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")
            row = {col: "" for col in CSV_COLUMNS}
            row.update(
                {
                    "timestamp_iso": now_iso,
                    "timestamp_epoch": f"{now_epoch:.3f}",
                    "event_type": event_type,
                    "cycle_id": state["cycle_id"],
                    "scenario": state["scenario"],
                    "device_status": state["device_status"],
                    "notes": state["pending_note"],
                }
            )
            state["pending_note"] = ""

            for key in data:
                if key in row:
                    row[key] = data[key]

            writer.writerow(row)
            csv_file.flush()
            state["rows_written"] += 1

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print(f"[LOGGER] Connected to {args.broker}:{args.port} -> writing to {args.out}")
            client.subscribe([(TOPIC_TELEMETRY, 0), (TOPIC_RISK, 0), (TOPIC_STATUS, 0)])
        else:
            print(f"[LOGGER] Connect error: {reason_code}")

    def on_message(client, userdata, msg):
        topic = msg.topic
        raw = msg.payload.decode("utf-8", errors="replace").strip()

        if topic == TOPIC_STATUS:
            with state_lock:
                state["device_status"] = raw
            write_row("status", {})
            print(f"[STATUS] device={raw}")
            return

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            print(f"[LOGGER] Invalid JSON on {topic}: {raw}")
            return

        if topic == TOPIC_TELEMETRY:
            write_row("telemetry", data)
            print(
                f"[TEL c={state['cycle_id']} {state['scenario']}] "
                f"h={data.get('water_level_now')}cm rise={data.get('rise_speed')} "
                f"rain={data.get('rain_value')} float={data.get('float_alert')} "
                f"edge={data.get('edge_pred_30s')}({data.get('edge_risk')})"
            )
        elif topic == TOPIC_RISK:
            write_row("risk", data)
            print(
                f"[RSK c={state['cycle_id']} {state['scenario']}] "
                f"pred={data.get('pred_30s')}cm risk={data.get('risk')} "
                f"dt={data.get('dt_risk')} src={data.get('source')}"
            )

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"slinga_k5_logger_{random.randint(1000, 9999)}",
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=15)
    client.loop_start()

    print("Commands: 'cycle <id> <scenario>' | 'note <text>' | 'pause' | 'resume' | 'status' | 'quit'")
    try:
        while True:
            cmd = input().strip()
            if not cmd:
                continue
            parts = cmd.split(maxsplit=2)
            verb = parts[0].lower()

            if verb == "quit":
                break
            elif verb == "pause":
                with state_lock:
                    state["paused"] = True
                print("[LOGGER] PAUSED")
            elif verb == "resume":
                with state_lock:
                    state["paused"] = False
                print("[LOGGER] RESUMED")
            elif verb == "status":
                with state_lock:
                    print(f"[LOGGER] cycle={state['cycle_id']} scenario={state['scenario']} paused={state['paused']} rows={state['rows_written']}")
            elif verb == "cycle" and len(parts) >= 2:
                with state_lock:
                    state["cycle_id"] = int(parts[1])
                    if len(parts) == 3:
                        state["scenario"] = parts[2]
                    print(f"[LOGGER] Switched -> cycle_id={state['cycle_id']} scenario={state['scenario']}")
            elif verb == "note" and len(parts) >= 2:
                text = cmd.split(maxsplit=1)[1]
                with state_lock:
                    state["pending_note"] = text
                print(f"[LOGGER] Queued note for next row: '{text}'")
            else:
                print("Usage: cycle <id> <scenario> | note <text> | pause | resume | status | quit")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        client.loop_stop()
        client.disconnect()
        csv_file.close()
        print(f"[LOGGER] Saved {state['rows_written']} rows to {args.out}")


if __name__ == "__main__":
    main()