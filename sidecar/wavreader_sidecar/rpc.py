from dataclasses import asdict, is_dataclass
from typing import Any, Callable, Dict, Optional

from .argos_model import ArgosError
from .deepl import DeepLError
from .facade import CoreFacade
from .llm import LLMError
from .paper import PaperError

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
PAPER_ERROR = -32000


def error_response(request_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def _result_response(request_id: Any, result: Any) -> Dict[str, Any]:
    payload = asdict(result) if is_dataclass(result) else result
    return {"jsonrpc": "2.0", "id": request_id, "result": payload}


class RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def response(self, request_id: Any) -> Dict[str, Any]:
        return error_response(request_id, self.code, self.message)


def _require_string(params: Dict[str, Any], name: str) -> str:
    value = params.get(name)
    if not isinstance(value, str) or not value:
        raise RpcError(INVALID_PARAMS, f"缺少 {name} 参数")
    return value


def _optional_string(params: Dict[str, Any], name: str) -> str:
    value = params.get(name)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RpcError(INVALID_PARAMS, f"{name} 必须是字符串")
    return value


def _generate_progress(
    notify: Optional[Callable[[Dict[str, Any]], None]],
) -> Optional[Callable[[int, int, str], None]]:
    if notify is None:
        return None

    def progress(done: int, total: int, message: str) -> None:
        notify({"done": done, "total": total, "message": message})

    return progress


def _dispatch(
    facade: CoreFacade,
    method: str,
    params: Dict[str, Any],
    notify: Optional[Callable[[Dict[str, Any]], None]],
) -> Any:
    if method == "open_paper":
        return facade.open_paper(_require_string(params, "path"))
    if method == "test_connection":
        engine = params.get("engine", "deepl")
        key = params.get("key")
        model_dir = params.get("model_dir")
        base_url = params.get("base_url")
        model = params.get("model")
        if not isinstance(engine, str):
            raise RpcError(INVALID_PARAMS, "engine 必须是字符串")
        if not isinstance(key, str):
            raise RpcError(INVALID_PARAMS, "缺少 key 参数")
        if model_dir is not None and not isinstance(model_dir, str):
            raise RpcError(INVALID_PARAMS, "model_dir 必须是字符串")
        if base_url is not None and not isinstance(base_url, str):
            raise RpcError(INVALID_PARAMS, "base_url 必须是字符串")
        if model is not None and not isinstance(model, str):
            raise RpcError(INVALID_PARAMS, "model 必须是字符串")
        return facade.test_connection(
            engine,
            key,
            model_dir=model_dir,
            base_url=base_url or "",
            model=model or "",
        )
    if method == "ensure_argos_model":
        archive = _require_string(params, "archive")
        model_dir = _require_string(params, "model_dir")
        if notify:
            notify({"done": 0, "total": 0, "message": "正在准备离线模型…"})
        info = facade.ensure_argos_model(archive, model_dir)
        if notify:
            notify(
                {
                    "done": 0,
                    "total": 0,
                    "message": f"离线模型已就绪（en→zh {info.version}）",
                }
            )
        return info
    if method == "translation_status":
        argos_model_dir = params.get("argos_model_dir")
        return facade.translation_status(
            path=_require_string(params, "path"),
            engine=_require_string(params, "engine"),
            target_language=_require_string(params, "target_language"),
            cache_root=_require_string(params, "cache_dir"),
            argos_model_dir=argos_model_dir
            if isinstance(argos_model_dir, str) and argos_model_dir
            else None,
            model=_optional_string(params, "model"),
        )
    if method == "export_translation":
        translated_path = params.get("translated_path")
        argos_model_dir = params.get("argos_model_dir")
        return facade.export_translation(
            path=_require_string(params, "path"),
            destination=_require_string(params, "destination"),
            engine=_require_string(params, "engine"),
            target_language=_require_string(params, "target_language"),
            cache_root=_require_string(params, "cache_dir"),
            translated_path=translated_path
            if isinstance(translated_path, str) and translated_path
            else None,
            argos_model_dir=argos_model_dir
            if isinstance(argos_model_dir, str) and argos_model_dir
            else None,
            model=_optional_string(params, "model"),
        )
    if method == "generate_translation":
        path = _require_string(params, "path")
        engine = _require_string(params, "engine")
        target_language = _require_string(params, "target_language")
        cache_root = _require_string(params, "cache_dir")
        key = params.get("key", "")
        source = params.get("source_language")
        argos_archive = params.get("argos_archive")
        argos_model_dir = params.get("argos_model_dir")
        base_url = _optional_string(params, "base_url")
        model = _optional_string(params, "model")
        return facade.generate_translation(
            path=path,
            engine=engine,
            target_language=target_language,
            cache_root=cache_root,
            key=key if isinstance(key, str) else "",
            base_url=base_url,
            model=model,
            source_language=source if isinstance(source, str) and source else None,
            concurrency=int(params.get("concurrency", 4)),
            min_font_size=float(params.get("min_font_size", 6.0)),
            progress=_generate_progress(notify),
            argos_archive=argos_archive
            if isinstance(argos_archive, str) and argos_archive
            else None,
            argos_model_dir=argos_model_dir
            if isinstance(argos_model_dir, str) and argos_model_dir
            else None,
        )
    raise RpcError(METHOD_NOT_FOUND, f"未知方法：{method}")


def handle_request(
    facade: CoreFacade,
    request: Dict[str, Any],
    notify: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}
    try:
        if not isinstance(method, str):
            raise RpcError(INVALID_REQUEST, "无效的请求")
        if not isinstance(params, dict):
            raise RpcError(INVALID_PARAMS, "参数必须是对象")
        result = _dispatch(facade, method, params, notify)
    except RpcError as exc:
        return exc.response(request_id)
    except (PaperError, DeepLError, ArgosError, LLMError) as exc:
        return error_response(request_id, PAPER_ERROR, str(exc))
    except Exception as exc:
        return error_response(request_id, INTERNAL_ERROR, f"内部错误：{exc}")
    return _result_response(request_id, result)
