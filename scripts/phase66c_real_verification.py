#!/usr/bin/env python3
"""Phase 6.6C real verification: M1 24kHz fix, M5 long-form (30s EN + 30s TR),
M6 TR 2-speaker dialogue (4 alternating segments), M11 offline test,
and M12 short 8-model sequential mixed workload benchmark.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.audio import ChatterboxMultilingualAdapter, KokoroAdapter
from studio.adapters.photoagent import PhotoAgentAdapter
from studio.adapters.seedvr2 import SeedVR2Adapter, read_png_dimensions
from studio.api.app import create_app
from studio.audio.processor import concatenate_audio, convert_audio, normalize_audio, probe_audio
from studio.audio.segmenter import segment_text
from studio.config import Settings

OUT = Path("outputs/audio-verification")
EVID = Path("docs/phase6/evidence")
OUT.mkdir(parents=True, exist_ok=True)
EVID.mkdir(parents=True, exist_ok=True)

TOKEN = "p66c-real-token"
H = {"Authorization": f"Bearer {TOKEN}"}


def swap_mb() -> float | None:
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
    # Enforce offline mode for M11 verification across ALL audio runs!
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    kokoro = KokoroAdapter()
    cb = ChatterboxMultilingualAdapter()
    swap_start = swap_mb()

    # --- M5: Real 30s+ EN Long-Form Narration (Kokoro) ---
    en_long_script = (
        "Welcome to MyGent Studio, your private local workspace for creative production on Apple Silicon.\n\n"
        "Every workflow runs directly on your Mac with zero cloud dependency and full data ownership. "
        "Start by shaping a clear campaign brief, then let the local planner structure every shot for consistency.\n\n"
        "Generate high-craft editorial images, inspect them with two complementary quality reviewers, "
        "and upscale your favorite frames with SeedVR2 before adding crisp local narration.\n\n"
        "Today you can produce complete image and voice packages right on your desk, for $0.00 in monthly cloud fees."
    )
    en_segs = segment_text(en_long_script, max_chars=240)
    en_seg_paths = []
    en_seg_meta = []
    t_en0 = time.perf_counter()
    for i, s in enumerate(en_segs):
        p_raw = OUT / f"long_en_seg_{i}.wav"
        res = kokoro.synthesize(s, p_raw, voice="af_heart", speed=1.0, lang_code="a")
        en_seg_paths.append(p_raw)
        en_seg_meta.append({"index": i, "text": s, "dur_s": res.duration_s, "inf_s": res.inference_s, "rtf": res.rtf})
    en_concat = OUT / "long_en_30s_concat.wav"
    en_norm = OUT / "long_en_30s_24k.wav"
    concatenate_audio(en_seg_paths, en_concat, pause_s=0.30, sample_rate=24000)
    normalize_audio(en_concat, en_norm, target_sample_rate=24000)
    en_info = probe_audio(en_norm)
    print(f"[M5 EN] {len(en_segs)} segs -> {en_info['duration_s']:.2f}s @ {en_info['sample_rate']}Hz ({en_info['byte_size']} B)", flush=True)

    # --- M5: Real 30s+ TR Long-Form Narration (Chatterbox) ---
    tr_long_script = (
        "MyGent Studio ile Apple Silicon bilgisayarınızda tamamen yerel ve gizli bir üretim deneyimi yaşayın.\n\n"
        "Hiçbir veriniz buluta gitmez. Kampanya brifinizi yazın, yaratıcı planı yerel yapay zeka ile oluşturun "
        "ve editorial kalitede ürün görsellerinizi saniyeler içinde üretin.\n\n"
        "Çiğdem, Şükrü ve Öğünç için 25 Aralık 2026 tarihine kadar özel seramik koleksiyonumuz ₺1.250 fiyatla hazır. "
        "Her görsel çift katmanlı kalite kontrolünden geçer ve SeedVR2 ile netliği artırılır.\n\n"
        "Son olarak Türkçe veya İngilizce seslendirmenizi ekleyerek yayına hazır paketinizi tamamlayın."
    )
    tr_segs = segment_text(tr_long_script, max_chars=240)
    tr_seg_paths = []
    tr_seg_meta = []
    for i, s in enumerate(tr_segs):
        p_raw = OUT / f"long_tr_seg_{i}.wav"
        res = cb.synthesize(s, p_raw, lang_code="tr", exaggeration=0.3)
        tr_seg_paths.append(p_raw)
        tr_seg_meta.append({"index": i, "text": s, "dur_s": res.duration_s, "inf_s": res.inference_s, "rtf": res.rtf})
    tr_concat = OUT / "long_tr_30s_concat.wav"
    tr_norm = OUT / "long_tr_30s_24k.wav"
    concatenate_audio(tr_seg_paths, tr_concat, pause_s=0.30, sample_rate=24000)
    normalize_audio(tr_concat, tr_norm, target_sample_rate=24000)
    tr_info = probe_audio(tr_norm)
    print(f"[M5 TR] {len(tr_segs)} segs -> {tr_info['duration_s']:.2f}s @ {tr_info['sample_rate']}Hz ({tr_info['byte_size']} B)", flush=True)

    longform_ev = {
        "offline_env": {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
        "en_30s": {"segments": en_seg_meta, "final": en_info, "file": str(en_norm)},
        "tr_30s": {"segments": tr_seg_meta, "final": tr_info, "file": str(tr_norm)},
        "swap_after_longform_mb": swap_mb(),
    }
    (EVID / "phase66c_longform.json").write_text(json.dumps(longform_ev, indent=2) + "\n")

    # --- M6: Real Turkish 2-Speaker Alternating Dialogue (4 segments) ---
    synth_ref = OUT / "en_kokoro_adam_norm.wav"
    dlg_lines = [
        ("Ayşe", None, "Merhaba Deniz, yeni seramik kupa çekimleri nasıl gidiyor?"),
        ("Deniz", synth_ref if synth_ref.exists() else None, "Harika gidiyor Ayşe! Işık çok doğal ve SeedVR2 detayları gerçekten keskinleştirdi."),
        ("Ayşe", None, "Fiyatı ₺1.250 olarak belirledik, 25 Aralık tarihine kadar geçerli olacak."),
        ("Deniz", synth_ref if synth_ref.exists() else None, "Süper, Türkçe ve İngilizce seslendirmeleri hemen MyGent paketine ekliyorum."),
    ]
    dlg_paths = []
    dlg_meta = []
    for i, (spk, ref, txt) in enumerate(dlg_lines):
        p_raw = OUT / f"tr_dlg_seg_{i}_{spk}.wav"
        res = cb.synthesize(txt, p_raw, lang_code="tr", exaggeration=0.32, ref_audio=ref)
        dlg_paths.append(p_raw)
        dlg_meta.append({"index": i, "speaker": spk, "used_ref": ref is not None, "text": txt, "dur_s": res.duration_s, "inf_s": res.inference_s, "rtf": res.rtf})
    dlg_tr_concat = OUT / "dialogue_2speaker_tr_raw.wav"
    dlg_tr_norm = OUT / "dialogue_2speaker_tr_24k.wav"
    concatenate_audio(dlg_paths, dlg_tr_concat, pause_s=0.35, sample_rate=24000)
    normalize_audio(dlg_tr_concat, dlg_tr_norm, target_sample_rate=24000)
    dlg_tr_info = probe_audio(dlg_tr_norm)
    convert_audio(dlg_tr_norm, OUT / "dialogue_2speaker_tr_24k.mp3", fmt="mp3")
    print(f"[M6 TR DLG] 4 segs -> {dlg_tr_info['duration_s']:.2f}s @ {dlg_tr_info['sample_rate']}Hz ({dlg_tr_info['byte_size']} B)", flush=True)
    (EVID / "phase66c_dialogue.json").write_text(json.dumps({"segments": dlg_meta, "final": dlg_tr_info, "file": str(dlg_tr_norm)}, indent=2) + "\n")

    # --- M11 Offline Verification Record ---
    offline_ev = {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "kokoro_offline_ok": en_info["sample_rate"] == 24000 and en_info["duration_s"] > 20.0,
        "chatterbox_offline_ok": tr_info["sample_rate"] == 24000 and tr_info["duration_s"] > 15.0,
        "ffmpeg_24k_preserved": en_info["sample_rate"] == 24000 and tr_info["sample_rate"] == 24000 and dlg_tr_info["sample_rate"] == 24000,
    }
    (EVID / "phase66c_offline_verification.json").write_text(json.dumps(offline_ev, indent=2) + "\n")

    # --- M12: Short 8-Model Sequential Mixed Workload Benchmark ---
    bench: dict = {"swap_start_mb": swap_start, "steps": []}
    with tempfile.TemporaryDirectory(prefix="studio_p66c_8m_") as tmp:
        root = Path(tmp)
        cfg = Settings(data_dir=root / "data", cache_dir=root / "cache", session_token=TOKEN, worker_mode="mflux", agent_mode="mlx", min_free_disk_gb=2.0)
        app = create_app(cfg)
        with TestClient(app) as client:
            # 1) Qwen3 + 2) Z-Image + 3) Qwen2.5-VL via tpl-multi-agent-campaign
            t0 = time.perf_counter()
            r_wf = client.post("/graphs/tpl-multi-agent-campaign/run", headers=H)
            run_id = r_wf.json()["id"]
            while True:
                wf = client.get(f"/graph-runs/{run_id}", headers=H).json()
                if wf["status"] in {"awaiting_human_approval", "succeeded", "failed"}:
                    break
                time.sleep(0.5)
            bench["steps"].append({"models": ["qwen3-4b-4bit", "z-image-turbo-q4", "qwen25-vl-7b-4bit"], "status": wf["status"], "elapsed_s": round(time.perf_counter() - t0, 2)})
            src_asset = client.get("/assets", headers=H).json()[0]
            src_path = cfg.assets_dir / src_asset["relative_path"]

            # 4) FLUX.2 Klein edit
            t0 = time.perf_counter()
            r_ed = client.post("/jobs/generate", headers=H, json={"model_id": "flux2-klein-4b-q4", "prompt": "Warm sunset glow", "width": 512, "height": 512, "steps": 4, "seed": 77, "source_asset_id": src_asset["id"]})
            j_ed = wait_job(client, r_ed.json()["job"]["id"])
            bench["steps"].append({"models": ["flux2-klein-4b-q4"], "status": j_ed["status"], "elapsed_s": round(time.perf_counter() - t0, 2)})

            # 5) PhotoAgent
            t0 = time.perf_counter()
            pa_ev = PhotoAgentAdapter().evaluate_image(src_path, asset_id=src_asset["id"])
            bench["steps"].append({"models": ["photoagent-ugc-reward-7b-gguf"], "status": pa_ev.parsing_status, "rating": pa_ev.parsed_rating, "elapsed_s": round(time.perf_counter() - t0, 2)})

            # 6) SeedVR2 3B
            t0 = time.perf_counter()
            sr_out = root / "sr_1024.png"
            sr_res = SeedVR2Adapter().upscale_image(src_path, sr_out, resolution=1024, quantize=4, low_ram=True)
            ow, oh = read_png_dimensions(sr_out)
            bench["steps"].append({"models": ["seedvr2-3b"], "status": "succeeded", "output": f"{ow}x{oh}", "elapsed_s": round(time.perf_counter() - t0, 2)})

            # 7) Kokoro-82M + 8) Chatterbox V3
            t0 = time.perf_counter()
            k_res = kokoro.synthesize("Short benchmark clip.", root / "k.wav", voice="af_heart", lang_code="a")
            bench["steps"].append({"models": ["kokoro-82m-bf16"], "status": "succeeded", "rtf": k_res.rtf, "elapsed_s": round(time.perf_counter() - t0, 2)})
            t0 = time.perf_counter()
            c_res = cb.synthesize("Kısa benchmark kaydı.", root / "c.wav", lang_code="tr")
            bench["steps"].append({"models": ["chatterbox-mtl-v3"], "status": "succeeded", "rtf": c_res.rtf, "elapsed_s": round(time.perf_counter() - t0, 2)})

    bench["swap_end_mb"] = swap_mb()
    bench["swap_delta_mb"] = round((bench["swap_end_mb"] or 0) - (swap_start or 0), 2)
    (EVID / "phase66c_mixed_benchmark.json").write_text(json.dumps(bench, indent=2) + "\n")
    print("[M12 8-MODEL BENCHMARK] DONE swap_delta_mb=", bench["swap_delta_mb"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
