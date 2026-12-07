import json
import urllib.error

import pytest

from wavreader_sidecar.deepl import DeepLEngine, DeepLError


def make_transport(responses):
    calls = []

    def transport(method, url, headers, body):
        calls.append({"method": method, "url": url, "headers": headers, "body": body})
        return responses.pop(0)

    return transport, calls


def usage_response(count=10, limit=500000):
    return 200, json.dumps({"character_count": count, "character_limit": limit}).encode()


def test_test_connection_uses_free_host_for_fx_keys():
    transport, calls = make_transport([usage_response(42, 1000)])
    engine = DeepLEngine("secret:fx", transport=transport)

    result = engine.test_connection()

    assert result.ok is True
    assert calls[0]["url"] == "https://api-free.deepl.com/v2/usage"
    assert calls[0]["headers"]["Authorization"] == "DeepL-Auth-Key secret:fx"
    assert "42" in result.detail and "1000" in result.detail


def test_test_connection_uses_pro_host_for_regular_keys():
    transport, calls = make_transport([usage_response()])
    engine = DeepLEngine("secret", transport=transport)

    engine.test_connection()

    assert calls[0]["url"].startswith("https://api.deepl.com/v2/usage")


def test_test_connection_reports_invalid_key_clearly():
    transport, _ = make_transport([(403, b"")])
    engine = DeepLEngine("bad", transport=transport)

    result = engine.test_connection()

    assert result.ok is False
    assert "密钥" in result.detail


def test_translate_maps_target_language_and_pins_source():
    transport, calls = make_transport(
        [
            (
                200,
                json.dumps(
                    {"translations": [{"detected_source_language": "EN", "text": "你好"}]}
                ).encode(),
            )
        ]
    )
    engine = DeepLEngine("secret:fx", transport=transport)

    text = engine.translate("Hello", "zh-CN", "en")

    assert text == "你好"
    body = json.loads(calls[0]["body"])
    assert body == {"text": ["Hello"], "target_lang": "ZH", "source_lang": "EN"}


def test_translate_lets_engine_detect_source_when_auto():
    transport, calls = make_transport(
        [(200, json.dumps({"translations": [{"text": "你好"}]}).encode())]
    )
    engine = DeepLEngine("secret", transport=transport)

    engine.translate("Hello", "zh-CN", "auto")

    body = json.loads(calls[0]["body"])
    assert "source_lang" not in body


def test_translate_rejects_unsupported_target_language():
    transport, _ = make_transport([])
    engine = DeepLEngine("secret", transport=transport)

    with pytest.raises(DeepLError):
        engine.translate("Hello", "xx", "auto")


def test_test_connection_reports_network_failure():
    def transport(method, url, headers, body):
        raise urllib.error.URLError("no route to host")

    engine = DeepLEngine("secret", transport=transport)

    result = engine.test_connection()

    assert result.ok is False
    assert "网络" in result.detail


def test_translate_reports_network_failure():
    def transport(method, url, headers, body):
        raise urllib.error.URLError("no route to host")

    engine = DeepLEngine("secret", transport=transport)

    with pytest.raises(DeepLError) as excinfo:
        engine.translate("Hello", "zh-CN", "auto")

    assert "网络" in str(excinfo.value)
