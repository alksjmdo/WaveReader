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
# Table cells holding model/architecture names stay in the source language.
# Rule: a short (<=40 chars) source-language identifier with no sentence
# punctuation, starting with a camel-case model token plus an optional
# number/letter-number variant (ResNet 18, MobileNet V2), followed only by
# '+' separators, upper-case acronyms (with trailing footnote marks such as
# CBAM† or CBAM* stripped before matching), footnote marks, or short
# parenthetical codes such as (gc*). No lower-case English words of length
# >=3 are allowed outside the model token and parentheses.
IDENTIFIER_MAX_CHARS = 40
IDENTIFIER_SENTENCE_PUNCTUATION = frozenset(".:;!?")
IDENTIFIER_FOOTNOTE_MARKS = frozenset("†‡*")
IDENTIFIER_FOOTNOTE_MARK_CHARS = "".join(sorted(IDENTIFIER_FOOTNOTE_MARKS))
IDENTIFIER_MODEL_PATTERN = re.compile(
    r"^[A-Z][a-z]+(?:[A-Z][a-z0-9]*)+(?:\s+[A-Z]?\d+)?"
)
IDENTIFIER_PARENTHETICAL_PATTERN = re.compile(r"\([A-Za-z0-9*+\-_/]{1,12}\)")
IDENTIFIER_ACRONYM_PATTERN = re.compile(r"^[A-Z][A-Z0-9-]{0,11}$")


def looks_like_citation(text: str) -> bool:
    return bool(CITATION_PATTERN.match(text.strip()))


def looks_like_numeric(text: str) -> bool:
    return bool(NUMERIC_CELL_PATTERN.match(text.strip()))


def looks_like_identifier(text: str) -> bool:
    candidate = text.strip()
    if not candidate or len(candidate) > IDENTIFIER_MAX_CHARS:
        return False
    if any(char in IDENTIFIER_SENTENCE_PUNCTUATION for char in candidate):
        return False
    if any(
        ord(char) > 127 and char not in IDENTIFIER_FOOTNOTE_MARKS
        for char in candidate
    ):
        return False
    match = IDENTIFIER_MODEL_PATTERN.match(candidate)
    if not match:
        return False
    remainder = IDENTIFIER_PARENTHETICAL_PATTERN.sub(" ", candidate[match.end():])
    if "(" in remainder or ")" in remainder:
        return False
    tokens = remainder.replace("+", " + ").split()
    for token in tokens:
        if token == "+":
            continue
        token = token.strip(IDENTIFIER_FOOTNOTE_MARK_CHARS)
        if not token:
            continue
        if IDENTIFIER_ACRONYM_PATTERN.match(token):
            continue
        return False
    return True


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
    if looks_like_identifier(text):
        return False
    if looks_like_formula(text):
        return False
    if looks_like_code(block):
        return False
    return True
