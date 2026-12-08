import json
import zipfile
from pathlib import Path

import pytest

from wavreader_sidecar.argos_model import (
    ArgosError,
    cache_identity,
    ensure_argos_model,
    inspect_model,
)


def write_model_tree(root: Path, version: str = "1.9", from_code: str = "en", to_code: str = "zh") -> None:
    (root / "model").mkdir(parents=True, exist_ok=True)
    (root / "metadata.json").write_text(
        json.dumps(
            {
                "package_version": version,
                "argos_version": "1.9.0",
                "from_code": from_code,
                "to_code": to_code,
            }
        ),
        encoding="utf-8",
    )
    (root / "model" / "config.json").write_text("{}", encoding="utf-8")
    (root / "model" / "model.bin").write_bytes(b"fake-bin")
    (root / "model" / "shared_vocabulary.json").write_text("{}", encoding="utf-8")
    (root / "sentencepiece.model").write_bytes(b"fake-sp")


def build_archive(
    path: Path,
    version: str = "1.9",
    from_code: str = "en",
    to_code: str = "zh",
    root_name: str = "translate-en_zh-1_9",
) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            f"{root_name}/metadata.json",
            json.dumps(
                {
                    "package_version": version,
                    "argos_version": "1.9.0",
                    "from_code": from_code,
                    "to_code": to_code,
                }
            ),
        )
        archive.writestr(f"{root_name}/model/config.json", "{}")
        archive.writestr(f"{root_name}/model/model.bin", b"fake-bin")
        archive.writestr(f"{root_name}/model/shared_vocabulary.json", "{}")
        archive.writestr(f"{root_name}/sentencepiece.model", b"fake-sp")
    return path


def test_inspect_model_reports_version(tmp_path):
    model_dir = tmp_path / "1.9"
    write_model_tree(model_dir)

    info = inspect_model(str(model_dir))

    assert info.version == "1.9"
    assert Path(info.path) == model_dir


def test_inspect_model_missing_directory_reports_chinese_error(tmp_path):
    with pytest.raises(ArgosError) as excinfo:
        inspect_model(str(tmp_path / "missing"))

    assert "离线模型" in str(excinfo.value)


def test_inspect_model_wrong_version_reports_mismatch(tmp_path):
    model_dir = tmp_path / "1.9"
    write_model_tree(model_dir, version="2.0")

    with pytest.raises(ArgosError) as excinfo:
        inspect_model(str(model_dir))

    assert "版本" in str(excinfo.value)


def test_inspect_model_corrupt_metadata_reports_error(tmp_path):
    model_dir = tmp_path / "1.9"
    write_model_tree(model_dir)
    (model_dir / "metadata.json").write_text("{not json", encoding="utf-8")

    with pytest.raises(ArgosError) as excinfo:
        inspect_model(str(model_dir))

    assert "离线模型" in str(excinfo.value)


def test_ensure_extracts_fresh_archive_atomically(tmp_path):
    archive = build_archive(tmp_path / "model.argosmodel")
    model_dir = tmp_path / "appdata" / "argos" / "en_zh" / "1.9"

    info = ensure_argos_model(str(archive), str(model_dir))

    assert info.version == "1.9"
    assert (model_dir / "metadata.json").exists()
    assert (model_dir / "model" / "model.bin").read_bytes() == b"fake-bin"
    leftovers = [p for p in model_dir.parent.iterdir() if p.name.startswith(".argos-")]
    assert leftovers == []


def test_ensure_is_idempotent(tmp_path):
    archive = build_archive(tmp_path / "model.argosmodel")
    model_dir = tmp_path / "appdata" / "1.9"
    ensure_argos_model(str(archive), str(model_dir))
    marker = model_dir / "keep.txt"
    marker.write_text("kept", encoding="utf-8")

    info = ensure_argos_model(str(archive), str(model_dir))

    assert info.version == "1.9"
    assert marker.read_text(encoding="utf-8") == "kept"


def test_ensure_missing_archive_reports_error(tmp_path):
    with pytest.raises(ArgosError) as excinfo:
        ensure_argos_model(str(tmp_path / "missing.argosmodel"), str(tmp_path / "1.9"))

    assert "找不到离线模型" in str(excinfo.value)


def test_ensure_corrupt_archive_reports_error(tmp_path):
    archive = tmp_path / "broken.argosmodel"
    archive.write_bytes(b"not a zip")

    with pytest.raises(ArgosError) as excinfo:
        ensure_argos_model(str(archive), str(tmp_path / "1.9"))

    assert "损坏" in str(excinfo.value)
    assert not (tmp_path / "1.9").exists()


def test_ensure_wrong_version_reports_error_and_leaves_no_target(tmp_path):
    archive = build_archive(tmp_path / "model.argosmodel", version="2.0")
    model_dir = tmp_path / "1.9"

    with pytest.raises(ArgosError) as excinfo:
        ensure_argos_model(str(archive), str(model_dir))

    assert "版本" in str(excinfo.value)
    assert not model_dir.exists()


def test_ensure_rejects_archive_for_other_language_pair(tmp_path):
    archive = build_archive(tmp_path / "model.argosmodel", from_code="de")

    with pytest.raises(ArgosError) as excinfo:
        ensure_argos_model(str(archive), str(tmp_path / "1.9"))

    assert "英文" in str(excinfo.value)


def test_cache_identity_includes_model_version():
    assert cache_identity("1.9") == "argos-en-zh@1.9"
