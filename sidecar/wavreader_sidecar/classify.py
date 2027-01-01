import re

from .paper import TextBlock

MATH_SYMBOLS = set("∫∑∏√≈≤≥±×÷∂∇∞")
MATH_OPERATORS = set("=+^_{}")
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


def looks_like_citation(text: str) -> bool:
    return bool(CITATION_PATTERN.match(text.strip()))


def looks_like_formula(text: str) -> bool:
    compact = "".join(text.split())
    if not compact:
        return False
    if any(char in MATH_SYMBOLS for char in compact):
        return True
    operators = sum(1 for char in compact if char in MATH_OPERATORS)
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
    if looks_like_citation(text):
        return False
    if looks_like_formula(text):
        return False
    if looks_like_code(block):
        return False
    return True
