import ast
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
            out.append(n.module)
    return out


def test_pure_modules_have_no_forbidden_imports() -> None:
    for pkg in PURE:
        for f in (SRC / pkg).rglob("*.py"):
            for imp in _imports(f):
                assert not any(imp == b or imp.startswith(b + ".") for b in FORBIDDEN), (
                    f"{f}: {imp}"
                )
