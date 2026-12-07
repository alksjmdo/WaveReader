from dataclasses import asdict, is_dataclass
from typing import Any, Dict

from .facade import CoreFacade
from .paper import PaperError


class RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def response(self, request_id: Any) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": self.code, "message": self.message},
        }


def _to_jsonable(value: Any) -> Any:
    return asdict(value) if is_dataclass(value) else value


def _dispatch(facade: CoreFacade, method: str, params: Dict[str, Any]) -> Any:
    if method == "open_paper":
        path = params.get("path")
        if not isinstance(path, str) or not path:
            raise RpcError(-32602, "缺少 path 参数")
        return facade.open_paper(path)
    raise RpcError(-32601, f"未知方法：{method}")


def handle_request(facade: CoreFacade, request: Dict[str, Any]) -> Dict[str, Any]:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}
    try:
        if not isinstance(method, str):
            raise RpcError(-32600, "无效的请求")
        if not isinstance(params, dict):
            raise RpcError(-32602, "参数必须是对象")
        result = _dispatch(facade, method, params)
    except RpcError as exc:
        return exc.response(request_id)
    except PaperError as exc:
        return RpcError(-32000, str(exc)).response(request_id)
    except Exception as exc:
        return RpcError(-32603, f"内部错误：{exc}").response(request_id)
    return {"jsonrpc": "2.0", "id": request_id, "result": _to_jsonable(result)}
