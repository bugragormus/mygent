"""Phase 6.7D M2–M4: Controlled synthetic character dataset preparation for 'Mila'.

- Reuses ref_01.png as the primary identity anchor (no progressive drift!).
- Generates 12 new diverse synthetic images (well under max 30 candidate budget) using FLUX.2 Klein 4B Q4 offline.
- Builds clean non-overlapping splits: 12 train / 2 validation / 2 held_out_eval.
- Runs real Qwen2.5-VL captioning on train split images (preserving raw captions + trigger token 'mygent_mila').
- Snapshots immutable dataset version in SQLite v9.
- Writes local HTML contact sheet (outputs/phase67d/owner-review/) and sanitized JSON evidence.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from studio.adapters.mflux import MfluxAdapter
from studio.adapters.routing import resolve_cached_snapshot
from studio.domain.models import GenerationRequest
from studio.storage.repository import Repository, default_model_registry

BASE = ROOT / "outputs" / "phase67d"
RAW_DIR = BASE / "dataset_raw"
TRAIN_DIR = BASE / "train_set"
VAL_DIR = BASE / "val_set"
HOLD_DIR = BASE / "held_out_set"
REVIEW_DIR = BASE / "owner-review"
EV_PATH = ROOT / "docs" / "phase6" / "evidence" / "phase67d_dataset.json"

TRIGGER = "mygent_mila"

NEW_SPECS = [
    # (filename, split, seed, prompt)
    ("mila_t05.png", "train", 8105, "same woman from reference, side profile portrait, auburn bob hair, green eyes, wearing a charcoal turtleneck, warm studio rim lighting, clean dark gray background, photorealistic"),
    ("mila_t06.png", "train", 8106, "same woman from reference, full body standing shot, wearing a denim jacket, white tee, black trousers, sneakers, urban park pathway, overcast natural daylight, photorealistic"),
    ("mila_t07.png", "train", 8107, "same woman from reference, wearing a tailored burgundy blazer and white shirt, modern glass office background, confident subtle smile, medium shot, photorealistic"),
    ("mila_t08.png", "train", 8108, "same woman from reference, casual olive green knit cardigan, sitting at a wooden cafe table with a ceramic cup, warm window light, candid three-quarter shot, photorealistic"),
    ("mila_t09.png", "train", 8109, "same woman from reference, wearing a cream summer dress, golden hour seaside boardwalk, wind gently moving auburn bob hair, smiling, medium portrait, photorealistic"),
    ("mila_t10.png", "train", 8110, "same woman from reference, wearing a sleek black evening dress, minimalist gallery interior, soft architectural lighting, poised neutral expression, three-quarter portrait, photorealistic"),
    ("mila_t11.png", "train", 8111, "same woman from reference, close-up smiling portrait, wearing a light gray hoodie, cozy bright living room bokeh background, soft diffused daylight, photorealistic"),
    ("mila_t12.png", "train", 8112, "same woman from reference, wearing a camel wool coat and scarf, autumn city street with blurred trees, looking slightly off-camera, medium shot, photorealistic"),
    ("mila_v01.png", "validation", 8201, "same woman from reference, wearing a mustard yellow sweater, bright library bookshelves background, neutral expression, three-quarter portrait, photorealistic"),
    ("mila_v02.png", "validation", 8202, "same woman from reference, wearing a crisp white button-down shirt, rooftop terrace at dusk, gentle smile, medium portrait, photorealistic"),
    ("mila_h01.png", "held_out_eval", 8301, "same woman from reference, wearing an emerald green linen shirt, sunlit botanical greenhouse, holding a small ceramic coffee mug, editorial medium shot, photorealistic"),
    ("mila_h02.png", "held_out_eval", 8302, "same woman from reference, wearing a navy tailored jumpsuit, minimalist concrete courtyard, afternoon shadows, full body standing pose, photorealistic"),
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def main() -> None:
    for d in (RAW_DIR, TRAIN_DIR, VAL_DIR, HOLD_DIR, REVIEW_DIR, EV_PATH.parent):
        d.mkdir(parents=True, exist_ok=True)

    models = {m.id: m for m in default_model_registry()}
    f_model = models["flux2-klein-4b-q4"]
    vlm_model = models["qwen2.5-vl-7b-4bit"]
    adapter = MfluxAdapter(cache_limit_gb=8)
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"

    anchor = ROOT / "outputs" / "phase67b" / "refs" / "ref_01.png"
    assert anchor.exists(), "Primary anchor ref_01.png missing"

    # 1. Reuse ref_01..ref_04 into dataset_raw & train_set
    all_items: list[dict] = []
    for idx in range(1, 5):
        src = ROOT / "outputs" / "phase67b" / "refs" / f"ref_0{idx}.png"
        dst = RAW_DIR / f"mila_t0{idx}.png"
        shutil.copy2(src, dst)
        shutil.copy2(src, TRAIN_DIR / dst.name)
        all_items.append({"file": dst.name, "split": "train", "seed": 7100 + idx, "reused": True, "path": dst, "sha256": _sha256(dst)})

    # 2. Generate 12 new diverse synthetic shots anchored to ref_01.png
    print("=== Generating 12 diverse anchor-conditioned Mila images (FLUX.2 Klein 4B Q4) ===", flush=True)
    for fname, split, seed, prompt in NEW_SPECS:
        out_raw = RAW_DIR / fname
        req = GenerationRequest(model_id=f_model.id, prompt=prompt, width=512, height=512, steps=4, seed=seed)
        t0 = time.monotonic()
        res = adapter.generate(f_model, req, out_raw, reference_image_paths=[anchor], timeout_s=300)
        dt = round(time.monotonic() - t0, 2)
        target_dir = TRAIN_DIR if split == "train" else (VAL_DIR if split == "validation" else HOLD_DIR)
        shutil.copy2(out_raw, target_dir / fname)
        all_items.append({
            "file": fname, "split": split, "seed": seed, "prompt": prompt,
            "reused": False, "latency_s": dt, "peak_mlx_mb": res.params.get("peak_mlx_mb"),
            "path": out_raw, "sha256": _sha256(out_raw),
        })
        print(f"  {fname} ({split}): {dt}s sha={all_items[-1]['sha256'][:10]}", flush=True)

    # 3. Caption train split with Qwen2.5-VL + persist immutable dataset snapshot
    print("=== Captioning 12 train images with Qwen2.5-VL (offline) ===", flush=True)
    snap = resolve_cached_snapshot(vlm_model.repo, vlm_model.revision)
    assert snap is not None
    vlm_exe = shutil.which("mlx_vlm.generate") or str(Path.home() / ".local" / "bin" / "mlx_vlm.generate")
    db_path = BASE / "phase67d.db"
    repo = Repository(db_path)
    char = repo.create_character(
        __import__("studio.domain.models", fromlist=["Character"]).Character(
            name="Mila (Synthetic Fictional)",
            is_synthetic=True,
            consent_note="Fully synthetic fictional adult character generated locally for Phase 6.7D verification.",
            appearance="Young adult woman, shoulder-length auburn bob hair, green eyes, natural light skin tone.",
            style="Photorealistic editorial and casual lifestyle photography.",
        )
    )
    ds = repo.lora.create_dataset({
        "name": "Mila Production Character Dataset v1",
        "description": "12 train / 2 val / 2 held-out synthetic images anchored to ref_01.png",
        "character_id": char.id,
        "trigger_token": TRIGGER,
        "rights_confirmed": True,
        "rights_note": "Synthetic local generation via Apache-2.0 models (z-image-turbo-q4 & flux2-klein-4b-q4)",
        "commercial_allowed": True,
    })

    for it in all_items:
        raw_cap = ""
        final_cap = ""
        cap_s = 0.0
        if it["split"] == "train":
            t0 = time.monotonic()
            proc = subprocess.run(
                [vlm_exe, "--model", str(snap), "--max-tokens", "90", "--temp", "0.2",
                 "--image", str(it["path"]),
                 "--prompt", "Concisely describe the outfit, pose, expression, lighting, framing, and background in one sentence. Do not speculate about identity."],
                shell=False, env=env, capture_output=True, text=True, timeout=180,
            )
            cap_s = round(time.monotonic() - t0, 2)
            txt = (proc.stdout or "").strip()
            if "==========\n" in txt:
                txt = txt.split("==========\n")[1].strip()
            raw_cap = " ".join(txt.splitlines()).strip()
            final_cap = f"{TRIGGER}, {raw_cap}"
            (TRAIN_DIR / Path(it["file"]).with_suffix(".txt").name).write_text(final_cap, encoding="utf-8")
            print(f"  caption {it['file']}: {cap_s}s", flush=True)
        it["raw_caption"] = raw_cap
        it["caption"] = final_cap
        it["caption_s"] = cap_s
        repo.lora.add_dataset_item(ds["id"], {
            "image_path": str(it["path"]),
            "split": it["split"],
            "caption": final_cap,
        })

    snap_rec = repo.lora.snapshot_dataset_version(ds["id"])
    repo.close()

    # 4. Write local HTML contact sheet
    cards = []
    for it in all_items:
        rel = f"../dataset_raw/{it['file']}"
        cards.append(
            f"<div style='width:240px;background:#18181f;padding:8px;border-radius:8px;border:1px solid #2e2e3d'>"
            f"<img src='{rel}' style='width:100%;border-radius:4px'/>"
            f"<div style='font:11px monospace;color:#a78bfa;margin-top:4px'>{it['file']} · {it['split']}</div>"
            f"<div style='font:11px sans-serif;color:#ccc;margin-top:2px'>{(it['caption'] or '(eval only)')[:120]}</div>"
            f"</div>"
        )
    html = (
        "<!doctype html><html><body style='background:#0d0d12;color:#eee;font-family:system-ui;padding:20px'>"
        "<h2>Mila — Phase 6.7D Synthetic Dataset Contact Sheet (12 train / 2 val / 2 held-out)</h2>"
        "<div style='display:flex;flex-wrap:wrap;gap:12px'>" + "".join(cards) + "</div></body></html>"
    )
    (REVIEW_DIR / "dataset_contact_sheet.html").write_text(html, encoding="utf-8")

    # 5. Save sanitized JSON evidence
    ev = {
        "phase": "6.7D",
        "character_id": char.id,
        "dataset_id": ds["id"],
        "immutable_snapshot_version": snap_rec["version"],
        "trigger_token": TRIGGER,
        "splits": {
            "train": sum(1 for x in all_items if x["split"] == "train"),
            "validation": sum(1 for x in all_items if x["split"] == "validation"),
            "held_out_eval": sum(1 for x in all_items if x["split"] == "held_out_eval"),
        },
        "newly_generated_count": sum(1 for x in all_items if not x["reused"]),
        "candidate_budget_max": 30,
        "items": [
            {k: v for k, v in it.items() if k != "path"}
            for it in all_items
        ],
    }
    EV_PATH.write_text(json.dumps(ev, indent=2), encoding="utf-8")
    print(f"=== Dataset ready: snapshot v{snap_rec['version']} · {EV_PATH} ===", flush=True)


if __name__ == "__main__":
    main()
