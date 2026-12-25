"""Phase 6.7B tests: LoRA Registry, Dataset Studio, multi-ref & LoRA adapter routing."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mflux import MfluxAdapter
from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import CommercialStatus, GenerationRequest, ModelRecord, ValidationStatus


def _minimal_png(w: int = 16, h: int = 16, rgb: tuple[int, int, int] = (40, 80, 160)) -> bytes:
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token="phase67b-test-token",
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.01,
    )


def _auth(token: str = "phase67b-test-token") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_mflux_build_command_supports_multiref_and_lora(tmp_path: Path) -> None:
    adapter = MfluxAdapter(cache_limit_gb=8)
    model = ModelRecord(
        id="flux2-klein-4b-q4",
        repo="mflux-community/flux2-klein-4b-mflux-q4",
        revision="794cd159538149ad9830848508c31f0ea7088e58",
        runtime="mflux",
        architecture="flux2-klein-4b",
        capabilities=["text-to-image", "image-edit"],
        quantization="q4",
        disk_bytes=1024,
        license="Apache-2.0",
        commercial_status=CommercialStatus.ALLOWED,
        validation_status=ValidationStatus.VALIDATED,
    )
    r1 = tmp_path / "ref1.png"
    r2 = tmp_path / "ref2.png"
    lora = tmp_path / "adapter.safetensors"
    for p in (r1, r2):
        p.write_bytes(_minimal_png())
    lora.write_bytes(b"fake-safetensors")
    req = GenerationRequest(model_id=model.id, prompt="portrait in green jacket", width=512, height=512, steps=4, seed=42)
    cmd, _ = adapter.build_command(
        model,
        req,
        tmp_path / "out.png",
        reference_image_paths=[r1, r2],
        lora_paths=[lora],
        lora_scales=[0.75],
        resolve_executable=False,
    )
    assert cmd[0] == "mflux-generate-flux2-edit"
    ip_idx = cmd.index("--image-paths")
    assert cmd[ip_idx + 1] == str(r1)
    assert cmd[ip_idx + 2] == str(r2)
    lp_idx = cmd.index("--lora-paths")
    assert cmd[lp_idx + 1] == str(lora)
    ls_idx = cmd.index("--lora-scales")
    assert cmd[ls_idx + 1] == "0.75"


def test_lora_registry_safetensors_only_restrictive_default_and_dependency_guard(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01))
    client = TestClient(app)

    # Non-safetensors rejected
    bad_file = tmp_path / "bad.pt"
    bad_file.write_bytes(b"pickle")
    resp = client.post(
        "/loras",
        headers=_auth(),
        json={
            "name": "Bad PT",
            "file_path": str(bad_file),
            "base_model_id": "z-image-turbo-q4",
            "base_architecture": "s3-dit-z-image-turbo",
        },
    )
    assert resp.status_code == 400

    # Create character so we can test dependency-safe deletion
    ch = client.post(
        "/characters",
        headers=_auth(),
        json={"name": "Mila Test", "is_synthetic": True, "consent_note": "synthetic"},
    ).json()

    good_file = tmp_path / "mila_v1.safetensors"
    import json, struct
    hdr = json.dumps({
        "layers.0.attention.to_q.lora_A.weight": {"dtype": "F16", "shape": [4, 8], "data_offsets": [0, 64]},
        "layers.0.attention.to_q.lora_B.weight": {"dtype": "F16", "shape": [8, 4], "data_offsets": [64, 128]},
    }).encode("utf-8")
    good_file.write_bytes(struct.pack("<Q", len(hdr)) + hdr + b"\x00" * 128)
    created = client.post(
        "/loras",
        headers=_auth(),
        json={
            "name": "Mila LoRA v1",
            "file_path": str(good_file),
            "base_model_id": "z-image-turbo-q4",
            "base_architecture": "s3-dit-z-image-turbo",
            "trigger_tokens": ["mygent_mila"],
            "character_id": ch["id"],
        },
    )
    assert created.status_code == 201
    lora = created.json()
    assert lora["commercial_allowed"] is False  # restrictive default!
    assert lora["adapter_format"] == "safetensors"
    assert len(lora["sha256"]) == 64

    # Dependency-safe delete must return 409 ADAPTER_IN_USE
    del_resp = client.delete(f"/loras/{lora['id']}", headers=_auth())
    assert del_resp.status_code == 409
    assert del_resp.json()["detail"]["code"] == "ADAPTER_IN_USE"

    # Unassign by updating empty string or archive still works
    patch_resp = client.patch(f"/loras/{lora['id']}", headers=_auth(), json={"archived": True, "recommended_strength": 0.65})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["archived"] is True
    assert patch_resp.json()["recommended_strength"] == 0.65


def test_dataset_studio_crud_splits_and_duplicate_rejection(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01))
    client = TestClient(app)

    ds_resp = client.post(
        "/datasets",
        headers=_auth(),
        json={
            "name": "Mila Dataset",
            "trigger_token": "mygent_mila",
            "rights_confirmed": True,
            "rights_note": "synthetic test",
            "commercial_allowed": True,
        },
    )
    assert ds_resp.status_code == 201
    ds = ds_resp.json()
    assert ds["version"] == 1

    img1 = tmp_path / "img1.png"
    img2 = tmp_path / "img2.png"
    img1.write_bytes(_minimal_png(16, 16, (10, 20, 30)))
    img2.write_bytes(_minimal_png(16, 16, (40, 50, 60)))

    it1 = client.post(
        f"/datasets/{ds['id']}/items",
        headers=_auth(),
        json={"image_path": str(img1), "width": 16, "height": 16, "split": "train", "caption": "mygent_mila portrait"},
    )
    assert it1.status_code == 201

    it2 = client.post(
        f"/datasets/{ds['id']}/items",
        headers=_auth(),
        json={"image_path": str(img2), "width": 16, "height": 16, "split": "validation"},
    )
    assert it2.status_code == 201

    # Duplicate SHA-256 rejected
    dup = client.post(
        f"/datasets/{ds['id']}/items",
        headers=_auth(),
        json={"image_path": str(img1), "width": 16, "height": 16, "split": "train"},
    )
    assert dup.status_code == 400
    assert "Duplicate" in dup.json()["detail"]

    # Invalid split rejected
    bad_split = client.post(
        f"/datasets/{ds['id']}/items",
        headers=_auth(),
        json={"image_path": str(img2), "width": 16, "height": 16, "split": "invalid_split"},
    )
    assert bad_split.status_code == 400

    # Manual caption update increments version
    upd = client.patch(
        f"/datasets/{ds['id']}/items/{it2.json()['id']}",
        headers=_auth(),
        json={"caption": "mygent_mila candid shot", "split": "held_out_eval"},
    )
    assert upd.status_code == 200
    assert upd.json()["split"] == "held_out_eval"

    ds_after = client.get(f"/datasets/{ds['id']}", headers=_auth()).json()
    assert ds_after["item_count"] == 2
    assert ds_after["splits"]["train"] == 1
    assert ds_after["splits"]["held_out_eval"] == 1
    assert ds_after["version"] > ds["version"]
