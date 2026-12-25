# Phase 4 — API-to-Control Matrix (P4.0)

**Source of Truth:** FastAPI OpenAPI schema generated at commit `db448d2` (46 routes).

| Route | Method | Auth | SwiftUI Control / Screen | Status |
|---|---|---|---|---|
| `/health` | GET | Public | Connection probe | Supported |
| `/system` | GET | Bearer | Status strip, Overview, Settings | Supported |
| `/events` | GET | Bearer | SSE targeted state patcher | Supported |
| `/projects` | GET / POST | Bearer | Projects list / Create Project | Supported |
| `/projects/{id}` | PUT / DELETE | Bearer | Projects Edit / Delete (confirmed) | Supported |
| `/projects/{id}/assets` | GET | Bearer | Projects detail assets | Supported |
| `/projects/{id}/assignments` | POST | Bearer | Projects assign character/agent | Supported |
| `/projects/{id}/assignments` | **GET** | — | **Gap:** read endpoint missing (no fake persistence; add narrow tested endpoint in P4.4) | Gap |
| `/characters` | GET / POST | Bearer | Characters list / Create | Supported |
| `/characters/{id}` | GET / PUT / DELETE | Bearer | Characters editor / Delete (confirmed) | Supported |
| `/characters/{id}/references` | POST | Bearer | Characters attach reference PNG | Supported |
| `/characters/{id}/versions` | GET | Bearer | Characters version history | Supported |
| `/models` | GET | Bearer | Image Studio / Model Hub picker | Supported |
| `/models/status` | GET | Bearer | Model Hub Installed tab | Supported |
| `/models/download` | POST | Bearer | Model Hub Download (confirmation sheet) | Supported |
| `/models/downloads` | GET | Bearer | Model Hub Downloads tab | Supported |
| `/models/downloads/{id}` | GET | Bearer | Model Hub Download detail | Supported |
| `/models/downloads/{id}/cancel` | POST | Bearer | Model Hub Cancel download | Supported |
| `/models/downloads/{id}/resume` | POST | Bearer | Model Hub Resume download | Supported |
| `/hub/adapters` | GET | Bearer | Model Hub SDK compatibility info | Supported |
| `/hub/search` | GET | Bearer | Model Hub Discover tab (debounced) | Supported |
| `/jobs` | GET | Bearer | Image Studio queue / Status strip / Overview | Supported |
| `/jobs/generate` | POST | Bearer | Image Studio Generate / Edit | Supported |
| `/jobs/{id}` | GET / DELETE | Bearer | Job detail / Delete non-running | Supported |
| `/jobs/{id}/cancel` | POST | Bearer | Job Stop / Cancel | Supported |
| `/jobs/{id}/resume` | POST | Bearer | Job Resume interrupted/failed | Supported |
| `/workflows` | GET | Bearer | Production run list / Overview | Supported |
| `/workflows/run` | POST | Bearer | Production Run Workflow (202 async) | Supported |
| `/workflows/{id}` | GET / DELETE | Bearer | Production Inspector / Delete | Supported |
| `/workflows/{id}/cancel` | POST | Bearer | Production Stop / Cancel | Supported |
| `/workflow-definitions` | GET / POST | Bearer | Workflows list / Create definition | Supported |
| `/workflow-definitions/{id}` | DELETE | Bearer | Workflows Delete (confirmed) | Supported |
| `/workflow-definitions/{id}` | **PUT** | — | **Not supported** (do not claim update exists) | N/A |
| `/agents` | GET / POST | Bearer | Agent Studio list / Create / Duplicate | Supported |
| `/agents/{id}` | GET / PUT / DELETE | Bearer | Agent Studio form Save / Delete | Supported |
| `/agents/{id}/memory` | GET / POST | Bearer | Agent Studio Inspector memory | Supported |
| `/agents/{id}/executions` | GET | Bearer | Agent Studio Inspector execution logs | Supported |
| `/assets` | GET | Bearer | Assets grid / Quality Lab / Overview | Supported |
| `/assets/{id}` | GET / DELETE | Bearer | Assets detail / Delete (confirmed) | Supported |
| `/assets/{id}/file` | GET | Bearer | Internal preview thumbnail/canvas | Supported |
| `/assets/{id}/export?mode=internal\|commercial` | GET | Bearer | Assets Internal / Commercial Export (403 enforced) | Supported |
| `/assets/{id}/reviews` | GET | Bearer | Quality Lab / Assets Inspector | Supported |
| `/assets/{id}/approve` | POST | Bearer | Quality Lab / Assets Approve | Supported |
