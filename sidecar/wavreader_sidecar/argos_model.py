import json
import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

ARGOS_ENGINE = "argos"
EXPECTED_VERSION = "1.9"
EXPECTED_FROM = "en"
EXPECTED_TO = "zh"

REQUIRED_FILES = (
    "metadata.json",
    "sentencepiece.model",
    "model/config.json",
    "model/model.bin",
    "model/shared_vocabulary.json",
)


class ArgosError(Exception):
    """The bundled offline model is unavailable or unusable."""


@dataclass(frozen=True)
class ModelInfo:
    version: str
    path: str


def cache_identity(version: str) -> str:
    return f"argos-en-zh@{version}"


def _metadata(path: Path) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ArgosError(f"离线模型不可用：无法读取 {path.name}") from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ArgosError(f"离线模型不可用：{path.name} 不是有效的 JSON") from exc
    if not isinstance(data, dict):
        raise ArgosError(f"离线模型不可用：{path.name} 格式不正确")
    return data


def inspect_model(model_dir: str) -> ModelInfo:
    root = Path(model_dir)
    if not root.is_dir():
        raise ArgosError(f"离线模型尚未准备：{model_dir}")

    metadata = _metadata(root / "metadata.json")
    version = str(metadata.get("package_version") or "")
    if not version:
        raise ArgosError("离线模型不可用：metadata.json 缺少 package_version")
    if version != EXPECTED_VERSION:
        raise ArgosError(
            f"离线模型版本不匹配：需要 {EXPECTED_VERSION}，实际 {version}，请重新安装"
        )
    if metadata.get("from_code") != EXPECTED_FROM or metadata.get("to_code") != EXPECTED_TO:
        raise ArgosError("离线模型语言不匹配：需要英文原文（en→zh）")

    missing = [name for name in REQUIRED_FILES if not (root / name).exists()]
    if missing:
        raise ArgosError(f"离线模型不完整：缺少 {', '.join(missing)}，请重新安装")
    return ModelInfo(version=version, path=str(root))


def _safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    for name in archive.namelist():
        member = Path(name)
        if member.is_absolute() or ".." in member.parts:
            raise ArgosError("离线模型文件已损坏：包含非法路径")
    archive.extractall(destination)


def _package_root(directory: Path) -> Path:
    entries = list(directory.iterdir())
    if len(entries) == 1 and entries[0].is_dir() and (entries[0] / "metadata.json").exists():
        return entries[0]
    return directory


def ensure_argos_model(archive: str, model_dir: str) -> ModelInfo:
    target = Path(model_dir)
    try:
        return inspect_model(str(target))
    except ArgosError:
        pass

    archive_path = Path(archive)
    if not archive_path.is_file():
        raise ArgosError(f"找不到离线模型文件：{archive}，请重新安装 WaveReader")

    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".argos-", dir=str(target.parent)))
    try:
        try:
            with zipfile.ZipFile(archive_path) as package:
                _safe_extract(package, staging)
        except zipfile.BadZipFile as exc:
            raise ArgosError("离线模型文件已损坏，请重新安装 WaveReader") from exc

        source = _package_root(staging)
        info = inspect_model(str(source))
        if target.exists():
            shutil.rmtree(target)
        os.replace(source, target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    return ModelInfo(version=info.version, path=str(target))
