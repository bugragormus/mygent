#!/usr/bin/env python3
"""Phase 6.5A (M0): Short real hardware verification for PhotoAgent, SeedVR2 3B, and retry loop."""

from __future__ import annotations

import json
import re
import struct
import subprocess
import tempfile
import time
import zlib
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.photoagent import PhotoAgentAdapter, parse_photoagent_rating
from studio.adapters.seedvr2 import SeedVR2Adapter, read_png_dimensions
from studio.api.app import create_app
from studio.config import Settings

TOKEN = "p65a-m0-token"
H = {"Authorization": f"Bearer {TOKEN}"}


def write_synth_png(path: Path, w: int, h: int, pattern: str) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            if pattern == "blank_gray":
                r = g = b = 128
            elif pattern == "noise_bars":
                v = 40 if ((x // 32) % 2 == 0) else 220
                r, g, b = v, (v + 40) % 256, (255 - v)
            elif pattern == "dark_underexposed":
                r, g, b = int(10 + 18 * x / w), int(8 + 14 * y / h), 12
            elif pattern == "warm_gradient":
                r, g, b = int(190 + 55 * x / w), int(160 + 60 * y / h), 140
            elif pattern == "overexposed_flat":
                r, g, b = 248, 246, 242
            else:  # cool_blocks
                r, g, b = 90 if x < w // 2 else 180, 120 if y < h // 2 else 200, 175
            raw.extend((r, g, b))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 1)) + chunk(b"IEND", b"")
    )


def swap_used_mb() -> float | None:
    p = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=False)
    m = re.search(r"used\s*=\s*([0-9.]+)M", p.stdout)
    return float(m.group(1)) if m else None


def wait_job(client: TestClient, job_id: str, timeout_s: float = 240.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        d = client.get(f"/jobs/{job_id}", headers=H).json()
        if d["status"] in {"succeeded", "failed", "cancelled"}:
            return d
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} timed out")


def main() -> int:
    out_path = Path("docs/phase6/evidence/phase65a_m0_verification.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report: dict = {"swap_start_mb": swap_used_mb(), "photoagent_12": [], "seedvr2_matrix": [], "regeneration_loop": {}}

    prompts = [
        ("product_mug", "Minimalist cream ceramic mug on oak table, morning window light"),
        ("portrait_editorial", "Fictional woman in linen shirt, soft natural daylight portrait, clean studio backdrop"),
        ("landscape_coast", "Calm Nordic rocky coastline at golden hour, soft sea mist, editorial film grain"),
        ("text_signage", "Vintage cafe storefront wooden sign reading MORNING COFFEE, daylight"),
        ("texture_linen", "Macro close-up of woven beige artisan linen fabric texture, raking side light"),
        ("indoor_kitchen", "Minimalist sunlit kitchen counter with stoneware bowl and fresh lemons"),
    ]

    with tempfile.TemporaryDirectory(prefix="studio_p65a_m0_") as tmp:
        root = Path(tmp)
        cfg = Settings(
            data_dir=root / "data",
            cache_dir=root / "cache",
            session_token=TOKEN,
            worker_mode="mflux",
            agent_mode="mlx",
            min_free_disk_gb=2.0,
        )
        app = create_app(cfg)
        pa = PhotoAgentAdapter()
        sr = SeedVR2Adapter()

        with TestClient(app) as client:
            # 1) Generate 6 real Z-Image images covering required categories
            gen_assets = {}
            for label, prompt in prompts:
                r = client.post(
                    "/jobs/generate",
                    headers=H,
                    json={"model_id": "z-image-turbo-q4", "prompt": prompt, "width": 512, "height": 512, "steps": 9, "seed": 101},
                )
                assert r.status_code == 202, r.text
                j = wait_job(client, r.json()["job"]["id"])
                assert j["status"] == "succeeded", j
                gen_assets[label] = client.get(f"/assets/{j['asset_id']}", headers=H).json()
                print(f"[GEN] {label} -> {j['asset_id'][:8]}", flush=True)

            # 2) PhotoAgent 12-image evaluation (6 real generated + 6 deliberately degraded synthetic)
            for label, asset in gen_assets.items():
                img_path = cfg.assets_dir / asset["relative_path"]
                ev = pa.evaluate_image(img_path, asset_id=asset["id"])
                report["photoagent_12"].append({"label": label, "kind": "real_zimage", "rating": ev.parsed_rating, "parse_status": ev.parsing_status, "raw": ev.raw_response, "ms": ev.duration_ms})
                print(f"[PA] {label}: {ev.parsed_rating}/5 ({ev.duration_ms}ms)", flush=True)

            # Repeatability check on product_mug
            mug_path = cfg.assets_dir / gen_assets["product_mug"]["relative_path"]
            rep_ev = pa.evaluate_image(mug_path, asset_id=gen_assets["product_mug"]["id"])
            report["photoagent_repeatability"] = {
                "first_rating": report["photoagent_12"][0]["rating"],
                "repeat_rating": rep_ev.parsed_rating,
                "match": report["photoagent_12"][0]["rating"] == rep_ev.parsed_rating,
                "repeat_ms": rep_ev.duration_ms,
            }

            degraded_dir = root / "degraded"
            degraded_dir.mkdir()
            for pat in ["blank_gray", "noise_bars", "dark_underexposed", "warm_gradient", "overexposed_flat", "cool_blocks"]:
                dp = degraded_dir / f"{pat}.png"
                write_synth_png(dp, 512, 512, pat)
                ev = pa.evaluate_image(dp, asset_id=pat)
                report["photoagent_12"].append({"label": pat, "kind": "degraded_synthetic", "rating": ev.parsed_rating, "parse_status": ev.parsing_status, "raw": ev.raw_response, "ms": ev.duration_ms})
                print(f"[PA] {pat}: {ev.parsed_rating}/5 ({ev.duration_ms}ms)", flush=True)

            valid_parses = sum(1 for x in report["photoagent_12"] if x["rating"] is not None)
            report["photoagent_parse_reliability"] = f"{valid_parses}/12"

            # 3) SeedVR2 3B matrix: 512->1024, 768->1536, non-square 512x384->1024x768
            mug_asset = gen_assets["product_mug"]
            for name, in_path, res in [
                ("square_512_to_1024", mug_path, 1024),
                ("portrait_512_to_1024", cfg.assets_dir / gen_assets["portrait_editorial"]["relative_path"], 1024),
                ("text_512_to_1024", cfg.assets_dir / gen_assets["text_signage"]["relative_path"], 1024),
                ("texture_512_to_1024", cfg.assets_dir / gen_assets["texture_linen"]["relative_path"], 1024),
            ]:
                out_png = root / f"{name}.png"
                up = sr.upscale_image(in_path, out_png, resolution=res, quantize=4, low_ram=True)
                ow, oh = read_png_dimensions(out_png)
                report["seedvr2_matrix"].append({"case": name, "input": "512x512", "output": f"{ow}x{oh}", "ms": up.duration_ms, "bytes": out_png.stat().st_size})
                print(f"[SR] {name}: 512x512 -> {ow}x{oh} ({up.duration_ms}ms)", flush=True)

            # Non-square test (512x384 -> target shortest side 768)
            ns_in = degraded_dir / "nonsquare_512x384.png"
            write_synth_png(ns_in, 512, 384, "warm_gradient")
            ns_out = root / "nonsquare_out.png"
            up_ns = sr.upscale_image(ns_in, ns_out, resolution=768, quantize=4, low_ram=True)
            nsw, nsh = read_png_dimensions(ns_out)
            report["seedvr2_matrix"].append({"case": "nonsquare_512x384_to_768", "input": "512x384", "output": f"{nsw}x{nsh}", "ms": up_ns.duration_ms, "bytes": ns_out.stat().st_size})
            print(f"[SR] nonsquare: 512x384 -> {nsw}x{nsh} ({up_ns.duration_ms}ms)", flush=True)

            # 768->1536 via API upscale provenance check
            r768 = client.post(
                "/jobs/generate",
                headers=H,
                json={"model_id": "z-image-turbo-q4", "prompt": "Ceramic vase on pale wood table, window light", "width": 768, "height": 768, "steps": 9, "seed": 202},
            )
            j768 = wait_job(client, r768.json()["job"]["id"])
            up_api = client.post(f"/assets/{j768['asset_id']}/upscale", headers=H, json={"resolution": 1536, "quantize": 4, "low_ram": True})
            assert up_api.status_code == 201, up_api.text
            enh = up_api.json()["asset"]
            report["seedvr2_matrix"].append({
                "case": "api_768_to_1536_provenance",
                "input": "768x768",
                "output": f"{enh['width']}x{enh['height']}",
                "ms": up_api.json()["upscale"]["duration_ms"],
                "parent_ids": enh["parent_ids"],
                "approved_reset": enh["approved"] is False,
                "commercial_inherited": enh["commercial_status"] == "allowed",
            })
            print(f"[SR-API] 768x768 -> {enh['width']}x{enh['height']} approved={enh['approved']}", flush=True)

            # 4) Real failed-quality regeneration loop: gen1 -> Qwen3 revise -> gen2 (distinct asset IDs)
            orig_asset = mug_asset
            rev_prompt = app.state.repo.list_models()  # confirm repo alive
            from studio.adapters.mlx_agents import MlxLmPlanner
            from studio.agents.roles import ShotSpec
            from studio.domain.models import Review, ReviewVerdict

            planner = MlxLmPlanner()
            shot = ShotSpec(index=1, title="Mug", composition="center", lighting="window", prompt=orig_asset["prompt"])
            fake_fail = Review(asset_id=orig_asset["id"], verdict=ReviewVerdict.RETRY, issues=["too flat lighting"], suggested_changes=["add stronger directional morning side light"], reviewer_model="deterministic-fixture")
            revised = planner.revise_prompt(shot, fake_fail, 1)
            r_regen = client.post(
                "/jobs/generate",
                headers=H,
                json={"model_id": "z-image-turbo-q4", "prompt": revised, "width": 512, "height": 512, "steps": 9, "seed": 102},
            )
            j_regen = wait_job(client, r_regen.json()["job"]["id"])
            assert j_regen["status"] == "succeeded" and j_regen["asset_id"] != orig_asset["id"]
            report["regeneration_loop"] = {
                "fixture_controlled_failure": True,
                "initial_asset_id": orig_asset["id"],
                "revised_prompt": revised[:240],
                "regenerated_asset_id": j_regen["asset_id"],
                "distinct_ids": orig_asset["id"] != j_regen["asset_id"],
            }
            print(f"[REGEN] {orig_asset['id'][:8]} -> {j_regen['asset_id'][:8]} (distinct=True)", flush=True)

    report["swap_end_mb"] = swap_used_mb()
    out_path.write_text(json.dumps(report, indent=2) + "\n")
    print("DONE ->", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
