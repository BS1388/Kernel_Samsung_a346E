"""Vendor module list, expanded M= units and per-module symvers checks."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from buildlib.known import (
    EXPANDED_MODULES,
    KNOWN_MISSING,
    SUPPLEMENTARY_SYMBOLS,
    Conflict,
    ExpandedUnit,
    KnownMissing,
)
from buildlib.paths import Paths
from buildlib.runner import EXIT_OK, EXIT_PARTIAL, BuildError, Runner
from buildlib.symvers import (
    SymversState,
    check_conflict_consumers,
    check_versions,
    collect_symvers,
    link_devmodule_tables,
)
from buildlib.toolchain import (
    DEFCONFIG_OVERLAYS,
    KERNEL_DEFCONFIG,
    MAKE,
    make_args,
)


@dataclass
class ExtState:
    symvers: SymversState = field(default_factory=SymversState)
    pending_conflicts: dict[str, list[Conflict]] = field(default_factory=dict)


def module_rel(paths: Paths, entry: str) -> str:
    resolved = (paths.android_root / entry).resolve()
    return os.path.relpath(resolved, paths.ksrc.resolve())


def generate_build_config(paths: Paths, runner: Runner) -> str:
    output = paths.gen_dir / "build.config"
    command = [
        "python3",
        str(paths.dev_modules / "scripts/gen_build_config.py"),
        "--kernel-defconfig",
        KERNEL_DEFCONFIG,
        "--kernel-defconfig-overlays",
        " ".join(DEFCONFIG_OVERLAYS),
        "--kernel-build-config-overlays",
        "",
        "-m",
        "user",
        "-o",
        str(output),
    ]
    if not runner.dry_run:
        paths.gen_dir.mkdir(parents=True, exist_ok=True)
        runner.run_step("gen-build-config", command, cwd=paths.android_root)
        generated = paths.gen_dir / "build.config.mtk"
        if not generated.is_file():
            raise BuildError(f"gen_build_config.py did not write {generated}")
        return generated.read_text(encoding="utf-8")
    runner.run_step("gen-build-config", command, cwd=paths.android_root)
    with tempfile.TemporaryDirectory() as tmp:
        temp_output = Path(tmp) / "build.config"
        real = [str(temp_output) if part == str(output) else part for part in command]
        done = subprocess.run(
            real, cwd=paths.android_root, env=runner.env, capture_output=True, text=True
        )
        if done.returncode != 0:
            raise BuildError(f"gen_build_config.py failed: {done.stderr.strip()}")
        return (Path(tmp) / "build.config.mtk").read_text(encoding="utf-8")


def vendor_entries(paths: Paths, runner: Runner) -> list[str]:
    shipped = (
        paths.source
        / "out"
        / "target"
        / "product"
        / paths.device
        / "obj"
        / "KERNEL_OBJ"
        / "build.config.mtk"
    )
    text = (
        shipped.read_text(encoding="utf-8")
        if shipped.is_file()
        else generate_build_config(paths, runner)
    )
    match = re.search(r'^EXT_MODULES_TMP="(.*)"$', text, re.MULTILINE)
    if not match:
        raise BuildError("no EXT_MODULES_TMP line in the generated build config")
    return [token for token in match.group(1).split() if token and not token.startswith("#")]


def evaluated_extra_symbols(
    paths: Paths, entry: str, out_dir: Path, env: dict[str, str]
) -> list[str]:
    """Read the module's own final modules/all invocation via make.

    MAKE=/bin/echo makes make print the expanded recursive recipe instead of
    executing it, so this reads the exact KBUILD_EXTRA_SYMBOLS value the build
    would use and writes nothing.
    """
    source = (paths.android_root / entry).resolve()
    if not (source / "Makefile").is_file():
        return []
    base = [
        MAKE,
        "-C",
        str(source),
        "-n",
        "MAKE=/bin/echo",
        f"KERNEL_SRC={paths.ksrc}",
        f"DEVICE_MODULES_REL_DIR={paths.dev_modules_rel}",
        f"OUT_DIR={out_dir}",
        f"O={out_dir}",
        f"M={module_rel(paths, entry)}",
        "-j1",
    ]
    evaluated = False
    for target in ("modules", "all"):
        done = subprocess.run(base + [target], capture_output=True, text=True, env=env)
        if done.returncode != 0:
            continue
        evaluated = True
        matches = re.findall(r'KBUILD_EXTRA_SYMBOLS="([^"]*)"', done.stdout)
        if matches:
            return [token for token in matches[-1].split() if token]
    if evaluated:
        return []
    raise BuildError(f"could not evaluate EXTRA_SYMBOLS for {entry}")


def expand_entries(
    entries: Sequence[str], paths: Paths, runner: Runner
) -> list[ExpandedUnit]:
    units: list[ExpandedUnit] = []
    for entry in entries:
        spec = EXPANDED_MODULES.get(entry)
        if spec is None:
            units.append(ExpandedUnit(entry, (), ""))
            continue
        reason, sub_units = spec
        stale = paths.build_root / entry.replace("../", "", 1) / "Module.symvers"
        if stale.is_file():
            if runner.dry_run:
                print(f"+ rm {stale}", flush=True)
            else:
                stale.unlink()
                runner.log(f"  expand {entry}: removed stale merged table {stale}")
        runner.log(f"  expand {entry}: {len(sub_units)} units ({reason})")
        for unit in sub_units:
            runner.log(f"    unit {unit.entry}  [{unit.reason}]")
            units.append(unit)
    return units


def declared_tables(
    runner: Runner,
    paths: Paths,
    entry: str,
    unit: ExpandedUnit,
    declared: Sequence[str],
    devmod: Path,
) -> list[Path]:
    tables: list[Path] = []
    for token in declared:
        path = Path(token)
        if not path.exists():
            runner.log(f"  symvers: declared table missing: {path}")
            continue
        tables.append(path)
    for rel in unit.providers:
        path = paths.build_root / rel.replace("../", "", 1) / "Module.symvers"
        if not path.exists():
            raise BuildError(f"{entry}: required provider table missing: {path}")
        tables.append(path)
        runner.log(f"  symvers: provider {path} for {entry}")
    if devmod.exists():
        tables.append(devmod)
    for prefix, rel, reason in SUPPLEMENTARY_SYMBOLS:
        if entry.startswith("../vendor/mediatek/kernel_modules/" + prefix):
            extra = paths.build_root / "vendor/mediatek/kernel_modules" / rel
            if extra.exists():
                tables.append(extra)
                runner.log(f"  symvers: supplementary {extra} for {entry}: {reason}")
    return tables


def vendor_command(
    paths: Paths,
    source: Path,
    entry: str,
    out_dir: Path,
    jobs: int,
    symvers: str,
    allow_unresolved: bool,
    target: str,
) -> list[str]:
    common = [f"KBUILD_EXTRA_SYMBOLS={symvers}", f"EXTRA_SYMBOLS={symvers}"]
    if allow_unresolved:
        common.append("KBUILD_MODPOST_WARN=1")
    common.extend(make_args(paths, out_dir, jobs))
    rel = module_rel(paths, entry)
    if (source / "Makefile").is_file():
        return [
            MAKE,
            "-C",
            str(source),
            f"M={rel}",
            f"KERNEL_SRC={paths.ksrc}",
            *common,
            target,
        ]
    return [MAKE, "-C", str(paths.ksrc), f"M={rel}", *common, target]


def run_vendor(
    runner: Runner,
    paths: Paths,
    entry: str,
    source: Path,
    out_dir: Path,
    jobs: int,
    symvers: str,
    allow_unresolved: bool,
) -> tuple[Path | None, BuildError | None]:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", entry)

    def step(name: str, target: str) -> Path:
        command = vendor_command(
            paths, source, entry, out_dir, jobs, symvers, allow_unresolved, target
        )
        return runner.run_step(name, command)

    try:
        return step(f"ext-{safe}", "modules"), None
    except BuildError as error:
        text = (
            error.log_path.read_text(encoding="utf-8", errors="replace")
            if error.log_path
            else ""
        )
        if "No rule to make target 'modules'" in text and (source / "Makefile").is_file():
            try:
                return step(f"ext-{safe}-all", "all"), None
            except BuildError as second:
                return None, second
        return None, error


def unresolved_symbols(log_path: Path | None) -> list[str]:
    if log_path is None or not log_path.is_file():
        return []
    text = log_path.read_text(encoding="utf-8", errors="replace")
    found = re.findall(r'modpost: "([^"]+)" \[[^\]]+\] undefined!', text)
    return list(dict.fromkeys(found))


def report_unresolved(runner: Runner, entry: str, log_path: Path | None) -> None:
    symbols = unresolved_symbols(log_path)
    if not symbols:
        return
    runner.log(f"  {entry}: {len(symbols)} unresolved symbol(s)")
    for symbol in symbols:
        runner.log(f"    {symbol}")


def documented_partial(
    runner: Runner, entry: str, source: Path, log_path: Path | None
) -> str | None:
    """Return "partial" only for a documented dangling-symlink source gap."""
    if log_path is None or not log_path.is_file():
        return None
    text = log_path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"No rule to make target '([^']+)'", text)
    if match is not None:
        raw = match.group(1)
    else:
        raw = ""
        suffix = ": No such file or directory"
        for line in text.splitlines():
            if line.endswith(suffix):
                raw = line[: -len(suffix)].split(": ")[-1]
                break
        if not raw:
            return None
    missing = Path(os.path.normpath(raw))
    if not missing.is_absolute():
        return None
    try:
        relative = missing.relative_to(source)
    except ValueError:
        return None
    if len(relative.parts) < 2:
        return None
    key = f"{source.name}/{relative.parts[0]}"
    info = KNOWN_MISSING.get(key)
    if info is None:
        return None
    if not missing.is_symlink() or missing.exists():
        return None
    target = Path(os.path.realpath(missing))
    if target == source or source in target.parents:
        return None
    runner.log(f"  partial {entry}: {key}: {info.reason} (checked {info.date})")
    return "partial"


def known_missing_by_module(module: str) -> tuple[str, KnownMissing] | None:
    for key, info in KNOWN_MISSING.items():
        if key.split("/", 1)[0] == module:
            return key, info
    return None


def build_vendor_module(
    runner: Runner,
    paths: Paths,
    state: ExtState,
    unit: ExpandedUnit,
    jobs: int,
    allow_unresolved: bool,
) -> str:
    entry = unit.entry
    source = (paths.android_root / entry).resolve()
    if not source.is_dir():
        runner.log(f"  skip {entry} (not shipped in this release)")
        return "unavailable"
    if runner.dry_run:
        symvers = str(paths.build_root / ".extra-symvers")
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", entry)
        command = vendor_command(
            paths, source, entry, paths.out_dir, jobs, symvers, allow_unresolved, "modules"
        )
        runner.run_step(f"ext-{safe}", command)
        return "built"
    out_tree = (paths.out_dir / module_rel(paths, entry)).resolve()
    devmod = (
        paths.build_root / "kernel" / "kernel_device_modules-6.6" / "Module.symvers"
    ).resolve()
    declared = evaluated_extra_symbols(paths, entry, paths.out_dir, runner.env)
    declares = any(Path(p).resolve() != devmod for p in declared)
    pinned = bool(unit.reason)
    tables: list[Path] = []
    if pinned or declares:
        tables = declared_tables(runner, paths, entry, unit, declared, devmod)
        symvers, _ = collect_symvers(
            runner, paths, paths.out_dir, state.symvers,
            exclude_tree=out_tree, tables=tables, strict=True,
        )
    else:
        symvers, pending = collect_symvers(
            runner, paths, paths.out_dir, state.symvers,
            exclude_tree=out_tree, strict=False,
        )
        state.pending_conflicts[entry] = pending
    log_path, error = run_vendor(
        runner, paths, entry, source, paths.out_dir, jobs, symvers, allow_unresolved
    )
    if log_path is None and error is not None:
        partial = documented_partial(runner, entry, source, error.log_path)
        if partial is not None:
            return partial
        report_unresolved(runner, entry, error.log_path)
        raise error
    report_unresolved(runner, entry, log_path)
    if pinned or declares:
        check_versions(runner, entry, out_tree, tables, state.symvers)
    else:
        pending = state.pending_conflicts.pop(entry, [])
        if pending:
            check_conflict_consumers(runner, entry, pending, out_tree, state.symvers)
    return "built"


def count_status(
    units: Sequence[ExpandedUnit], statuses: dict[str, str], state: str
) -> int:
    return sum(1 for unit in units if statuses.get(unit.entry) == state)


def log_counts(
    runner: Runner, units: Sequence[ExpandedUnit], statuses: dict[str, str]
) -> None:
    not_attempted = sum(1 for unit in units if unit.entry not in statuses)
    runner.log("external modules summary:")
    runner.log(
        f"  built={count_status(units, statuses, 'built')} "
        f"partial={count_status(units, statuses, 'partial')} "
        f"failed={count_status(units, statuses, 'failed')} "
        f"skipped={count_status(units, statuses, 'unavailable')} "
        f"not_attempted={not_attempted}"
    )


def log_partials(
    runner: Runner, units: Sequence[ExpandedUnit], statuses: dict[str, str]
) -> None:
    for unit in units:
        if statuses.get(unit.entry) != "partial":
            continue
        info = known_missing_by_module(Path(unit.entry).name)
        detail = (
            f"{info[0]}: {info[1].reason} (checked {info[1].date})"
            if info
            else "documented missing source"
        )
        runner.log(f"  partial {unit.entry}  [{detail}]")


def log_failures_and_skips(
    runner: Runner, units: Sequence[ExpandedUnit], statuses: dict[str, str]
) -> None:
    for unit in units:
        if statuses.get(unit.entry) == "failed":
            runner.log(f"  failed {unit.entry}")
    runner.log("  skipped (not shipped in this release):")
    for unit in units:
        if statuses.get(unit.entry) == "unavailable":
            runner.log(f"    {unit.entry}")


def log_state(runner: Runner, state: ExtState) -> None:
    symvers = state.symvers
    if symvers.inert_conflicts:
        runner.log(
            f"  known-inert CRC conflicts ({len(symvers.inert_conflicts)}): "
            + ", ".join(sorted(symvers.inert_conflicts))
        )
    if symvers.unused_conflicts:
        runner.log(
            f"  conflicting symbols with no consumer ({len(symvers.unused_conflicts)}): "
            + ", ".join(sorted(symvers.unused_conflicts))
        )
    if symvers.unversioned_imports:
        runner.log(f"  unversioned imports ({len(symvers.unversioned_imports)}):")
        for path in sorted(symvers.unversioned_imports):
            runner.log(f"    {path}")
    if symvers.variant_evidence:
        runner.log("  ISP variant mapping from __versions:")
        for ko, items in sorted(symvers.variant_evidence.items()):
            runner.log(f"    {ko}: " + ", ".join(items))


def run_extmodules(
    runner: Runner,
    paths: Paths,
    jobs: int,
    allow_unresolved: bool,
) -> int:
    state = ExtState()
    entries = vendor_entries(paths, runner)
    units = expand_entries(entries, paths, runner)
    link_devmodule_tables(runner, paths)
    statuses: dict[str, str] = {}
    failure: BuildError | None = None
    for unit in units:
        try:
            statuses[unit.entry] = build_vendor_module(
                runner, paths, state, unit, jobs, allow_unresolved
            )
        except BuildError as error:
            statuses[unit.entry] = "failed"
            failure = error
            break
    if runner.dry_run:
        return EXIT_OK
    log_counts(runner, units, statuses)
    log_partials(runner, units, statuses)
    log_failures_and_skips(runner, units, statuses)
    log_state(runner, state)
    if failure is not None:
        raise failure
    if any(status == "partial" for status in statuses.values()):
        return EXIT_PARTIAL
    return EXIT_OK
