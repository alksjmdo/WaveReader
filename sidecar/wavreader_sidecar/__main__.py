import json
import sys

from .facade import CoreFacade
from .rpc import INVALID_REQUEST, PARSE_ERROR, error_response, handle_request


def _write_notification(payload: dict) -> None:
    message = {"jsonrpc": "2.0", "method": "progress", "params": payload}
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    facade = CoreFacade()
    for raw in sys.stdin:
        line = raw.strip()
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
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
