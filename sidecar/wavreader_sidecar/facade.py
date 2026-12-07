from typing import Callable, Optional

from .deepl import DeepLError, create_engine
from .engines import ConnectionResult, TranslationEngine
from .paper import PaperInfo, extract_paper

EngineFactory = Callable[[str, str], TranslationEngine]


class CoreFacade:
    """The single seam the Rust shell calls over JSON-RPC."""

    def __init__(
        self,
        engine: Optional[TranslationEngine] = None,
        engine_factory: Optional[EngineFactory] = None,
    ) -> None:
        self._engine = engine
        self._engine_factory = engine_factory or create_engine

    def open_paper(self, path: str) -> PaperInfo:
        return extract_paper(path)

    def test_connection(self, engine: str, key: str) -> ConnectionResult:
        try:
            target = self._engine if self._engine is not None else self._engine_factory(engine, key)
            return target.test_connection()
        except DeepLError as exc:
            return ConnectionResult(False, str(exc))
