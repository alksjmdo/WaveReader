def test_open_paper_reports_page_count(facade, text_paper):
    info = facade.open_paper(text_paper)

    assert info.page_count == 2


def test_open_paper_reports_text_blocks_per_page(facade, text_paper):
    info = facade.open_paper(text_paper)

    assert [page.text_block_count for page in info.pages] == [2, 1]


def test_open_paper_flags_text_paper_as_extractable(facade, text_paper):
    info = facade.open_paper(text_paper)

    assert info.text_extractable is True


def test_open_paper_flags_scanned_paper_as_not_extractable(facade, scanned_paper):
    info = facade.open_paper(scanned_paper)

    assert info.text_extractable is False
    assert [page.text_block_count for page in info.pages] == [0, 0]


def test_open_paper_detects_english_source_language(facade, text_paper):
    info = facade.open_paper(text_paper)

    assert info.source_language == "en"


def test_open_paper_reports_missing_file(facade, tmp_path):
    import pytest

    from wavreader_sidecar.paper import PaperError

    with pytest.raises(PaperError):
        facade.open_paper(str(tmp_path / "missing.pdf"))
