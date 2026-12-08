from wavreader_sidecar.classify import is_translatable
from wavreader_sidecar.paper import TextBlock


def block(text: str, fonts=("Helvetica",)) -> TextBlock:
    return TextBlock(0, (0.0, 0.0, 1.0, 1.0), text, tuple(fonts), 11.0)


def test_table_caption_is_translatable():
    assert is_translatable(block("Table 2: Results across all benchmarks."))


def test_formula_is_not_translatable():
    assert not is_translatable(block("E = mc^2 + 3x - 2y"))


def test_code_font_is_not_translatable():
    assert not is_translatable(block("x = compute(y)", fonts=("Courier New",)))


def test_bracketed_citation_is_not_translatable():
    assert not is_translatable(block("[12]"))
