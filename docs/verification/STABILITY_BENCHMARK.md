# Phase 5.1 — Stability Benchmark (V7)

**Status:** **DEFERRED (Stopped Early at User Request)**  
**Machine-readable evidence:** `docs/verification/evidence/phase51_soak_60m.json`

## Summary
The 60-minute sustained workload (`scripts/phase51_soak_60m.py`) was started on Apple M4 Pro (24 GB unified memory) and **stopped cleanly after 3 completed cycles** at the user's request (`"60 min sustained banchmarki durdur. ona gerek yok su an"`).

The prior full **30-minute sustained soak** from Phase 3 M3.7 (`scripts/phase3_soak_30m.py`, `35/35` succeeded, `0` failed, `7/7` cancel checks, `1835.25 s`) remains valid historical evidence.

## Partial 60m Soak Measurements (3 Completed Cycles)
- **Cycles completed / succeeded / failed:** `3 / 3 / 0`
- **Operations succeeded / failed:** `7 / 0`
- **Cancel checks passed:** `1 / 1` (`0.003 s` API cancel latency)
- **Memory free percentage:** `62%` (start) → `63%` → `64%` → `63%`
- **Swap used:** `3584.38 MB` (start) → `3584.38 MB` (delta: **`0.00 MB`**)
- **Disk free:** `84.21 GB` → `84.21 GB`
- **Thermal state:** `No thermal warning level has been recorded` across all 3 cycles

| Cycle | Graph Template | Graph Status | Graph Latency | Edit Latency | Cancel Check | Mem Free | Swap MB |
|---|---|---|---|---|---|---|---|
| 1 | `tpl-quality-retry` | `succeeded` (`3d1a7a02`) | `30.20 s` | `15.18 s` | — | `63%` | `3584.38` |
| 2 | `tpl-multi-agent-campaign` | `awaiting_human_approval` | `34.00 s` | `15.14 s` | — | `64%` | `3584.38` |
| 3 | `tpl-quality-retry` | `succeeded` (`d696a049`) | `29.48 s` | `15.17 s` | `passed` (`0.003s`) | `63%` | `3584.38` |
