"""Copy tracked Python application files into the prepared Lambda package."""

import shutil
import subprocess
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    backend = root / "backend"
    destination = backend / "build" / "lambda-next"

    if not destination.is_dir():
        raise SystemExit("Prepare backend/build/lambda-next dependencies first.")

    result = subprocess.run(
        ["git", "ls-files", "-z", "--", "backend/app"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    sources = [
        root / filename.decode()
        for filename in result.stdout.split(b"\0")
        if filename and Path(filename.decode()).suffix == ".py"
    ]

    if not sources or any(not source.is_file() for source in sources):
        raise SystemExit("Tracked application files are missing; check Git status.")

    for source in sources:
        target = destination / source.relative_to(backend)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    print(f"Copied {len(sources)} Python application files into lambda-next.")


if __name__ == "__main__":
    main()
