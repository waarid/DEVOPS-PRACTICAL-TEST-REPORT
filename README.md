# Warung Selera Jalanan 🍔

**DevOps Essentials Practical Test – Docker and Docker Hub**

## Project Overview

Warung Selera Jalanan is an IoT-based food ordering and monitoring system developed for the DevOps Essentials practical test. The system allows customers to place food orders online, monitors refrigerator temperature through MQTT, and tracks delivery status.

## Project Features

### 1. Online Food Ordering
Customers can browse the food and drinks menu, place orders and send order details through WhatsApp.

### 2. Refrigerator Monitoring
The fridge simulator publishes temperature readings every five seconds using MQTT. The system also supports temperature alerts.

### 3. Delivery Tracking
The delivery simulator updates order statuses through MQTT:

- Placed
- Preparing
- Out for Delivery
- Delivered

### 4. Docker Deployment
The system uses Docker Compose to run four services:

- Web Application
- MQTT Broker
- Fridge Simulator
- Delivery Simulator

Named volumes are used to preserve order records and broker data.

## Project Structure

```text
Warung-Selera-Jalanan/
│
├── web/
│   ├── app.py
│   ├── index.html
│   ├── Dockerfile
│   ├── .dockerignore
│   └── requirements.txt
│
├── fridge-sim/
│   ├── fridge.py
│   └── requirements.txt
│
├── delivery-sim/
│   ├── delivery.py
│   └── requirements.txt
│
├── mosquitto/
│   └── mosquitto.conf
│
├── docker-compose.yml
├── .env.example
├── README.md
└── PRACTICAL TEST DEVOPS WAARIDAH.pdf
```

## Docker Hub Repositories

- [Web Application](https://hub.docker.com/r/waarid/stall-web)
- [Fridge Simulator](https://hub.docker.com/r/waarid/stall-fridge-sim)
- [Delivery Simulator](https://hub.docker.com/r/waarid/stall-delivery-sim)

## How to Run the Project

1. Install Docker Desktop.
2. Clone this repository.
3. Create a `.env` file using `.env.example` as a reference.
4. Configure the MQTT credentials and other required environment variables.
5. Start the services using:

```bash
docker compose up -d
```

6. Check the running containers:

```bash
docker compose ps
```

7. Open the web application:

```text
http://localhost:8080
```

## Project Report

The practical test report is included in this repository as:

`PRACTICAL TEST DEVOPS WAARIDAH.pdf`

## Author

**Waaridah Solehah Binti Mohd Shukri**  
Student ID: 52224224147  
Universiti Kuala Lumpur – Malaysian Institute of Information Technology

## Conclusion

This project demonstrates the implementation of containerisation, image management, MQTT communication, service orchestration and IoT monitoring using Docker-based technologies.
