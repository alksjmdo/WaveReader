from typing import List, Protocol, Tuple


class TranslationEngine(Protocol):
    def translate(self, text: str, target_language: str, source_language: str) -> str:
        ...


class StubEngine:
    """Deterministic engine used by tests until the DeepL adapter lands."""

    def __init__(self) -> None:
        self.calls: List[Tuple[str, str, str]] = []

    def translate(self, text: str, target_language: str, source_language: str) -> str:
        self.calls.append((text, target_language, source_language))
        return f"[{target_language}] {text}"
