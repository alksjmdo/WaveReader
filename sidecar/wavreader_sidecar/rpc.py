from dataclasses import asdict, is_dataclass
from typing import Any, Dict

from .facade import CoreFacade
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


def _dispatch(facade: CoreFacade, method: str, params: Dict[str, Any]) -> Any:
    if method == "open_paper":
        path = params.get("path")
        if not isinstance(path, str) or not path:
            raise RpcError(INVALID_PARAMS, "缺少 path 参数")
        return facade.open_paper(path)
    if method == "test_connection":
        engine = params.get("engine", "deepl")
        key = params.get("key")
        if not isinstance(engine, str):
            raise RpcError(INVALID_PARAMS, "engine 必须是字符串")
        if not isinstance(key, str):
            raise RpcError(INVALID_PARAMS, "缺少 key 参数")
        return facade.test_connection(engine, key)
    raise RpcError(METHOD_NOT_FOUND, f"未知方法：{method}")


def handle_request(facade: CoreFacade, request: Dict[str, Any]) -> Dict[str, Any]:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}
    try:
        if not isinstance(method, str):
            raise RpcError(INVALID_REQUEST, "无效的请求")
        if not isinstance(params, dict):
            raise RpcError(INVALID_PARAMS, "参数必须是对象")
        result = _dispatch(facade, method, params)
    except RpcError as exc:
        return exc.response(request_id)
    except PaperError as exc:
        return error_response(request_id, PAPER_ERROR, str(exc))
    except Exception as exc:
        return error_response(request_id, INTERNAL_ERROR, f"内部错误：{exc}")
    return _result_response(request_id, result)
