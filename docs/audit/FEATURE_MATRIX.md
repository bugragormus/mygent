# Feature Matrix — Compliance vs `ANTIGRAVITY_MASTER_GUIDE.md`

Status legend:
- **Implemented:** Code exists and matches spec intent with verification evidence.
- **Partial:** Core piece exists but misses spec details, robustness, or UI/API wiring.
- **Missing:** Not implemented.
- **Broken:** Implemented code has a functional defect.
- **Unverified:** Code exists or model is registered, but end-to-end behavior has not been tested.

| Master Guide Section / Requirement | Status | Evidence (Actual Code / Artifacts) | Gap / Severity |
|---|---|---|---|
| **§1** Hardware & tool discovery (`sw_vers`, `df -h`, versions) | Implemented | `docs/STATUS.md`, real outputs recorded | — |
| **§1** Living docs (`STATUS.md`, `DECISIONS.md`, `BENCHMARKS.md`) | Implemented | `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/BENCHMARKS.md` | — |
| **§2** Model management (list, download, delete, validate) | Partial | `GET /models` implemented (`app.py:160`) | `POST /models/download` missing (**High**) |
| **§2** Single image generation | Implemented | `POST /jobs/generate`, `MfluxAdapter`, `Image Studio` UI, M1/M2/M5 verified | Non-default model text-to-image routing broken (**Critical**) |
| **§2** Image editing (`FLUX.2 Klein 4B`) | Partial | `mflux-generate-flux2-edit` CLI smoke PASS (`33.57 s`, `flux2_edit_smoke.png`); backend/UI wired | Backend `POST /jobs/generate` edit path not tested end-to-end via API (**Medium**) |
| **§2** Character profile with references | Partial | `POST /characters`, `GET /characters`, synthetic flag & consent note | No reference image picker/upload UI; `MlxVlmReviewer` ignores `character` (**Medium**) |
| **§2** Brief → plan → prompt → generate → review → retry → approve | Implemented (with caveats) | `workflows/engine.py`, `mlx_agents.py`, `Production` tab | Planner/VLM bypass single-worker lock (**High**); `revise_prompt` is rule-based (**Medium**) |
| **§2** Local gallery + export | Partial | `Library` thumbnail grid, Inspector, `Export PNG` (`NSSavePanel`) | `Export PNG` ignores `commercial_status` (**Critical**) |
| **§2** Resource monitoring | Partial | `GET /system` returns `free_disk_gb`, `memory_free_pct` | No thermal state, swap delta, or MLX peak memory API in backend (**Medium**) |
| **§2** Synthetic label & provenance | Implemented | `Asset.synthetic_label=True`, `sha256`, `model_revision`, `parent_ids` stored in SQLite | — |
| **§3** Loopback-only API (`127.0.0.1`), random token, CORS | Implemented | `config.py:25-32`, `app.py:117-140`, `main.py:13` | `APIClient` accepts `localhost` too (safe loopback) |
| **§3** Keychain token storage | Missing | Token kept in memory only (`StudioViewModel.swift:9`) | No Keychain persistence (**Medium**) |
| **§3** Single heavy inference worker at a time | Partial | `Scheduler` runs 1 job thread at a time (`runner.py:72`) | `MlxLmPlanner`/`MlxVlmReviewer` run outside `Scheduler` (**High**) |
| **§3** `shell=False`, allowlist args, timeout, cancellation | Implemented | `mflux.py:109`, `mlx_agents.py:97,194` | `mlx_lm`/`mlx_vlm` use `subprocess.run` (not cancellable mid-run) (**Medium**) |
| **§3** SQLite WAL + versioned migrations + FK | Implemented | `storage/db.py:165-178` | `Project` & `AgentConfig` tables have no CRUD endpoints (**Low/Medium**) |
| **§3** Runtime data under `~/Library/Application Support/<bundle-id>/` | Implemented | `config.py:14-19` | No user-selectable model directory in UI (**Medium**) |
| **§4** Z-Image Turbo Q4 validation | Implemented | HF SHA pinned, M1 3×3 benchmarks, M5 10-image soak | — |
| **§4** ChatR Omni MLX 4-bit | Unverified / Gated | Registered as `commercial_status: unknown` (`repository.py:78-90`) | Not downloaded/tested; routing bug if invoked (**Critical/Medium**) |
| **§4** PhotoAgent UGC Reward 7B GGUF | Missing (Deferred) | Documented in `DECISIONS.md` ADR-004 | Intentionally deferred; `mlx-vlm` used instead |
| **§4** SeedVR2 3B Upscale | Missing | CLI `mflux-upscale-seedvr2` installed, no adapter/route/UI | Post-MVP |
| **§4** Remote code off by default; safetensors | Implemented | No `--trust-remote-code` passed anywhere | — |
| **§4** Pin model revision at download/run time | Broken / Missing | `revision` column exists in DB (`repository.py`) | Never passed to `mflux`, `mlx_lm`, or `mlx_vlm` (**High**) |
| **§6** Repo structure (`workers/`, `fixtures/`, `docs/API.md`) | Partial | Clean `backend/`, `desktop/`, `docs/`, `scripts/` | `backend/src/studio/workers/` & `fixtures/` empty; `docs/API.md` missing (**Low**) |
| **§7** OpenAPI contract matching Swift client | Partial | FastAPI auto-generates `/openapi.json`; manual Swift DTOs | No codegen/contract test between OpenAPI & Swift (**Medium**) |
| **§7** Restart recovery (`interrupted`) | Partial | `jobs` recovered (`repository.py:303-317`) | `workflow_runs` NOT recovered on restart (**High**) |
| **§8** Reviewer error never auto-approves | Implemented | `workflows/engine.py:159-169`, verified by `test_workflow_reviewer_error_never_auto_approves` | — |
| **§8** Max 2 retries | Implemented | `max_retries: int = Field(default=2, ge=0, le=2)`, verified by test | — |
| **§9** Native SwiftUI screens (7 MVP screens) | Implemented | `ContentView.swift`: Overview, Studio, Production, Characters, Models, Library, Settings | Missing TR/EN localization, keyboard shortcuts, accessibility labels (**Medium**) |
| **§10** M6 Packaging / Signing / Notarization | Partial | `scripts/package_app.sh` builds ad-hoc `.app` | No Developer ID signing, notarization, or bundled Python runtime (**High**) |
| **§11** Automated tests (pytest + XCTest) | Partial | 12 passed / 1 skipped pytest; 2 passed XCTest | Missing tests for cancel/delete workflow, `409`, edit routing, SSE, ViewModel (**High**) |
