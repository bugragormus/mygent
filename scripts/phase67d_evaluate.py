"""Phase 6.7D M8–M11, M21: Checkpoint evaluation, strength calibration, held-out comparison, and owner review pack.

Uses ONLY locally installed models (HF_HUB_OFFLINE=1).
Computes decoded RGB pixel MAE/RMSE differences (pure stdlib PNG decoder).
Never claims biometric identity percentages or owner approval.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from studio.adapters.mflux import MfluxAdapter
from studio.domain.models import GenerationRequest
from studio.storage.repository import default_model_registry
from phase67c2_run import _pixel_mae_rmse, _sha256

BASE = ROOT / "outputs" / "phase67d"
EVAL_DIR = BASE / "eval"
REVIEW_DIR = BASE / "owner-review"
TRAIN_EV = ROOT / "docs" / "phase6" / "evidence" / "phase67d_training.json"
OUT_EV = ROOT / "docs" / "phase6" / "evidence" / "phase67d_evaluation.json"


def main() -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    tev = json.loads(TRAIN_EV.read_text(encoding="utf-8"))
    run_dir = ROOT / tev["run_dir"] if tev.get("run_dir") else None
    assert run_dir and run_dir.exists(), "No training run_dir found"

    ckpts = [c for c in tev.get("checkpoints", []) if c.get("adapter_file") and c.get("validation_state") == "architecture_validated"]
    assert ckpts, "No validated checkpoint adapter found"

    model = {m.id: m for m in default_model_registry()}["flux2-klein-4b-q4"]
    mflux = MfluxAdapter(cache_limit_gb=8)
    anchor = BASE / "dataset_raw" / "mila_t01.png"

    def gen(name: str, prompt: str, seed: int, lp: list[Path] | None = None, ls: list[float] | None = None, refs: list[Path] | None = None) -> dict:
        outp = EVAL_DIR / f"{name}.png"
        req = GenerationRequest(model_id=model.id, prompt=prompt, width=512, height=512, steps=4, seed=seed)
        t0 = time.monotonic()
        res = mflux.generate(model, req, outp, reference_image_paths=refs, lora_paths=lp, lora_scales=ls, timeout_s=300)
        dt = round(time.monotonic() - t0, 2)
        print(f"  gen {name}: {dt}s sha={_sha256(outp)[:10]}", flush=True)
        return {
            "name": name,
            "file": outp.name,
            "seed": seed,
            "lora_scale": ls[0] if ls else None,
            "ref_count": len(refs or []),
            "latency_s": dt,
            "peak_mlx_mb": res.params.get("peak_mlx_mb"),
            "byte_size": outp.stat().st_size,
            "sha256": _sha256(outp),
            "_path": outp,
        }

    # 1. Checkpoint progression @ scale 0.6
    print("=== M8: Checkpoint progression (scale=0.6) ===", flush=True)
    val_prompt = "mygent_mila, wearing a sage green knit sweater, sunlit Scandinavian apartment, medium portrait, photorealistic"
    base_val = gen("val_baseline", val_prompt, 8501)
    ckpt_evals = []
    for c in ckpts:
        ap = run_dir / c["adapter_file"]
        step_num = c.get("completed_steps", 0)
        r = gen(f"val_ckpt_{step_num:03d}_s06", val_prompt, 8501, lp=[ap], ls=[0.6])
        r["step"] = step_num
        r["diff_vs_baseline"] = _pixel_mae_rmse(base_val["_path"], r["_path"])
        ckpt_evals.append(r)

    # 2. Strength calibration on final valid checkpoint
    best = ckpts[-1]
    best_ap = run_dir / best["adapter_file"]
    print(f"=== M10: Strength calibration on {best['adapter_file']} ===", flush=True)
    cal_evals = []
    for sc in (0.4, 0.6, 0.8, 1.0):
        r = gen(f"cal_s{int(sc*10):02d}", val_prompt, 8501, lp=[best_ap], ls=[sc])
        r["diff_vs_baseline"] = _pixel_mae_rmse(base_val["_path"], r["_path"])
        cal_evals.append(r)
    dis = gen("cal_disabled_again", val_prompt, 8501)
    dis_diff = _pixel_mae_rmse(base_val["_path"], dis["_path"])

    # 3. 4-way held-out lifestyle product campaign comparison (ceramic coffee mug)
    print("=== M11/M17: 4-way ceramic coffee mug campaign comparison ===", flush=True)
    camp_prompt = "mygent_mila, holding a matte ceramic coffee mug in a sunlit modern kitchen, editorial lifestyle portrait, photorealistic"
    c_prompt = gen("camp_prompt_only", camp_prompt, 8601)
    c_ref = gen("camp_single_ref", camp_prompt, 8601, refs=[anchor])
    c_lora = gen("camp_lora_s06", camp_prompt, 8601, lp=[best_ap], ls=[0.6])
    c_both = gen("camp_lora_plus_ref", camp_prompt, 8601, lp=[best_ap], ls=[0.6], refs=[anchor])

    def _clean(d: dict) -> dict:
        return {k: v for k, v in d.items() if k != "_path"}

    ev = {
        "phase": "6.7D",
        "selected_adapter_file": best["adapter_file"],
        "selected_adapter_step": best.get("completed_steps"),
        "validation_prompt": val_prompt,
        "campaign_prompt": camp_prompt,
        "checkpoint_evaluations": [_clean(x) for x in ckpt_evals],
        "strength_calibration": [_clean(x) for x in cal_evals],
        "disabled_again_vs_baseline": dis_diff,
        "campaign_comparison": {
            "prompt_only": _clean(c_prompt),
            "single_ref": _clean(c_ref),
            "lora_0.6": _clean(c_lora),
            "lora_plus_ref_0.6": _clean(c_both),
        },
        "owner_visual_acceptance": "OWNER_REVIEW_REQUIRED",
    }
    OUT_EV.write_text(json.dumps(ev, indent=2), encoding="utf-8")

    # 4. Write local HTML owner review index
    def card(label: str, path: Path, sub: str = "") -> str:
        rel = f"../eval/{path.name}" if "eval" in str(path) else f"../dataset_raw/{path.name}"
        return (
            f"<div style='width:220px;background:#18181f;padding:8px;border-radius:8px;border:1px solid #2e2e3d'>"
            f"<img src='{rel}' style='width:100%;border-radius:4px'/>"
            f"<div style='font:11px monospace;color:#a78bfa;margin-top:4px'>{label}</div>"
            f"<div style='font:11px sans-serif;color:#bbb'>{sub}</div></div>"
        )

    sec1 = "".join([card("Anchor ref_01", anchor, "primary identity")] + [card("Baseline (no LoRA)", base_val["_path"])] + [
        card(f"ckpt step {x['step']} (0.6)", x["_path"], f"MAE {x['diff_vs_baseline']['mae_rgb_0_255']}") for x in ckpt_evals
    ])
    sec2 = "".join([
        card(f"scale {x['lora_scale']}", x["_path"], f"MAE {x['diff_vs_baseline']['mae_rgb_0_255']} ({x['diff_vs_baseline']['changed_pixel_pct']}%)") for x in cal_evals
    ] + [card("disabled_again", dis["_path"], f"MAE {dis_diff['mae_rgb_0_255']}")])
    sec3 = "".join([
        card("Prompt Only", c_prompt["_path"]),
        card("Single Ref", c_ref["_path"]),
        card("LoRA (0.6)", c_lora["_path"]),
        card("LoRA + Ref (0.6)", c_both["_path"]),
    ])
    html = (
        "<!doctype html><html><body style='background:#0d0d12;color:#eee;font-family:system-ui;padding:24px'>"
        "<h1>Mila — Phase 6.7D Owner Visual Review Pack</h1>"
        "<p style='color:#f59e0b'>Status: OWNER_REVIEW_REQUIRED (do not treat pixel MAE as identity score)</p>"
        "<h2>1. Checkpoint Progression (scale=0.6)</h2><div style='display:flex;flex-wrap:wrap;gap:12px'>" + sec1 + "</div>"
        "<h2>2. Adapter Strength Calibration</h2><div style='display:flex;flex-wrap:wrap;gap:12px'>" + sec2 + "</div>"
        "<h2>3. Ceramic Coffee Mug Campaign (4-Way Comparison)</h2><div style='display:flex;flex-wrap:wrap;gap:12px'>" + sec3 + "</div>"
        "<p style='margin-top:20px'><a href='dataset_contact_sheet.html' style='color:#a78bfa'>Open Dataset Contact Sheet (12 train / 2 val / 2 held-out)</a></p>"
        "</body></html>"
    )
    (REVIEW_DIR / "index.html").write_text(html, encoding="utf-8")
    print(f"=== Wrote {OUT_EV} & {REVIEW_DIR / 'index.html'} ===", flush=True)


if __name__ == "__main__":
    main()
