"""Phase 6.7E M5–M6 & M17: Bounded 18-image Reference-First Character Consistency Benchmark.

- 8 scenarios × (single_ref vs multi_ref_2) = 16 images
- 2 Hybrid Mode shots (LoRA16 @ 0.6 + ref_01) = 2 images
- Total new images: 18 (EXACT cap; zero training; zero downloads; HF_HUB_OFFLINE=1).
- Structured qualitative Qwen2.5-VL review on clothing flexibility & identity consistency.
- Writes local owner review HTML pack: outputs/phase67e/owner-review/index.html
- Writes sanitized JSON evidence: docs/phase6/evidence/phase67e_benchmark.json
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from studio.adapters.mflux import MfluxAdapter
from studio.adapters.routing import resolve_cached_snapshot
from studio.domain.character_production import (
    CharacterGenerationMode,
    CharacterProductionProfile,
    SceneInstructions,
    compose_character_prompt,
)
from studio.domain.models import GenerationRequest
from studio.storage.repository import default_model_registry

BASE = ROOT / "outputs" / "phase67e"
IMG_DIR = BASE / "benchmark"
REV_DIR = BASE / "owner-review"
EV_PATH = ROOT / "docs" / "phase6" / "evidence" / "phase67e_benchmark.json"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def _swap_mb() -> float:
    out = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True)
    m = re.search(r"used\s*=\s*([0-9.]+)M", out)
    return float(m.group(1)) if m else -1.0


SCENARIOS = [
    ("s1_studio_shirt", 9101, SceneInstructions(
        scene="neutral warm gray studio backdrop",
        clothing="a crisp crimson silk button-up shirt (NOT a navy sweater)",
        expression="calm confident gaze",
        camera_framing="medium close-up portrait",
        lighting="soft key studio lighting",
    )),
    ("s2_outdoor_jacket", 9102, SceneInstructions(
        scene="tree-lined city park path in spring",
        clothing="an olive green utility jacket over a white tee (NOT a navy sweater)",
        expression="relaxed slight smile",
        camera_framing="medium portrait",
        lighting="natural overcast daylight",
    )),
    ("s3_office_formal", 9103, SceneInstructions(
        scene="modern glass corporate office interior",
        clothing="a tailored charcoal wool blazer and white shirt (NOT a navy sweater)",
        expression="professional subtle smile",
        camera_framing="three-quarter medium shot",
        lighting="cool daylight window light",
    )),
    ("s4_casual_summer", 9104, SceneInstructions(
        scene="sunlit Mediterranean stone terrace with plants",
        clothing="a bright yellow linen sundress (NOT a navy sweater)",
        expression="warm joyful smile",
        camera_framing="medium portrait",
        lighting="golden hour sunlight",
    )),
    ("s5_full_body", 9105, SceneInstructions(
        scene="minimalist urban concrete plaza",
        clothing="a long beige trench coat, black trousers, and ankle boots",
        pose="standing relaxed with one hand in pocket",
        camera_framing="full-body fashion photograph",
        lighting="soft afternoon sunlight",
    )),
    ("s6_side_profile", 9106, SceneInstructions(
        scene="dark minimalist architectural wall",
        clothing="a burgundy ribbed turtleneck sweater",
        camera_angle="strict side-profile portrait",
        camera_framing="head and shoulders",
        lighting="warm rim lighting",
    )),
    ("s7_expr_lighting", 9107, SceneInstructions(
        scene="rain-slicked city street at dusk with bokeh lights",
        clothing="a black leather biker jacket",
        expression="laughing candidly looking slightly off-camera",
        camera_framing="close-up portrait",
        lighting="colorful cyan and magenta dusk ambient lighting",
    )),
    ("s8_product_mug", 9108, SceneInstructions(
        scene="sunlit Scandinavian kitchen counter with plants",
        clothing="a cream ribbed cardigan (NOT a navy sweater)",
        product_interaction="holding a matte terracotta ceramic coffee mug",
        expression="warm inviting smile",
        camera_framing="editorial lifestyle medium portrait",
        lighting="bright morning window light",
    )),
]


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    EV_PATH.parent.mkdir(parents=True, exist_ok=True)

    models = {m.id: m for m in default_model_registry()}
    f_model = models["flux2-klein-4b-q4"]
    vlm_model = models["qwen2.5-vl-7b-4bit"]
    mflux = MfluxAdapter(cache_limit_gb=8)

    ref1 = ROOT / "outputs" / "phase67b" / "refs" / "ref_01.png"
    ref2 = ROOT / "outputs" / "phase67d" / "dataset_raw" / "mila_t06.png"  # full-body denim jacket to reduce navy sweater overfitting!
    lora16 = ROOT / "outputs" / "phase67c" / "f_out_20261225_130303" / "0000016_adapter.safetensors"

    ref_profile = CharacterProductionProfile(
        character_id="mila-synthetic",
        character_version=1,
        default_mode=CharacterGenerationMode.REFERENCE,
        stable_identity="young adult woman with shoulder-length auburn bob hair, green eyes, natural light skin",
        ordered_reference_ids=["ref_01", "mila_t06"],
    )
    hybrid_profile = ref_profile.model_copy(update={"default_mode": CharacterGenerationMode.HYBRID, "trigger_token": "mygent_mila", "lora_id": "lora16", "lora_strength": 0.6})

    swap_before = _swap_mb()
    disk_before = round(shutil.disk_usage(ROOT).free / (1024 ** 3), 2)
    results: list[dict] = []

    print(f"=== Running bounded 18-image Phase 6.7E benchmark (disk={disk_before}GiB swap={swap_before}MB) ===", flush=True)
    for sid, seed, scene in SCENARIOS:
        prompt = compose_character_prompt(ref_profile, scene)
        for mode_label, refs in [("single_ref", [ref1]), ("multi_ref_2", [ref1, ref2])]:
            outp = IMG_DIR / f"{sid}_{mode_label}.png"
            req = GenerationRequest(model_id=f_model.id, prompt=prompt, width=512, height=512, steps=4, seed=seed)
            t0 = time.monotonic()
            res = mflux.generate(f_model, req, outp, reference_image_paths=refs, timeout_s=300)
            dt = round(time.monotonic() - t0, 2)
            results.append({
                "scenario": sid, "mode": mode_label, "seed": seed, "prompt": prompt,
                "ref_count": len(refs), "lora_scale": None, "latency_s": dt,
                "file": outp.name, "byte_size": outp.stat().st_size, "sha256": _sha256(outp),
            })
            print(f"  {sid} {mode_label}: {dt}s", flush=True)

    # 2 Hybrid Mode shots (scenarios 1 & 8 -> total = 18 images exact cap!)
    for sid, seed, scene in (SCENARIOS[0], SCENARIOS[7]):
        prompt = compose_character_prompt(hybrid_profile, scene)
        outp = IMG_DIR / f"{sid}_hybrid_s06.png"
        req = GenerationRequest(model_id=f_model.id, prompt=prompt, width=512, height=512, steps=4, seed=seed)
        t0 = time.monotonic()
        mflux.generate(f_model, req, outp, reference_image_paths=[ref1], lora_paths=[lora16], lora_scales=[0.6], timeout_s=300)
        dt = round(time.monotonic() - t0, 2)
        results.append({
            "scenario": sid, "mode": "hybrid_s06", "seed": seed, "prompt": prompt,
            "ref_count": 1, "lora_scale": 0.6, "latency_s": dt,
            "file": outp.name, "byte_size": outp.stat().st_size, "sha256": _sha256(outp),
        })
        print(f"  {sid} hybrid_s06: {dt}s", flush=True)

    # Qualitative Qwen2.5-VL clothing-flexibility check on 4 key outputs (s1 & s8)
    print("=== Qwen2.5-VL qualitative clothing/identity check ===", flush=True)
    snap = resolve_cached_snapshot(vlm_model.repo, vlm_model.revision)
    vlm_exe = shutil.which("mlx_vlm.generate") or str(Path.home() / ".local" / "bin" / "mlx_vlm.generate")
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    vlm_reviews = {}
    for target in ("s1_studio_shirt_single_ref.png", "s1_studio_shirt_multi_ref_2.png", "s8_product_mug_single_ref.png", "s8_product_mug_multi_ref_2.png"):
        p = IMG_DIR / target
        proc = subprocess.run(
            [vlm_exe, "--model", str(snap), "--max-tokens", "90", "--temp", "0.1", "--image", str(p),
             "--prompt", "State ONLY: (1) visible hair color/style, (2) exact clothing color and garment type, (3) visible setting/object. One short line."],
            shell=False, env=env, capture_output=True, text=True, timeout=180,
        )
        txt = (proc.stdout or "").strip()
        if "==========\n" in txt:
            txt = txt.split("==========\n")[1].strip()
        vlm_reviews[target] = " ".join(txt.splitlines()).strip()
        print(f"  VL {target}: {vlm_reviews[target][:120]}", flush=True)

    swap_after = _swap_mb()
    disk_after = round(shutil.disk_usage(ROOT).free / (1024 ** 3), 2)

    ev = {
        "phase": "6.7E",
        "total_new_images": len(results),
        "max_authorized_images": 18,
        "disk_before_gib": disk_before,
        "disk_after_gib": disk_after,
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "references_used": ["ref_01.png (navy sweater portrait anchor)", "mila_t06.png (denim jacket full-body)"],
        "results": results,
        "qwen25_vl_clothing_checks": vlm_reviews,
        "owner_visual_acceptance": "OWNER_REVIEW_REQUIRED",
    }
    EV_PATH.write_text(json.dumps(ev, indent=2), encoding="utf-8")

    # Build local HTML owner review pack
    cards = []
    for r in results:
        cards.append(
            f"<div style='width:210px;background:#18181f;padding:8px;border-radius:8px;border:1px solid #2e2e3d'>"
            f"<img src='../benchmark/{r['file']}' style='width:100%;border-radius:4px'/>"
            f"<div style='font:11px monospace;color:#a78bfa;margin-top:4px'>{r['scenario']} · {r['mode']}</div>"
            f"<div style='font:10px sans-serif;color:#bbb'>{r['latency_s']}s · refs={r['ref_count']} · lora={r['lora_scale']}</div></div>"
        )
    html = (
        "<!doctype html><html><body style='background:#0d0d12;color:#eee;font-family:system-ui;padding:24px'>"
        "<h1>Mila — Phase 6.7E Reference-First Benchmark (18 Images)</h1>"
        "<p style='color:#f59e0b'>Status: OWNER_REVIEW_REQUIRED. Reference Mode is default; LoRA training deferred by owner.</p>"
        "<div style='display:flex;flex-wrap:wrap;gap:12px'>" + "".join(cards) + "</div></body></html>"
    )
    (REV_DIR / "index.html").write_text(html, encoding="utf-8")
    print(f"=== Wrote {EV_PATH} & {REV_DIR / 'index.html'} (images={len(results)}/18) ===", flush=True)


if __name__ == "__main__":
    main()
