"""Run the plugin SDK test driver against a hash-verified PyPI selection."""

import argparse
import os
import runpy
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("minimum", "latest"), required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--driver", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    helper = [sys.executable, "-I", root / "scripts/pypi_selection.py"]
    if args.selection:
        if args.mode != "latest":
            parser.error("Only the latest endpoint reuses the package selection")
        selection = args.selection
    else:
        selection = args.output.with_name(args.output.name + "-pypi")
        command = [
            *helper,
            "resolve",
            "--candidate-wheel",
            args.wheel,
            "--output",
            selection,
        ]
        if args.mode == "minimum":
            project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
            _, floor = runpy.run_path(str(args.driver))["sdk_requirement"](project)
            command.extend(["--requirement", f"toolframe-sdk=={floor}"])
        subprocess.run(command, check=True)
    constraints = args.output.with_name(args.output.name + "-constraints.txt")
    subprocess.run(
        [
            *helper,
            "verify",
            "--directory",
            selection,
            "--candidate-wheel",
            args.wheel,
            "--wheel-constraints",
            constraints,
        ],
        check=True,
    )
    wheel_urls = dict(
        line.split(" @ ", 1) for line in constraints.read_text().splitlines()
    )
    sdk_wheel = Path.from_uri(wheel_urls["toolframe-sdk"])
    subprocess.run(
        [
            sys.executable,
            "-I",
            args.driver,
            "--project",
            root,
            "--mode",
            args.mode,
            "--wheel",
            args.wheel,
            "--sdk-wheel",
            sdk_wheel,
            "--output",
            args.output,
        ],
        check=True,
        env={**os.environ, "UV_CONSTRAINT": str(constraints.resolve())},
    )
    shutil.copyfile(selection / "selection.json", args.output / "selection.json")


if __name__ == "__main__":
    main()
