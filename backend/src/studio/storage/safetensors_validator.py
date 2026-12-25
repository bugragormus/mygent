"""Bounded, zero-dependency safetensors header & LoRA tensor structure validator.

Never loads tensor weights into memory, never executes code, rejects symlinks,
validates exact byte offsets / overlap / dtypes / LoRA A-B or down-up pairs / rank.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_ADAPTER_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB safety cap for LoRA adapters
MAX_HEADER_BYTES = 16 * 1024 * 1024  # 16 MiB safety cap for JSON header

DTYPE_BYTES: dict[str, int] = {
    "BOOL": 1,
    "U8": 1,
    "I8": 1,
    "U16": 2,
    "I16": 2,
    "F16": 2,
    "BF16": 2,
    "U32": 4,
    "I32": 4,
    "F32": 4,
    "U64": 8,
    "I64": 8,
    "F64": 8,
}

# Known architecture-specific module prefixes for supported local architectures
ARCH_TARGET_MARKERS: dict[str, tuple[str, ...]] = {
    "s3-dit-z-image-turbo": ("layers.", "cap_embedder", "all_final_layer", "feed_forward."),
    "flux2-klein-4b": ("transformer_blocks.", "single_transformer_blocks."),
}


class SafetensorsValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class SafetensorsSummary:
    byte_size: int
    header_bytes: int
    tensor_count: int
    dtypes: list[str]
    metadata: dict[str, Any]
    lora_pair_count: int
    ranks: list[int]
    convention: str
    validation_state: str  # "format_validated" | "architecture_validated"


def _expected_nbytes(dtype: str, shape: list[int]) -> int:
    if dtype not in DTYPE_BYTES:
        raise SafetensorsValidationError("UNSUPPORTED_DTYPE", f"Unsupported safetensors dtype '{dtype}'.")
    if not isinstance(shape, list) or any((not isinstance(d, int) or d < 0) for d in shape):
        raise SafetensorsValidationError("INVALID_SHAPE", f"Invalid tensor shape {shape!r}.")
    elems = math.prod(shape) if shape else 1
    return elems * DTYPE_BYTES[dtype]


def validate_safetensors_lora(
    path: Path,
    *,
    expected_architecture: str | None = None,
    max_file_bytes: int = MAX_ADAPTER_BYTES,
    allow_symlinks: bool = False,
) -> SafetensorsSummary:
    if not allow_symlinks and path.is_symlink():
        raise SafetensorsValidationError("SYMLINK_REJECTED", f"Symlink adapter paths are rejected: {path.name}")
    if path.suffix.lower() != ".safetensors":
        raise SafetensorsValidationError("INVALID_EXTENSION", f"Only .safetensors files are allowed; got '{path.name}'.")
    if not path.exists() or not path.is_file():
        raise SafetensorsValidationError("FILE_NOT_FOUND", f"LoRA file not found: {path}")

    file_size = path.stat().st_size
    if file_size < 8:
        raise SafetensorsValidationError("TRUNCATED_FILE", "File is smaller than 8-byte safetensors header length.")
    if file_size > max_file_bytes:
        raise SafetensorsValidationError(
            "FILE_TOO_LARGE",
            f"Adapter file size ({file_size} B) exceeds max permitted LoRA size ({max_file_bytes} B).",
        )

    with open(path, "rb") as f:
        header_len = int.from_bytes(f.read(8), "little")
        if header_len == 0 or header_len > MAX_HEADER_BYTES:
            raise SafetensorsValidationError(
                "INVALID_HEADER_LENGTH",
                f"Invalid safetensors header length: {header_len} B (limit {MAX_HEADER_BYTES} B).",
            )
        if 8 + header_len > file_size:
            raise SafetensorsValidationError(
                "TRUNCATED_HEADER",
                f"Declared header length ({header_len} B) exceeds file size ({file_size} B).",
            )
        raw_header = f.read(header_len)

    try:
        header_obj = json.loads(raw_header.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SafetensorsValidationError("INVALID_HEADER_JSON", f"Malformed safetensors JSON header: {exc}") from exc

    if not isinstance(header_obj, dict):
        raise SafetensorsValidationError("INVALID_HEADER_JSON", "Safetensors header must be a JSON object.")

    metadata = header_obj.pop("__metadata__", {})
    if not isinstance(metadata, dict):
        raise SafetensorsValidationError("INVALID_METADATA", "__metadata__ must be a JSON object.")
    if not header_obj:
        raise SafetensorsValidationError("EMPTY_TENSORS", "Safetensors file contains zero tensors.")

    data_len = file_size - 8 - header_len
    ranges: list[tuple[int, int, str]] = []
    dtypes_seen: set[str] = set()
    tensors: dict[str, tuple[str, list[int]]] = {}

    for name, entry in header_obj.items():
        if not isinstance(name, str) or not isinstance(entry, dict):
            raise SafetensorsValidationError("INVALID_TENSOR_ENTRY", f"Malformed tensor entry for '{name}'.")
        dtype = entry.get("dtype")
        shape = entry.get("shape")
        offsets = entry.get("data_offsets")
        if not isinstance(dtype, str):
            raise SafetensorsValidationError("UNSUPPORTED_DTYPE", f"Missing dtype for tensor '{name}'.")
        if not isinstance(offsets, list) or len(offsets) != 2 or not all(isinstance(o, int) for o in offsets):
            raise SafetensorsValidationError("INVALID_OFFSETS", f"Invalid data_offsets for tensor '{name}'.")
        start, end = offsets
        if start < 0 or end < start or end > data_len:
            raise SafetensorsValidationError(
                "INVALID_OFFSETS",
                f"Tensor '{name}' offsets [{start}, {end}) out of bounds for data length {data_len}.",
            )
        expected_sz = _expected_nbytes(dtype, shape)
        if (end - start) != expected_sz:
            raise SafetensorsValidationError(
                "SIZE_MISMATCH",
                f"Tensor '{name}' byte span ({end - start}) != expected {expected_sz} for {dtype} {shape}.",
            )
        ranges.append((start, end, name))
        dtypes_seen.add(dtype)
        tensors[name] = (dtype, shape)

    ranges.sort(key=lambda x: (x[0], x[1]))
    for i in range(1, len(ranges)):
        prev_end = ranges[i - 1][1]
        cur_start = ranges[i][0]
        if cur_start < prev_end:
            raise SafetensorsValidationError(
                "OVERLAPPING_OFFSETS",
                f"Tensor '{ranges[i][2]}' overlaps '{ranges[i - 1][2]}'.",
            )

    # --- LoRA-specific structural checks ---
    a_keys: dict[str, list[int]] = {}
    b_keys: dict[str, list[int]] = {}
    convention = ""

    for name, (_, shape) in tensors.items():
        if "lora_A" in name:
            convention = convention or "lora_A/lora_B"
            base = name.split("lora_A")[0]
            a_keys[base] = shape
        elif "lora_B" in name:
            convention = convention or "lora_A/lora_B"
            base = name.split("lora_B")[0]
            b_keys[base] = shape
        elif "lora_down" in name:
            convention = convention or "lora_down/lora_up"
            base = name.split("lora_down")[0]
            a_keys[base] = shape
        elif "lora_up" in name:
            convention = convention or "lora_down/lora_up"
            base = name.split("lora_up")[0]
            b_keys[base] = shape

    if not a_keys and not b_keys:
        raise SafetensorsValidationError(
            "NOT_A_LORA_ADAPTER",
            "No recognized LoRA tensor pairs (lora_A/lora_B or lora_down/lora_up) found; full model weights are rejected.",
        )

    missing_b = sorted(set(a_keys) - set(b_keys))
    missing_a = sorted(set(b_keys) - set(a_keys))
    if missing_a or missing_b:
        raise SafetensorsValidationError(
            "UNPAIRED_LORA_TENSORS",
            f"Incomplete LoRA pairs (missing_A={len(missing_a)}, missing_B={len(missing_b)}).",
        )

    ranks: set[int] = set()
    for base in a_keys:
        sa = a_keys[base]
        sb = b_keys[base]
        if len(sa) < 2 or len(sb) < 2:
            raise SafetensorsValidationError("INVALID_LORA_DIM", f"LoRA pair '{base}' must be at least 2D.")
        rank_a = sa[0]
        rank_b = sb[1]
        if rank_a != rank_b or rank_a <= 0:
            raise SafetensorsValidationError(
                "INCONSISTENT_RANK",
                f"LoRA pair '{base}' has mismatched inner ranks ({rank_a} vs {rank_b}).",
            )
        ranks.add(rank_a)

    if len(ranks) > 1:
        raise SafetensorsValidationError(
            "INCONSISTENT_RANK",
            f"LoRA adapter mixes multiple ranks across layers: {sorted(ranks)}.",
        )

    validation_state = "format_validated"
    if expected_architecture and expected_architecture in ARCH_TARGET_MARKERS:
        markers = ARCH_TARGET_MARKERS[expected_architecture]
        matched = sum(1 for k in a_keys if any(m in k for m in markers))
        if matched == 0:
            raise SafetensorsValidationError(
                "INCOMPATIBLE_ARCHITECTURE",
                f"No LoRA target modules match expected architecture '{expected_architecture}'.",
            )
        validation_state = "architecture_validated"

    return SafetensorsSummary(
        byte_size=file_size,
        header_bytes=header_len,
        tensor_count=len(tensors),
        dtypes=sorted(dtypes_seen),
        metadata=metadata,
        lora_pair_count=len(a_keys),
        ranks=sorted(ranks),
        convention=convention,
        validation_state=validation_state,
    )
