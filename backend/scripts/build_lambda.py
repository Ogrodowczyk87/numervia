"""Build and verify the local Lambda deployment package using Docker."""

import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
BUILD = BACKEND / "build"
DESTINATION = BUILD / "lambda-next"

IMAGE = "public.ecr.aws/lambda/python:3.14"

def install_dependencies(package: Path) -> None:
    subprocess.run(
        [
            "docker", "run", "--rm",
            "--platform", "linux/amd64",
            "--mount",
            (
                f"type=bind,source={BACKEND / 'requirements-lambda.lock.txt'},"
                "target=/tmp/requirements.txt,readonly"
            ),
            "--mount",
            f"type=bind,source={package},target=/output",
            "--entrypoint", "python",
            IMAGE,
            "-m", "pip", "install",
            "--no-cache-dir",
            "--no-compile",
            "--requirement", "/tmp/requirements.txt",
            "--target", "/output",
        ],
        check=True,
    )


def copy_application(package: Path) -> None:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", "backend/app"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )

    sources = [
        ROOT / filename.decode()
        for filename in result.stdout.split(b"\0")
        if filename and Path(filename.decode()).suffix == ".py"
    ]

    if not sources or any(not source.is_file() for source in sources):
        raise RuntimeError("Tracked application files are missing")

    for source in sources:
        target = package / source.relative_to(BACKEND)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    print(f"Copied {len(sources)} Python application files.")

def verify_package(package: Path) -> None:
    verification = BACKEND / "scripts" / "verify_lambda.py"

    subprocess.run(
        [
            "docker", "run", "--rm",
            "--platform", "linux/amd64",
            "--network", "none",
            "--mount",
            f"type=bind,source={package},target=/var/task,readonly",
            "--mount",
            (
                f"type=bind,source={verification},"
                "target=/tmp/verify_lambda.py,readonly"
            ),
            "--workdir", "/var/task",
            "--env", "PYTHONPATH=/var/task",
            "--entrypoint", "python",
            IMAGE,
            "-B", "/tmp/verify_lambda.py",
        ],
        check=True,
    )

def main() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="lambda-build-",
        dir=BUILD,
    ) as temporary:
        workspace = Path(temporary)
        package = workspace / "package"
        package.mkdir()

        print("Installing Lambda dependencies...", flush=True)
        install_dependencies(package)

        print("Copying application code...", flush=True)
        copy_application(package)

        print("Verifying Lambda package...", flush=True)
        verify_package(package)

        previous = workspace / "previous"

        if DESTINATION.exists():
            DESTINATION.rename(previous)

        try:
            package.rename(DESTINATION)
        except OSError:
            if previous.exists():
                previous.rename(DESTINATION)
            raise

    print("Verified package ready: backend/build/lambda-next")


if __name__ == "__main__":
    main()
