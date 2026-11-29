---
title: Lesson: the Friday deploy
type: resource
status: active
tags: [mistakes, devops]
created: 2026-10-10
updated: 2026-10-10
visibility: public
---
# Lesson: the Friday deploy

What happened: I deployed a login change at 17:30 on a Friday. A missing environment variable broke sign-in for
about two hours while I was out.

Rule for next time: **no production deploys after Thursday noon**, and every deploy has a one-command rollback.

Related: [[docker-compose-tips]].
