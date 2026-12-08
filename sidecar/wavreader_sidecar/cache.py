import hashlib
import json
import os
from pathlib import Path
from typing import Dict


def paper_id(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:16]


def block_key(text: str, engine: str, target_language: str, source_language: str) -> str:
    raw = "\x1f".join((engine, target_language, source_language or "", text))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cache_dir(cache_root: str, paper: str, engine: str, target_language: str) -> Path:
    return Path(cache_root) / paper / engine / target_language


def blocks_path(directory: Path) -> Path:
    return directory / "blocks.json"


def load_blocks(path: Path) -> Dict[str, str]:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(key): str(value) for key, value in data.items()}


def save_blocks(path: Path, blocks: Dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / (path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(blocks, handle, ensure_ascii=False)
    os.replace(tmp, path)
