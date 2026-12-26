"""Kernel image and in-tree module stages."""
from __future__ import annotations

from buildlib.paths import Paths
from buildlib.runner import Runner
from buildlib.toolchain import MAKE, make_args


def run_kernel(runner: Runner, paths: Paths, jobs: int) -> None:
    runner.run_step(
        "kernel-image",
        [MAKE, "-C", str(paths.ksrc), *make_args(paths, paths.out_dir, jobs), "Image.gz"],
    )


def run_modules(runner: Runner, paths: Paths, jobs: int) -> None:
    runner.run_step(
        "kernel-modules",
        [MAKE, "-C", str(paths.ksrc), *make_args(paths, paths.out_dir, jobs), "modules"],
    )
