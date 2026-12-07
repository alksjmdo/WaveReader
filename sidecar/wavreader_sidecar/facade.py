from typing import Optional

from .engines import TranslationEngine
from .paper import PaperInfo, extract_paper


class CoreFacade:
    """The single seam the Rust shell calls over JSON-RPC."""

    def __init__(self, engine: Optional[TranslationEngine] = None) -> None:
        self._engine = engine

    def open_paper(self, path: str) -> PaperInfo:
        return extract_paper(path)
