# Security & Privacy Review

**Audit Date:** 2026-12-25  
**Scope:** Local API, authentication, CORS, filesystem handling, subprocess execution, model downloads/supply chain, dependency surface, and offline behavior.

## 1. Security Controls Verified as Implemented
- **Loopback Binding:** `Settings.host` defaults to `"127.0.0.1"`; `api/main.py:13` refuses non-loopback hosts. Swift `APIClient.swift:26-32` rejects hosts other than `127.0.0.1` or `localhost`.
- **Authentication:** Constant-time comparison via `secrets.compare_digest` (`app.py:135`). All endpoints except `/health` require `Authorization: Bearer <token>` or `X-Studio-Token`. Token is never written to app logs.
- **CORS:** Restricted to `["http://127.0.0.1:8765", "http://localhost:8765"]`, `allow_credentials=False`, methods `["GET", "POST", "DELETE"]`.
- **Path Traversal Protection:** `storage/assets.py:12-21` resolves canonical paths and enforces `relative_to(root_resolved)`. Tested with `../secret.txt`, `/etc/passwd`, and nested traversal (`test_path_traversal_blocked`).
- **Subprocess Safety:** All `subprocess.Popen` / `subprocess.run` calls use `shell=False` and list arguments (`mflux.py:109`, `mlx_agents.py:97,194`). LLM outputs are never executed as commands.
- **Remote Code Disabled:** `--trust-remote-code` is never enabled in `mlx_lm.generate`, `mlx_vlm.generate`, or `mflux`.
- **Commercial License Gate (API):** `POST /assets/{id}/approve` returns HTTP `403 COMMERCIAL_EXPORT_BLOCKED` when `commercial_export_requested=True` and `asset.commercial_status != allowed`.

## 2. Security & Risk Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| SEC-01 | **Critical** | Commercial Export / Licensing | `GET /assets/{id}/file` and SwiftUI `Export PNG` (`ContentView.swift:433`) allow exporting `unknown` / `research-only` assets with zero restriction or warning, bypassing the `403` commercial export gate on `/approve`. |
| SEC-02 | **High** | Model Supply Chain | `MfluxAdapter`, `MlxLmPlanner`, and `MlxVlmReviewer` pass Hugging Face repo names without pinned `--revision` SHA (`mflux.py:84`, `mlx_agents.py:86,184`). An upstream change or compromised repo could alter weights on fresh download. |
| SEC-03 | **High** | Model Download Integrity | No `checksum` verification (SHA-256) exists for downloaded model weights; `ModelRecord.checksum` is always `None` in `repository.py`. |
| SEC-04 | **Medium** | Secret Handling | `scripts/dev.sh:16` prints the active `STUDIO_SESSION_TOKEN` to stdout (terminal scrollback/logs). SwiftUI holds the token only in memory rather than macOS Keychain. |
| SEC-05 | **Medium** | Input / DoS Bounds | `POST /jobs/generate` accepts `width`/`height` up to `2048×2048` and `steps` up to `50` with no per-model safe memory limit check on 24 GB unified memory. |
| SEC-06 | **Medium** | Audit / Error Handling | `app.py:289` catches `PathSecurityError` with silent `pass` on `DELETE /assets/{id}` instead of recording a warning event. |
| SEC-07 | **Low** | Dependency Hygiene | `backend/tests` relies on `httpx` with `starlette.testclient`, triggering a `StarletteDeprecationWarning` recommending `httpx2`. Two different `mlx` versions exist across isolated `uv` tools (`0.32.5` vs `0.33.0`). |

## 3. Offline Functionality Check
- Once models are cached locally in `~/.cache/huggingface/`, inference via `mflux`, `mlx-lm`, and `mlx-vlm` runs completely offline with no API keys required.
- **Gap:** First-time execution on an offline machine fails because `HF_HUB_OFFLINE=1` fallback and bundled offline model setup UI are not implemented.
