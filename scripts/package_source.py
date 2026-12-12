"""Create a source-only archive, excluding dependencies, local data and secrets."""
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {".venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache",
                "dist", "data", ".git", "htmlcov"}
EXCLUDE_FILES = {".env", ".coverage"}
EXCLUDE_SUFFIXES = {".log", ".pid", ".db", ".tsbuildinfo", ".pyc"}


def main():
    destination = ROOT.parent / "Relay_Order_Inventory_Platform.zip"
    count = 0
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for folder, directories, files in os.walk(ROOT):
            directories[:] = sorted(d for d in directories
                                    if d not in EXCLUDE_DIRS and not (Path(folder) / d).is_symlink())
            for filename in sorted(files):
                path = Path(folder) / filename
                if path.is_symlink() or filename in EXCLUDE_FILES or path.suffix in EXCLUDE_SUFFIXES:
                    continue
                archive.write(path, Path("order-inventory-platform") / path.relative_to(ROOT))
                count += 1
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        for required in ("README.md", "compose.yaml", "backend/app/main.py",
                         "frontend/package-lock.json", "scripts/dev.py"):
            assert "order-inventory-platform/" + required in names
        assert not any("/node_modules/" in name or "/.venv/" in name or name.endswith("/.env")
                       for name in names)
    print(f"Created {destination.name}: {count} source files, {destination.stat().st_size:,} bytes.")


if __name__ == "__main__":
    main()
