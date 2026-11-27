import ast
import re
from pathlib import Path

from postloop.learning.schema import SCHEMA, text_key
from postloop.web.texts.de import TEXTS

FORBIDDEN = [
    "token",
    "api",
    "scope",
    "modell-id",
    "prompt",
    "json",
    "oauth",
    "webhook",
    "container",
    "endpoint",
]
SRC = Path(__file__).parents[2] / "src/postloop"
TEMPLATES = SRC / "web/templates"


def test_no_forbidden_words_in_visible_texts() -> None:
    for key, text in TEXTS.items():
        if key.startswith(("details.", "advanced.")):
            continue
        for w in FORBIDDEN:
            assert not re.search(rf"\b{re.escape(w)}", text, re.I), f"{key}: forbidden word {w!r}"


def _python_keys(path: Path) -> list[str]:
    """Catalog keys in Python code: t("..."), UserFacingError(what, tried, todo), render(error=...).
    shortcut: a key handed over any other way is not seen; add the pattern here when one appears."""
    found: list[ast.expr] = []
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Call):
            name = getattr(n.func, "id", getattr(n.func, "attr", ""))
            found += n.args[:1] if name == "t" else n.args[:3] if name == "UserFacingError" else []
            found += [k.value for k in n.keywords if name == "render" and k.arg == "error"]
    return [a.value for a in found if isinstance(a, ast.Constant) and isinstance(a.value, str)]


def test_every_used_key_exists() -> None:
    for f in TEMPLATES.glob("*.html"):
        for key in re.findall(r"""\bt\(["']([^"']+)["']""", f.read_text()):
            assert key in TEXTS, f"{f.name}: missing text key {key}"
    for f in SRC.rglob("*.py"):
        for key in _python_keys(f):
            assert key in TEXTS, f"{f.name}: missing text key {key}"


def test_every_schema_value_has_a_german_word() -> None:
    for feature, values in SCHEMA.items():
        for value in values:
            assert text_key(feature, value) in TEXTS
