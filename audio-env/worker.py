#!/usr/bin/env python3
"""Isolated MLX-Audio worker invoked as a cancellable subprocess by MyGent backend."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import mlx.core as mx
import numpy as np
import soundfile as sf


def run_kokoro(args: argparse.Namespace) -> dict:
    from mlx_audio.tts.utils import load_model

    snap = Path(args.snapshot_dir)
    t0 = time.perf_counter()
    model = load_model(str(snap))
    t_load = time.perf_counter() - t0

    t1 = time.perf_counter()
    chunks = []
    sr = 24000
    for res in model.generate(
        text=args.text,
        voice=args.voice or "af_heart",
        speed=float(args.speed),
        lang_code=args.lang_code or "a",
    ):
        chunks.append(np.array(res.audio, dtype=np.float32).flatten())
        sr = int(getattr(res, "sample_rate", 24000))
    audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    if audio.size > 0:
        audio = audio - float(np.mean(audio))
        peak = float(np.max(np.abs(audio)))
        if peak > 1e-6:
            audio = (audio / peak) * 0.92
    t_inf = time.perf_counter() - t1

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), audio, sr)
    dur = len(audio) / float(sr) if sr > 0 else 0.0
    return {
        "model_id": "kokoro-82m-bf16",
        "output_path": str(out),
        "sample_rate": sr,
        "duration_s": round(dur, 4),
        "load_s": round(t_load, 4),
        "inference_s": round(t_inf, 4),
        "rtf": round(t_inf / max(dur, 0.001), 4),
        "byte_size": out.stat().st_size,
    }


def run_chatterbox(args: argparse.Namespace) -> dict:
    from mlx_audio.tts.models.chatterbox.chatterbox import Conditionals, Model
    from mlx_audio.tts.models.chatterbox.config import ModelConfig
    from mlx_audio.tts.models.chatterbox.t3.cond_enc import T3Cond
    from mlx_audio.tts.models.chatterbox.tokenizer import MTLTokenizer

    snap = Path(args.snapshot_dir)
    t0 = time.perf_counter()
    cfg_dict = json.loads((snap / "config.json").read_text())
    model = Model(ModelConfig.from_dict(cfg_dict))

    ve_san = model.ve.sanitize(mx.load(str(snap / "ve.safetensors")))
    t3_san = model.t3.sanitize(mx.load(str(snap / "t3_mtl23ls_v3.safetensors")))
    s3_raw = mx.load(str(snap / "s3gen_v3.safetensors"))
    s3_san = model.s3gen.sanitize({k: v for k, v in s3_raw.items() if not k.startswith("tokenizer.")})

    model.ve.load_weights(list(ve_san.items()), strict=False)
    model.t3.load_weights(list(t3_san.items()), strict=False)
    model.s3gen.load_weights(list(s3_san.items()), strict=False)
    # Prevent mlx-audio HiFiGAN hard-clipping at ±0.99 (unclipped peaks reach ~±7.0);
    # we remove DC offset and peak-normalize cleanly before writing WAV.
    if hasattr(model, "s3gen") and hasattr(model.s3gen, "mel2wav") and hasattr(model.s3gen.mel2wav, "audio_limit"):
        model.s3gen.mel2wav.audio_limit = 1e6
    model.eval()

    flat_conds = mx.load(str(snap / "conds.safetensors"))
    t3_cond = T3Cond(
        speaker_emb=flat_conds["t3.speaker_emb"],
        cond_prompt_speech_tokens=flat_conds["t3.cond_prompt_speech_tokens"].astype(mx.int32),
        emotion_adv=flat_conds["t3.emotion_adv"],
    )
    gen_cond = {k[4:]: v for k, v in flat_conds.items() if k.startswith("gen.")}
    if "prompt_feat_len" not in gen_cond and "prompt_feat" in gen_cond:
        gen_cond["prompt_feat_len"] = mx.array([gen_cond["prompt_feat"].shape[1]], dtype=mx.int32)
    if "prompt_token_len" not in gen_cond and "prompt_token" in gen_cond:
        gen_cond["prompt_token_len"] = mx.array([gen_cond["prompt_token"].shape[1]], dtype=mx.int32)
    if "prompt_token" in gen_cond:
        gen_cond["prompt_token"] = gen_cond["prompt_token"].astype(mx.int32)
    conds = Conditionals(t3=t3_cond, gen=gen_cond)
    model._conds = conds
    model.mtl_tokenizer = MTLTokenizer(str(snap / "grapheme_mtl_merged_expanded_v1.json"))
    t_load = time.perf_counter() - t0

    t1 = time.perf_counter()
    gen_kwargs = {
        "text": args.text,
        "lang_code": args.lang_code or "tr",
        "exaggeration": float(args.exaggeration),
        "cfg_weight": float(args.cfg_weight),
        "temperature": float(args.temperature),
    }
    if args.ref_audio:
        gen_kwargs["ref_audio"] = args.ref_audio
    else:
        gen_kwargs["conds"] = conds

    chunks = []
    sr = 24000
    for res in model.generate(**gen_kwargs):
        chunks.append(np.array(res.audio, dtype=np.float32).flatten())
        sr = int(getattr(res, "sample_rate", 24000))
    audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    if audio.size > 0:
        audio = audio - float(np.mean(audio))
        peak = float(np.max(np.abs(audio)))
        if peak > 1e-6:
            audio = (audio / peak) * 0.92
    t_inf = time.perf_counter() - t1

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), audio, sr)
    dur = len(audio) / float(sr) if sr > 0 else 0.0
    return {
        "model_id": "chatterbox-mtl-v3",
        "output_path": str(out),
        "sample_rate": sr,
        "duration_s": round(dur, 4),
        "load_s": round(t_load, 4),
        "inference_s": round(t_inf, 4),
        "rtf": round(t_inf / max(dur, 0.001), 4),
        "byte_size": out.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", required=True, choices=["kokoro", "chatterbox"])
    parser.add_argument("--snapshot-dir", required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--lang-code", default="a")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--exaggeration", type=float, default=0.3)
    parser.add_argument("--cfg-weight", type=float, default=0.5)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--ref-audio", default="")
    args = parser.parse_args()

    result = run_kokoro(args) if args.engine == "kokoro" else run_chatterbox(args)
    print("MYGENT_AUDIO_RESULT:" + json.dumps(result), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
