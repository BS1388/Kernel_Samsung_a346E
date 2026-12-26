"""Source root, device and output directory resolution."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEVICE = "a34x"


@dataclass(frozen=True)
class Paths:
    source: Path
    device: str
    out_dir: Path
    dist_dir: Path
    log_dir: Path

    @property
    def android_root(self) -> Path:
        return self.source / "kernel"

    @property
    def ksrc(self) -> Path:
        return self.source / "kernel-6.6"

    @property
    def dev_modules(self) -> Path:
        return self.android_root / "kernel_device_modules-6.6"

    @property
    def dev_modules_rel(self) -> Path:
        return Path("../kernel/kernel_device_modules-6.6")

    @property
    def vendor(self) -> Path:
        return self.source / "vendor" / "mediatek" / "kernel_modules"

    @property
    def shims(self) -> Path:
        return REPO_ROOT / "shims"

    @property
    def gen_dir(self) -> Path:
        return REPO_ROOT / ".build-gen"

    @property
    def build_root(self) -> Path:
        return self.out_dir.parent


def resolve(
    source_root: Path,
    device: str,
    out: str | None,
    dist_dir: Path,
    log_dir: Path,
) -> Paths:
    return Paths(
        source=source_root.resolve(),
        device=device,
        out_dir=Path(out).resolve() if out else (REPO_ROOT / "out" / device).resolve(),
        dist_dir=dist_dir.resolve(),
        log_dir=log_dir.resolve(),
    )
