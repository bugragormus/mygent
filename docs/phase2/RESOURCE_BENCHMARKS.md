# Phase 2 Resource Benchmarks (Mixed-Model Soak)

**Date:** 2026-12-25  
**Device:** MacBook Pro (`Mac16,7`) · Apple M4 Pro (14-core) · 24 GB unified memory · macOS 27.2.1 (`arm64`)  
**Workload:** `Qwen3-4B-4bit` planning + 2× `Z-Image Turbo Q4` (`512×512`, `steps=9`) + 2× `Qwen2.5-VL-7B-Instruct-4bit` review + 1× `FLUX.2 Klein 4B Q4` edit (`512×512`, `steps=4`) — all serialized via global `Scheduler.acquire_heavy_slot()`.

## Measured Telemetry
| Metric | Start | End | Delta / Peak |
|---|---|---|---|
| Total Elapsed | — | **`78.63 s`** | Campaign `63.37 s` + Edit `15.18 s` |
| System Memory Free % (`memory_pressure`) | `71%` | `68%` | `-3%` |
| Swap Used (`sysctl vm.swapusage`) | `5881.75 MB` | `5865.75 MB` | **`-16.0 MB`** |
| Z-Image Turbo Q4 Peak MLX | — | — | **`4311.0 MB`** *(4.21 GB)* |
| FLUX.2 Klein 4B Q4 Edit Peak MLX | — | — | **`3840.0 MB`** *(3.75 GB)* |
| Thermal State (`pmset -g therm`) | No thermal warning | No thermal warning | No performance warning |

## Notes
- No OOM, crash, or overlapping heavy MLX process occurred.
- Exact `Qwen3-4B` and `Qwen2.5-VL-7B` peak MLX figures are measured via their subprocess outputs (previously verified `Qwen3-4B` at `2.552 GB` peak in M3); CLI subprocess isolation reclaims 100% of each process's Metal memory on exit.
