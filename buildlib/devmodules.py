"""M= build of kernel_device_modules-6.6."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Sequence

from buildlib.paths import Paths
from buildlib.runner import BuildError, Runner
from buildlib.toolchain import MAKE, make_args


def check_inside_build_root(target: Path, paths: Paths) -> None:
    root = paths.build_root.resolve()
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        raise BuildError(f"refusing to write {resolved}: outside build root {root}")
    if resolved.is_relative_to(paths.source):
        raise BuildError(
            f"refusing to write {resolved}: inside protected source root {paths.source}"
        )


def step_name(path: str) -> str:
    if not path:
        return "devmodules"
    return "devmodules-" + re.sub(r"[^A-Za-z0-9_.-]+", "_", path)


def run_devmodules(
    runner: Runner,
    paths: Paths,
    jobs: int,
    subpaths: Sequence[str],
) -> None:
    for path in subpaths:
        source = (paths.dev_modules / path).resolve()
        if not source.is_dir():
            raise BuildError(f"devmodules path missing: {source}")
        relative = os.path.relpath(source, paths.ksrc.resolve())
        check_inside_build_root(paths.out_dir / relative, paths)
        runner.run_step(
            step_name(path),
            [
                MAKE,
                "-C",
                str(paths.ksrc),
                f"M={relative}",
                f"KERNEL_SRC={paths.ksrc}",
                *make_args(paths, paths.out_dir, jobs),
                "modules",
            ],
        )
