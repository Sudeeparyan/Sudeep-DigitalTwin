---
title: Garden soil sensor
type: project
status: active
tags: [hardware, iot]
created: 2026-08-14
updated: 2026-08-14
visibility: public
---
# Garden soil sensor

An ESP32 board with a capacitive soil-moisture probe in the tomato bed.

- Sends a reading every 30 minutes over MQTT to the Mosquitto broker on the Raspberry Pi 4.
- Deep sleep between readings: one 18650 cell lasts about **three weeks**.
- Grafana on the Pi draws the moisture chart; below 35% I water.
- Enclosure printed in PETG (PLA warped in the sun last summer).

Next: a second probe for the herb box. See [[home-lab]].
