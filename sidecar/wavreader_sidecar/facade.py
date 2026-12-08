from typing import Optional

from .deepl import DeepLError, create_engine
from .engines import ConnectionResult, TranslationEngine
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

    def test_connection(self, engine: str, key: str) -> ConnectionResult:
        try:
            target = self._engine if self._engine is not None else create_engine(engine, key)
            return target.test_connection()
        except DeepLError as exc:
            return ConnectionResult(False, str(exc))

    def generate_translation(
        self,
        *,
        path: str,
        engine: str,
        target_language: str,
        cache_root: str,
        key: str = "",
        source_language: Optional[str] = None,
        concurrency: int = 4,
        min_font_size: float = 6.0,
        progress=None,
    ) -> TranslationResult:
        engine_impl = self._engine if self._engine is not None else create_engine(engine, key)
        return run_translation(
            path=path,
            engine=engine,
            engine_impl=engine_impl,
            target_language=target_language,
            cache_root=cache_root,
            source_language=source_language,
            concurrency=concurrency,
            min_font_size=min_font_size,
            progress=progress,
        )

    def translation_status(
        self,
        *,
        path: str,
        engine: str,
        target_language: str,
        cache_root: str,
    ) -> CacheStatus:
        return lookup_status(
            path=path,
            engine=engine,
            target_language=target_language,
            cache_root=cache_root,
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
    ) -> str:
        return run_export(
            path=path,
            destination=destination,
            engine=engine,
            target_language=target_language,
            cache_root=cache_root,
            translated_path=translated_path,
        )
