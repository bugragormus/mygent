#!/usr/bin/env python3
"""Phase 6.6D real hardware verification:
- M5/M6: Real Campaign A (EN, Kokoro) & Campaign B (TR, Chatterbox) through GraphExecutor
  with pause at awaiting_human_approval -> backend restart check -> approve -> succeeded.
- M8: Reference rights propagation through generate -> normalize -> concat -> MP3 commercial 403.
- M9: Real active audio subprocess cancellation test.
- M10: ~60-second English narration (Kokoro) saved under outputs/audio-verification/.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.audio import ChatterboxMultilingualAdapter, KokoroAdapter
from studio.adapters.base import AdapterCancelledError
from studio.api.app import create_app
from studio.audio.processor import concatenate_audio, normalize_audio, probe_audio
from studio.audio.segmenter import segment_text
from studio.audio.service import AudioExecutionService
from studio.config import Settings

TOKEN = "p66d-real-token"
H = {"Authorization": f"Bearer {TOKEN}"}
EVID = Path("docs/phase6/evidence")
OUT = Path("outputs/audio-verification")
EVID.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)


def swap_mb() -> float | None:
    p = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=False)
    m = re.search(r"used\s*=\s*([0-9.]+)M", p.stdout)
    return float(m.group(1)) if m else None


def wait_graph(client: TestClient, run_id: str, timeout_s: float = 420.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        d = client.get(f"/graph-runs/{run_id}", headers=H).json()
        if d["status"] in {"awaiting_human_approval", "succeeded", "failed", "cancelled"}:
            return d
        time.sleep(0.75)
    raise TimeoutError(f"Graph run {run_id} timed out")


def main() -> int:
    swap_start = swap_mb()
    with tempfile.TemporaryDirectory(prefix="studio_p66d_") as tmp:
        root = Path(tmp)
        cfg = Settings(
            data_dir=root / "data",
            cache_dir=root / "cache",
            session_token=TOKEN,
            worker_mode="mflux",
            agent_mode="mlx",
            min_free_disk_gb=2.0,
        )

        # --- M5 & M6: Campaign A (EN, Kokoro) ---
        app1 = create_app(cfg)
        with TestClient(app1) as c1:
            t0 = time.perf_counter()
            r_en = c1.post("/graphs/tpl-ugc-image-voice-campaign/run", headers=H)
            assert r_en.status_code == 202, r_en.text
            en_id = r_en.json()["id"]
            en_paused = wait_graph(c1, en_id)
            print(f"[CAMPAIGN EN] paused={en_paused['status']} elapsed={time.perf_counter()-t0:.2f}s", flush=True)
            if en_paused["status"] != "awaiting_human_approval":
                print("EN ERROR:", en_paused.get("error_message"), json.dumps(en_paused["node_states"], indent=2), flush=True)
                raise SystemExit(1)

        # Simulate backend restart while awaiting approval (fresh app pointing to same SQLite DB!)
        app2 = create_app(cfg)
        with TestClient(app2) as c2:
            persisted = c2.get(f"/graph-runs/{en_id}", headers=H).json()
            assert persisted["status"] == "awaiting_human_approval", persisted["status"]
            appr_en = c2.post(f"/graph-runs/{en_id}/approve", headers=H, json={"approved": True, "note": "M6 post-restart EN approval"})
            assert appr_en.status_code == 200, appr_en.text
            en_final = appr_en.json()
            print(f"[CAMPAIGN EN] resumed after restart -> {en_final['status']}", flush=True)
            (EVID / "phase66d_workflow_en.json").write_text(json.dumps({
                "run_id": en_final["id"],
                "status_before_restart": en_paused["status"],
                "status_after_restart_check": persisted["status"],
                "final_status": en_final["status"],
                "node_states": {k: {"status": v["status"], "elapsed_ms": v["elapsed_ms"], "asset_id": v.get("asset_id"), "summary": v.get("summary")} for k, v in en_final["node_states"].items()},
            }, indent=2) + "\n")

            # --- M5: Campaign B (TR, Chatterbox) ---
            dup = c2.post("/graphs/tpl-ugc-image-voice-campaign/duplicate", headers=H).json()
            tr_gid = dup["id"]
            tr_graph = dup["graph"]
            for n in tr_graph["nodes"]:
                if n["id"] == "n1":
                    n["params"]["brief"] = "El yapımı seramik kahve kupası, doğal sabah pencere ışığı"
                elif n["id"] == "n7":
                    n["params"]["language"] = "tr"
                elif n["id"] == "n8":
                    n["params"]["voice_profile_id"] = "voice-chatterbox-default-tr"
                    n["params"]["language"] = "tr"
            c2.put(f"/graphs/{tr_gid}", headers=H, json={"name": "Unified UGC Campaign (TR)", "graph": tr_graph})
            t1 = time.perf_counter()
            r_tr = c2.post(f"/graphs/{tr_gid}/run", headers=H)
            assert r_tr.status_code == 202, r_tr.text
            tr_id = r_tr.json()["id"]
            tr_paused = wait_graph(c2, tr_id)
            print(f"[CAMPAIGN TR] paused={tr_paused['status']} elapsed={time.perf_counter()-t1:.2f}s", flush=True)
            if tr_paused["status"] != "awaiting_human_approval":
                print("TR ERROR:", tr_paused.get("error_message"), json.dumps(tr_paused["node_states"], indent=2), flush=True)
                raise SystemExit(1)
            appr_tr = c2.post(f"/graph-runs/{tr_id}/approve", headers=H, json={"approved": True, "note": "M5 TR approval"})
            assert appr_tr.status_code == 200, appr_tr.text
            tr_final = appr_tr.json()
            print(f"[CAMPAIGN TR] final -> {tr_final['status']}", flush=True)
            (EVID / "phase66d_workflow_tr.json").write_text(json.dumps({
                "run_id": tr_final["id"],
                "status_before_approval": tr_paused["status"],
                "final_status": tr_final["status"],
                "node_states": {k: {"status": v["status"], "elapsed_ms": v["elapsed_ms"], "asset_id": v.get("asset_id"), "summary": v.get("summary")} for k, v in tr_final["node_states"].items()},
            }, indent=2) + "\n")

            # --- M8: Reference rights propagation end-to-end ---
            svc = AudioExecutionService(repo=app2.state.repo, scheduler=app2.state.scheduler)
            r_prof = c2.post("/voices", headers=H, json={
                "name": "Restricted Synth Ref",
                "model_id": "chatterbox-mtl-v3",
                "language": "tr",
                "voice_type": "reference",
                "consent_confirmed": True,
                "consent_note": "M8 restricted rights test",
            }).json()
            assert r_prof["commercial_allowed"] is False
            a1 = svc.synthesize_tts("Gizli deneme kaydı.", voice_profile_id=r_prof["id"], language="tr")
            assert a1["commercial_status"] == "restricted"
            a_norm = svc.normalize_asset(a1["id"])
            assert a_norm["commercial_status"] == "restricted"
            a_cat = svc.concatenate_assets([a1["id"], a_norm["id"]])
            assert a_cat["commercial_status"] == "restricted"
            blocked = False
            try:
                svc.export_asset(a_cat["id"], fmt="mp3", mode="commercial")
            except PermissionError:
                blocked = True
            assert blocked is True
            (EVID / "phase66d_rights_propagation.json").write_text(json.dumps({
                "profile_commercial_allowed": r_prof["commercial_allowed"],
                "generated_status": a1["commercial_status"],
                "normalized_status": a_norm["commercial_status"],
                "concatenated_status": a_cat["commercial_status"],
                "commercial_mp3_export_blocked": blocked,
            }, indent=2) + "\n")
            print("[M8 RIGHTS PROPAGATION] PASS (restricted through generate->normalize->concat->export 403)", flush=True)

            # --- M9: Real active audio subprocess cancellation ---
            cancel_evt = threading.Event()
            cancel_result = {"cancelled": False, "elapsed_s": None}
            def _trigger():
                time.sleep(0.8)
                cancel_evt.set()
            threading.Thread(target=_trigger, daemon=True).start()
            tc0 = time.perf_counter()
            try:
                ChatterboxMultilingualAdapter().synthesize(
                    "Bu uzun bir iptal testi cümlesidir. İkinci cümle burada devam eder ve üçüncü cümle ile sona erer.",
                    root / "cancelled.wav",
                    lang_code="tr",
                    cancel_event=cancel_evt,
                )
            except AdapterCancelledError:
                cancel_result["cancelled"] = True
            cancel_result["elapsed_s"] = round(time.perf_counter() - tc0, 3)
            cancel_result["partial_file_cleaned"] = not (root / "cancelled.wav").exists()
            (EVID / "phase66d_cancellation.json").write_text(json.dumps(cancel_result, indent=2) + "\n")
            print(f"[M9 CANCEL] cancelled={cancel_result['cancelled']} elapsed={cancel_result['elapsed_s']}s cleaned={cancel_result['partial_file_cleaned']}", flush=True)

    # --- M10: ~60-second English Narration (Kokoro) ---
    long_text = (
        "Welcome to MyGent Studio, a private local creative workstation built natively for Apple Silicon.\n\n"
        "Start every campaign with a clear brief. Your local language model plans distinct scenes without sending data to the cloud.\n\n"
        "Next, generate crisp editorial product images and review them with two complementary visual evaluators.\n\n"
        "Selected frames are upscaled with SeedVR2 while preserving complete parent provenance and license restrictions.\n\n"
        "Then craft natural English or Turkish voiceovers directly on your Mac with Kokoro and Chatterbox Multilingual.\n\n"
        "Finally, normalize loudness to broadcast standards at twenty-four kilohertz, pause for human approval, and deliver your complete campaign package."
    )
    segs = segment_text(long_text, max_chars=220)
    kokoro = KokoroAdapter()
    seg_paths = []
    seg_meta = []
    for i, s in enumerate(segs):
        sp = OUT / f"long60_en_seg_{i}.wav"
        res = kokoro.synthesize(s, sp, voice="af_heart", speed=0.95, lang_code="a")
        seg_paths.append(sp)
        seg_meta.append({"i": i, "dur_s": res.duration_s, "inf_s": res.inference_s, "rtf": res.rtf})
    cat60 = OUT / "long60_en_concat.wav"
    out60 = OUT / "long60_en_24k.wav"
    concatenate_audio(seg_paths, cat60, pause_s=0.40, sample_rate=24000)
    normalize_audio(cat60, out60, target_sample_rate=24000)
    info60 = probe_audio(out60)
    (EVID / "phase66d_longform.json").write_text(json.dumps({
        "segments": seg_meta,
        "final": info60,
        "file": str(out60),
        "swap_start_mb": swap_start,
        "swap_end_mb": swap_mb(),
    }, indent=2) + "\n")
    print(f"[M10 60s EN] {len(segs)} segs -> {info60['duration_s']:.2f}s @ {info60['sample_rate']}Hz ({info60['byte_size']} B)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
