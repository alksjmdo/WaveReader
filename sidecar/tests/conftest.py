import fitz
import pytest

from argos_helpers import write_model_tree
from wavreader_sidecar.engines import StubEngine
from wavreader_sidecar.facade import CoreFacade

PARAGRAPH_ONE = (
    "The transformer architecture has become a dominant approach in natural "
    "language processing. It relies entirely on attention mechanisms and "
    "removes recurrence, which lets models train in parallel and scale to "
    "very large datasets."
)
PARAGRAPH_TWO = (
    "In this paper we study how well these models generalize to unseen tasks. "
    "We evaluate several benchmarks and report consistent improvements over "
    "strong baselines across multiple settings."
)
PARAGRAPH_THREE = (
    "Our experiments suggest that careful data curation matters as much as "
    "model size, and we discuss the implications for future research."
)


def _write_text_paper(path: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(72, 72, 523, 190), PARAGRAPH_ONE, fontsize=11, fontname="helv")
    page.insert_textbox(fitz.Rect(72, 280, 523, 400), PARAGRAPH_TWO, fontsize=11, fontname="helv")
    second = doc.new_page(width=595, height=842)
    second.insert_textbox(fitz.Rect(72, 72, 523, 210), PARAGRAPH_THREE, fontsize=11, fontname="helv")
    doc.save(path)
    doc.close()


def _write_scanned_paper(path: str) -> None:
    doc = fitz.open()
    for _ in range(2):
        page = doc.new_page(width=595, height=842)
        pix = fitz.Pixmap(fitz.csGRAY, fitz.IRect(0, 0, 200, 260), 0)
        pix.clear_with(180)
        page.insert_image(fitz.Rect(72, 72, 523, 700), pixmap=pix)
    doc.save(path)
    doc.close()


@pytest.fixture(scope="session")
def text_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "text_paper.pdf"
    _write_text_paper(str(path))
    return str(path)


@pytest.fixture(scope="session")
def scanned_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "scanned_paper.pdf"
    _write_scanned_paper(str(path))
    return str(path)


FORMULA = "E = mc^2 + 3x - 2y"
CAPTION = "Figure 1: The proposed pipeline architecture."
CODE = "def main():\n    return 42"
CITATION = "[12]"


def _write_rich_paper(path: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(72, 72, 523, 150), PARAGRAPH_ONE, fontsize=11, fontname="helv")
    page.insert_textbox(fitz.Rect(72, 180, 523, 210), FORMULA, fontsize=11, fontname="helv")
    page.insert_textbox(fitz.Rect(72, 230, 523, 260), CAPTION, fontsize=11, fontname="helv")
    second = doc.new_page(width=595, height=842)
    second.insert_textbox(fitz.Rect(72, 72, 523, 150), PARAGRAPH_TWO, fontsize=11, fontname="helv")
    second.insert_textbox(fitz.Rect(72, 180, 523, 220), CODE, fontsize=9, fontname="cour")
    second.insert_textbox(fitz.Rect(72, 235, 140, 265), CITATION, fontsize=11, fontname="helv")
    pix = fitz.Pixmap(fitz.csGRAY, fitz.IRect(0, 0, 120, 160), 0)
    pix.clear_with(120)
    second.insert_image(fitz.Rect(220, 320, 420, 560), pixmap=pix)
    doc.save(path)
    doc.close()


def _write_tiny_paper(path: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(72, 72, 120, 92), "Hi there", fontsize=9, fontname="helv")
    doc.save(path)
    doc.close()


@pytest.fixture(scope="session")
def rich_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "rich_paper.pdf"
    _write_rich_paper(str(path))
    return str(path)


@pytest.fixture(scope="session")
def tiny_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "tiny_paper.pdf"
    _write_tiny_paper(str(path))
    return str(path)


def _write_duplicate_paper(path: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(72, 72, 523, 110), "Hello duplicate world.", fontsize=11, fontname="helv")
    page.insert_textbox(fitz.Rect(72, 140, 523, 180), "Hello duplicate world.", fontsize=11, fontname="helv")
    doc.save(path)
    doc.close()


@pytest.fixture(scope="session")
def duplicate_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "duplicate_paper.pdf"
    _write_duplicate_paper(str(path))
    return str(path)


STYLE_PARAGRAPH = (
    "Alpha serif paragraph with several words to wrap across lines so "
    "alignment and spacing can be observed clearly in the rebuilt page for "
    "comparison. Additional sentences keep this paragraph long enough that "
    "the source occupies several lines while the translation still has room "
    "to keep its original font size."
)
STYLE_HEADING = "Centered Sans Heading"
STYLE_ITALIC = "Beta italic serif emphasis line."


def _write_styled_paper(path: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(
        fitz.Rect(72, 72, 523, 180),
        STYLE_PARAGRAPH,
        fontname="tiro",
        fontsize=11,
        color=(0.1, 0.2, 0.7),
        lineheight=1.4,
    )
    page.insert_textbox(
        fitz.Rect(72, 220, 523, 260),
        STYLE_HEADING,
        fontname="hebo",
        fontsize=20,
        align=fitz.TEXT_ALIGN_CENTER,
    )
    page.insert_textbox(
        fitz.Rect(72, 300, 523, 340),
        STYLE_ITALIC,
        fontname="tiit",
        fontsize=12,
        color=(0.7, 0.1, 0.1),
    )
    doc.save(path)
    doc.close()


@pytest.fixture(scope="session")
def styled_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "styled_paper.pdf"
    _write_styled_paper(str(path))
    return str(path)


ROTATED_STAMP = "arXiv:2202.09741v5  [cs.CV]  11 Jul 2022"


def _write_rotated_paper(path: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(
        fitz.Rect(24, 120, 44, 420),
        ROTATED_STAMP,
        fontsize=11,
        fontname="helv",
        rotate=90,
    )
    doc.save(path)
    doc.close()


@pytest.fixture(scope="session")
def rotated_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("fixtures") / "rotated_paper.pdf"
    _write_rotated_paper(str(path))
    return str(path)


@pytest.fixture
def stub_engine() -> StubEngine:
    return StubEngine()


@pytest.fixture
def facade(stub_engine: StubEngine) -> CoreFacade:
    return CoreFacade(engine=stub_engine)


@pytest.fixture
def fake_argos_model(tmp_path) -> str:
    model = tmp_path / "argos-model" / "1.9"
    write_model_tree(model)
    return str(model)
