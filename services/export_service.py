import io
from pathlib import Path
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_ROOT_FILES = (
    "README.md",
    ".env.example",
    "docker-compose.yml",
    "package.json",
    "server.ts",
    ".gitignore",
)

ALLOWED_DIRS = ("frontend", "backend")

EXCLUDED_DIR_NAMES = {
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "dist",
    ".git",
    ".mypy_cache",
}

EXCLUDED_FILE_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".pyc", ".pyo", ".zip")
EXCLUDED_EXACT_FILES = {".env", ".env.local"}


def build_project_zip_bytes() -> bytes:
    """
    Packages the cleanly separated frontend/ and backend/ directories along with
    root orchestration files into an in-memory ZIP archive.
    Strictly excludes runtime secrets (.env), SQLite databases (*.db), virtualenvs, and build artifacts.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in ALLOWED_ROOT_FILES:
            fpath = PROJECT_ROOT / fname
            if fpath.is_file():
                zf.write(fpath, arcname=fname)

        for folder in ALLOWED_DIRS:
            root_dir = PROJECT_ROOT / folder
            if not root_dir.is_dir():
                continue
            for path in sorted(root_dir.rglob("*")):
                if not path.is_file():
                    continue
                rel_parts = path.relative_to(PROJECT_ROOT).parts
                if any(part in EXCLUDED_DIR_NAMES for part in rel_parts):
                    continue
                if path.name in EXCLUDED_EXACT_FILES or path.name.endswith(EXCLUDED_FILE_SUFFIXES):
                    continue
                zf.write(path, arcname="/".join(rel_parts))

    buffer.seek(0)
    return buffer.getvalue()
