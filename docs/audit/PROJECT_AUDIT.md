# Comprehensive Project Audit — Local AI Creator Studio

**Audit Date:** 2026-12-25  
**Repository:** `/Users/bugragormus/Desktop/business/mygent`  
**HEAD Commit:** `3c27763` (`chore: validate FLUX.2 Klein 4B Q4 image-edit smoke test and update docs`)  
**Hardware:** MacBook Pro (`Mac16,7`) · Apple M4 Pro (14-core: 10P/4E) · 24 GB unified memory · macOS 27.2.1 (`arm64`) · 81 Gi / 460 Gi free disk  
**Auditor Role:** Independent Senior Software Architect, macOS Engineer, AI Systems Engineer & QA Lead  
**Scope:** Full evidence-based code, model, performance, UI/UX, security, test, and distribution audit. **No application code was modified.**

---

## Executive Summary

**Overall Verdict:** **Functional Local Prototype / Pre-Beta — NOT Release-Ready**

Local AI Creator Studio has genuinely impressive working foundations: real local Apple Silicon inference across **4 Apache-2.0 models** (`Z-Image Turbo Q4`, `FLUX.2 Klein 4B Q4`, `Qwen3-4B-4bit`, `Qwen2.5-VL-7B-Instruct-4bit`), a loopback-only FastAPI backend with SQLite WAL persistence, real `shell=False` subprocess execution with process-kill cancellation, a compiling native SwiftUI macOS client (`dist/Local AI Creator Studio.app`), and clean licensing separation (`ChatR` gated as `research-only`).

However, reading the actual implementation exposes **2 Critical bugs**, **5 High-severity gaps**, and several **Medium/Low** issues that must be resolved before treating the MVP as hardened or user-ready.

### Finding Counts by Severity
| Severity | Count | Summary |
|---|---|---|
| **Critical** | **2** | Wrong CLI binary/base-model routing for non-default models in `MfluxAdapter`; UI `Export PNG` bypasses `commercial_status` gating |
| **High** | **6** | Planner/VLM bypass single-worker lock; `workflow_runs` not recovered on restart; HF model revisions not pinned at runtime; `POST /models/download` missing; zero tests for new M3/M4/M5/delete/cancel/edit paths; standalone `.app` does not bundle Python/MLX runtimes or Developer ID signature |
| **Medium** | **8** | `MlxVlmReviewer` ignores character references; `MlxLmPlanner.revise_prompt` uses rule-based fallback; SSE triggers 6-endpoint refresh storms; no Keychain token storage; no `Project`/`AgentConfig` CRUD; empty `workers/` and `fixtures/`; missing TR/EN localization & accessibility labels; no thermal/MLX API telemetry in backend |
| **Low** | **4** | Dead `"__pending__"` fallback key; `assert asset is not None`; `load()` assumes `text-to-image`; `streamEvents` drops error body; `StarletteDeprecationWarning` |

---

## Top Blockers Before Next Phase
1. **[CRITICAL] Model-to-CLI Routing Bug (`backend/src/studio/adapters/mflux.py:67-80`):** Selecting `flux2-klein-4b-q4` or `chatr-omni-2.1-mlx-4bit` for text-to-image silently invokes `mflux-generate-z-image-turbo --base-model z-image-turbo`.
2. **[CRITICAL] Commercial Export Bypass in UI (`desktop/Sources/CreatorStudioApp/ContentView.swift:433`):** `Export PNG` fetches `/assets/{id}/file` and saves to disk via `NSSavePanel` with no warning or block for `research-only` / `unknown` assets.
3. **[HIGH] Single-Worker Memory Violation (`backend/src/studio/workflows/engine.py:98,156`):** `MlxLmPlanner` and `MlxVlmReviewer` run outside `Scheduler`, so an Image Studio generation can execute simultaneously with Qwen3-4B or Qwen2.5-VL-7B on 24 GB unified memory.
4. **[HIGH] Stale Workflows on Restart (`backend/src/studio/storage/repository.py:303-317`):** `recover_interrupted_jobs()` marks `jobs` as `interrupted`, but never touches `workflow_runs` left in `running`.
5. **[HIGH] Unpinned Runtime Downloads (`mflux.py:84`, `mlx_agents.py:86,184`):** SHA revisions are stored in SQLite (`repository.py`) but never passed to `mflux`, `mlx_lm`, or `mlx_vlm`.
6. **[HIGH] Distribution Gap:** `dist/Local AI Creator Studio.app` is ad-hoc signed (`TeamIdentifier=not set`) and depends on external `uv`/`mflux`/`mlx-lm`/`mlx-vlm` installations plus manual terminal startup (`scripts/dev.sh`).

---

## Prioritized Action Plan (Do Not Execute Until Approved)
1. **P0 (Correctness & Safety):** Fix `MfluxAdapter` per-model CLI/base-model routing (or reject unsupported models explicitly); gate/warn `Export PNG` on `commercial_status`.
2. **P0 (Memory Safety):** Route planner and VLM subprocesses through the `Scheduler` single-worker lock.
3. **P1 (Resilience):** Recover `running` `workflow_runs` on backend restart; eliminate `cancel_workflow` vs `_worker` race; add `pytest` coverage for async cancel, delete, `409 WORKFLOW_BUSY`, edit routing, and SSE.
4. **P1 (Supply Chain & Provenance):** Pass pinned model revisions / local cache checks into worker commands; implement `POST /models/download` with checksum and disk admission checks.
5. **P2 (UX & Daily Use):** Embed backend lifecycle in the SwiftUI app with Keychain token persistence; replace 6-endpoint SSE refresh storm with targeted state patching; wire character reference images into `MlxVlmReviewer`; add TR/EN `Localizable.xcstrings` and accessibility labels.
6. **P3 (Distribution):** Decide Python runtime bundling strategy, Developer ID signing/notarization, and clean-Mac offline testing.

---

## Audit Deliverables Index
- [FEATURE_MATRIX.md](FEATURE_MATRIX.md) — Requirement-by-requirement compliance vs `ANTIGRAVITY_MASTER_GUIDE.md`
- [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md) — Models, runtimes, licenses, ChatR/PhotoAgent status
- [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) — Verified M4 Pro 24 GB measurements & gaps
- [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md) — Repo, API, IPC, modularity, dead code & debt
- [UI_UX_AUDIT.md](UI_UX_AUDIT.md) — Screen-by-screen SwiftUI audit, states & accessibility
- [SECURITY_REVIEW.md](SECURITY_REVIEW.md) — Auth, CORS, filesystem, subprocess, supply chain
- [TEST_REPORT.md](TEST_REPORT.md) — Exact test commands, outputs & coverage gaps
- [RELEASE_READINESS.md](RELEASE_READINESS.md) — Packaging, signing, runtime bundling, onboarding
- [NEXT_PHASE_ROADMAP.md](NEXT_PHASE_ROADMAP.md) — Prioritized remediation & v2 roadmap
