import ast
import re
import sys
from pathlib import Path

SRC = Path(__file__).parents[2] / "src/postloop"
PURE = ("domain", "learning")
# R10: pure modules import no db/models/web/adapters/services and no network or database libraries.
FORBIDDEN = {
    "postloop.db",
    "postloop.models",
    "postloop.web",
    "postloop.adapters",
    "postloop.services",
    "postloop.jobs",
    "sqlalchemy",
    "psycopg",
    "httpx",
    "requests",
    "boto3",
    "fastapi",
    "socket",
}


def _imports(path: Path) -> list[str]:
    out: list[str] = []
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            out += [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.append(n.module)  # "from a.b import c" may import the module a.b.c
            out += [f"{n.module}.{a.name}" for a in n.names]
    return out


def test_pure_modules_have_no_forbidden_imports() -> None:
    for pkg in PURE:
        for f in (SRC / pkg).rglob("*.py"):
            for imp in _imports(f):
                assert not any(imp == b or imp.startswith(b + ".") for b in FORBIDDEN), (
                    f"{f}: {imp}"
                )


def test_learning_imports_only_the_standard_library_and_numpy() -> None:
    # R10: the learning module runs without the rest of the application (M2-04).
    for f in (SRC / "learning").rglob("*.py"):
        for imp in _imports(f):
            top = imp.split(".")[0]
            assert top in sys.stdlib_module_names | {"numpy", "postloop"}, f"{f}: {imp}"
            assert top != "postloop" or imp.startswith("postloop.learning"), f"{f}: {imp}"


def test_database_session_is_committed_before_the_response() -> None:
    # Depends(get_db) without the scope commits after the response and opens a second
    # transaction next to the one of current_session (review finding F1).
    for f in SRC.rglob("*.py"):
        for use in re.findall(r"Depends\(\s*get_db[^)]*\)", f.read_text()):
            assert 'scope="function"' in use, f"{f}: {use}"


def test_models_are_reached_only_through_the_gateway() -> None:
    # R15: provider SDKs and provider adapters stay inside adapters/models; the rest of the code
    # gets the gateway from wiring.py and talks to the ModelGateway port.
    for f in SRC.rglob("*.py"):
        if "adapters/models" in f.as_posix():
            continue
        for imp in _imports(f):
            direct = imp.split(".")[0] in ("anthropic", "openai", "google") or imp.startswith(
                "postloop.adapters.models"
            )
            wiring = f.name == "wiring.py" and imp.startswith("postloop.adapters.models.gateway")
            assert not direct or wiring, f"{f}: {imp}"
