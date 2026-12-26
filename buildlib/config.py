"""Defconfig, merge_config and olddefconfig stages."""
from __future__ import annotations

from buildlib.paths import REPO_ROOT, Paths
from buildlib.runner import Runner
from buildlib.toolchain import (
    DEFCONFIG_OVERLAYS,
    KERNEL_DEFCONFIG,
    MAKE,
    SIGN_CONFIG,
    make_args,
)


def defconfig_fragments(paths: Paths) -> list[str]:
    return [
        str(paths.dev_modules / "arch/arm64/configs" / KERNEL_DEFCONFIG),
        *[str(paths.dev_modules / "kernel/configs" / name) for name in DEFCONFIG_OVERLAYS],
        str(paths.dev_modules / "kernel/configs" / SIGN_CONFIG),
    ]


def run_config(runner: Runner, paths: Paths, jobs: int) -> None:
    apply_sh = REPO_ROOT / "patch" / "kernel-6.6" / "apply.sh"
    if apply_sh.is_file():
        runner.run_step(
            "config-patches",
            ["bash", str(apply_sh), str(paths.ksrc)],
        )
    args = make_args(paths, paths.out_dir, jobs)
    runner.run_step(
        "config-defconfig",
        [MAKE, "-C", str(paths.ksrc), *args, "gki_defconfig"],
    )
    runner.run_step(
        "config-merge",
        [
            "bash",
            str(paths.ksrc / "scripts/kconfig/merge_config.sh"),
            "-m",
            ".config",
            *defconfig_fragments(paths),
        ],
        cwd=paths.out_dir,
    )
    runner.run_step(
        "config-olddefconfig",
        [MAKE, "-C", str(paths.ksrc), *args, "olddefconfig"],
    )


def ensure_config(runner: Runner, paths: Paths, jobs: int) -> None:
    if not (paths.out_dir / ".config").is_file():
        runner.log("no .config yet; running the config stage first")
        run_config(runner, paths, jobs)
