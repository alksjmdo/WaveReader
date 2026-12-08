import json
import sys

from .facade import CoreFacade
from .rpc import INVALID_REQUEST, PARSE_ERROR, error_response, handle_request


def _write_message(message: dict) -> None:
    text = json.dumps(message, ensure_ascii=False) + "\n"
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))
        buffer.flush()
    else:
        sys.stdout.write(text)
        sys.stdout.flush()


def _write_notification(payload: dict) -> None:
    _write_message({"jsonrpc": "2.0", "method": "progress", "params": payload})


def _iter_requests():
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is not None:
        for raw in buffer:
            yield raw.decode("utf-8", errors="replace").strip()
    else:
        for raw in sys.stdin:
            yield raw.strip()


def main() -> None:
    facade = CoreFacade()
    for line in _iter_requests():
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            response = error_response(None, PARSE_ERROR, "JSON 解析失败")
        else:
            if isinstance(request, dict):
                response = handle_request(facade, request, notify=_write_notification)
            else:
                response = error_response(None, INVALID_REQUEST, "无效的请求")
        _write_message(response)


if __name__ == "__main__":
    main()
