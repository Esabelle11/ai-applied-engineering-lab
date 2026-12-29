"""Stage the playground's static files for a separate frontend deployment.

This does not configure the /api proxy or make the application deployment-ready.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "apps" / "playground" / "frontend"


def build(output: Path) -> None:
    output = output.resolve()
    if FRONTEND.is_relative_to(output) or output.is_relative_to(FRONTEND):
        raise ValueError("Output must not contain the project or its source frontend")
    static = output / "static"
    static.mkdir(parents=True, exist_ok=True)
    for name, destination in (
        ("index.html", output / "index.html"),
        ("app.js", static / "app.js"),
        ("styles.css", static / "styles.css"),
    ):
        shutil.copyfile(FRONTEND / name, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "playground-frontend")
    args = parser.parse_args()
    build(args.output)
    print(f"Static frontend staged at {args.output}")
    print("Configure and verify the same-origin /api proxy before deployment.")


if __name__ == "__main__":
    main()
