"""Dist selection, collision rule and checksum file."""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from typing import Iterator, Sequence

from buildlib.known import DEVICE_MODULES, DIST_METADATA
from buildlib.paths import Paths
from buildlib.runner import BuildError, Runner


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_kernel_objects(root: Path) -> Iterator[Path]:
    if not root.is_dir():
        return
    for dirpath, _, filenames in os.walk(root, followlinks=False):
        for filename in filenames:
            if filename.endswith(".ko"):
                yield Path(dirpath) / filename


def write_checksums(dist_dir: Path) -> None:
    lines = []
    for path in sorted(dist_dir.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            relative = path.relative_to(dist_dir)
            lines.append(f"{sha256_file(path)}  {relative}")
    (dist_dir / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plan_dist(objects: Sequence[Path], root: Path) -> dict[Path, Path]:
    """Unique names stay flat; variants go under their source directory name."""
    groups: dict[str, list[Path]] = {}
    for ko in objects:
        groups.setdefault(ko.name, []).append(ko)
    plan: dict[Path, Path] = {}
    for name, sources in groups.items():
        unique = sorted(set(sources))
        if len(unique) != len(sources):
            raise BuildError(f"duplicate .ko from the same source: {name}")
        if len(unique) == 1:
            plan[unique[0]] = Path(name)
            continue
        used: set[Path] = set()
        for source in unique:
            relative = source.relative_to(root)
            destination = Path(relative.parent.name) / name
            if destination in used:
                destination = relative.parent / name
            used.add(destination)
            plan[source] = destination
    if len(plan.values()) != len(set(plan.values())):
        raise BuildError("dist collision after planning")
    return plan


def collect_objects(paths: Paths) -> tuple[list[Path], Path]:
    root = paths.build_root
    device_root = root / "kernel" / "kernel_device_modules-6.6"
    objects = list(iter_kernel_objects(paths.out_dir))
    objects += list(iter_kernel_objects(root / "vendor"))
    for rel in DEVICE_MODULES:
        path = device_root / rel
        if not path.is_file():
            raise BuildError(f"missing selected device module: {path}")
        objects.append(path)
    return objects, root


def copy_metadata(paths: Paths) -> None:
    for name, relative in DIST_METADATA:
        source = paths.out_dir / relative
        if not source.is_file():
            raise BuildError(f"missing dist input: {source}")
        shutil.copy2(source, paths.dist_dir / name)
    config = paths.out_dir / ".config"
    if not config.is_file():
        raise BuildError(f"missing dist input: {config}")
    shutil.copy2(config, paths.dist_dir / "kernel.config")


def print_plan(paths: Paths) -> None:
    pairs = [
        (paths.out_dir / relative, paths.dist_dir / name)
        for name, relative in DIST_METADATA
    ]
    pairs.append((paths.out_dir / ".config", paths.dist_dir / "kernel.config"))
    if paths.build_root.is_dir():
        objects = list(iter_kernel_objects(paths.out_dir))
        objects += list(iter_kernel_objects(paths.build_root / "vendor"))
        device_root = paths.build_root / "kernel" / "kernel_device_modules-6.6"
        for rel in DEVICE_MODULES:
            path = device_root / rel
            if path.is_file():
                objects.append(path)
        for source, destination in sorted(plan_dist(objects, paths.build_root).items()):
            pairs.append((source, paths.dist_dir / destination))
    else:
        print(f"# dist: build tree {paths.build_root} not present; no .ko to plan")
    for source, destination in pairs:
        print(f"+ cp {source} {destination}")
    print(f"+ write {paths.dist_dir / 'SHA256SUMS'}")


def run_dist(runner: Runner, paths: Paths) -> None:
    if runner.dry_run:
        print_plan(paths)
        return
    if paths.dist_dir.is_dir():
        shutil.rmtree(paths.dist_dir)
    paths.dist_dir.mkdir(parents=True, exist_ok=True)
    copy_metadata(paths)
    objects, root = collect_objects(paths)
    plan = plan_dist(objects, root)
    for source, destination in sorted(plan.items()):
        target = paths.dist_dir / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    write_checksums(paths.dist_dir)
    runner.log(f"dist: {len(plan)} .ko copied to {paths.dist_dir}")
