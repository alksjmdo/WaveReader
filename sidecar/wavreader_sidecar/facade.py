from typing import Optional

from .argos_model import (
    ARGOS_ENGINE,
    ArgosError,
    cache_identity,
    ensure_argos_model,
    inspect_model,
)
from .deepl import DeepLError, create_engine
from .engines import ConnectionResult, TranslationEngine
from .llm import LLMError, llm_engine_id
from .paper import PaperInfo, extract_paper
from .translate import CacheStatus, TranslationResult
from .translate import export_translation as run_export
from .translate import generate_translation as run_translation
from .translate import translation_status as lookup_status


class CoreFacade:
    """The single seam the Rust shell calls over JSON-RPC."""

    def __init__(self, engine: Optional[TranslationEngine] = None) -> None:
        self._engine = engine

    def open_paper(self, path: str) -> PaperInfo:
        return extract_paper(path)

    def ensure_argos_model(self, archive: str, model_dir: str):
        return ensure_argos_model(archive, model_dir)

    def test_connection(
        self,
        engine: str,
        key: str,
        model_dir: Optional[str] = None,
        base_url: str = "",
        model: str = "",
    ) -> ConnectionResult:
        try:
            if self._engine is not None:
                target = self._engine
            else:
                target = create_engine(
                    engine,
                    key,
                    model_dir=model_dir,
                    base_url=base_url,
                    model=model,
                )
            return target.test_connection()
        except (DeepLError, ArgosError, LLMError) as exc:
            return ConnectionResult(False, str(exc))

    def generate_translation(
        self,
        *,
        path: str,
        engine: str,
        target_language: str,
        cache_root: str,
        key: str = "",
        base_url: str = "",
        model: str = "",
        source_language: Optional[str] = None,
        concurrency: int = 4,
        min_font_size: float = 6.0,
        progress=None,
        argos_archive: Optional[str] = None,
        argos_model_dir: Optional[str] = None,
    ) -> TranslationResult:
        engine_id = engine
        if engine == ARGOS_ENGINE:
            if not argos_model_dir:
                raise ArgosError("未找到离线模型目录，请重新安装 WaveReader")
            if progress:
                progress(0, 0, "正在准备离线模型…")
            info = (
                ensure_argos_model(argos_archive, argos_model_dir)
                if argos_archive
                else inspect_model(argos_model_dir)
            )
            engine_id = cache_identity(info.version)
            engine_impl = (
                self._engine
                if self._engine is not None
                else create_engine(ARGOS_ENGINE, model_dir=str(info.path))
            )
            concurrency = 1
            if progress:
                progress(0, 0, f"离线模型已就绪（en→zh {info.version}）")
        elif engine == "llm":
            engine_impl = (
                self._engine
                if self._engine is not None
                else create_engine(
                    engine, key, base_url=base_url, model=model
                )
            )
            effective_model = model or getattr(engine_impl, "model", "")
            engine_id = llm_engine_id(effective_model)
        else:
            engine_impl = (
                self._engine if self._engine is not None else create_engine(engine, key)
            )
        return run_translation(
            path=path,
            engine=engine_id,
            engine_impl=engine_impl,
            target_language=target_language,
            cache_root=cache_root,
            source_language=source_language,
            concurrency=concurrency,
            min_font_size=min_font_size,
            progress=progress,
            engine_name=engine,
            model=model,
        )

    def translation_status(
        self,
        *,
        path: str,
        engine: str,
        target_language: str,
        cache_root: str,
        argos_model_dir: Optional[str] = None,
        model: Optional[str] = None,
    ) -> CacheStatus:
        return lookup_status(
            path=path,
            engine=engine,
            target_language=target_language,
            cache_root=cache_root,
            argos_model_dir=argos_model_dir,
            model=model or getattr(self._engine, "model", None),
        )

    def export_translation(
        self,
        *,
        path: str,
        destination: str,
        engine: str,
        target_language: str,
        cache_root: str,
        translated_path: Optional[str] = None,
        argos_model_dir: Optional[str] = None,
        model: Optional[str] = None,
    ) -> str:
        return run_export(
            path=path,
            destination=destination,
            engine=engine,
            target_language=target_language,
            cache_root=cache_root,
            translated_path=translated_path,
            argos_model_dir=argos_model_dir,
            model=model or getattr(self._engine, "model", None),
        )
