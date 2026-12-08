import re
import threading
from pathlib import Path
from typing import Callable, List, Optional

from .argos_model import ArgosError, inspect_model
from .engines import ConnectionResult

TARGET_LANGUAGE = "zh-CN"

_ABBREVIATIONS = {
    "mr.",
    "mrs.",
    "ms.",
    "dr.",
    "prof.",
    "sr.",
    "jr.",
    "st.",
    "vs.",
    "etc.",
    "al.",
    "fig.",
    "figs.",
    "eq.",
    "eqs.",
    "sec.",
    "secs.",
    "no.",
    "nos.",
    "cf.",
    "approx.",
    "inc.",
    "ltd.",
    "co.",
    "dept.",
    "univ.",
}

_CJK_PUNCTUATION = "，。！？；：、”）》】…"


def _needs_join(segment: str) -> bool:
    words = segment.rstrip().split()
    if not words:
        return False
    last = words[-1]
    if last.lower() in _ABBREVIATIONS:
        return True
    if re.fullmatch(r"[A-Z]\.", last):
        return True
    if re.fullmatch(r"(?:[A-Za-z]\.){2,}", last):
        return True
    return False


def split_sentences(text: str) -> List[str]:
    collapsed = re.sub(r"\s+", " ", text.strip())
    if not collapsed:
        return []
    raw = re.split(r"(?<=[.!?;])\s+", collapsed)
    sentences: List[str] = []
    for part in raw:
        part = part.strip()
        if not part:
            continue
        if sentences and _needs_join(sentences[-1]):
            sentences[-1] = f"{sentences[-1]} {part}"
        else:
            sentences.append(part)
    return sentences


def postprocess_text(text: str) -> str:
    text = re.sub(rf"\s+([{_CJK_PUNCTUATION}])", r"\1", text)
    text = re.sub(r"([，。！？；：、])\s+", r"\1", text)
    text = re.sub(r"([，。！？；：、”）》】])\1+", r"\1", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


class ArgosEngine:
    def __init__(
        self,
        model_dir: str,
        translator: Optional[Callable[[str], str]] = None,
    ) -> None:
        self._model_dir = model_dir
        self._injected_translator = translator
        self._sentencepiece = None
        self._translator = None
        self._lock = threading.Lock()

    def test_connection(self) -> ConnectionResult:
        try:
            info = inspect_model(self._model_dir)
        except ArgosError as exc:
            return ConnectionResult(False, str(exc))
        return ConnectionResult(True, f"模型已就绪（en→zh {info.version}）")

    def translate(self, text: str, target_language: str, source_language: str) -> str:
        self._check_languages(target_language, source_language)
        pieces = split_sentences(text)
        if not pieces:
            return ""
        with self._lock:
            if self._injected_translator is not None:
                translate_sentence = self._injected_translator
            else:
                self._load()
                translate_sentence = self._translate_one
            translated = "".join(translate_sentence(piece) for piece in pieces)
        return postprocess_text(translated)

    def _load(self) -> None:
        if self._translator is not None:
            return
        inspect_model(self._model_dir)
        import ctranslate2
        import sentencepiece

        root = Path(self._model_dir)
        try:
            self._sentencepiece = sentencepiece.SentencePieceProcessor(
                model_file=str(root / "sentencepiece.model")
            )
            self._translator = ctranslate2.Translator(str(root / "model"), device="cpu")
        except Exception as exc:
            self._sentencepiece = None
            self._translator = None
            raise ArgosError(f"离线模型加载失败：{exc}") from exc

    def _translate_one(self, sentence: str) -> str:
        tokens = self._sentencepiece.encode(sentence, out_type=str)
        if not tokens:
            return ""
        result = self._translator.translate_batch([tokens])[0]
        return self._sentencepiece.decode(result.hypotheses[0])

    def _check_languages(self, target_language: str, source_language: str) -> None:
        if (target_language or "").strip() != TARGET_LANGUAGE:
            raise ArgosError("Argos 离线引擎仅支持译成简体中文（zh-CN）")
        source = (source_language or "").strip().lower()
        if source and source not in ("en", "unknown", "auto"):
            raise ArgosError(
                f"Argos 离线引擎仅支持英文原文，当前源语言为 {source_language}。"
                "请改用 DeepL，或选择英文原文。"
            )
