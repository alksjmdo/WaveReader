from dataclasses import dataclass
from typing import List, Protocol, Tuple


@dataclass(frozen=True)
class ConnectionResult:
    ok: bool
    detail: str


class TranslationEngine(Protocol):
    def test_connection(self) -> ConnectionResult:
        ...

    def translate(self, text: str, target_language: str, source_language: str) -> str:
        ...


class StubEngine:
    """Deterministic engine used by tests until the DeepL adapter lands."""

    def __init__(self) -> None:
        self.calls: List[Tuple[str, str, str]] = []
        self.connection_checks = 0

    def test_connection(self) -> ConnectionResult:
        self.connection_checks += 1
        return ConnectionResult(True, "stub 连接正常")

    def translate(self, text: str, target_language: str, source_language: str) -> str:
        self.calls.append((text, target_language, source_language))
        return f"[{target_language}] {text}"
