"""Package just the local app and its resources. No git or network operations."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent


def package(target):
    files = [
        root / "__main__.py",
        *sorted((root / "recheck").glob("*.py")),
        *[
            root / "recheck" / name
            for name in ["layout.html", "report.css", "start.html", "picker.swift"]
        ],
    ]
    with ZipFile(target, "x", compression=ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(root).as_posix())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination")
    package(parser.parse_args().destination)
