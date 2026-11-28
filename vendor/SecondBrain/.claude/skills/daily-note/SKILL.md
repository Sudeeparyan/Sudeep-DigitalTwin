---
name: daily-note
description: Create or open today's daily note. Use when the user says "start my day", "daily note", "today's note", "log this", "add to today", "what's on for today", or wants a dated journal/log entry. Manages daily/YYYY-MM-DD.md.
---

# Daily Note Skill

## Purpose
Maintain a single note per day in `daily/YYYY-MM-DD.md` as the day's log: tasks, what
happened, quick captures, and links to the projects/people touched.

## Steps
1. Determine today's date (`YYYY-MM-DD`).
2. If `daily/<date>.md` exists → open it and append to the right section.
   If it doesn't exist → create it from `templates/daily.md` (fall back to the structure
   below if the template is missing).
3. If the user gave content ("log this: …"), add it under the matching section
   (Tasks / Log / Captures / Notes).
4. Optionally carry over unfinished `- [ ]` tasks from yesterday's note if the user asks.
5. Cross-link any project/person mentioned with `[[wiki-links]]`.
6. Confirm in one line with the path.

## Default structure
```markdown
---
title: <YYYY-MM-DD>
type: daily
created: <YYYY-MM-DD>
---

# 📅 <Weekday>, <Month DD, YYYY>

## ✅ Tasks
- [ ]

## 📓 Log
-

## 📥 Quick captures
-

## 🔗 Touched today
<!-- [[project-slug]], [[person-slug]] -->
```

## Rules
- Exactly one note per calendar day — never create duplicates.
- Append, don't overwrite — preserve earlier entries from the same day.
- Quick captures here are lightweight; if something deserves its own note, suggest `capture`.
- Use the real current date.
