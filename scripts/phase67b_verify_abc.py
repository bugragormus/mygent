"""Phase 6.7B real verification script for Priority A (multi-ref FLUX.2) & Priority C (Dataset Studio + Qwen2.5-VL captioning).

Runs sequentially (one heavy inference subprocess at a time).
Never downloads models; uses pinned local HF snapshots only.
Saves generated synthetic images under outputs/phase67b/ (gitignored).
Writes sanitized JSON evidence under docs/phase6/evidence/.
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
from studio.adapters.routing import resolve_cached_snapshot
from studio.domain.models import GenerationRequest
from studio.storage.repository import Repository, default_model_registry

OUT_DIR = ROOT / "outputs" / "phase67b"
REF_DIR = OUT_DIR / "refs"
MULTIREF_DIR = OUT_DIR / "multiref"
EV_DIR = ROOT / "docs" / "phase6" / "evidence"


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


def _parse_peak_mlx_mb(text: str) -> float | None:
    m = re.search(r"Peak MLX memory:\s*([0-9.]+)\s*GB", text)
    return round(float(m.group(1)) * 1024.0, 1) if m else None


def main() -> None:
    for d in (REF_DIR, MULTIREF_DIR, EV_DIR):
        d.mkdir(parents=True, exist_ok=True)

    models = {m.id: m for m in default_model_registry()}
    z_model = models["z-image-turbo-q4"]
    f_model = models["flux2-klein-4b-q4"]
    vlm_model = models["qwen2.5-vl-7b-4bit"]

    adapter = MfluxAdapter(cache_limit_gb=8)
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"

    # --- 1. Generate 4 synthetic fictional character images (for multiref + Priority D smoke train) ---
    ref_prompts = [
        ("ref_01.png", 7101, "mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a navy wool sweater, neutral studio backdrop, front portrait, photorealistic"),
        ("ref_02.png", 7102, "mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a navy wool sweater, soft daylight, three-quarter portrait, indoor cafe background"),
        ("ref_03.png", 7103, "mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a beige trench coat, golden hour city street, medium shot, photorealistic"),
        ("ref_04.png", 7104, "mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a white linen shirt, minimal bright room, candid smile, photorealistic"),
    ]
    ref_paths: list[Path] = []
    ref_meta: list[dict] = []
    print("=== Generating 4 synthetic character images (z-image-turbo-q4, 512x512, 9 steps) ===", flush=True)
    for fname, seed, prompt in ref_prompts:
        out = REF_DIR / fname
        req = GenerationRequest(model_id=z_model.id, prompt=prompt, width=512, height=512, steps=9, seed=seed)
        t0 = time.monotonic()
        res = adapter.generate(z_model, req, out, timeout_s=300)
        dt = round(time.monotonic() - t0, 2)
        ref_paths.append(out)
        ref_meta.append({
            "file": fname,
            "seed": seed,
            "prompt": prompt,
            "latency_s": dt,
            "peak_mlx_mb": res.params.get("peak_mlx_mb"),
            "byte_size": out.stat().st_size,
            "sha256": _sha256(out),
        })
        # Write sidecar txt caption placeholder for Priority D dataset
        out.with_suffix(".txt").write_text(prompt, encoding="utf-8")
        print(f"  {fname}: {dt}s peak={res.params.get('peak_mlx_mb')}MB size={out.stat().st_size}", flush=True)

    # --- 2. Priority A: FLUX.2 Klein 4B comparison (prompt-only vs single-ref vs multi-ref) ---
    print("=== Priority A: FLUX.2 Klein 4B multi-reference comparison ===", flush=True)
    eval_prompt = (
        "fictional young woman with auburn bob hair and green eyes, wearing an emerald green jacket, "
        "standing in a sunlit botanical greenhouse, editorial medium portrait, photorealistic"
    )
    cases = [
        ("prompt_only", [], "prompt_only.png"),
        ("single_ref", [ref_paths[0]], "single_ref.png"),
        ("multi_ref_2", [ref_paths[0], ref_paths[1]], "multi_ref_2.png"),
    ]
    swap_before = _swap_used_mb()
    multiref_results: list[dict] = []
    for label, refs, fname in cases:
        out = MULTIREF_DIR / fname
        req = GenerationRequest(
            model_id=f_model.id,
            prompt=eval_prompt,
            width=512,
            height=512,
            steps=4,
            seed=7201,
        )
        cmd, is_pinned = adapter.build_command(
            f_model, req, out, reference_image_paths=refs or None, resolve_executable=True
        )
        t0 = time.monotonic()
        proc = subprocess.run(cmd, shell=False, env=env, capture_output=True, text=True, timeout=300)
        dt = round(time.monotonic() - t0, 2)
        if proc.returncode != 0:
            raise RuntimeError(f"FLUX.2 case {label} failed: {(proc.stderr or proc.stdout)[-600:]}")
        peak_mb = _parse_peak_mlx_mb((proc.stdout or "") + "\n" + (proc.stderr or ""))
        multiref_results.append({
            "case": label,
            "model_id": f_model.id,
            "model_revision": f_model.revision,
            "pinned_local_snapshot": is_pinned,
            "reference_count": len(refs),
            "reference_files": [p.name for p in refs],
            "seed": 7201,
            "steps": 4,
            "size": "512x512",
            "offline_env": True,
            "latency_s": dt,
            "peak_mlx_mb": peak_mb,
            "byte_size": out.stat().st_size,
            "sha256": _sha256(out),
            "output_file": fname,
        })
        print(f"  {label}: {dt}s peak={peak_mb}MB refs={len(refs)} size={out.stat().st_size}", flush=True)
    swap_after = _swap_used_mb()

    multiref_ev = {
        "phase": "6.7B",
        "priority": "A",
        "prompt": eval_prompt,
        "synthetic_references": ref_meta[:2],
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "results": multiref_results,
        "limitation_note": (
            "Visual identity consistency is subjective and not numerically guaranteed by FLUX.2 Klein 4B "
            "reference conditioning. Human visual comparison of the generated images is required."
        ),
    }
    (EV_DIR / "phase67b_multiref.json").write_text(json.dumps(multiref_ev, indent=2), encoding="utf-8")

    # --- 3. Priority C: Dataset Studio + duplicate check + real Qwen2.5-VL captioning ---
    print("=== Priority C: Dataset Studio + real Qwen2.5-VL captioning ===", flush=True)
    with tempfile.TemporaryDirectory() as td:
        repo = Repository(Path(td) / "verify.db")
        ds = repo.lora.create_dataset({
            "name": "Mila Synthetic Smoke Dataset",
            "description": "4 synthetic fictional character images for Phase 6.7B verification",
            "trigger_token": "mygent_mila",
            "rights_confirmed": True,
            "rights_note": "Fully synthetic images generated locally with z-image-turbo-q4 (Apache-2.0)",
            "commercial_allowed": True,
        })
        items = []
        for idx, p in enumerate(ref_paths):
            split = "validation" if idx == 3 else "train"
            it = repo.lora.add_dataset_item(ds["id"], {
                "image_path": str(p),
                "width": 512,
                "height": 512,
                "caption": "",
                "split": split,
            })
            items.append(it)

        # Duplicate SHA-256 rejection test
        dup_rejected = False
        try:
            repo.lora.add_dataset_item(ds["id"], {"image_path": str(ref_paths[0]), "width": 512, "height": 512, "split": "train"})
        except ValueError:
            dup_rejected = True

        # Real Qwen2.5-VL assisted captioning on ref_01.png
        snap = resolve_cached_snapshot(vlm_model.repo, vlm_model.revision)
        assert snap is not None, "qwen2.5-vl-7b-4bit snapshot missing"
        vlm_exe = shutil.which("mlx_vlm.generate") or str(Path.home() / ".local" / "bin" / "mlx_vlm.generate")
        cap_prompt = (
            "Write a concise single-paragraph training caption describing the subject, "
            "appearance, outfit, pose, lighting, camera framing, and background of this image."
        )
        t0 = time.monotonic()
        cap_proc = subprocess.run(
            [vlm_exe, "--model", str(snap), "--max-tokens", "120", "--temp", "0.2", "--image", str(ref_paths[0]), "--prompt", cap_prompt],
            shell=False,
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )
        cap_s = round(time.monotonic() - t0, 2)
        if cap_proc.returncode != 0:
            raise RuntimeError(f"Qwen2.5-VL captioning failed: {(cap_proc.stderr or cap_proc.stdout)[-500:]}")
        raw_cap = (cap_proc.stdout or "").strip()
        if "==========\n" in raw_cap:
            parts = raw_cap.split("==========\n")
            raw_cap = parts[1].strip() if len(parts) > 1 else parts[-1].strip()
        final_cap = f"mygent_mila, {raw_cap}"
        updated_it = repo.lora.update_dataset_item(ds["id"], items[0]["id"], caption=final_cap)
        assert updated_it is not None
        ds_after = repo.lora.get_dataset(ds["id"])
        repo.close()

        ds_ev = {
            "phase": "6.7B",
            "priority": "C",
            "dataset_name": ds["name"],
            "initial_version": ds["version"],
            "final_version": ds_after["version"],
            "splits": ds_after["splits"],
            "item_count": ds_after["item_count"],
            "duplicate_sha256_rejected": dup_rejected,
            "vlm_caption_model": vlm_model.id,
            "vlm_caption_revision": vlm_model.revision,
            "vlm_caption_latency_s": cap_s,
            "vlm_generated_caption_sample": final_cap[:500],
            "synthetic_dataset_files": [p.name for p in ref_paths],
        }
        (EV_DIR / "phase67b_dataset.json").write_text(json.dumps(ds_ev, indent=2), encoding="utf-8")
        print(f"  dataset verified: items={ds_after['item_count']} dup_rejected={dup_rejected} vlm_caption={cap_s}s", flush=True)
        print(f"  caption sample: {final_cap[:180]}...", flush=True)


if __name__ == "__main__":
    main()
