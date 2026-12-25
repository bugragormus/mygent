"""Phase 6.7C security & dataset versioning tests (M5–M8, M16)."""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.storage.safetensors_validator import SafetensorsValidationError, validate_safetensors_lora


def _build_safetensors(tensors: dict[str, tuple[str, list[int], bytes]], metadata: dict | None = None) -> bytes:
    header: dict = {}
    if metadata:
        header["__metadata__"] = metadata
    body = bytearray()
    for name, (dtype, shape, raw) in tensors.items():
        start = len(body)
        body.extend(raw)
        end = len(body)
        header[name] = {"dtype": dtype, "shape": shape, "data_offsets": [start, end]}
    header_bytes = json.dumps(header).encode("utf-8")
    return struct.pack("<Q", len(header_bytes)) + header_bytes + bytes(body)


def _valid_lora_bytes(prefix: str = "layers.0.attention.to_q", rank: int = 4, conv: str = "ab") -> bytes:
    if conv == "ab":
        a_name, b_name = f"{prefix}.lora_A.weight", f"{prefix}.lora_B.weight"
    else:
        a_name, b_name = f"{prefix}.lora_down.weight", f"{prefix}.lora_up.weight"
    # F16 = 2 bytes/elem
    a_raw = b"\x00" * (rank * 8 * 2)
    b_raw = b"\x00" * (8 * rank * 2)
    return _build_safetensors(
        {a_name: ("F16", [rank, 8], a_raw), b_name: ("F16", [8, rank], b_raw)},
        metadata={"format": "pt"},
    )


def _minimal_png(w: int = 32, h: int = 32, rgb: tuple[int, int, int] = (20, 40, 80)) -> bytes:
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token="phase67c-token",
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.01,
    )


HEADERS = {"Authorization": "Bearer phase67c-token"}


def test_safetensors_validator_positive_and_negative_cases(tmp_path: Path) -> None:
    # 1. Valid lora_A/lora_B for z-image-turbo
    good = tmp_path / "valid_ab.safetensors"
    good.write_bytes(_valid_lora_bytes("layers.0.attention.to_q", rank=4, conv="ab"))
    summary = validate_safetensors_lora(good, expected_architecture="s3-dit-z-image-turbo")
    assert summary.validation_state == "architecture_validated"
    assert summary.lora_pair_count == 1
    assert summary.ranks == [4]

    # 2. Valid lora_down/lora_up for flux2
    good_du = tmp_path / "valid_du.safetensors"
    good_du.write_bytes(_valid_lora_bytes("transformer_blocks.0.attn.to_q", rank=8, conv="du"))
    s_du = validate_safetensors_lora(good_du, expected_architecture="flux2-klein-4b")
    assert s_du.convention == "lora_down/lora_up"
    assert s_du.ranks == [8]

    # 3. Arbitrary fake bytes rejected
    fake = tmp_path / "fake.safetensors"
    fake.write_bytes(b"SAFE-TEST-PAYLOAD")
    with pytest.raises(SafetensorsValidationError):
        validate_safetensors_lora(fake)

    # 4. Invalid header length
    bad_len = tmp_path / "bad_len.safetensors"
    bad_len.write_bytes(struct.pack("<Q", 99999999) + b"{}")
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(bad_len)
    assert exc.value.code in {"INVALID_HEADER_LENGTH", "TRUNCATED_HEADER"}

    # 5. Invalid JSON header
    bad_json = tmp_path / "bad_json.safetensors"
    raw = b"{not-json"
    bad_json.write_bytes(struct.pack("<Q", len(raw)) + raw)
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(bad_json)
    assert exc.value.code == "INVALID_HEADER_JSON"

    # 6. Truncated tensor data
    trunc = tmp_path / "trunc.safetensors"
    trunc.write_bytes(_valid_lora_bytes()[:-4])
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(trunc)
    assert exc.value.code == "INVALID_OFFSETS"

    # 7. Overlapping offsets
    hdr = json.dumps({
        "layers.0.attention.to_q.lora_A.weight": {"dtype": "F16", "shape": [2, 2], "data_offsets": [0, 8]},
        "layers.0.attention.to_q.lora_B.weight": {"dtype": "F16", "shape": [2, 2], "data_offsets": [4, 12]},
    }).encode("utf-8")
    overlap = tmp_path / "overlap.safetensors"
    overlap.write_bytes(struct.pack("<Q", len(hdr)) + hdr + b"\x00" * 16)
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(overlap)
    assert exc.value.code == "OVERLAPPING_OFFSETS"

    # 8. Unsupported dtype
    bad_dt = tmp_path / "bad_dt.safetensors"
    bad_dt.write_bytes(_build_safetensors({"layers.0.attention.to_q.lora_A.weight": ("C128", [1, 1], b"\x00" * 16)}))
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(bad_dt)
    assert exc.value.code == "UNSUPPORTED_DTYPE"

    # 9. Missing LoRA pair
    unpaired = tmp_path / "unpaired.safetensors"
    unpaired.write_bytes(_build_safetensors({"layers.0.attention.to_q.lora_A.weight": ("F16", [4, 8], b"\x00" * 64)}))
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(unpaired)
    assert exc.value.code == "UNPAIRED_LORA_TENSORS"

    # 10. Inconsistent rank across layers
    mix = tmp_path / "mix_rank.safetensors"
    mix.write_bytes(
        _build_safetensors({
            "layers.0.attention.to_q.lora_A.weight": ("F16", [4, 8], b"\x00" * 64),
            "layers.0.attention.to_q.lora_B.weight": ("F16", [8, 4], b"\x00" * 64),
            "layers.0.attention.to_k.lora_A.weight": ("F16", [8, 8], b"\x00" * 128),
            "layers.0.attention.to_k.lora_B.weight": ("F16", [8, 8], b"\x00" * 128),
        })
    )
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(mix)
    assert exc.value.code == "INCONSISTENT_RANK"

    # 11. Incompatible architecture
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(good, expected_architecture="flux2-klein-4b")
    assert exc.value.code == "INCOMPATIBLE_ARCHITECTURE"

    # 12. Full model weights submitted as LoRA rejected
    full_w = tmp_path / "full.safetensors"
    full_w.write_bytes(_build_safetensors({"layers.0.attention.to_q.weight": ("F16", [8, 8], b"\x00" * 128)}))
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(full_w)
    assert exc.value.code == "NOT_A_LORA_ADAPTER"

    # 13. Symlink rejected
    sym = tmp_path / "sym.safetensors"
    sym.symlink_to(good)
    with pytest.raises(SafetensorsValidationError) as exc:
        validate_safetensors_lora(sym)
    assert exc.value.code == "SYMLINK_REJECTED"


def test_lora_integrity_tamper_detection_and_dataset_immutable_versions(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01))
    client = TestClient(app)

    # Register valid LoRA, then tamper with file -> integrity check fails
    lf = tmp_path / "mila.safetensors"
    lf.write_bytes(_valid_lora_bytes("layers.0.attention.to_q", rank=4, conv="ab"))
    reg = client.post(
        "/loras",
        headers=HEADERS,
        json={
            "name": "Mila Valid",
            "file_path": str(lf),
            "base_model_id": "z-image-turbo-q4",
            "base_architecture": "s3-dit-z-image-turbo",
        },
    )
    assert reg.status_code == 201
    lora_id = reg.json()["id"]
    assert reg.json()["commercial_allowed"] is False
    assert reg.json()["metadata"]["safetensors_validation"]["validation_state"] == "architecture_validated"
    assert reg.json()["metadata"]["safetensors_validation"]["inference_verified"] is False

    # Corrupt file after registration
    lf.write_bytes(_valid_lora_bytes("layers.0.attention.to_q", rank=8, conv="ab"))
    ok, msg = app.state.repo.lora.verify_lora_integrity(lora_id)
    assert ok is False
    assert "SHA-256" in msg

    # Dataset immutable snapshot + split leakage prevention + real header dims
    ds = client.post("/datasets", headers=HEADERS, json={"name": "DS Imm", "trigger_token": "tok"}).json()
    p_train = tmp_path / "t.png"
    p_val = tmp_path / "v.png"
    p_train.write_bytes(_minimal_png(48, 32, (1, 2, 3)))
    p_val.write_bytes(_minimal_png(32, 32, (9, 8, 7)))

    # Client lies about dimensions (9999x9999) — server must store real 48x32
    it1 = client.post(
        f"/datasets/{ds['id']}/items",
        headers=HEADERS,
        json={"image_path": str(p_train), "width": 9999, "height": 9999, "split": "train", "caption": "cap1"},
    )
    assert it1.status_code == 201
    assert it1.json()["width"] == 48 and it1.json()["height"] == 32

    it2 = client.post(
        f"/datasets/{ds['id']}/items",
        headers=HEADERS,
        json={"image_path": str(p_val), "split": "validation", "caption": "cap_val"},
    )
    assert it2.status_code == 201

    # Cross-split duplicate rejected
    dup = client.post(
        f"/datasets/{ds['id']}/items",
        headers=HEADERS,
        json={"image_path": str(p_train), "split": "held_out_eval"},
    )
    assert dup.status_code == 400
    assert "train" in dup.json()["detail"]

    # Snapshot immutable version
    snap = client.post(f"/datasets/{ds['id']}/snapshot", headers=HEADERS)
    assert snap.status_code == 201
    snap_v = snap.json()["version"]

    # Mutate caption after snapshot
    client.patch(f"/datasets/{ds['id']}/items/{it1.json()['id']}", headers=HEADERS, json={"caption": "cap_modified"})
    # Snapshot must preserve original "cap1"
    vers = client.get(f"/datasets/{ds['id']}/versions", headers=HEADERS).json()
    snap_item = [x for x in vers[0]["manifest"] if x["id"] == it1.json()["id"]][0]
    assert snap_item["caption"] == "cap1"

    # Training manifest must exclude validation split
    tm = client.get(f"/datasets/{ds['id']}/training-manifest?version={snap_v}", headers=HEADERS).json()
    assert tm["train_item_count"] == 1
    assert tm["items"][0]["split"] == "train"

    # Readiness endpoint reports real blockers and pause_resume_supported=False
    rd = client.get("/training/readiness", headers=HEADERS).json()
    assert rd["pause_resume_supported"] is False
    assert isinstance(rd["blockers"], list)
