
import os
import json
import time
import random
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

# MQTT configuration
MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "stall")
MQTT_PASS = os.getenv("MQTT_PASS", "")
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX", "stall")

# Fridge configuration
FRIDGE_ID = os.getenv("FRIDGE_ID", "fridge-01")
PUBLISH_INTERVAL_S = int(os.getenv("PUBLISH_INTERVAL_S", "5"))
BASE_TEMP_C = float(os.getenv("BASE_TEMP_C", "3.5"))
ALERT_THRESHOLD_C = float(os.getenv("ALERT_THRESHOLD_C", "5.0"))

telemetry_topic = (
    f"{TOPIC_PREFIX}/fridge/{FRIDGE_ID}/telemetry"
)
alert_topic = (
    f"{TOPIC_PREFIX}/fridge/{FRIDGE_ID}/alert"
)

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"{FRIDGE_ID}-simulator"
)

if MQTT_USER:
    client.username_pw_set(MQTT_USER, MQTT_PASS)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to MQTT broker successfully!", flush=True)
    else:
        print(f"MQTT connection failed: {reason_code}", flush=True)


client.on_connect = on_connect

print(f"Connecting to MQTT broker: {MQTT_HOST}:{MQTT_PORT}", flush=True)

while True:
    try:
        client.connect(MQTT_HOST, MQTT_PORT, 60)
        break
    except OSError as error:
        print(f"Broker not ready: {error}. Retrying in 5 seconds...", flush=True)
        time.sleep(5)

client.loop_start()

consecutive_high_readings = 0

try:
    while True:
        temperature = round(
            BASE_TEMP_C + random.uniform(-0.5, 0.5), 2
        )

        door_open = random.choice([False, False, False, True])

        if door_open:
            temperature = round(temperature + 0.8, 2)

        timestamp = datetime.now(timezone.utc).isoformat()

        telemetry = {
            "fridgeId": FRIDGE_ID,
            "tempC": temperature,
            "doorOpen": door_open,
            "ts": timestamp
        }

        client.publish(
            telemetry_topic,
            json.dumps(telemetry),
            qos=1
        )

        print(
            f"Telemetry published: {json.dumps(telemetry)}",
            flush=True
        )

        if temperature > ALERT_THRESHOLD_C:
            consecutive_high_readings += 1
        else:
            consecutive_high_readings = 0

        if consecutive_high_readings >= 3:
            alert = {
                "fridgeId": FRIDGE_ID,
                "tempC": temperature,
                "message": (
                    f"Temperature exceeded {ALERT_THRESHOLD_C} C "
                    "for 3 consecutive readings!"
                ),
                "ts": timestamp
            }

            client.publish(
                alert_topic,
                json.dumps(alert),
                qos=1
            )

            print(
                f"ALERT published: {json.dumps(alert)}",
                flush=True
            )

            consecutive_high_readings = 0

        time.sleep(PUBLISH_INTERVAL_S)

except KeyboardInterrupt:
    print("Stopping fridge simulator...", flush=True)

finally:
    client.loop_stop()
    client.disconnect()
