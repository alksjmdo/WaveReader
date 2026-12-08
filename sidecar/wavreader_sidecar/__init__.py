from .engines import ConnectionResult
from .facade import CoreFacade
from .paper import PageInfo, PaperError, PaperInfo, TextBlock
from .translate import BlockFailure, TranslationResult

__all__ = [
    "BlockFailure",
    "ConnectionResult",
    "CoreFacade",
    "PageInfo",
    "PaperError",
    "PaperInfo",
    "TextBlock",
    "TranslationResult",
]
