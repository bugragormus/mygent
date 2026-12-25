"""Phase 6.7B Priority D: Authorized minimal mflux-train smoke test with live hardware safety monitoring.

Runs offline against the pinned local z-image-turbo-q4 snapshot.
Never downloads models. Aborts cleanly if free disk < 25 GiB or swap exceeds 14 GiB.
If a valid .safetensors adapter is produced, verifies tensor keys, SHA-256,
LoRA Registry registration, restart persistence, and baseline vs 2-strength inference.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from studio.adapters.mflux import MfluxAdapter
from studio.domain.models import GenerationRequest
from studio.storage.repository import Repository, default_model_registry

OUT_DIR = ROOT / "outputs" / "phase67b"
TRAIN_CFG = OUT_DIR / "train_smoke.json"
TRAIN_OUT = OUT_DIR / "train_smoke"
TRAIN_LOG = OUT_DIR / "train_smoke.log"
INF_DIR = OUT_DIR / "lora_inference"
EV_PATH = ROOT / "docs" / "phase6" / "evidence" / "phase67b_smoke_train.json"


def _free_disk_gib(path: Path = ROOT) -> float:
    return shutil.disk_usage(path).free / (1024 ** 3)


def _swap_used_mb() -> float:
    out = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True)
    m = re.search(r"used\s*=\s*([0-9.]+)M", out)
    return float(m.group(1)) if m else -1.0


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def _inspect_safetensors(path: Path) -> dict:
    # Zero-dependency safetensors header parser (8-byte LE uint64 header length + JSON header)
    with open(path, "rb") as f:
        header_len = int.from_bytes(f.read(8), "little")
        header_json = f.read(header_len).decode("utf-8")
    header = json.loads(header_json)
    metadata = header.pop("__metadata__", {})
    keys = sorted(header.keys())
    return {
        "tensor_count": len(keys),
        "sample_keys": keys[:8],
        "metadata": metadata,
        "byte_size": path.stat().st_size,
        "sha256": _sha256(path),
    }


def main() -> None:
    TRAIN_OUT.mkdir(parents=True, exist_ok=True)
    INF_DIR.mkdir(parents=True, exist_ok=True)
    EV_PATH.parent.mkdir(parents=True, exist_ok=True)

    disk_before = round(_free_disk_gib(), 2)
    swap_before = _swap_used_mb()
    if disk_before < 25.0:
        raise RuntimeError(f"Aborting: free disk {disk_before} GiB < 25.0 GiB reserve")

    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    cmd = [
        shutil.which("mflux-train") or str(Path.home() / ".local" / "bin" / "mflux-train"),
        "--config",
        str(TRAIN_CFG),
        "--low-ram",
        "--mlx-cache-limit-gb",
        "8",
        "--vae-tiling",
    ]
    print(f"=== Starting Priority D mflux-train smoke test ===", flush=True)
    print(f"  disk_before={disk_before} GiB  swap_before={swap_before} MB", flush=True)
    t0 = time.monotonic()
    samples: list[dict] = []
    aborted_reason: str | None = None
    with open(TRAIN_LOG, "w", encoding="utf-8") as logf:
        proc = subprocess.Popen(cmd, shell=False, env=env, stdout=logf, stderr=subprocess.STDOUT, text=True)
        while proc.poll() is None:
            elapsed = round(time.monotonic() - t0, 1)
            d_free = round(_free_disk_gib(), 2)
            sw = _swap_used_mb()
            samples.append({"t_s": elapsed, "free_disk_gib": d_free, "swap_used_mb": sw})
            if d_free < 25.0:
                aborted_reason = f"DISK_BELOW_RESERVE ({d_free} GiB)"
                proc.terminate()
                break
            if sw > 14000.0:
                aborted_reason = f"SWAP_SAFETY_LIMIT ({sw} MB)"
                proc.terminate()
                break
            if elapsed > 600.0:
                aborted_reason = "TIMEOUT_600S"
                proc.terminate()
                break
            time.sleep(5.0)
        rc = proc.wait(timeout=15)

    train_s = round(time.monotonic() - t0, 2)
    disk_after = round(_free_disk_gib(), 2)
    swap_after = _swap_used_mb()
    log_text = TRAIN_LOG.read_text(encoding="utf-8", errors="replace")
    log_tail = "\n".join(log_text.splitlines()[-40:])
    print(f"  mflux-train finished rc={rc} elapsed={train_s}s disk_after={disk_after}GiB swap_after={swap_after}MB aborted={aborted_reason}", flush=True)

    # Locate produced safetensors adapter(s)
    adapters = sorted(TRAIN_OUT.rglob("*.safetensors"))
    ev: dict = {
        "phase": "6.7B",
        "priority": "D",
        "model_id": "z-image-turbo-q4",
        "config": json.loads(TRAIN_CFG.read_text(encoding="utf-8")),
        "command_flags": ["--low-ram", "--mlx-cache-limit-gb", "8", "--vae-tiling"],
        "offline_env": True,
        "returncode": rc,
        "aborted_reason": aborted_reason,
        "duration_s": train_s,
        "disk_before_gib": disk_before,
        "disk_after_gib": disk_after,
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "peak_swap_mb": max([s["swap_used_mb"] for s in samples] + [swap_after]),
        "monitor_sample_count": len(samples),
        "produced_adapters": [str(p.relative_to(ROOT)) for p in adapters],
        "log_tail": log_tail,
    }

    if rc == 0 and adapters:
        adapter_file = adapters[-1]
        st_info = _inspect_safetensors(adapter_file)
        ev["adapter_inspection"] = st_info
        print(f"  adapter produced: {adapter_file.name} tensors={st_info['tensor_count']} size={st_info['byte_size']} sha256={st_info['sha256'][:16]}...", flush=True)

        # Register in isolated LoRA Registry DB and verify restart persistence
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "lora_verify.db"
            repo = Repository(db_path)
            reg = repo.lora.register_lora({
                "name": "Mila Smoke Test LoRA (16 steps)",
                "description": "Phase 6.7B Priority D technical feasibility smoke test adapter",
                "file_path": str(adapter_file),
                "base_model_id": "z-image-turbo-q4",
                "base_architecture": "s3-dit-z-image-turbo",
                "base_revision": "f427e257d8e6ffa03edd4d9ac554a05809da456c",
                "trigger_tokens": ["mygent_mila"],
                "recommended_strength": 0.6,
                "license": "Apache-2.0-derived-synthetic-smoke",
                "commercial_allowed": False,
            })
            repo.close()
            repo2 = Repository(db_path)
            reloaded = repo2.lora.get_lora(reg["id"])
            repo2.close()
            ev["registry_persistence_verified"] = reloaded is not None and reloaded["sha256"] == st_info["sha256"]

        # Real inference comparison: baseline vs strength 0.6 vs strength 1.0 (same prompt & seed)
        z_model = {m.id: m for m in default_model_registry()}["z-image-turbo-q4"]
        mflux = MfluxAdapter(cache_limit_gb=8)
        prompt = "mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a charcoal blazer, studio portrait"
        inf_results = []
        for label, lp, ls in [
            ("baseline_no_lora", None, None),
            ("lora_scale_0.6", [adapter_file], [0.6]),
            ("lora_scale_1.0", [adapter_file], [1.0]),
        ]:
            out = INF_DIR / f"{label}.png"
            req = GenerationRequest(model_id=z_model.id, prompt=prompt, width=512, height=512, steps=9, seed=7401)
            t_inf = time.monotonic()
            res = mflux.generate(z_model, req, out, lora_paths=lp, lora_scales=ls, timeout_s=300)
            inf_dt = round(time.monotonic() - t_inf, 2)
            inf_results.append({
                "label": label,
                "lora_scale": ls[0] if ls else None,
                "seed": 7401,
                "steps": 9,
                "latency_s": inf_dt,
                "peak_mlx_mb": res.params.get("peak_mlx_mb"),
                "byte_size": out.stat().st_size,
                "sha256": _sha256(out),
            })
            print(f"  inference {label}: {inf_dt}s sha256={inf_results[-1]['sha256'][:16]}", flush=True)
        unique_hashes = len({r["sha256"] for r in inf_results})
        ev["inference_comparison"] = inf_results
        ev["adapter_affected_output"] = unique_hashes > 1
        print(f"  unique output hashes across baseline/0.6/1.0: {unique_hashes}/3", flush=True)

    EV_PATH.write_text(json.dumps(ev, indent=2), encoding="utf-8")
    print(f"=== Wrote evidence: {EV_PATH} ===", flush=True)


if __name__ == "__main__":
    main()
