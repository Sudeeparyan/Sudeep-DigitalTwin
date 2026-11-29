---
title: Docker Compose tips
type: resource
status: active
tags: [docker, devops]
created: 2026-05-02
updated: 2026-05-02
visibility: public
---
# Docker Compose tips

- Give every service a `healthcheck`, then use `depends_on: {db: {condition: service_healthy}}` so the app waits for
  the database instead of crashing on start.
- Keep secrets in an `.env` file that is never committed.
- `docker compose logs -f --tail 50 app` to follow one service.
