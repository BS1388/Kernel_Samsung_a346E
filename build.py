#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Host-clang kbuild driver for the Samsung SM-A346E (MT6877) kernel release.

This is an alternative host-toolchain path, not Samsung's official Bazel/Kleaf
flow.  src/build_kernel.sh is never called.  Outputs go to out/<device>/,
dist/, logs/ and .build-gen/; src/ is read-only.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Sequence

from buildlib import config, devmodules, dist, extmodules, kernel, toolchain
from buildlib.paths import DEFAULT_DEVICE, REPO_ROOT, Paths, resolve
from buildlib.runner import EXIT_FAILED, EXIT_OK, BuildError, Runner, log

STAGES = ("config", "kernel", "modules", "devmodules", "extmodules", "dist", "all")


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", nargs="?", default="all", choices=STAGES)
    parser.add_argument("--jobs", type=int, default=int(os.environ.get("JOBS", "4")))
    parser.add_argument(
        "--source-root",
        default=os.environ.get("SOURCE_ROOT", str(REPO_ROOT / "src")),
        help="extracted Samsung source tree (default: ./src)",
    )
    parser.add_argument("--device", default=os.environ.get("DEVICE", DEFAULT_DEVICE))
    parser.add_argument(
        "--clang",
        default=os.environ.get("CLANG"),
        help="clang binary or bin directory to put first in PATH",
    )
    parser.add_argument("--out", default=os.environ.get("OUT"))
    parser.add_argument(
        "--dist",
        "--dist-dir",
        dest="dist_dir",
        default=os.environ.get("DIST_DIR", str(REPO_ROOT / "dist")),
    )
    parser.add_argument(
        "--log-dir", default=os.environ.get("LOG_DIR", str(REPO_ROOT / "logs"))
    )
    parser.add_argument("--allow-unresolved", action="store_true")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print every command with its env overrides instead of running it",
    )
    parser.add_argument(
        "--devmodules-path",
        action="append",
        dest="devmodules_path",
        default=None,
        help="subpath(s) of kernel_device_modules-6.6 to build (default: the whole tree)",
    )
    return parser.parse_args(argv)


def dispatch(stage: str, args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    jobs = args.jobs
    if stage in ("config", "all"):
        config.run_config(runner, paths, jobs)
    if stage in ("kernel", "modules", "devmodules", "extmodules", "all"):
        config.ensure_config(runner, paths, jobs)
    if stage in ("kernel", "all"):
        kernel.run_kernel(runner, paths, jobs)
    if stage in ("modules", "all"):
        kernel.run_modules(runner, paths, jobs)
    if stage in ("devmodules", "all"):
        devmodules.run_devmodules(
            runner, paths, jobs, args.devmodules_path or [""]
        )
    rc = EXIT_OK
    if stage in ("extmodules", "all"):
        rc = extmodules.run_extmodules(runner, paths, jobs, args.allow_unresolved)
    if stage in ("dist", "all"):
        dist.run_dist(runner, paths)
    return rc


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    toolchain.select_clang(args.clang)
    paths = resolve(
        Path(args.source_root),
        args.device,
        args.out,
        Path(args.dist_dir),
        Path(args.log_dir),
    )
    try:
        toolchain.preflight(paths)
        if paths.out_dir.name != paths.device:
            raise BuildError(
                f"--out must end in /{paths.device} so device-module output stays "
                f"inside the build root (e.g. --out out/{paths.device})"
            )
        if not args.dry_run:
            paths.out_dir.mkdir(parents=True, exist_ok=True)
            paths.log_dir.mkdir(parents=True, exist_ok=True)
        env, overrides = toolchain.environment(paths, dry_run=args.dry_run)
        runner = Runner(
            paths=paths, env=env, env_overrides=overrides, dry_run=args.dry_run
        )
        if not args.dry_run:
            toolchain.check_toolchain(paths)
        rc = dispatch(args.stage or "all", args, paths, runner)
    except BuildError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_FAILED
    if not args.dry_run:
        log("done")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
