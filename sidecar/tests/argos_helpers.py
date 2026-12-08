import json
import zipfile
from pathlib import Path


def write_model_tree(
    root: Path,
    version: str = "1.9",
    from_code: str = "en",
    to_code: str = "zh",
) -> None:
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
