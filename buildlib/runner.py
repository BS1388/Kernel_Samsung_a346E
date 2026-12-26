"""Step execution, logging, disk monitoring and exit codes."""
from __future__ import annotations

import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from buildlib.paths import Paths

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_PARTIAL = 3
MIN_FREE_MB = 1500


class BuildError(Exception):
    """A build step failed or a precondition was not met."""

    def __init__(self, message: str, log_path: Path | None = None) -> None:
        super().__init__(message)
        self.log_path = log_path


def log(message: str) -> None:
    print(message, flush=True)


def check_disk(paths: Paths, name: str) -> None:
    """Stop before a step when free space drops below MIN_FREE_MB."""
    paths.log_dir.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(
        ["df", "-Pm", str(paths.build_root)], capture_output=True, text=True
    )
    if done.returncode != 0:
        raise BuildError(f"df failed for {paths.build_root}: {done.stderr.strip()}")
    (paths.log_dir / f"{name}.df.log").write_text(done.stdout, encoding="utf-8")
    lines = done.stdout.strip().splitlines()
    if len(lines) < 2:
        raise BuildError(f"unexpected df output for {paths.build_root}")
    fields = lines[-1].split()
    try:
        available = int(fields[3])
    except (IndexError, ValueError) as exc:
        raise BuildError(f"unexpected df output for {paths.build_root}") from exc
    if available < MIN_FREE_MB:
        raise BuildError(
            f"free space {available} MB below {MIN_FREE_MB} MB at {paths.build_root}"
        )


def raise_step_error(name: str, returncode: int, log_path: Path) -> None:
    text = log_path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(\S+): Permission denied", text)
    if match:
        raise BuildError(
            f"step '{name}' hit a permission error on {match.group(1)}. "
            "No retry is performed. This is usually a just-relinked host tool on "
            "this filesystem; delete the stale binary and rerun.",
            log_path,
        )
    raise BuildError(
        f"step '{name}' failed with exit status {returncode}; see {log_path}",
        log_path,
    )


def run_step(
    name: str,
    command: Sequence[str],
    log_dir: Path,
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Run one command, streaming it to the console and to logs/<name>.log."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{name}.log"
    log(f"+ {' '.join(command)}")
    with log_path.open("w", encoding="utf-8", errors="replace") as handle:
        handle.write(f"+ {' '.join(command)}\n")
        process = subprocess.Popen(
            list(command),
            cwd=str(cwd) if cwd else None,
            env=dict(env) if env else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            bufsize=1,
        )
        assert process.stdout is not None
        for line in process.stdout:
            sys.stdout.write(line)
            handle.write(line)
        returncode = process.wait()
    if returncode != 0:
        raise_step_error(name, returncode, log_path)
    return log_path


@dataclass
class Runner:
    paths: Paths
    env: dict[str, str]
    env_overrides: dict[str, str]
    dry_run: bool = False

    def log(self, message: str) -> None:
        if not self.dry_run:
            log(message)

    def run_step(
        self,
        name: str,
        command: Sequence[str],
        *,
        cwd: Path | None = None,
    ) -> Path:
        if self.dry_run:
            self.print_command(command, cwd)
            return self.paths.log_dir / f"{name}.log"
        check_disk(self.paths, name)
        return run_step(name, command, self.paths.log_dir, cwd=cwd, env=self.env)

    def print_command(self, command: Sequence[str], cwd: Path | None = None) -> None:
        print("+ " + " ".join(str(part) for part in command), flush=True)
        if self.env_overrides:
            pairs = " ".join(
                f"{key}={shlex.quote(value)}"
                for key, value in self.env_overrides.items()
            )
            print(f"  env: {pairs}", flush=True)
        if cwd is not None:
            print(f"  cwd: {cwd}", flush=True)
