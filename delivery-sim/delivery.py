
import os
import json
import time
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "stall")
MQTT_PASS = os.getenv("MQTT_PASS", "")
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX", "stall")

ORDER_TOPIC = f"{TOPIC_PREFIX}/orders/new"

STATUSES = [
    "placed",
    "preparing",
    "out_for_delivery",
    "delivered"
]

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="stall-delivery-simulator"
)

if MQTT_USER:
    client.username_pw_set(MQTT_USER, MQTT_PASS)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to MQTT broker!", flush=True)
        client.subscribe(ORDER_TOPIC, qos=1)
        print(f"Subscribed to {ORDER_TOPIC}", flush=True)
    else:
        print(f"Connection failed: {reason_code}", flush=True)


def on_message(client, userdata, message):
    try:
        order = json.loads(message.payload.decode())
        order_id = str(order.get("orderId", "unknown"))

        print(f"New order received: {order_id}", flush=True)

        status_topic = (
            f"{TOPIC_PREFIX}/orders/{order_id}/status"
        )

        for status in STATUSES:
            payload = {
                "orderId": order_id,
                "status": status
            }

            client.publish(
                status_topic,
                json.dumps(payload),
                qos=1
            )

            print(
                f"Published {status_topic}: {json.dumps(payload)}",
                flush=True
            )

            time.sleep(15)

    except Exception as error:
        print(f"Order processing error: {error}", flush=True)


client.on_connect = on_connect
client.on_message = on_message

while True:
    try:
        print(
            f"Connecting to {MQTT_HOST}:{MQTT_PORT}",
            flush=True
        )
        client.connect(MQTT_HOST, MQTT_PORT, 60)
        break
    except OSError as error:
        print(f"Broker not ready: {error}. Retrying...", flush=True)
        time.sleep(5)

client.loop_forever()
