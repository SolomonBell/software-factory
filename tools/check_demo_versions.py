"""Run the offline walkthrough against one trusted wheel and local Python versions."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

DEMO = Path(__file__).with_name("check_demo.py").resolve()


def _run(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PIP_", "PYTHON"))}
    env.update(PIP_CONFIG_FILE=os.devnull, TMPDIR=str(root), HOME=str(root))
    return subprocess.run(
        args,
        cwd=root,
        env=env,
        capture_output=True,
        check=True,
        timeout=120,
        text=True,
        encoding="utf-8",
    ).stdout.strip()


def check(wheel, interpreter):
    executable = shutil.which(interpreter)
    if not executable:
        raise ValueError("interpreter unavailable")
    executable = os.path.abspath(executable)
    with TemporaryDirectory() as directory:
        root = Path(directory)
        version = _run(
            root,
            executable,
            "-I",
            "-c",
            "import sys; print(*sys.version_info[:3], sep='.')",
        )
        if tuple(map(int, version.split("."))) < (3, 11):
            raise ValueError("Python 3.11 or later required")
        _run(root, executable, "-I", "-m", "venv", "--without-pip", "demo")
        python = root / "demo" / "bin" / "python"
        _run(
            root,
            sys.executable,
            "-I",
            "-m",
            "pip",
            "--python",
            python,
            "install",
            "--no-index",
            "--no-deps",
            "--no-cache-dir",
            wheel,
        )
        result = _run(root, python, "-I", DEMO)
        if not result.startswith("Passed offline"):
            raise ValueError("unexpected demo output")
    return version


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("interpreters", nargs="+")
    args = parser.parse_args(argv)
    wheel = args.wheel.resolve()
    if not wheel.is_file() or wheel.suffix != ".whl":
        parser.error("provide a local wheel")
    if not shutil.which("git"):
        parser.error("Git is required")
    failed = False
    for index, interpreter in enumerate(args.interpreters, 1):
        try:
            version = check(wheel, interpreter)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            reason = str(error) if type(error) is ValueError else "check failed"
            print(f"Interpreter {index} · {reason}", file=sys.stderr)
            failed = True
        else:
            print(f"Python {version} · offline demo passed")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
