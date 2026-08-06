#!/usr/bin/env python3
"""Safely configure Codex for a Sol root and Luna Max workers."""

from __future__ import annotations

import argparse
import difflib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone

try:
    import tomllib
except ModuleNotFoundError as exc:  # pragma: no cover - depends on interpreter
    raise SystemExit("Python 3.11 or newer is required (tomllib is missing).") from exc


ROOT_MODEL = "gpt-5.6-sol"
ROOT_EFFORT = "max"
WORKER_MODEL = "gpt-5.6-luna"
WORKER_EFFORT = "max"
AGENT_FILENAME = "luna-worker.toml"

TOP_LEVEL_VALUES = {
    "model": json.dumps(ROOT_MODEL),
    "model_reasoning_effort": json.dumps(ROOT_EFFORT),
}
SECTION_VALUES = {
    "features": {
        "default_mode_request_user_input": "true",
    },
    "agents": {
        "enabled": "true",
        "default_subagent_model": json.dumps(WORKER_MODEL),
        "default_subagent_reasoning_effort": json.dumps(WORKER_EFFORT),
    },
}

KEY_RE = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z0-9_-]+)\s*=")


class UnsafeConfigError(RuntimeError):
    """Raised when a config cannot be updated without guessing."""


def default_codex_home() -> Path:
    configured = os.environ.get("CODEX_HOME")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".codex"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Configure Codex with Sol as root and Luna Max as workers."
    )
    parser.add_argument(
        "--codex-home",
        type=Path,
        default=default_codex_home(),
        help="Codex home directory (default: CODEX_HOME or ~/.codex).",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the proposed diff without writing files.",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Verify the expected setup without writing files.",
    )
    return parser.parse_args()


def table_header(line: str) -> tuple[str, bool] | None:
    candidate = line.split("#", 1)[0].strip()
    if candidate.startswith("[[") and candidate.endswith("]]"):
        return candidate[2:-2].strip(), True
    if candidate.startswith("[") and candidate.endswith("]"):
        return candidate[1:-1].strip(), False
    return None


def inline_comment(line: str) -> str:
    in_basic = False
    in_literal = False
    escaped = False
    for index, char in enumerate(line):
        if in_basic:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_basic = False
            continue
        if in_literal:
            if char == "'":
                in_literal = False
            continue
        if char == '"':
            in_basic = True
        elif char == "'":
            in_literal = True
        elif char == "#":
            return line[index:].rstrip()
    return ""


def rewrite_region(region: list[str], values: dict[str, str]) -> list[str]:
    rewritten: list[str] = []
    seen: set[str] = set()

    for line in region:
        match = KEY_RE.match(line)
        key = match.group("key") if match else None
        if key not in values:
            rewritten.append(line)
            continue
        if key in seen:
            continue
        comment = inline_comment(line)
        suffix = f"  {comment}" if comment else ""
        rewritten.append(f"{match.group('indent')}{key} = {values[key]}{suffix}")
        seen.add(key)

    trailing_blanks: list[str] = []
    while rewritten and not rewritten[-1].strip():
        trailing_blanks.insert(0, rewritten.pop())

    for key, value in values.items():
        if key not in seen:
            rewritten.append(f"{key} = {value}")

    rewritten.extend(trailing_blanks)
    return rewritten


def first_table_index(lines: list[str]) -> int:
    for index, line in enumerate(lines):
        if table_header(line) is not None:
            return index
    return len(lines)


def upsert_top_level(lines: list[str]) -> list[str]:
    boundary = first_table_index(lines)
    return rewrite_region(lines[:boundary], TOP_LEVEL_VALUES) + lines[boundary:]


def upsert_section(
    lines: list[str], section_name: str, values: dict[str, str]
) -> list[str]:
    starts = [
        index
        for index, line in enumerate(lines)
        if table_header(line) == (section_name, False)
    ]
    if len(starts) > 1:
        raise UnsafeConfigError(
            f"Duplicate [{section_name}] tables require manual resolution."
        )

    if not starts:
        result = list(lines)
        if result and result[-1].strip():
            result.append("")
        result.append(f"[{section_name}]")
        result.extend(f"{key} = {value}" for key, value in values.items())
        return result

    start = starts[0]
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if table_header(lines[index]) is not None:
            end = index
            break

    body = rewrite_region(lines[start + 1 : end], values)
    return lines[: start + 1] + body + lines[end:]


def render_config(original: str) -> str:
    if original.strip():
        try:
            tomllib.loads(original)
        except tomllib.TOMLDecodeError as exc:
            raise UnsafeConfigError(f"Existing config.toml is invalid: {exc}") from exc

    if "\r\n" in original:
        newline = "\r\n"
    elif "\n" in original:
        newline = "\n"
    else:
        newline = os.linesep
    lines = original.splitlines()
    lines = upsert_top_level(lines)
    for section_name, values in SECTION_VALUES.items():
        lines = upsert_section(lines, section_name, values)

    rendered = newline.join(lines).rstrip() + newline
    try:
        tomllib.loads(rendered)
    except tomllib.TOMLDecodeError as exc:  # pragma: no cover - defensive
        raise UnsafeConfigError(f"Generated config.toml is invalid: {exc}") from exc
    return rendered


def asset_path() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / AGENT_FILENAME


def load_agent_template() -> str:
    path = asset_path()
    content = path.read_text(encoding="utf-8")
    try:
        parsed = tomllib.loads(content)
    except tomllib.TOMLDecodeError as exc:
        raise UnsafeConfigError(f"Bundled agent template is invalid: {exc}") from exc
    expected = {
        "name": "luna_worker",
        "model": WORKER_MODEL,
        "model_reasoning_effort": WORKER_EFFORT,
    }
    for key, value in expected.items():
        if parsed.get(key) != value:
            raise UnsafeConfigError(
                f"Bundled agent template has {key}={parsed.get(key)!r}, "
                f"expected {value!r}."
            )
    return os.linesep.join(content.splitlines()).rstrip() + os.linesep


def read_existing(path: Path) -> str:
    if not path.exists():
        return ""
    if not path.is_file():
        raise UnsafeConfigError(f"Expected a file but found another object: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return handle.read()


def resolve_agent_path(codex_home: Path) -> Path:
    agents_directory = codex_home / "agents"
    canonical = agents_directory / AGENT_FILENAME
    if not agents_directory.exists():
        return canonical
    if not agents_directory.is_dir():
        raise UnsafeConfigError(
            f"Expected an agents directory but found another object: "
            f"{agents_directory}"
        )

    matches: list[Path] = []
    for candidate in sorted(agents_directory.glob("*.toml")):
        try:
            parsed = tomllib.loads(candidate.read_text(encoding="utf-8-sig"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            if candidate.stem.replace("-", "_") == "luna_worker":
                raise UnsafeConfigError(
                    f"Cannot inspect the existing Luna worker file "
                    f"{candidate}: {exc}"
                ) from exc
            continue
        if parsed.get("name") == "luna_worker":
            matches.append(candidate)

    if len(matches) > 1:
        rendered = ", ".join(str(path) for path in matches)
        raise UnsafeConfigError(
            f"Duplicate luna_worker role definitions found: {rendered}. "
            "Keep one active .toml file and move the others to backup names."
        )
    return matches[0] if matches else canonical


def next_backup_path(path: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    candidate = path.with_name(f"{path.name}.backup-{stamp}")
    sequence = 2
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.backup-{stamp}-{sequence}")
        sequence += 1
    return candidate


def backup_file(path: Path) -> Path | None:
    if not path.exists():
        return None
    destination = next_backup_path(path)
    shutil.copy2(path, destination)
    return destination


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists():
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def print_diff(path: Path, before: str, after: str) -> None:
    if before == after:
        print(f"[UNCHANGED] {path}")
        return
    previous_label = str(path) if path.exists() else f"{path} (missing)"
    diff = difflib.unified_diff(
        before.splitlines(),
        after.splitlines(),
        fromfile=previous_label,
        tofile=str(path),
        lineterm="",
    )
    print("\n".join(diff))


def verify_config(config_path: Path, agent_path: Path) -> list[str]:
    failures: list[str] = []

    if not config_path.is_file():
        failures.append(f"Missing config: {config_path}")
    else:
        try:
            config = tomllib.loads(config_path.read_text(encoding="utf-8-sig"))
        except tomllib.TOMLDecodeError as exc:
            failures.append(f"Invalid config TOML: {exc}")
        else:
            expected_paths = {
                "model": config.get("model"),
                "model_reasoning_effort": config.get("model_reasoning_effort"),
                "features.default_mode_request_user_input": (
                    config.get("features", {}).get("default_mode_request_user_input")
                ),
                "agents.enabled": config.get("agents", {}).get("enabled"),
                "agents.default_subagent_model": (
                    config.get("agents", {}).get("default_subagent_model")
                ),
                "agents.default_subagent_reasoning_effort": (
                    config.get("agents", {}).get(
                        "default_subagent_reasoning_effort"
                    )
                ),
            }
            expected_values = {
                "model": ROOT_MODEL,
                "model_reasoning_effort": ROOT_EFFORT,
                "features.default_mode_request_user_input": True,
                "agents.enabled": True,
                "agents.default_subagent_model": WORKER_MODEL,
                "agents.default_subagent_reasoning_effort": WORKER_EFFORT,
            }
            for key, expected in expected_values.items():
                actual = expected_paths[key]
                if actual != expected:
                    failures.append(
                        f"{key} is {actual!r}; expected {expected!r}."
                    )

    if not agent_path.is_file():
        failures.append(f"Missing custom agent: {agent_path}")
    else:
        try:
            agent = tomllib.loads(agent_path.read_text(encoding="utf-8-sig"))
        except tomllib.TOMLDecodeError as exc:
            failures.append(f"Invalid agent TOML: {exc}")
        else:
            expected_agent = {
                "name": "luna_worker",
                "model": WORKER_MODEL,
                "model_reasoning_effort": WORKER_EFFORT,
            }
            for key, expected in expected_agent.items():
                actual = agent.get(key)
                if actual != expected:
                    failures.append(
                        f"agent.{key} is {actual!r}; expected {expected!r}."
                    )
            if not str(agent.get("developer_instructions", "")).strip():
                failures.append("agent.developer_instructions is empty.")

    return failures


def main() -> int:
    args = parse_args()
    codex_home = args.codex_home.expanduser().resolve()
    if codex_home == Path(codex_home.anchor):
        print(f"[FAIL] Refusing to use a filesystem root as CODEX_HOME: {codex_home}")
        return 2

    config_path = codex_home / "config.toml"
    try:
        agent_path = resolve_agent_path(codex_home)
    except UnsafeConfigError as exc:
        print(f"[FAIL] {exc}")
        return 1 if args.check else 2

    if args.check:
        failures = verify_config(config_path, agent_path)
        if failures:
            for failure in failures:
                print(f"[FAIL] {failure}")
            return 1
        print(f"[OK] Root: {ROOT_MODEL} ({ROOT_EFFORT})")
        print(f"[OK] Worker: {WORKER_MODEL} ({WORKER_EFFORT})")
        print("[OK] Custom role: luna_worker")
        print("[OK] Default-mode request_user_input: enabled")
        return 0

    try:
        original_config = read_existing(config_path)
        original_agent = read_existing(agent_path)
        desired_config = render_config(original_config)
        desired_agent = load_agent_template()
    except (OSError, UnsafeConfigError) as exc:
        print(f"[FAIL] {exc}")
        return 2

    if args.dry_run:
        print_diff(config_path, original_config, desired_config)
        print_diff(agent_path, original_agent, desired_agent)
        return 0

    changed = False
    try:
        if original_config != desired_config:
            backup = backup_file(config_path)
            atomic_write(config_path, desired_config)
            changed = True
            print(f"[UPDATED] {config_path}")
            if backup:
                print(f"[BACKUP] {backup}")
        else:
            print(f"[UNCHANGED] {config_path}")

        if original_agent != desired_agent:
            backup = backup_file(agent_path)
            atomic_write(agent_path, desired_agent)
            changed = True
            print(f"[UPDATED] {agent_path}")
            if backup:
                print(f"[BACKUP] {backup}")
        else:
            print(f"[UNCHANGED] {agent_path}")
    except OSError as exc:
        print(f"[FAIL] Could not write configuration: {exc}")
        return 2

    failures = verify_config(config_path, agent_path)
    if failures:
        for failure in failures:
            print(f"[FAIL] {failure}")
        return 1

    if changed:
        print("[OK] Configuration verified. Start a new Codex session.")
    else:
        print("[OK] Configuration was already correct.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
