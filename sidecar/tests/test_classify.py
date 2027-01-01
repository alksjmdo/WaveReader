import pytest

from wavreader_sidecar.classify import (
    is_translatable,
    looks_like_formula,
    looks_like_identifier,
)
from wavreader_sidecar.paper import TextBlock


def block(text: str, fonts=("Helvetica",), font_size=11.0) -> TextBlock:
    return TextBlock(0, (0.0, 0.0, 1.0, 1.0), text, tuple(fonts), font_size)


def test_table_caption_is_translatable():
    assert is_translatable(block("Table 2: Results across all benchmarks."))


def test_formula_is_not_translatable():
    assert not is_translatable(block("E = mc^2 + 3x - 2y"))


def test_code_font_is_not_translatable():
    assert not is_translatable(block("x = compute(y)", fonts=("Courier New",)))


def test_bracketed_citation_is_not_translatable():
    assert not is_translatable(block("[12]"))


@pytest.mark.parametrize(
    "text",
    [
        (
            "Each input image is resized to 224×224 and fed into the global "
            "attention module to extract channel and spatial features."
        ),
        (
            "We train the model with SGD for 100 epochs, using a momentum of "
            "0.9 and a weight decay of 4 × 10−4."
        ),
        (
            "Our objective is to retain information across channel and spatial "
            "dimensions so that the refined features remain discriminative and "
            "the error rate stays ≤ the baseline reported in Table 2."
        ),
    ],
)
def test_prose_with_inline_math_is_translatable(text):
    assert is_translatable(block(text))


def test_displayed_equation_is_formula_and_not_translatable():
    text = "F2 = Mc(F1) ⊗F1 / (1) / F3 = Ms(F2) ⊗F2 / (2)"

    assert looks_like_formula(text)
    assert not is_translatable(block(text))


@pytest.mark.parametrize(
    "text",
    [
        "11.69M",
        "1.82G",
        "30.91",
        "11.12",
        "3.51M",
        "0.31G",
        "(1)",
        "4 × 10−4",
        "85.3%",
    ],
)
def test_numeric_and_unit_only_cells_are_not_translatable(text):
    assert not is_translatable(block(text))


@pytest.mark.parametrize(
    "text",
    [
        "ResNet 18",
        "ResNet 18†",
        "ResNet 50",
        "ResNet 50 + SE",
        "ResNet 50 + CBAM",
        "ResNet 18 + GAM (gc*)",
        "ResNet 18 + GAM (ch*sp)†",
        "ResNet 18 + CBAM†",
        "ResNet 18 + GAM†",
        "ResNet 50 + CBAM*",
        "ResNet 50 + CBAM†",
        "ResNet 18 + CBAM‡",
        "MobileNet V2",
        "MobileNet V2 + SE",
        "MobileNet V2 + CBAM",
    ],
)
def test_identifier_like_table_cells_are_not_translatable(text):
    assert looks_like_identifier(text)
    assert not is_translatable(block(text))


@pytest.mark.parametrize(
    "text",
    [
        "Architecture",
        "Parameters",
        "FLOPs",
        "Top-1 Error (%)",
        "Top-5 Error (%)",
        "The encoder maps the input features to a compact representation.",
    ],
)
def test_headers_and_plain_prose_are_not_identifiers(text):
    assert not looks_like_identifier(text)
    assert is_translatable(block(text))


@pytest.mark.parametrize(
    "text",
    [
        "ResNet 18 outperforms the baseline on all benchmarks.",
        "We compare ResNet 50 + CBAM with MobileNet V2 in Table 3.",
        "Our model adds GAM to MobileNet V2 and improves accuracy.",
    ],
)
def test_prose_containing_model_names_remains_translatable(text):
    assert not looks_like_identifier(text)
    assert is_translatable(block(text))


@pytest.mark.parametrize(
    "text",
    ["Channel Attention", "Spatial Attention", "permutation", "7x7 Conv"],
)
def test_tiny_figure_labels_are_not_translatable(text):
    assert not is_translatable(block(text, font_size=7.3))
    assert not is_translatable(block(text, font_size=4.4))


def test_eight_point_font_is_translatable():
    assert is_translatable(block("Channel Attention", font_size=8.0))
    assert is_translatable(block("Normal body text.", font_size=11.0))
