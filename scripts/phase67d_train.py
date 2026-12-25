"""Phase 6.7D M6–M7: Controlled FLUX.2 Klein 4B Q4 LoRA training (96 optimizer steps <= 100).

- 12 synthetic train images × 8 epochs = 96 optimizer steps (strictly <= 100).
- Checkpoints every 24 steps -> 24, 48, 72, 96.
- Hard safety guardrails:
  * Stop if free disk < 30.0 GiB
  * Stop if swap growth > +4096 MB relative to pre-training baseline
  * Stop if timeout > 1800s
- Zero downloads (HF_HUB_OFFLINE=1).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from studio.adapters.routing import resolve_cached_snapshot
from studio.storage.repository import default_model_registry
from studio.storage.safetensors_validator import validate_safetensors_lora

BASE = ROOT / "outputs" / "phase67d"
TRAIN_DIR = BASE / "train_set"
CFG_PATH = BASE / "mila_train_96.json"
OUT_PREFIX = BASE / "train_run"
LOG_PATH = BASE / "mila_train_96.log"
EV_PATH = ROOT / "docs" / "phase6" / "evidence" / "phase67d_training.json"

MAX_SWAP_DELTA_MB = 4096.0
MIN_FREE_DISK_GIB = 30.0
TIMEOUT_S = 1800.0


def _free_disk_gib() -> float:
    return shutil.disk_usage(ROOT).free / (1024 ** 3)


def _swap_used_mb() -> float:
    out = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True)
    m = re.search(r"used\s*=\s*([0-9.]+)M", out)
    return float(m.group(1)) if m else -1.0


def main() -> None:
    reg = {m.id: m for m in default_model_registry()}
    f_model = reg["flux2-klein-4b-q4"]
    f_snap = resolve_cached_snapshot(f_model.repo, f_model.revision)
    assert f_snap is not None, "flux2-klein-4b-q4 snapshot missing"

    train_imgs = sorted(TRAIN_DIR.glob("*.png"))
    assert len(train_imgs) == 12, f"Expected 12 train images, found {len(train_imgs)}"
    cfg = {
        "model": "flux2-klein-4b",
        "model_path": str(f_snap),
        "data": str(TRAIN_DIR.resolve()),
        "seed": 8401,
        "steps": 4,
        "guidance": 1.0,
        "quantize": 4,
        "max_resolution": 512,
        "low_ram": True,
        "training_loop": {
            "num_epochs": 8,  # 12 × 8 = 96 optimizer steps (<= 100!)
            "batch_size": 1,
            "timestep_low": 0,
            "timestep_high": 4,
        },
        "optimizer": {"name": "AdamW", "learning_rate": 1e-4},
        "checkpoint": {"save_frequency": 24, "output_path": str(OUT_PREFIX.resolve())},
        "monitoring": {
            "preview_width": 512,
            "preview_height": 512,
            "plot_frequency": 24,
            "generate_image_frequency": 9999,
        },
        "lora_layers": {
            "targets": [
                {"module_path": "transformer_blocks.{block}.attn.to_q", "blocks": {"start": 0, "end": 5}, "rank": 4},
                {"module_path": "transformer_blocks.{block}.attn.to_k", "blocks": {"start": 0, "end": 5}, "rank": 4},
            ]
        },
    }
    CFG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    # Dry-run first
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    exe = shutil.which("mflux-train") or str(Path.home() / ".local" / "bin" / "mflux-train")
    dry = subprocess.run([exe, "--config", str(CFG_PATH), "--low-ram", "--mlx-cache-limit-gb", "8", "--vae-tiling", "--dry-run"],
                         shell=False, env=env, capture_output=True, text=True, timeout=60)
    if dry.returncode != 0:
        raise RuntimeError(f"Dry-run failed: {(dry.stderr or dry.stdout)[-600:]}")
    print("=== Dry-run validated (12 imgs × 8 epochs = 96 steps, ckpts every 24) ===", flush=True)

    disk_before = round(_free_disk_gib(), 2)
    swap_before = _swap_used_mb()
    if disk_before < MIN_FREE_DISK_GIB:
        raise RuntimeError(f"Disk admission rejected: {disk_before} GiB < {MIN_FREE_DISK_GIB} GiB")

    print(f"  BASELINE: disk={disk_before} GiB  swap={swap_before} MB  swap_abort_limit={swap_before + MAX_SWAP_DELTA_MB:.1f} MB", flush=True)
    cmd = [exe, "--config", str(CFG_PATH), "--low-ram", "--mlx-cache-limit-gb", "8", "--vae-tiling"]
    t0 = time.monotonic()
    samples = []
    aborted_reason = None
    with open(LOG_PATH, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(cmd, shell=False, env=env, stdout=lf, stderr=subprocess.STDOUT, text=True)
        while proc.poll() is None:
            el = round(time.monotonic() - t0, 1)
            df = round(_free_disk_gib(), 2)
            sw = _swap_used_mb()
            delta = round(sw - swap_before, 2)
            samples.append({"t_s": el, "free_disk_gib": df, "swap_used_mb": sw, "swap_delta_mb": delta})
            if df < MIN_FREE_DISK_GIB:
                aborted_reason = f"DISK_BELOW_30GIB ({df} GiB)"
                proc.terminate()
                break
            if delta > MAX_SWAP_DELTA_MB:
                aborted_reason = f"SWAP_DELTA_EXCEEDED (+{delta} MB > +{MAX_SWAP_DELTA_MB} MB)"
                proc.terminate()
                break
            if el > TIMEOUT_S:
                aborted_reason = f"TIMEOUT_{int(TIMEOUT_S)}S"
                proc.terminate()
                break
            time.sleep(5.0)
        rc = proc.wait(timeout=30)

    duration_s = round(time.monotonic() - t0, 2)
    disk_after = round(_free_disk_gib(), 2)
    swap_after = _swap_used_mb()
    peak_swap = max([s["swap_used_mb"] for s in samples] + [swap_after])
    max_swap_delta = round(peak_swap - swap_before, 2)
    min_disk = min([s["free_disk_gib"] for s in samples] + [disk_after])

    # Find timestamped output directory created by mflux-train
    run_dirs = sorted(BASE.glob("train_run_*"))
    ckpts_info = []
    if run_dirs:
        rd = run_dirs[-1]
        for zpath in sorted((rd / "checkpoints").glob("*.zip")):
            entry = {"file": zpath.name, "byte_size": zpath.stat().st_size, "path": str(zpath.relative_to(ROOT))}
            try:
                with zipfile.ZipFile(zpath) as zf:
                    names = zf.namelist()
                    ad_names = [n for n in names if n.endswith("_adapter.safetensors")]
                    loss_names = [n for n in names if n.endswith("_loss.json")]
                    if ad_names:
                        dest = rd / ad_names[0]
                        dest.write_bytes(zf.read(ad_names[0]))
                        s = validate_safetensors_lora(dest, expected_architecture="flux2-klein-4b")
                        entry["adapter_file"] = ad_names[0]
                        entry["adapter_bytes"] = s.byte_size
                        entry["validation_state"] = s.validation_state
                        entry["ranks"] = s.ranks
                        entry["lora_pair_count"] = s.lora_pair_count
                    if loss_names:
                        ld = json.loads(zf.read(loss_names[0]).decode("utf-8"))
                        sl = ld.get("step_loss") or []
                        entry["completed_steps"] = len(sl)
                        if sl:
                            entry["last_loss"] = sl[-1]["loss"]
                            entry["min_loss"] = min(x["loss"] for x in sl)
                            entry["step_loss"] = sl
            except Exception as exc:
                entry["inspect_error"] = str(exc)
            ckpts_info.append(entry)

    ev = {
        "phase": "6.7D",
        "model_id": f_model.id,
        "model_revision": f_model.revision,
        "planned_steps": 96,
        "max_authorized_steps": 100,
        "returncode": rc,
        "aborted_reason": aborted_reason,
        "duration_s": duration_s,
        "disk_before_gib": disk_before,
        "disk_after_gib": disk_after,
        "min_disk_gib": min_disk,
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "peak_swap_mb": peak_swap,
        "max_swap_delta_mb": max_swap_delta,
        "swap_guardrail_mb": MAX_SWAP_DELTA_MB,
        "run_dir": str(run_dirs[-1].relative_to(ROOT)) if run_dirs else None,
        "checkpoints": ckpts_info,
        "monitor_samples_count": len(samples),
    }
    EV_PATH.write_text(json.dumps(ev, indent=2), encoding="utf-8")
    print(f"=== Training done rc={rc} aborted={aborted_reason} elapsed={duration_s}s max_swap_delta={max_swap_delta}MB min_disk={min_disk}GiB ckpts={len(ckpts_info)} ===", flush=True)


if __name__ == "__main__":
    main()
