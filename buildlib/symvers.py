"""Module.symvers merge, CRC conflict detection and __versions checks."""
from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from buildlib.known import (
    ISP_VARIANT_SYMBOLS,
    KNOWN_CONFLICTS,
    KNOWN_INERT_CONFLICTS,
    Conflict,
)
from buildlib.paths import Paths
from buildlib.runner import BuildError, Runner


@dataclass
class SymversState:
    providers_checked: set[str] = field(default_factory=set)
    inert_conflicts: set[str] = field(default_factory=set)
    unused_conflicts: set[str] = field(default_factory=set)
    unversioned_imports: set[str] = field(default_factory=set)
    variant_evidence: dict[str, list[str]] = field(default_factory=dict)
    last_multi: int = -1


@dataclass
class _Tables:
    rows: dict[tuple[str, str], str] = field(default_factory=dict)
    symbol_crc: dict[str, tuple[str, str, str]] = field(default_factory=dict)
    modules: dict[str, set[str]] = field(default_factory=dict)
    conflicts: list[Conflict] = field(default_factory=list)


def parse_versions(ko: Path) -> dict[str, int]:
    """Return every symbol -> expected CRC recorded in ko's __versions."""
    with tempfile.NamedTemporaryFile(suffix=".bin") as handle:
        done = subprocess.run(
            ["objcopy", f"--dump-section=__versions={handle.name}", str(ko)],
            capture_output=True,
            text=True,
        )
        if done.returncode != 0:
            raise BuildError(f"objcopy __versions failed for {ko}: {done.stderr.strip()}")
        data = Path(handle.name).read_bytes()
    entries: dict[str, int] = {}
    for offset in range(0, len(data) - 63, 64):
        name = data[offset + 8:offset + 64].split(b"\0", 1)[0].decode("ascii", "replace")
        if name:
            entries[name] = int.from_bytes(data[offset:offset + 8], "little")
    return entries


def symbol_crc(ko: Path, symbol: str) -> int | None:
    return parse_versions(ko).get(symbol)


def check_versions(
    runner: Runner,
    entry: str,
    out_tree: Path,
    tables: Sequence[Path],
    state: SymversState,
) -> None:
    """Every __versions CRC must match the providers the module declares."""
    rows: dict[str, list[tuple[str, int]]] = {}
    for table in tables:
        for line in table.read_text(encoding="utf-8", errors="replace").splitlines():
            fields = line.split("\t")
            if len(fields) < 4:
                continue
            module = fields[2].rsplit("/", 1)[-1].replace(".ko", "")
            rows.setdefault(fields[1], []).append((module, int(fields[0], 16)))
    kos = sorted(out_tree.rglob("*.ko"))
    for ko in kos:
        for symbol, found in parse_versions(ko).items():
            providers = rows.get(symbol)
            if not providers:
                continue
            if not any(crc == found for _, crc in providers):
                expected = ", ".join(f"{module} 0x{crc:08x}" for module, crc in providers)
                raise BuildError(
                    f"{entry}: {ko.name} records {symbol} 0x{found:08x}, but its "
                    f"declared providers export {expected}"
                )
            if symbol in ISP_VARIANT_SYMBOLS:
                provider = next(module for module, crc in providers if crc == found)
                state.variant_evidence.setdefault(ko.name, []).append(
                    f"{symbol}=0x{found:08x} ({provider})"
                )
    if kos:
        runner.log(f"  versions: {entry}: {len(kos)} .ko checked")


def check_provider(
    runner: Runner,
    paths: Paths,
    out_dir: Path,
    symbol: str,
    expected: int,
    state: SymversState,
) -> None:
    """Check the selected provider against every wlan_drv_gen4m_*.ko."""
    files = sorted(paths.dist_dir.glob("wlan_drv_gen4m_*.ko"))
    files += sorted((paths.build_root / "vendor").rglob("wlan_drv_gen4m_*.ko"))
    seen = 0
    for ko in files:
        crc = symbol_crc(ko, symbol)
        if crc is not None:
            seen += 1
            if crc != expected:
                raise BuildError(f"{ko} expects {symbol} 0x{crc:08x}, not 0x{expected:08x}")
            runner.log(f"  symvers: {ko}: {symbol} 0x{crc:08x} ok")
            continue
        done = subprocess.run(["nm", "-u", str(ko)], capture_output=True, text=True)
        if done.returncode != 0:
            raise BuildError(f"nm -u failed for {ko}: {done.stderr.strip()}")
        undefined = {line.split()[-1] for line in done.stdout.splitlines() if line.split()}
        if symbol in undefined:
            state.unversioned_imports.add(str(ko))
            runner.log(f"  symvers: warning {ko}: unversioned import of {symbol}")
        else:
            runner.log(f"  symvers: {ko}: not an importer")
    if seen == 0:
        raise BuildError(f"no .ko carries a {symbol} CRC; cannot confirm the provider")


def link_devmodule_tables(runner: Runner, paths: Paths) -> None:
    """Make Makefile.include's devmodules path resolve to the real table."""
    if runner.dry_run:
        return
    link = paths.build_root / "kernel_device_modules-6.6"
    target = paths.build_root / "kernel" / "kernel_device_modules-6.6"
    if link.exists() or link.is_symlink():
        return
    if not target.is_dir():
        return
    link.symlink_to(
        Path("kernel") / "kernel_device_modules-6.6", target_is_directory=True
    )
    runner.log(
        f"  symvers: {link} -> kernel/kernel_device_modules-6.6 "
        "(compensates for the missing kernel/ segment in Makefile.include)"
    )


def check_conflict_consumers(
    runner: Runner,
    entry: str,
    conflicts: list[Conflict],
    out_tree: Path,
    state: SymversState,
) -> None:
    """Non-declaring modules: fail only if their own .ko consume a conflict."""
    kos = sorted(out_tree.rglob("*.ko"))
    for conflict in conflicts:
        for ko in kos:
            done = subprocess.run(["nm", "-u", str(ko)], capture_output=True, text=True)
            if done.returncode != 0:
                raise BuildError(f"nm -u failed for {ko}: {done.stderr.strip()}")
            undefined = {
                line.split()[-1] for line in done.stdout.splitlines() if line.split()
            }
            if conflict.symbol in undefined:
                raise BuildError(
                    f"symbol {conflict.symbol} has conflicting CRCs and is needed "
                    f"by {ko}:\n"
                    f"  {conflict.module_a} {conflict.crc_a}\n"
                    f"  {conflict.module_b} {conflict.crc_b}"
                )
        state.unused_conflicts.add(conflict.symbol)


def _selected_tables(
    out_dir: Path, exclude_tree: Path | None, tables: Sequence[Path] | None
) -> list[Path]:
    kernel_symvers = (out_dir / "Module.symvers").resolve()
    candidates = (
        sorted(out_dir.parent.rglob("Module.symvers")) if tables is None else list(tables)
    )
    excluded = exclude_tree.resolve() if exclude_tree is not None else None
    selected: list[Path] = []
    seen: set[Path] = set()
    for table in candidates:
        real = table.resolve()
        if real == kernel_symvers:
            continue
        if excluded is not None and (real == excluded or excluded in real.parents):
            continue
        if real in seen:
            continue
        seen.add(real)
        selected.append(table)
    return selected


def _add_row(
    runner: Runner,
    paths: Paths,
    out_dir: Path,
    state: SymversState,
    acc: _Tables,
    crc: str,
    symbol: str,
    module: str,
    line: str,
) -> None:
    first = acc.symbol_crc.get(symbol)
    if first is not None and first[0] != crc:
        conflict = KNOWN_CONFLICTS.get(symbol)
        if conflict is not None and module == conflict.drop_module:
            if symbol not in state.providers_checked:
                check_provider(runner, paths, out_dir, symbol, conflict.symbol_crc, state)
                runner.log(
                    f"  symvers: drop {symbol} from {module} "
                    f"({conflict.evidence}; checked {conflict.date})"
                )
                state.providers_checked.add(symbol)
            return
        if symbol in KNOWN_INERT_CONFLICTS:
            state.inert_conflicts.add(symbol)
        else:
            acc.conflicts.append(Conflict(symbol, first[1], first[0], module, crc))
    acc.symbol_crc.setdefault(symbol, (crc, module, line))
    key = (symbol, module)
    if key in acc.rows:
        return
    acc.rows[key] = line
    acc.modules.setdefault(symbol, set()).add(module)


def collect_symvers(
    runner: Runner,
    paths: Paths,
    out_dir: Path,
    state: SymversState,
    *,
    exclude_tree: Path | None = None,
    tables: Sequence[Path] | None = None,
    strict: bool = True,
) -> tuple[str, list[Conflict]]:
    """Merge the given (or all non-kernel) Module.symvers tables."""
    acc = _Tables()
    for table in _selected_tables(out_dir, exclude_tree, tables):
        for line in table.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            fields = line.split("\t")
            if len(fields) < 4:
                raise BuildError(f"malformed Module.symvers row in {table}: {line!r}")
            _add_row(runner, paths, out_dir, state, acc, fields[0], fields[1], fields[2], line)
    if acc.conflicts and strict:
        raise BuildError(
            "symbols with conflicting CRCs (not documented):\n"
            + "\n".join(
                f"  {c.symbol}: {c.module_a} {c.crc_a} vs {c.module_b} {c.crc_b}"
                for c in acc.conflicts
            )
        )
    multi = sum(1 for names in acc.modules.values() if len(names) > 1)
    if multi != state.last_multi:
        runner.log(
            f"  symvers: {len(acc.rows)} rows; {multi} symbols exported by "
            "more than one module (equal CRC)"
        )
        state.last_multi = multi
    merged_path = paths.build_root / ".extra-symvers"
    merged_path.write_text("\n".join(acc.rows.values()) + "\n", encoding="utf-8")
    return str(merged_path), acc.conflicts
