"""Phase 6.8 M14: Real end-to-end autonomous execution of Campaign A (TR Mila Video Ad) & Campaign B (EN Product Pack).

Uses ONLY installed local models (HF_HUB_OFFLINE=1), exclusive sequential execution.
Never downloads models or trains adapters.
Writes local review pack under outputs/phase68/owner-review/index.html
and sanitized evidence under docs/phase6/evidence/phase68_campaigns.json.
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

from studio.adapters.audio import KokoroAdapter, ChatterboxMultilingualAdapter
from studio.adapters.mflux import MfluxAdapter
from studio.adapters.routing import resolve_cached_snapshot
from studio.domain.models import GenerationRequest
from studio.production.campaign_packager import (
    CampaignBrief,
    PackagedAsset,
    UnifiedCampaignApproval,
    export_campaign_zip,
    strip_qwen_think,
)
from studio.storage.repository import default_model_registry
from studio.video.assembler import assemble_video_project, write_srt

BASE = ROOT / "outputs" / "phase68"
REV = BASE / "owner-review"
EV_PATH = ROOT / "docs" / "phase6" / "evidence" / "phase68_campaigns.json"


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


def _llm_generate(prompt: str, max_tokens: int = 380) -> tuple[str, float]:
    exe = shutil.which("mlx_lm.generate") or str(Path.home() / ".local" / "bin" / "mlx_lm.generate")
    snap = resolve_cached_snapshot("mlx-community/Qwen3-4B-4bit", "4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25")
    assert snap is not None
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    t0 = time.monotonic()
    p = subprocess.run([exe, "--model", str(snap), "--max-tokens", str(max_tokens), "--temp", "0.3", "--prompt", prompt],
                       shell=False, env=env, capture_output=True, text=True, timeout=180)
    dt = round(time.monotonic() - t0, 2)
    raw = (p.stdout or "").strip()
    if "==========\n" in raw:
        raw = raw.split("==========\n")[1].strip()
    return strip_qwen_think(raw) or raw, dt


def main() -> None:
    camp_a_dir = BASE / "campaign_a_tr_mila"
    camp_b_dir = BASE / "campaign_b_en_product"
    for d in (camp_a_dir, camp_b_dir, REV, EV_PATH.parent):
        d.mkdir(parents=True, exist_ok=True)

    models = {m.id: m for m in default_model_registry()}
    f_model = models["flux2-klein-4b-q4"]
    z_model = models["z-image-turbo-q4"]
    mflux = MfluxAdapter(cache_limit_gb=8)
    anchor = ROOT / "outputs" / "phase67b" / "refs" / "ref_01.png"

    disk_before = round(shutil.disk_usage(ROOT).free / (1024 ** 3), 2)
    swap_before = _swap_mb()

    # ============================================================
    # CAMPAIGN A — Turkish Character Video Ad (Mila, ceramic mug)
    # ============================================================
    print("=== CAMPAIGN A: Turkish Character Video Ad (Mila) ===", flush=True)
    brief_a = CampaignBrief(
        campaign_id="camp-a-tr-mila",
        template_id="tpl-character-video-campaign",
        name="Mila — Mat Seramik Kupa Reklamı",
        brief="Kurgusal mat seramik kahve kupası markası için 15 saniyelik sıcak, modern Türkçe dikey reklam videosu.",
        product_description="Mat dokulu toprak rengi el yapımı görünümlü seramik kahve kupası",
        brand_name="Kupa Atelier (Synthetic)",
        language="tr",
        character_id="mila-synthetic",
        aspect="9:16",
        scene_count=3,
    )
    script_tr, llm_a_s = _llm_generate(
        "Bir mat seramik kahve kupası için 2 kısa cümlelik Türkçe reklam dış sesi yaz. "
        "Sadece seslendirme metnini yaz, açıklama veya başlık ekleme. /no_think"
    )
    script_tr = (script_tr or "Güne sıcak bir dokunuş kat. Mat seramik kupa ile her yudum daha keyifli.").strip()
    if len(script_tr) > 220:
        script_tr = script_tr[:220].rsplit(".", 1)[0] + "."
    print(f"  Qwen3 TR script ({llm_a_s}s): {script_tr}", flush=True)

    # 3 distinct Mila reference-conditioned scenes (zero LoRA!)
    scene_prompts = [
        ("scene_1.png", 9501, "young adult woman with auburn bob hair, green eyes, wearing a cream cardigan (NOT a navy sweater), holding a matte terracotta ceramic coffee mug, sunlit modern kitchen, editorial vertical portrait, photorealistic"),
        ("scene_2.png", 9502, "young adult woman with auburn bob hair, green eyes, wearing an olive linen shirt (NOT a navy sweater), smiling warmly beside a ceramic coffee mug on a wooden table, cozy morning cafe window light, vertical portrait, photorealistic"),
        ("scene_3.png", 9503, "young adult woman with auburn bob hair, green eyes, wearing a charcoal blazer (NOT a navy sweater), enjoying coffee from a matte terracotta mug on a bright terrace, golden hour soft light, vertical portrait, photorealistic"),
    ]
    a_imgs = []
    for fname, seed, pr in scene_prompts:
        outp = camp_a_dir / fname
        if outp.exists() and outp.stat().st_size > 10_000:
            print(f"  {fname}: reused existing", flush=True)
        else:
            t0 = time.monotonic()
            mflux.generate(f_model, GenerationRequest(model_id=f_model.id, prompt=pr, width=512, height=512, steps=4, seed=seed),
                           outp, reference_image_paths=[anchor], timeout_s=300)
            print(f"  {fname}: {round(time.monotonic()-t0, 2)}s", flush=True)
        a_imgs.append(outp)

    # Real Chatterbox TR voiceover
    vo_a = camp_a_dir / "voiceover_tr.wav"
    cb = ChatterboxMultilingualAdapter()
    t0 = time.monotonic()
    cb.synthesize(text=script_tr, output_path=vo_a, lang_code="tr")
    vo_a_s = round(time.monotonic() - t0, 2)
    print(f"  Chatterbox TR VO: {vo_a_s}s size={vo_a.stat().st_size}", flush=True)

    # Save script & SRT
    script_a_path = camp_a_dir / "script_tr.txt"
    script_a_path.write_text(script_tr, encoding="utf-8")
    subs_a = [
        {"start_s": 0.2, "end_s": 4.8, "text": "Güne sıcak ve sakin bir başlangıç yapın."},
        {"start_s": 5.2, "end_s": 9.8, "text": "Mat seramik tasarım, doğal ışıkla buluşuyor."},
        {"start_s": 10.2, "end_s": 14.8, "text": "Kupa Atelier — her yudumda el emeği hissi."},
    ]
    srt_a_path = write_srt(subs_a, camp_a_dir / "subtitles_tr.srt")

    # Render 15s 9:16 1080x1920 MP4
    mp4_a = camp_a_dir / "mila_ad_9x16_1080p.mp4"
    vmeta_a = assemble_video_project(
        [{"image_path": str(a_imgs[0]), "duration_s": 5.0, "motion": "zoom_in"},
         {"image_path": str(a_imgs[1]), "duration_s": 5.0, "motion": "pan_right"},
         {"image_path": str(a_imgs[2]), "duration_s": 5.0, "motion": "zoom_out"}],
        mp4_a, aspect="9:16", quality="1080p", fps=30, voiceover_path=vo_a, subtitles=subs_a,
    )
    print(f"  MP4 rendered: {vmeta_a['width']}x{vmeta_a['height']} {vmeta_a['duration_s']}s in {vmeta_a['render_s']}s", flush=True)

    # Package Campaign A with explicit combined approval (synthetic test approval)
    assets_a = [
        PackagedAsset(asset_id=f"img-a-{i+1}", kind="image", file_path=str(p), sha256=_sha256(p), commercial_allowed=True, model_id=f_model.id, model_revision=f_model.revision, approved=True)
        for i, p in enumerate(a_imgs)
    ] + [
        PackagedAsset(asset_id="aud-a-vo", kind="audio", file_path=str(vo_a), sha256=_sha256(vo_a), commercial_allowed=True, model_id="chatterbox-mtl-v3", model_revision="5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18", approved=True),
        PackagedAsset(asset_id="vid-a-1", kind="video", file_path=str(mp4_a), sha256=_sha256(mp4_a), commercial_allowed=True, model_id="ffmpeg-9.1-deterministic", model_revision="9.1", approved=True),
        PackagedAsset(asset_id="txt-a-script", kind="script", file_path=str(script_a_path), sha256=_sha256(script_a_path), commercial_allowed=True, model_id="qwen3-4b-4bit", model_revision="4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25", approved=True),
        PackagedAsset(asset_id="sub-a-srt", kind="subtitle", file_path=str(srt_a_path), sha256=_sha256(srt_a_path), commercial_allowed=True, model_id="deterministic-srt", model_revision="1.0", approved=True),
    ]
    app_a = UnifiedCampaignApproval(campaign_id=brief_a.campaign_id, image_approved=True, audio_approved=True, video_approved=True, note="Synthetic test approval for Phase 6.8 verification")
    zip_a = export_campaign_zip(brief_a, {"script_tr": script_tr, "video": vmeta_a}, assets_a, app_a, camp_a_dir / "campaign_a_package.zip", mode="commercial")
    print(f"  Campaign A ZIP: {zip_a['byte_size']} B ({zip_a['asset_count']} assets)", flush=True)

    # ============================================================
    # CAMPAIGN B — English Product Content Pack (NO character!)
    # ============================================================
    print("=== CAMPAIGN B: English Product Content Pack (No Character) ===", flush=True)
    brief_b = CampaignBrief(
        campaign_id="camp-b-en-product",
        template_id="tpl-product-photography-campaign",
        name="Nordic Desk Lamp — Product Pack",
        brief="Two studio product photos and a short English voiceover for a minimalist matte black desk lamp.",
        product_description="Minimalist matte black aluminum desk lamp with warm LED glow",
        brand_name="NordicGlow (Synthetic)",
        language="en",
        character_id=None,
        aspect="1:1",
        scene_count=2,
    )
    script_en, llm_b_s = _llm_generate(
        "Write a crisp 2-sentence English ad voiceover for a minimalist matte black desk lamp. "
        "Return only the voiceover text. /no_think"
    )
    script_en = (script_en or "Illuminate your workspace with calm precision. Crafted in matte black aluminum for timeless focus.").strip()
    if len(script_en) > 240:
        script_en = script_en[:240].rsplit(".", 1)[0] + "."
    print(f"  Qwen3 EN script ({llm_b_s}s): {script_en}", flush=True)

    b_imgs = []
    for fname, seed, pr in [
        ("product_1.png", 9601, "minimalist matte black aluminum desk lamp switched on with warm ambient glow on a pale oak desk, clean studio photography, crisp shadows, 4k"),
        ("product_2.png", 9602, "minimalist matte black aluminum desk lamp beside an open linen notebook and ceramic pen holder, architectural interior photography, soft natural side light"),
    ]:
        outp = camp_b_dir / fname
        t0 = time.monotonic()
        mflux.generate(z_model, GenerationRequest(model_id=z_model.id, prompt=pr, width=512, height=512, steps=9, seed=seed), outp, timeout_s=300)
        print(f"  {fname}: {round(time.monotonic()-t0, 2)}s", flush=True)
        b_imgs.append(outp)

    # Real Kokoro EN voiceover
    vo_b = camp_b_dir / "voiceover_en.wav"
    kok = KokoroAdapter()
    t0 = time.monotonic()
    kok.synthesize(text=script_en, output_path=vo_b, voice="af_heart")
    vo_b_s = round(time.monotonic() - t0, 2)
    print(f"  Kokoro EN VO: {vo_b_s}s size={vo_b.stat().st_size}", flush=True)

    script_b_path = camp_b_dir / "script_en.txt"
    script_b_path.write_text(script_en, encoding="utf-8")
    assets_b = [
        PackagedAsset(asset_id=f"img-b-{i+1}", kind="image", file_path=str(p), sha256=_sha256(p), commercial_allowed=True, model_id=z_model.id, model_revision=z_model.revision, approved=True)
        for i, p in enumerate(b_imgs)
    ] + [
        PackagedAsset(asset_id="aud-b-vo", kind="audio", file_path=str(vo_b), sha256=_sha256(vo_b), commercial_allowed=True, model_id="kokoro-82m-bf16", model_revision="a71e4d38b236d968966a2002c4c895dbd12b1c3c", approved=True),
        PackagedAsset(asset_id="txt-b-script", kind="script", file_path=str(script_b_path), sha256=_sha256(script_b_path), commercial_allowed=True, model_id="qwen3-4b-4bit", model_revision="4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25", approved=True),
    ]
    app_b = UnifiedCampaignApproval(campaign_id=brief_b.campaign_id, image_approved=True, audio_approved=True, video_approved=True, note="Synthetic test approval for Phase 6.8 verification")
    zip_b = export_campaign_zip(brief_b, {"script_en": script_en}, assets_b, app_b, camp_b_dir / "campaign_b_package.zip", mode="commercial")
    print(f"  Campaign B ZIP: {zip_b['byte_size']} B ({zip_b['asset_count']} assets)", flush=True)

    disk_after = round(shutil.disk_usage(ROOT).free / (1024 ** 3), 2)
    swap_after = _swap_mb()

    ev = {
        "phase": "6.8",
        "offline_env": True,
        "disk_before_gib": disk_before,
        "disk_after_gib": disk_after,
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "campaign_a_tr_mila": {
            "brief": brief_a.model_dump(),
            "script_tr": script_tr,
            "llm_s": llm_a_s,
            "chatterbox_vo_s": vo_a_s,
            "video_meta": vmeta_a,
            "package_zip": {"byte_size": zip_a["byte_size"], "sha256": zip_a["sha256"], "asset_count": zip_a["asset_count"]},
        },
        "campaign_b_en_product": {
            "brief": brief_b.model_dump(),
            "script_en": script_en,
            "llm_s": llm_b_s,
            "kokoro_vo_s": vo_b_s,
            "package_zip": {"byte_size": zip_b["byte_size"], "sha256": zip_b["sha256"], "asset_count": zip_b["asset_count"]},
        },
        "owner_acceptance": "OWNER_REVIEW_REQUIRED",
    }
    EV_PATH.write_text(json.dumps(ev, indent=2, ensure_ascii=False), encoding="utf-8")

    html = (
        "<!doctype html><html><body style='background:#0d0d12;color:#eee;font-family:system-ui;padding:24px'>"
        "<h1>MyGent — Phase 6.8 Unified Autonomous Campaigns Review Pack</h1>"
        "<p style='color:#f59e0b'>Status: OWNER_REVIEW_REQUIRED · Synthetic test approvals used for automated packaging verification only.</p>"
        "<h2>Campaign A — Turkish Character Video Ad (Mila, Ceramic Coffee Mug)</h2>"
        f"<p>{script_tr}</p>"
        "<video controls width='270' src='../campaign_a_tr_mila/mila_ad_9x16_1080p.mp4'></video>"
        "<div style='display:flex;gap:12px;margin-top:12px'>"
        "<img width='180' src='../campaign_a_tr_mila/scene_1.png'/>"
        "<img width='180' src='../campaign_a_tr_mila/scene_2.png'/>"
        "<img width='180' src='../campaign_a_tr_mila/scene_3.png'/></div>"
        "<audio controls style='margin-top:12px' src='../campaign_a_tr_mila/voiceover_tr.wav'></audio>"
        "<hr style='border-color:#2e2e3d;margin:28px 0'/>"
        "<h2>Campaign B — English Product Content Pack (No Character)</h2>"
        f"<p>{script_en}</p>"
        "<div style='display:flex;gap:12px'>"
        "<img width='220' src='../campaign_b_en_product/product_1.png'/>"
        "<img width='220' src='../campaign_b_en_product/product_2.png'/></div>"
        "<audio controls style='margin-top:12px' src='../campaign_b_en_product/voiceover_en.wav'></audio>"
        "</body></html>"
    )
    (REV / "index.html").write_text(html, encoding="utf-8")
    print(f"=== WROTE {EV_PATH} & {REV / 'index.html'} ===", flush=True)


if __name__ == "__main__":
    main()
