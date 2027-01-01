import json
import urllib.error
import urllib.request
from typing import Callable, Dict, Optional, Tuple

from .argos import ArgosEngine
from .argos_model import ARGOS_ENGINE, ArgosError
from .engines import ConnectionResult
from .llm import LLMEngine

FREE_HOST = "https://api-free.deepl.com"
PRO_HOST = "https://api.deepl.com"

TARGET_LANGUAGE_CODES = {
    "zh-CN": "ZH",
    "zh-TW": "ZH-HANT",
    "en": "EN-US",
    "ja": "JA",
    "ko": "KO",
    "fr": "FR",
    "de": "DE",
    "es": "ES",
    "ru": "RU",
}

HttpTransport = Callable[[str, str, Dict[str, str], Optional[bytes]], Tuple[int, bytes]]


class DeepLError(Exception):
    """A DeepL request could not be completed."""


def default_transport(
    method: str, url: str, headers: Dict[str, str], body: Optional[bytes]
) -> Tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _network_error(exc: OSError) -> str:
    return f"网络错误：{getattr(exc, 'reason', exc)}"


def _error_message(status: int) -> str:
    if status in (401, 403):
        return "DeepL 密钥无效或无权限，请检查后重试"
    if status == 456:
        return "DeepL 配额已用尽"
    if status == 429:
        return "DeepL 请求过于频繁，请稍后再试"
    return f"DeepL 返回错误（HTTP {status}）"


def target_language_code(target_language: str) -> str:
    try:
        return TARGET_LANGUAGE_CODES[target_language]
    except KeyError as exc:
        raise DeepLError(f"不支持的目标语言：{target_language}") from exc


class DeepLEngine:
    def __init__(self, key: str, transport: Optional[HttpTransport] = None) -> None:
        self._key = key
        self._transport = transport or default_transport

    def test_connection(self) -> ConnectionResult:
        try:
            status, body = self._transport(
                "GET", f"{self._host()}/v2/usage", self._headers(), None
            )
        except OSError as exc:
            return ConnectionResult(False, _network_error(exc))
        if status != 200:
            return ConnectionResult(False, _error_message(status))
        try:
            usage = json.loads(body)
            used = usage["character_count"]
            limit = usage["character_limit"]
        except (ValueError, KeyError):
            return ConnectionResult(False, "DeepL 返回了无法识别的数据")
        return ConnectionResult(True, f"连接成功：已用 {used} / {limit} 字符")

    def translate(self, text: str, target_language: str, source_language: str) -> str:
        payload = {"text": [text], "target_lang": target_language_code(target_language)}
        if source_language and source_language not in ("auto", "unknown"):
            payload["source_lang"] = source_language.upper()
        try:
            status, body = self._transport(
                "POST",
                f"{self._host()}/v2/translate",
                self._headers(),
                json.dumps(payload).encode("utf-8"),
            )
        except OSError as exc:
            raise DeepLError(_network_error(exc)) from exc
        if status != 200:
            raise DeepLError(_error_message(status))
        try:
            return json.loads(body)["translations"][0]["text"]
        except (ValueError, KeyError, IndexError) as exc:
            raise DeepLError("DeepL 返回了无法识别的译文") from exc

    def _host(self) -> str:
        return FREE_HOST if self._key.endswith(":fx") else PRO_HOST

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"DeepL-Auth-Key {self._key}",
            "Content-Type": "application/json",
        }


def create_engine(
    name: str,
    key: str = "",
    model_dir: Optional[str] = None,
    base_url: str = "",
    model: str = "",
):
    if name == "deepl":
        if not key.strip():
            raise DeepLError("请先填写 DeepL 密钥")
        return DeepLEngine(key)
    if name == ARGOS_ENGINE:
        if not model_dir:
            raise ArgosError("离线模型尚未准备，请重新安装 WaveReader")
        return ArgosEngine(model_dir)
    if name == "llm":
        return LLMEngine(base_url, model, key)
    raise DeepLError(f"未知翻译引擎：{name}")
