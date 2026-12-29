"""Install the playground SDK download in an isolated environment and exercise it."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from apps.playground.backend.service import build_sdk_zip


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="applied-ai-sdk-check-") as directory:
        root = Path(directory).resolve()
        with zipfile.ZipFile(io.BytesIO(build_sdk_zip())) as archive:
            for member in archive.infolist():
                if not (root / member.filename).resolve().is_relative_to(root):
                    raise ValueError("Unsafe SDK archive path")
            archive.extractall(root)
        environment = root / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        package = root / "applied-ai-sdk"
        # Isolate from the checkout and from the runner's Python import paths.
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        subprocess.run(
            [str(python), "-m", "pip", "install", str(package)], cwd=root, env=env, check=True
        )
        subprocess.run(
            [
                str(python),
                "-I",
                "-c",
                "from applied_ai import AppliedAIClient, MockProvider; "
                "assert AppliedAIClient(MockProvider(), 'mock-model').ask('hello').text "
                "== 'Mock response'",
            ],
            cwd=root,
            env=env,
            check=True,
        )
    print("SDK ZIP installs and runs in a clean environment")


if __name__ == "__main__":
    main()
