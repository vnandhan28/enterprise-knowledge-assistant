---
doc_id: IT-012
title: Backup schedule and restore steps
department: it
allowed_roles: it
sensitivity: internal
version: 1.9
updated_at: 2026-04-02
---

# Backup schedule and restore steps

| System | Backup | Kept for |
|---|---|---|
| MarsTrack | Every 15 minutes | 35 days |
| MarsBooks | Every night at 01:00 | 7 years |
| MarsPeople | Every night at 02:00 | 7 years |
| File shares | Every night at 03:00 | 90 days |

## Restoring a file

Restores need a ticket and approval from the data owner. A single file takes about 30 minutes. A full MarsTrack restore takes about 4 hours.

We test a full restore every quarter. The last test was on 26 March 2026 and took 3 hours 40 minutes.
