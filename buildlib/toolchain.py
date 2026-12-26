"""Clang selection, the -Wno-error table, host environment and libcrypto."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from buildlib.paths import Paths
from buildlib.runner import BuildError, log

MAKE = "make"
ARCH = "arm64"
KERNEL_DEFCONFIG = "mediatek-bazel_defconfig"
DEFCONFIG_OVERLAYS = ("mt6877_overlay.config", "mt6877_teegris_5_overlay.config")
SIGN_CONFIG = "disable_module_sig.config"
HOST_LIBCRYPTO_NAMES = ("libcrypto.so.3", "libcrypto.so")

# Every -Wno-error= flag lives here with the reason it is needed.  Kernel 6.6
# predates the host clang and CONFIG_WERROR=y turns these warnings into build
# failures.  They stay warnings; nothing is silenced.
WNO_ERROR_FLAGS: tuple[tuple[str, str], ...] = (
    (
        "-Wno-error=default-const-init-field-unsafe",
        "clang >= 20 enables this by default; 6.6 predates it and CONFIG_WERROR=y would fail.",
    ),
    (
        "-Wno-error=default-const-init-var-unsafe",
        "same default-on diagnostic as the field variant, variable form.",
    ),
    (
        "-Wno-error=uninitialized",
        "newer clang promotes more uninitialised uses to errors; 6.6 is not clean under it.",
    ),
    (
        "-Wno-error=unused-but-set-global",
        "clang 23 promotes this to an error and the device-modules Kbuild sets -Werror; "
        "6.6-era code is not clean under it.",
    ),
    (
        "-Wno-error=enum-compare",
        "clang 23 errors on the enum-to-enum comparisons in the 6.6-era vcodec code; "
        "the original external-module flags already carried this.",
    ),
    (
        "-Wno-error=implicit-enum-enum-cast",
        "clang 23 errors on the enum-to-enum casts in mtkcam/img_frm_sync; "
        "the original external-module flags already carried this.",
    ),
)

_OVERRIDE_KEYS = (
    "LLVM",
    "HOSTCFLAGS",
    "HOSTLDFLAGS",
    "DEVICE_MODULES_PATH",
    "DEVCIE_MODULES_INCLUDE",
    "MTK_PLATFORM",
    "OUT_DIR",
    "DEVICE_MODULES_REL_DIR",
    "CLANG_AUTOFDO_PROFILE",
    "TARGET_BUILD_VARIANT",
)


def kcflags() -> str:
    flags = " ".join(flag for flag, _ in WNO_ERROR_FLAGS)
    return f"-D__ANDROID_COMMON_KERNEL__ -Wno-unknown-warning-option {flags}"


def make_args(paths: Paths, out_dir: Path, jobs: int) -> list[str]:
    return [
        f"ARCH={ARCH}",
        "LLVM=1",
        f"KCONFIG_EXT_PREFIX={paths.dev_modules_rel}/",
        f"KCFLAGS={kcflags()}",
        f"DEVICE_MODULES_REL_DIR={paths.dev_modules_rel}",
        f"O={out_dir}",
        f"-j{jobs}",
    ]


def select_clang(clang: str | None) -> None:
    if not clang:
        return
    clang_path = Path(clang).resolve()
    clang_bin = clang_path if clang_path.is_dir() else clang_path.parent
    os.environ["PATH"] = f"{clang_bin}{os.pathsep}{os.environ.get('PATH', '')}"


def which_or_fail(program: str) -> str:
    found = shutil.which(program)
    if not found:
        raise BuildError(f"required program not found in PATH: {program}")
    return found


def clang_version() -> str:
    result = subprocess.run(
        ["clang", "--version"], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise BuildError("clang --version failed")
    return result.stdout.splitlines()[0].strip()


def recorded_clang_version(config_path: Path) -> str | None:
    if not config_path.is_file():
        return None
    match = re.search(
        r'^CONFIG_CC_VERSION_TEXT="(.*)"$',
        config_path.read_text(encoding="utf-8", errors="replace"),
        re.MULTILINE,
    )
    return match.group(1) if match else None


def check_toolchain(paths: Paths) -> None:
    actual = clang_version()
    log(f"clang: {actual}")
    recorded = recorded_clang_version(paths.out_dir / ".config")
    if recorded and recorded != actual:
        log(
            f"warning: kernel config records {recorded!r} but host clang is "
            f"{actual!r}; keeping the host toolchain as requested"
        )


def preflight(paths: Paths) -> None:
    for program in (
        "clang",
        "ld.lld",
        "llvm-ar",
        "llvm-nm",
        "llvm-objcopy",
        "llvm-objdump",
        "llvm-strip",
        "llvm-readelf",
        "make",
        "bash",
        "python3",
    ):
        which_or_fail(program)
    required = [
        paths.ksrc / "Makefile",
        paths.ksrc / "scripts/kconfig/merge_config.sh",
        paths.dev_modules / "scripts/gen_build_config.py",
        paths.shims / "include/host-compat.h",
        paths.android_root / "Google-FDO/kernel.afdo",
    ]
    for path in required:
        if not path.exists():
            raise BuildError(f"required path missing: {path}")


def _run_optional(command: list[str]) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        return None


def host_libcrypto() -> Path:
    """Locate the system libcrypto for kbuild host tools (sign-file, extract-cert)."""
    found: list[Path] = []
    done = _run_optional(["ldconfig", "-p"])
    if done is None:
        done = _run_optional(["/sbin/ldconfig", "-p"])
    if done is not None and done.returncode == 0:
        for line in done.stdout.splitlines():
            if "libcrypto.so" in line and "=>" in line:
                candidate = Path(line.split("=>", 1)[1].strip())
                if candidate.is_file():
                    found.append(candidate)
    if not found:
        pkg = _run_optional(["pkg-config", "--variable=libdir", "libcrypto"])
        if pkg is not None and pkg.returncode == 0 and pkg.stdout.strip():
            for name in HOST_LIBCRYPTO_NAMES:
                candidate = Path(pkg.stdout.strip()) / name
                if candidate.is_file():
                    found.append(candidate)
    if not found:
        raise BuildError(
            "system libcrypto not found (looked via ldconfig -p and pkg-config)"
        )
    for preferred in HOST_LIBCRYPTO_NAMES:
        for candidate in found:
            if candidate.name == preferred:
                return candidate
    return sorted(found)[0]


def host_lib_dir(build_root: Path) -> Path:
    return build_root / ".host-lib"


def link_host_libcrypto(build_root: Path) -> Path:
    """Create <build-root>/.host-lib/libcrypto.so -> system libcrypto."""
    libdir = host_lib_dir(build_root)
    libdir.mkdir(parents=True, exist_ok=True)
    link = libdir / "libcrypto.so"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(host_libcrypto())
    return libdir


def environment(
    paths: Paths, *, dry_run: bool
) -> tuple[dict[str, str], dict[str, str]]:
    env = dict(os.environ)
    env["LLVM"] = "1"
    env["CLANG_AUTOFDO_PROFILE"] = str(
        paths.android_root / "Google-FDO/kernel.afdo"
    )
    env["HOSTCFLAGS"] = (
        f"-include {paths.shims / 'include/host-compat.h'} "
        "-Wno-incompatible-pointer-types-discards-qualifiers "
        "-Wno-error=implicit-function-declaration "
        "-Wno-error=int-conversion"
    )
    libdir = (
        host_lib_dir(paths.build_root)
        if dry_run
        else link_host_libcrypto(paths.build_root)
    )
    env["HOSTLDFLAGS"] = f"-L{libdir}"
    env["DEVICE_MODULES_PATH"] = str(paths.dev_modules)
    env["DEVCIE_MODULES_INCLUDE"] = f"-I{paths.dev_modules}/include"
    env["MTK_PLATFORM"] = env.get("MTK_PLATFORM", "mt6877")
    env["OUT_DIR"] = str(paths.out_dir)
    env["DEVICE_MODULES_REL_DIR"] = str(paths.dev_modules_rel)
    env["TARGET_BUILD_VARIANT"] = env.get("TARGET_BUILD_VARIANT", "user")
    overrides = {key: env[key] for key in _OVERRIDE_KEYS}
    return env, overrides
