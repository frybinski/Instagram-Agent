import re
from pathlib import Path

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
TEMPLATES = Path(__file__).parents[2] / "src/postloop/web/templates"


def test_no_forbidden_words_in_visible_texts() -> None:
    for key, text in TEXTS.items():
        if key.startswith(("details.", "advanced.")):
            continue
        for w in FORBIDDEN:
            assert not re.search(rf"\b{re.escape(w)}", text, re.I), f"{key}: forbidden word {w!r}"


def test_every_template_key_exists() -> None:
    for f in TEMPLATES.glob("*.html"):
        for key in re.findall(r't\("([^"]+)"', f.read_text()):
            assert key in TEXTS, f"{f.name}: missing text key {key}"
