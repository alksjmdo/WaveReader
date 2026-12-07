from wavreader_sidecar import CoreFacade


def test_test_connection_uses_injected_engine(stub_engine):
    facade = CoreFacade(engine=stub_engine)

    result = facade.test_connection("deepl", "ignored")

    assert result.ok is True
    assert stub_engine.connection_checks == 1


def test_test_connection_reports_missing_key():
    facade = CoreFacade()

    result = facade.test_connection("deepl", "")

    assert result.ok is False
    assert "密钥" in result.detail


def test_test_connection_reports_reserved_llm_engine():
    facade = CoreFacade()

    result = facade.test_connection("llm", "key")

    assert result.ok is False
    assert "LLM" in result.detail
