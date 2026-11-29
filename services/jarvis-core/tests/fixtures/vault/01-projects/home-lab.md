---
title: Home lab server
type: project
status: active
tags: [homelab, linux]
created: 2026-05-20
updated: 2026-05-20
visibility: public
---
# Home lab server

An old ThinkPad with 32 GB RAM running Proxmox.

| VM / container | What it does |
|---|---|
| Jellyfin | films and music for the TV |
| Pi-hole | blocks ads for the whole flat |
| Mosquitto | MQTT broker (moved here from the Pi in October) |

- Backups: a nightly job at **03:00** copies the VM disks to the external USB drive; a monthly copy goes to my
  parents' house.
- Power draw at idle: about 14 W.

Related: [[garden-sensor]], [[docker-compose-tips]].
