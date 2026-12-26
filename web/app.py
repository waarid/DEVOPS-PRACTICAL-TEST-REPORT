
import os
import re
import json
import sqlite3
import uuid
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.publish as mqtt_publish
import paho.mqtt.client as mqtt
from flask import Flask, Response, jsonify, request

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_FILE = os.path.join(BASE_DIR, "index.html")
DB_PATH = os.getenv("DB_PATH", "/data/orders.db")

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "stall")
MQTT_PASS = os.getenv("MQTT_PASS", "")
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX", "stall")

latest_fridge = {
    "fridgeId": "fridge-01",
    "tempC": None,
    "doorOpen": None,
    "ts": None
}

latest_alert = None

def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_note TEXT,
                items TEXT NOT NULL,
                total REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'placed',
                created_at TEXT NOT NULL
            )
        """)


init_db()


def publish_mqtt(topic, payload):
    auth = None
    if MQTT_USER:
        auth = {"username": MQTT_USER, "password": MQTT_PASS}

    mqtt_publish.single(
        topic,
        json.dumps(payload),
        hostname=MQTT_HOST,
        port=MQTT_PORT,
        auth=auth,
        qos=1
    )


# Receive delivery status updates from MQTT
def on_mqtt_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe([
            (f"{TOPIC_PREFIX}/orders/+/status", 1),
            (f"{TOPIC_PREFIX}/fridge/+/telemetry", 1),
            (f"{TOPIC_PREFIX}/fridge/+/alert", 1)
        ])
        app.logger.info("Subscribed to order and fridge MQTT topics")
    else:
        app.logger.error("MQTT connection failed: %s", reason_code)


def on_mqtt_message(client, userdata, message):
    global latest_fridge, latest_alert

    try:
        data = json.loads(message.payload.decode("utf-8"))
        topic = message.topic

        # Receive fridge temperature
        if topic.endswith("/telemetry"):
            latest_fridge = data
            app.logger.info(
                "Fridge temperature updated: %s C",
                data.get("tempC")
            )
            return

        # Receive fridge alerts
        if topic.endswith("/alert"):
            latest_alert = data
            app.logger.warning("Fridge alert received: %s", data)
            return

        # Receive delivery status
        if topic.endswith("/status"):
            order_id = data.get("orderId")
            status = data.get("status")

            if not order_id or not status:
                return

            with get_db() as conn:
                result = conn.execute(
                    "UPDATE orders SET status = ? WHERE order_id = ?",
                    (status, order_id)
                )

            if result.rowcount:
                app.logger.info(
                    "Order %s status updated to %s",
                    order_id, status
                )

    except Exception:
        app.logger.exception("Failed to process MQTT message")



def mqtt_listener():
    while True:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"stall-web-{uuid.uuid4().hex[:8]}"
        )

        if MQTT_USER:
            client.username_pw_set(MQTT_USER, MQTT_PASS)

        client.on_connect = on_mqtt_connect
        client.on_message = on_mqtt_message
        client.reconnect_delay_set(min_delay=2, max_delay=15)

        try:
            app.logger.info(
                "Connecting web MQTT listener to %s:%s",
                MQTT_HOST, MQTT_PORT
            )
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            client.loop_forever()
        except Exception:
            app.logger.exception("Web MQTT listener unavailable; retrying")
            time.sleep(5)


# Start MQTT listener in background
mqtt_thread = threading.Thread(
    target=mqtt_listener,
    daemon=True
)
mqtt_thread.start()


@app.route("/")
def home():
    stall_name = os.getenv(
        "STALL_NAME",
        "Warung Selera Jalanan"
    )

    with open(HTML_FILE, "r", encoding="utf-8") as file:
        html = file.read()

    banner = f"""
    <div style="
        background:#a64b2a;
        color:white;
        padding:10px;
        text-align:center;
        font-weight:bold;
        position:relative;
        z-index:9999;">
        {stall_name}
    </div>
    """

    html = re.sub(
        r"(<body\b[^>]*>)",
        lambda match: match.group(1) + banner,
        html,
        count=1,
        flags=re.IGNORECASE
    )

    return Response(html, mimetype="text/html")


@app.route("/health")
def health():
    return {"status": "healthy"}, 200


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    items = data.get("items", [])
    total = data.get("total", 0)

    if not items:
        return jsonify({"error": "Order must contain items"}), 400

    order_id = str(uuid.uuid4())[:8].upper()
    created_at = datetime.now(timezone.utc).isoformat()

    order = {
        "orderId": order_id,
        "items": items,
        "total": total,
        "customerNote": data.get("customerNote", ""),
        "status": "placed",
        "createdAt": created_at
    }

    with get_db() as conn:
        conn.execute(
            """INSERT INTO orders
            (order_id, customer_note, items, total, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                order_id,
                order["customerNote"],
                json.dumps(items),
                float(total),
                "placed",
                created_at
            )
        )

    try:
        publish_mqtt(f"{TOPIC_PREFIX}/orders/new", order)
    except Exception as error:
        app.logger.exception("MQTT publish failed")
        return jsonify({
            "error": "Order saved but MQTT publish failed",
            "orderId": order_id,
            "details": str(error)
        }), 503

    return jsonify({
        "message": "Order received",
        "orderId": order_id,
        "status": "placed"
    }), 201


@app.route("/api/orders", methods=["GET"])
def list_orders():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY created_at DESC"
        ).fetchall()

    return jsonify([
        {
            "orderId": row["order_id"],
            "items": json.loads(row["items"]),
            "total": row["total"],
            "status": row["status"],
            "createdAt": row["created_at"]
        }
        for row in rows
    ])


@app.route("/api/fridge")
def fridge_api():
    return {
        "fridge": latest_fridge,
        "alert": latest_alert
    }


@app.route("/fridge")
def fridge_page():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Warung Selera Jalanan - Fridge Monitor</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial, sans-serif;
                background: #f5eee5;
                color: #49352a;
                text-align: center;
                padding: 30px;
            }
            .card {
                background: white;
                padding: 25px;
                margin: 20px auto;
                max-width: 450px;
                border-radius: 15px;
            }
            .temperature {
                font-size: 48px;
                font-weight: bold;
            }
        </style>
    </head>
    <body>
        <h1>Warung Selera Jalanan</h1>
        <h2>Live Fridge Monitoring</h2>

        <div class="card">
            <h3>Fridge Temperature</h3>
            <div class="temperature" id="temp">Loading...</div>
            <p>Door Status: <span id="door">Loading...</span></p>
            <p>Last Updated: <span id="updated">Loading...</span></p>
            <p>Alert: <span id="alert">None</span></p>
        </div>

        <script>
            async function updateFridge() {
                try {
                    const response = await fetch('/api/fridge');
                    const data = await response.json();

                    const fridge = data.fridge;
                    document.getElementById('temp').textContent =
                        fridge.tempC !== null ? fridge.tempC + ' °C' : 'Waiting...';

                    document.getElementById('door').textContent =
                        fridge.doorOpen === null ? 'Unknown' :
                        fridge.doorOpen ? 'OPEN' : 'CLOSED';

                    document.getElementById('updated').textContent =
                        fridge.ts || 'Waiting for data';

                    document.getElementById('alert').textContent =
                        data.alert ? JSON.stringify(data.alert) : 'None';

                } catch (error) {
                    document.getElementById('temp').textContent = 'Connection error';
                }
            }

            updateFridge();
            setInterval(updateFridge, 5000);
        </script>
    </body>
    </html>
    """


@app.route("/delivery")
def delivery_page():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Delivery Tracking</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial, sans-serif;
                background: #f5eee5;
                color: #49352a;
                padding: 25px;
            }
            h1, h2 { text-align: center; }
            .order {
                background: white;
                padding: 18px;
                margin: 15px auto;
                max-width: 650px;
                border-radius: 12px;
            }
            .status {
                color: #267342;
                font-weight: bold;
            }
        </style>
    </head>
    <body>
        <h1>Warung Selera Jalanan</h1>
        <h2>Live Delivery Tracking</h2>
        <div id="orders">Loading orders...</div>

        <script>
            async function loadOrders() {
                try {
                    const response = await fetch('/api/orders');
                    const result = await response.json();
                    const orders = Array.isArray(result) ? result : (result.value || []);

                    document.getElementById('orders').innerHTML =
                        orders.length ? orders.map(order => `
                            <div class="order">
                                <h3>Order #${order.orderId}</h3>
                                <p>Total: RM ${Number(order.total).toFixed(2)}</p>
                                <p>Status: <span class="status">${order.status}</span></p>
                                <p>Items: ${order.items.map(item =>
                                    `${item.name} x ${item.quantity}`
                                ).join(', ')}</p>
                            </div>
                        `).join('') : '<p>No orders yet.</p>';
                } catch (error) {
                    document.getElementById('orders').textContent =
                        'Unable to load delivery information.';
                }
            }

            loadOrders();
            setInterval(loadOrders, 5000);
        </script>
    </body>
    </html>
    """


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8080))
    )
