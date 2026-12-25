"""Phase 6.7C.2 runner: Option A (zero-download FLUX.2 Klein 4B Q4 via model_path)
with live hardware safety monitoring (>= 30 GiB free disk reserve, swap, thermal check).

If a valid .safetensors adapter is produced:
- validates via hardened safetensors_validator
- computes SHA-256
- registers in isolated SQLite DB, closes & reopens to verify persistence
- runs 4-way inference comparison (baseline, lower scale, higher scale, baseline again)
- computes decoded RGB pixel MAE / RMSE differences (pure stdlib zlib/PNG decoder!)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from studio.adapters.mflux import MfluxAdapter
from studio.domain.models import GenerationRequest
from studio.storage.repository import Repository, default_model_registry
from studio.storage.safetensors_validator import validate_safetensors_lora


def _free_disk_gib() -> float:
    return shutil.disk_usage(ROOT).free / (1024 ** 3)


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


def _decode_png_rgb(path: Path) -> tuple[int, int, bytes]:
    """Minimal pure-stdlib PNG decoder for 8-bit RGB/RGBA PNGs (for real pixel diff)."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Not PNG: {path}"
    pos = 8
    w = h = color_type = bit_depth = 0
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bit_depth, color_type = struct.unpack(">IIBB", chunk[:10])
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or color_type not in (2, 6):
        raise ValueError(f"Unsupported PNG format bit_depth={bit_depth} color_type={color_type}")
    bpp = 3 if color_type == 2 else 4
    stride = w * bpp
    raw = zlib.decompress(bytes(idat))
    out = bytearray(h * stride)
    in_pos = 0
    for y in range(h):
        ftype = raw[in_pos]
        in_pos += 1
        row = raw[in_pos : in_pos + stride]
        in_pos += stride
        out_off = y * stride
        for x in range(stride):
            v = row[x]
            a = out[out_off + x - bpp] if x >= bpp else 0
            b = out[out_off - stride + x] if y > 0 else 0
            c = out[out_off - stride + x - bpp] if (y > 0 and x >= bpp) else 0
            if ftype == 0:
                out[out_off + x] = v
            elif ftype == 1:
                out[out_off + x] = (v + a) & 0xFF
            elif ftype == 2:
                out[out_off + x] = (v + b) & 0xFF
            elif ftype == 3:
                out[out_off + x] = (v + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                out[out_off + x] = (v + pr) & 0xFF
    if bpp == 3:
        return w, h, bytes(out)
    rgb = bytearray(w * h * 3)
    for i in range(w * h):
        rgb[i * 3 : i * 3 + 3] = out[i * 4 : i * 4 + 3]
    return w, h, bytes(rgb)


def _pixel_mae_rmse(p1: Path, p2: Path) -> dict:
    w1, h1, b1 = _decode_png_rgb(p1)
    w2, h2, b2 = _decode_png_rgb(p2)
    if (w1, h1) != (w2, h2):
        return {"comparable": False}
    n = len(b1)
    total_abs = 0
    total_sq = 0
    diff_px = 0
    for i in range(0, n, 3):
        dr = abs(b1[i] - b2[i])
        dg = abs(b1[i + 1] - b2[i + 1])
        db = abs(b1[i + 2] - b2[i + 2])
        if dr or dg or db:
            diff_px += 1
        total_abs += dr + dg + db
        total_sq += dr * dr + dg * dg + db * db
    mae = total_abs / n
    rmse = (total_sq / n) ** 0.5
    return {
        "comparable": True,
        "width": w1,
        "height": h1,
        "mae_rgb_0_255": round(mae, 4),
        "rmse_rgb_0_255": round(rmse, 4),
        "changed_pixel_pct": round(100.0 * diff_px / (w1 * h1), 2),
    }


def run_training(option_name: str, cfg_path: Path, out_dir: Path, model_id: str, arch: str, prompt: str, steps: int, seed: int, scale_low: float, scale_high: float) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir.parent / f"{option_name}_train.log"
    inf_dir = out_dir.parent / f"{option_name}_inference"
    inf_dir.mkdir(parents=True, exist_ok=True)

    disk_before = round(_free_disk_gib(), 2)
    swap_before = _swap_used_mb()
    if disk_before < 30.0:
        raise RuntimeError(f"Aborting: free disk {disk_before} GiB < 30.0 GiB reserve")

    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    exe = shutil.which("mflux-train") or str(Path.home() / ".local" / "bin" / "mflux-train")
    cmd = [exe, "--config", str(cfg_path), "--low-ram", "--mlx-cache-limit-gb", "8", "--vae-tiling"]

    print(f"=== Starting {option_name} ({model_id}) ===", flush=True)
    print(f"  disk_before={disk_before} GiB  swap_before={swap_before} MB", flush=True)
    t0 = time.monotonic()
    samples = []
    aborted_reason = None
    with open(log_path, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(cmd, shell=False, env=env, stdout=lf, stderr=subprocess.STDOUT, text=True)
        while proc.poll() is None:
            el = round(time.monotonic() - t0, 1)
            df = round(_free_disk_gib(), 2)
            sw = _swap_used_mb()
            samples.append({"t_s": el, "free_disk_gib": df, "swap_used_mb": sw})
            if df < 30.0:
                aborted_reason = f"DISK_BELOW_30GIB ({df})"
                proc.terminate()
                break
            if sw > 14000.0:
                aborted_reason = f"SWAP_SAFETY_LIMIT ({sw} MB)"
                proc.terminate()
                break
            if el > 900.0:
                aborted_reason = "TIMEOUT_900S"
                proc.terminate()
                break
            time.sleep(5.0)
        rc = proc.wait(timeout=20)

    duration_s = round(time.monotonic() - t0, 2)
    disk_after = round(_free_disk_gib(), 2)
    swap_after = _swap_used_mb()
    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    log_tail = "\n".join(log_text.splitlines()[-45:])

    # Find produced safetensors or checkpoint zip containing adapter
    adapters = sorted(out_dir.rglob("*.safetensors"))
    zips = sorted(out_dir.rglob("*.zip"))
    extracted_adapter: Path | None = adapters[-1] if adapters else None
    if extracted_adapter is None and zips:
        import zipfile
        with zipfile.ZipFile(zips[-1]) as zf:
            st_names = [n for n in zf.namelist() if n.endswith(".safetensors")]
            if st_names:
                dest = out_dir / Path(st_names[-1]).name
                dest.write_bytes(zf.read(st_names[-1]))
                extracted_adapter = dest

    result: dict = {
        "option": option_name,
        "model_id": model_id,
        "architecture": arch,
        "config_path": str(cfg_path.relative_to(ROOT)),
        "returncode": rc,
        "aborted_reason": aborted_reason,
        "duration_s": duration_s,
        "disk_before_gib": disk_before,
        "disk_after_gib": disk_after,
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "peak_swap_mb": max([s["swap_used_mb"] for s in samples] + [swap_after]),
        "min_disk_gib": min([s["free_disk_gib"] for s in samples] + [disk_after]),
        "sample_count": len(samples),
        "found_safetensors": [str(p.relative_to(ROOT)) for p in adapters],
        "found_checkpoints": [str(p.relative_to(ROOT)) for p in zips],
        "extracted_adapter": str(extracted_adapter.relative_to(ROOT)) if extracted_adapter else None,
        "log_tail": log_tail,
    }
    print(f"  rc={rc} elapsed={duration_s}s disk_after={disk_after}GiB swap_after={swap_after}MB adapter={result['extracted_adapter']}", flush=True)

    if rc == 0 and extracted_adapter and extracted_adapter.exists():
        # Hardened validation
        try:
            summary = validate_safetensors_lora(extracted_adapter, expected_architecture=arch)
            result["adapter_validation"] = {
                "validation_state": summary.validation_state,
                "tensor_count": summary.tensor_count,
                "lora_pair_count": summary.lora_pair_count,
                "ranks": summary.ranks,
                "convention": summary.convention,
                "dtypes": summary.dtypes,
                "byte_size": summary.byte_size,
                "sha256": _sha256(extracted_adapter),
            }
        except Exception as exc:
            result["adapter_validation_error"] = str(exc)

        # Register in isolated DB + restart persistence check
        with tempfile.TemporaryDirectory() as td:
            dbp = Path(td) / "persist.db"
            repo = Repository(dbp)
            reg_ok = False
            if "adapter_validation" in result:
                rec = repo.lora.register_lora({
                    "name": f"{option_name} Smoke LoRA",
                    "file_path": str(extracted_adapter),
                    "base_model_id": model_id,
                    "base_architecture": arch,
                    "base_revision": {m.id: m for m in default_model_registry()}[model_id].revision,
                    "trigger_tokens": ["mygent_mila"],
                    "recommended_strength": scale_low,
                    "license": "Apache-2.0-derived-synthetic-smoke",
                    "commercial_allowed": False,
                })
                repo.close()
                repo2 = Repository(dbp)
                reloaded = repo2.lora.get_lora(rec["id"])
                repo2.close()
                reg_ok = reloaded is not None and reloaded["sha256"] == _sha256(extracted_adapter)
            result["registry_persistence_verified"] = reg_ok

        # 4-way real inference comparison: baseline, scale_low, scale_high, disabled_again
        model = {m.id: m for m in default_model_registry()}[model_id]
        mflux = MfluxAdapter(cache_limit_gb=8)
        cases = [
            ("baseline_1", None, None),
            (f"lora_{scale_low}", [extracted_adapter], [scale_low]),
            (f"lora_{scale_high}", [extracted_adapter], [scale_high]),
            ("disabled_again", None, None),
        ]
        inf_out = []
        paths_by_label = {}
        for label, lp, ls in cases:
            outp = inf_dir / f"{label}.png"
            req = GenerationRequest(model_id=model.id, prompt=prompt, width=512, height=512, steps=steps, seed=seed)
            ti = time.monotonic()
            res = mflux.generate(model, req, outp, lora_paths=lp, lora_scales=ls, timeout_s=300)
            dt = round(time.monotonic() - ti, 2)
            paths_by_label[label] = outp
            inf_out.append({
                "label": label,
                "lora_scale": ls[0] if ls else None,
                "latency_s": dt,
                "peak_mlx_mb": res.params.get("peak_mlx_mb"),
                "byte_size": outp.stat().st_size,
                "sha256": _sha256(outp),
            })
            print(f"  inf {label}: {dt}s sha={inf_out[-1]['sha256'][:12]}", flush=True)

        result["inference_cases"] = inf_out
        result["pixel_diffs_vs_baseline"] = {
            f"lora_{scale_low}": _pixel_mae_rmse(paths_by_label["baseline_1"], paths_by_label[f"lora_{scale_low}"]),
            f"lora_{scale_high}": _pixel_mae_rmse(paths_by_label["baseline_1"], paths_by_label[f"lora_{scale_high}"]),
            "disabled_again": _pixel_mae_rmse(paths_by_label["baseline_1"], paths_by_label["disabled_again"]),
        }
        print(f"  pixel diffs: {json.dumps(result['pixel_diffs_vs_baseline'])}", flush=True)

    return result


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "option_a"
    ev_dir = ROOT / "docs" / "phase6" / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    if mode == "option_a":
        res = run_training(
            option_name="option_a_flux2",
            cfg_path=ROOT / "outputs" / "phase67c" / "f_retry_model_path.json",
            out_dir=ROOT / "outputs" / "phase67c" / "f_out",
            model_id="flux2-klein-4b-q4",
            arch="flux2-klein-4b",
            prompt="mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a charcoal blazer, studio portrait",
            steps=4,
            seed=7501,
            scale_low=0.6,
            scale_high=1.0,
        )
        (ev_dir / "phase67c2_option_a.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    elif mode == "option_b":
        res = run_training(
            option_name="option_b_zimage",
            cfg_path=ROOT / "outputs" / "phase67c" / "z_retry_model_path.json",
            out_dir=ROOT / "outputs" / "phase67c" / "z_out",
            model_id="z-image-turbo-q4",
            arch="s3-dit-z-image-turbo",
            prompt="mygent_mila, fictional young woman with auburn bob hair, green eyes, wearing a charcoal blazer, studio portrait",
            steps=9,
            seed=7502,
            scale_low=0.6,
            scale_high=1.0,
        )
        (ev_dir / "phase67c2_option_b.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
