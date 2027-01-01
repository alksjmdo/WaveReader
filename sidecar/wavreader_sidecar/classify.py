import re

from .paper import TextBlock

MATH_SYMBOLS = set("∫∑∏√≈≤≥±×÷∂∇∞⊗⊕⊙∘−≠∝∈∪∩")
MATH_OPERATORS = set("=+^_{}<>/−⊗⊕")
WEAK_MATH_CHARS = set("/")
MATH_CHARS = MATH_SYMBOLS | MATH_OPERATORS
MIN_TRANSLATABLE_FONT_SIZE = 8.0
CODE_FONTS = ("courier", "mono", "consolas", "menlo", "code", "typewriter", "lucida")
CODE_TOKENS = (
    "def ",
    "class ",
    "import ",
    "#include",
    "=>",
    "&&",
    "||",
    "();",
    "});",
    "return ",
    "function ",
    "</",
)
CITATION_PATTERN = re.compile(r"^[\[\(]?\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*[\]\)]?$")
_NUMBER = r"\d+(?:[.,]\d+)?(?:[eE][+\-−]?\d+)?"
_POWER_OF_TEN = r"10\s*(?:\^\s*)?[+\-−]\s*\d+"
_NUMERIC_FACTOR = r"(?:" + _POWER_OF_TEN + r"|" + _NUMBER + r")"
_NUMERIC_MULTIPLIER = r"\s*[×xX*·]\s*"
NUMERIC_CELL_PATTERN = re.compile(
    r"^\s*[\(\[\{]?\s*[+\-−±]?\s*"
    + _NUMERIC_FACTOR
    + r"(?:"
    + _NUMERIC_MULTIPLIER
    + _NUMERIC_FACTOR
    + r")*"
    + r"\s*(?:%|[MKGB])?\s*[\)\]\}]?\s*$"
)


def looks_like_citation(text: str) -> bool:
    return bool(CITATION_PATTERN.match(text.strip()))


def looks_like_numeric(text: str) -> bool:
    return bool(NUMERIC_CELL_PATTERN.match(text.strip()))


def looks_like_formula(text: str) -> bool:
    compact = "".join(text.split())
    if not compact:
        return False
    math_chars = sum(1 for char in compact if char in MATH_CHARS)
    if math_chars == 0:
        return False
    strong_math = any(
        char in MATH_CHARS and char not in WEAK_MATH_CHARS for char in compact
    )
    if not strong_math:
        return False
    density = math_chars / len(compact)
    long_words = sum(
        1 for word in text.split() if sum(char.isalpha() for char in word) >= 3
    )
    if long_words >= 6 and density < 0.25:
        return False
    if density >= 0.2 and math_chars >= 2:
        return True
    if density >= 0.2 and not long_words:
        return True
    operators = sum(
        1
        for char in compact
        if char in MATH_OPERATORS and char not in WEAK_MATH_CHARS
    )
    return operators >= 3 and len(text.split()) <= 10 and len(compact) <= 120


def looks_like_code(block: TextBlock) -> bool:
    fonts = " ".join(block.fonts).lower()
    if any(name in fonts for name in CODE_FONTS):
        return True
    return sum(token in block.text for token in CODE_TOKENS) >= 2


def is_translatable(block: TextBlock) -> bool:
    text = block.text.strip()
    if not text or block.drop_cap or block.decoration:
        return False
    if block.font_size < MIN_TRANSLATABLE_FONT_SIZE:
        return False
    if looks_like_citation(text):
        return False
    if looks_like_numeric(text):
        return False
    if looks_like_formula(text):
        return False
    if looks_like_code(block):
        return False
    return True
