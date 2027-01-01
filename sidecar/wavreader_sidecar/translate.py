import json
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

import fitz

from . import cache as cache_store
from .argos_model import ARGOS_ENGINE, ArgosError, cache_identity, inspect_model
from .classify import is_translatable
from .engines import TranslationEngine
from .paper import PaperError, TextBlock, blocks_from_document, detect_source_language
from .rebuild import build_translated

Progress = Optional[Callable[[int, int, str], None]]

REBUILD_FORMAT = 3
BUILD_MARKER = "build.json"


@dataclass(frozen=True)
class BlockFailure:
    page_index: int
    text: str
    error: str


@dataclass(frozen=True)
class TranslationResult:
    translated_path: Optional[str]
    page_count: int
    total_blocks: int
    translated_blocks: int
    cached_blocks: int
    clipped_blocks: int
    failures: List[BlockFailure]
    complete: bool


@dataclass(frozen=True)
class CacheStatus:
    cached: bool
    translated_path: Optional[str]
    needs_rebuild: bool = False


def _build_format(directory: Path) -> Optional[int]:
    marker = directory / BUILD_MARKER
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    value = data.get("format")
    return value if isinstance(value, int) else None


def _argos_cache_key(engine: str, model_dir: Optional[str]) -> Optional[str]:
    if engine != ARGOS_ENGINE:
        return engine
    if not model_dir:
        return None
    try:
        info = inspect_model(model_dir)
    except ArgosError:
        if Path(model_dir).exists():
            raise
        return None
    return cache_identity(info.version)


def translation_status(
    *,
    path: str,
    engine: str,
    target_language: str,
    cache_root: str,
    argos_model_dir: Optional[str] = None,
) -> CacheStatus:
    cache_engine = _argos_cache_key(engine, argos_model_dir)
    if cache_engine is None:
        return CacheStatus(False, None)
    try:
        identifier = cache_store.paper_id(path)
    except OSError:
        return CacheStatus(False, None)
    directory = cache_store.cache_dir(cache_root, identifier, cache_engine, target_language)
    output = directory / "translated.pdf"
    if output.exists():
        if _build_format(directory) == REBUILD_FORMAT:
            return CacheStatus(True, str(output))
        return CacheStatus(False, None, True)
    return CacheStatus(False, None)


def export_translation(
    *,
    path: str,
    destination: str,
    engine: str,
    target_language: str,
    cache_root: str,
    translated_path: Optional[str] = None,
    argos_model_dir: Optional[str] = None,
) -> str:
    cached = translated_path
    if cached is None:
        status = translation_status(
            path=path,
            engine=engine,
            target_language=target_language,
            cache_root=cache_root,
            argos_model_dir=argos_model_dir,
        )
        cached = status.translated_path if status.cached else None
    if not cached or not Path(cached).exists():
        raise PaperError("尚无可导出的译文，请先生成译文")
    try:
        shutil.copyfile(cached, destination)
    except OSError as exc:
        raise PaperError(f"无法写入文件：{exc}") from exc
    return destination


def generate_translation(
    *,
    path: str,
    engine: str,
    engine_impl: TranslationEngine,
    target_language: str,
    cache_root: str,
    source_language: Optional[str] = None,
    concurrency: int = 4,
    min_font_size: float = 6.0,
    progress: Progress = None,
    engine_name: Optional[str] = None,
) -> TranslationResult:
    is_argos = (engine_name or engine) == ARGOS_ENGINE
    if is_argos and target_language != "zh-CN":
        raise PaperError("Argos 离线引擎仅支持译成简体中文（zh-CN）")
    try:
        doc = fitz.open(path)
    except Exception as exc:
        raise PaperError(f"无法打开该 PDF：{exc}") from exc
    try:
        blocks = blocks_from_document(doc)
        page_count = doc.page_count
        source = source_language or detect_source_language(
            "\n".join(block.text for block in blocks)
        )
        if is_argos and source.lower() not in ("en", "unknown", "auto"):
            raise PaperError(
                f"Argos 离线引擎仅支持英文原文，当前检测为 {source}。"
                "请改用 DeepL，或选择英文原文。"
            )
        translatable = [block for block in blocks if is_translatable(block)]
        total = len(translatable)

        directory = cache_store.cache_dir(
            cache_root, cache_store.paper_id(path), engine, target_language
        )
        directory.mkdir(parents=True, exist_ok=True)
        blocks_file = cache_store.blocks_path(directory)
        stored = cache_store.load_blocks(blocks_file)

        entries = [
            (block, cache_store.block_key(block.text, engine, target_language, source))
            for block in translatable
        ]
        blocks_by_key: Dict[str, List[TextBlock]] = {}
        for block, key in entries:
            blocks_by_key.setdefault(key, []).append(block)

        cached = sum(1 for _, key in entries if key in stored)
        pending_keys = [key for key in blocks_by_key if key not in stored]
        if progress:
            progress(cached, total, f"缓存命中 {cached} 段")

        failures: List[BlockFailure] = []
        lock = threading.Lock()
        done = cached
        if pending_keys:
            with ThreadPoolExecutor(max_workers=max(1, int(concurrency))) as pool:
                futures = {
                    pool.submit(
                        engine_impl.translate,
                        blocks_by_key[key][0].text,
                        target_language,
                        source,
                    ): key
                    for key in pending_keys
                }
                for future in as_completed(futures):
                    key = futures[future]
                    sample = blocks_by_key[key][0]
                    try:
                        translated = future.result()
                    except Exception as exc:
                        failures.append(BlockFailure(sample.page_index, sample.text, str(exc)))
                    else:
                        with lock:
                            stored[key] = translated
                            cache_store.save_blocks(blocks_file, stored)
                    done += len(blocks_by_key[key])
                    if progress:
                        progress(done, total, f"已翻译 {done} / {total} 段")

        translated_blocks = sum(1 for _, key in entries if key in stored)
        if failures:
            return TranslationResult(
                None, page_count, total, translated_blocks, cached, 0, failures, False
            )

        translations = [
            (block, stored[key]) for block, key in entries if key in stored
        ]
        translations.extend(
            (block, block.text) for block in blocks if block.drop_cap
        )
        clipped = build_translated(doc, translations, target_language, min_font_size)
        output = directory / "translated.pdf"
        tmp = directory / "translated.tmp.pdf"
        try:
            doc.subset_fonts()
        except Exception:
            pass
        doc.save(str(tmp))
        tmp.replace(output)
        (directory / BUILD_MARKER).write_text(
            json.dumps({"format": REBUILD_FORMAT}), encoding="utf-8"
        )
        return TranslationResult(
            str(output), page_count, total, translated_blocks, cached, clipped, [], True
        )
    finally:
        doc.close()
