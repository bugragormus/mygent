#!/usr/bin/env python3
"""Repeatable benchmark runner for Z-Image Turbo via mflux (shell=False)."""

from __future__ import annotations

import argparse
import json
import re
import resource
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MODEL = "mflux-community/z-image-turbo-mflux-q4"
DEFAULT_PROMPT = (
    "A ceramic coffee mug on a wooden table, natural window light, smartphone photo"
)


def parse_swap_used_mb() -> float | None:
    proc = subprocess.run(
        ["sysctl", "-n", "vm.swapusage"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    match = re.search(r"used\s*=\s*([0-9.]+)M", proc.stdout)
    return float(match.group(1)) if match else None


def parse_memory_free_pct() -> int | None:
    proc = subprocess.run(
        ["memory_pressure"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    match = re.search(r"System-wide memory free percentage:\s*([0-9]+)%", proc.stdout)
    return int(match.group(1)) if match else None


def find_mflux_bin() -> str:
    found = shutil.which("mflux-generate-z-image-turbo")
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "mflux-generate-z-image-turbo"
    if fallback.exists():
        return str(fallback)
    raise FileNotFoundError("mflux-generate-z-image-turbo not found in PATH")


def run_once(
    mflux_bin: str,
    model: str,
    prompt: str,
    width: int,
    height: int,
    steps: int,
    seed: int,
    output_path: Path,
    cache_limit_gb: int,
) -> dict:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        mflux_bin,
        "--model",
        model,
        "--base-model",
        "z-image-turbo",
        "--prompt",
        prompt,
        "--width",
        str(width),
        "--height",
        str(height),
        "--steps",
        str(steps),
        "--seed",
        str(seed),
        "--mlx-cache-limit-gb",
        str(cache_limit_gb),
        "--make-conf",
        "--output",
        str(output_path),
    ]

    swap_before = parse_swap_used_mb()
    free_before = parse_memory_free_pct()
    t0 = time.perf_counter()

    # Use /usr/bin/time -l on macOS to capture per-child maximum resident set size accurately.
    proc = subprocess.run(
        ["/usr/bin/time", "-l", *cmd],
        capture_output=True,
        text=True,
        check=False,
    )
    elapsed_s = round(time.perf_counter() - t0, 2)
    swap_after = parse_swap_used_mb()
    free_after = parse_memory_free_pct()

    peak_rss_mb = None
    rss_match = re.search(r"^\s*(\d+)\s+maximum resident set size", proc.stderr, re.M)
    if rss_match:
        # On macOS /usr/bin/time -l reports maximum resident set size in bytes.
        peak_rss_mb = round(int(rss_match.group(1)) / (1024 * 1024), 1)
    else:
        maxrss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        peak_rss_mb = round(maxrss / (1024 * 1024), 1)

    swap_delta_mb = (
        round(swap_after - swap_before, 2)
        if swap_before is not None and swap_after is not None
        else None
    )

    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "width": width,
        "height": height,
        "steps": steps,
        "seed": seed,
        "elapsed_s": elapsed_s,
        "peak_rss_mb": peak_rss_mb,
        "swap_before_mb": swap_before,
        "swap_after_mb": swap_after,
        "swap_delta_mb": swap_delta_mb,
        "memory_free_pct_before": free_before,
        "memory_free_pct_after": free_after,
        "output_path": str(output_path),
        "output_exists": output_path.exists(),
        "output_bytes": output_path.stat().st_size if output_path.exists() else 0,
        "metadata_sidecar_exists": output_path.with_suffix(".metadata.json").exists()
        or Path(f"{output_path}.metadata.json").exists(),
        "returncode": proc.returncode,
    }
    if proc.returncode != 0:
        result["stderr_tail"] = proc.stderr[-1500:]
        result["stdout_tail"] = proc.stdout[-1000:]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Z-Image Turbo with mflux.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--steps", type=int, default=9)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--cache-limit-gb", type=int, default=12)
    parser.add_argument("--out-dir", default="outputs/benchmarks")
    parser.add_argument("--tag", default="smoke")
    args = parser.parse_args()

    mflux_bin = find_mflux_bin()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for i in range(1, args.runs + 1):
        png_path = out_dir / f"{args.tag}_{args.width}x{args.height}_run{i}.png"
        print(
            f"[run {i}/{args.runs}] {args.width}x{args.height} steps={args.steps} seed={args.seed} -> {png_path}",
            flush=True,
        )
        res = run_once(
            mflux_bin=mflux_bin,
            model=args.model,
            prompt=args.prompt,
            width=args.width,
            height=args.height,
            steps=args.steps,
            seed=args.seed,
            output_path=png_path,
            cache_limit_gb=args.cache_limit_gb,
        )
        res["run_index"] = i
        results.append(res)
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        if res["returncode"] != 0:
            print("Aborting remaining runs due to non-zero exit code.", file=sys.stderr)
            break

    summary_path = out_dir / f"{args.tag}_{args.width}x{args.height}_summary.json"
    summary_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved summary: {summary_path}")
    return 0 if all(r["returncode"] == 0 for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
