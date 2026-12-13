#!/usr/bin/env python3
"""Run a Godot 4 project headless and report its errors with file and line.

Three steps: import the assets, parse every script, run the main scene for some frames.
This runs the project's own code. Only use it on projects you trust.

Exit codes: 0 no errors, 1 errors found, 2 wrong use, no Godot, or the wrong version.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".godot", ".git", ".import", "addons", "node_modules"}
NAMES = ("godot4", "godot", "Godot", "godot4.exe", "godot.exe")
MAC_APP = "/Applications/Godot.app/Contents/MacOS/Godot"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
HEAD = re.compile(r"^(?:USER )?(SCRIPT ERROR|SHADER ERROR|ERROR|WARNING|SCRIPT WARNING): ?(.*)$")
AT = re.compile(r"^\s+at: (.*) \((.*):(-?\d+)\)\s*$")
RES = re.compile(r"res://[^\s\"'():,]+")
UNKNOWN_NAME = re.compile(r'Identifier (?:"(\w+)" not declared|not found: (\w+))')


def find_godot(choice: str | None = None) -> str | None:
    """An explicit choice or GODOT wins. Otherwise look on PATH and in the macOS app folder."""
    explicit = choice or os.environ.get("GODOT")
    if explicit:
        return shutil.which(explicit)
    for name in NAMES:
        if found := shutil.which(name):
            return found
    return MAC_APP if os.access(MAC_APP, os.X_OK) else None


def parse_output(text: str) -> list[dict]:
    """Turn Godot's console output into findings."""
    found: list[dict] = []
    current: dict | None = None
    for raw in text.splitlines():
        line = ANSI.sub("", raw).rstrip()
        if head := HEAD.match(line):
            current = {
                "kind": head[1].lower(),
                "message": head[2],
                "file": None,
                "line": None,
                "source": "engine",
            }
            found.append(current)
            if path := RES.search(head[2]):
                current |= {"file": path[0].rstrip("."), "source": "project"}
        elif current and (at := AT.match(line)):
            if at[2].startswith("res://"):
                current |= {"file": at[2], "line": int(at[3]), "source": "project"}
            current = None
        elif current and line and not line.startswith(" ") and current["kind"].startswith("script"):
            current["message"] += " " + line  # a message may have more than one line
        elif not line:
            current = None
    for item in found:
        if item["kind"].startswith(("script", "shader")):
            item["source"] = "project"
    unique = {(i["kind"], i["message"], i["file"], i["line"]): i for i in found}
    return list(unique.values())


def autoloads(project: Path) -> set[str]:
    text = (project / "project.godot").read_text("utf-8-sig")
    section = re.search(r"^\[autoload\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
    return set(re.findall(r'^(\w+)\s*=\s*"\*', section[1], re.M)) if section else set()


def drop_autoload_noise(items: list[dict], names: set[str]) -> list[dict]:
    """--check-only does not load autoloads, so their names look undeclared. Godot itself is fine."""

    def noise(item: dict) -> bool:
        match = UNKNOWN_NAME.search(item["message"])
        return bool(match and (match[1] or match[2]) in names)

    if not any(noise(item) for item in items):
        return items
    # What is left of the same failure are lines that only say that the script did not load.
    follow_up = ("Failed to load script", "Failed to compile depended scripts", "Can't load script")
    return [i for i in items if not noise(i) and not any(text in i["message"] for text in follow_up)]


def run(command: list[str], timeout: float) -> tuple[int | None, str]:
    """Return (exit code, output). The exit code is None after a timeout."""
    try:
        done = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        return None, (error.stdout or b"").decode("utf-8", "replace")
    return done.returncode, done.stdout.decode("utf-8", "replace")


def scripts(project: Path) -> list[str]:
    found = []
    for folder, dirs, names in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not Path(folder, d, ".gdignore").exists())
        found += [Path(folder, n).relative_to(project).as_posix() for n in sorted(names) if n.endswith(".gd")]
    return found


def check(godot: str, project: Path, frames: int, timeout: float) -> list[dict]:
    base = [godot, "--headless", "--path", str(project)]
    names = autoloads(project)
    steps = [("import", [*base, "--import"])]
    if not (project / ".godot/global_script_class_cache.cfg").exists():
        # On the very first import Godot does not know the class_name types yet and may complain
        # about them. Script errors count from the second import on.
        steps.insert(0, ("first import", steps[0][1]))
    steps += [(f"parse {s}", [*base, "--check-only", "--script", f"res://{s}"]) for s in scripts(project)]
    if frames and re.search(r"^run/main_scene=", (project / "project.godot").read_text("utf-8-sig"), re.M):
        steps.append(("run", [*base, "--quit-after", str(frames)]))
    findings: dict[tuple, dict] = {}
    for step, command in steps:
        code, output = run(command, timeout)
        raw = parse_output(output)
        items = drop_autoload_noise(raw, names) if step.startswith("parse") else raw
        excused = len(items) < len(raw)
        if step == "first import":
            items = [item for item in raw if not item["kind"].startswith("script")]
        if code is None:
            items.append(_step_error(f"no end after {timeout:g} seconds"))
        elif code and step != "first import" and not excused and not any(_fails(i) for i in items):
            tail = " | ".join(ANSI.sub("", output).strip().splitlines()[-3:])
            items.append(_step_error(f"Godot ended with exit code {code}. {tail}".strip()))
        for item in items:
            findings.setdefault(
                (item["message"], item["file"], item["line"]),
                {"step": step.split()[-1 if "import" in step else 0], **item},
            )
    return list(findings.values())


def _step_error(message: str) -> dict:
    return {"kind": "error", "message": message, "file": None, "line": None, "source": "project"}


def _fails(item: dict, strict: bool = False) -> bool:
    return strict or ("error" in item["kind"] and item["source"] == "project")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="godot_check.py",
        description="Import, parse and run a Godot 4 project headless and list its errors.",
    )
    parser.add_argument("project", nargs="?", default=".", help="folder with project.godot (default: here)")
    parser.add_argument("--godot", help="Godot 4 binary (default: $GODOT, then PATH)")
    parser.add_argument(
        "--frames", type=int, default=60, help="frames to run the main scene, 0 to skip (default 60)"
    )
    parser.add_argument("--timeout", type=float, default=120, help="seconds for each step (default 120)")
    parser.add_argument("--strict", action="store_true", help="warnings and engine messages fail too")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    if args.frames < 0 or args.timeout <= 0:
        parser.error("--frames can't be negative and --timeout must be above 0")
    project = Path(args.project).resolve()
    if not (project / "project.godot").is_file():
        print(f"godot_check: no project.godot in {args.project}", file=sys.stderr)
        return 2
    godot = find_godot(args.godot)
    if not godot:
        wanted = args.godot or os.environ.get("GODOT")
        reason = f"{wanted} is not a program" if wanted else "no Godot on PATH"
        print(f"godot_check: {reason}. Install Godot 4, then use --godot or set GODOT.", file=sys.stderr)
        return 2
    try:
        _, version = run([godot, "--version"], 30)
        version = (version.strip().splitlines() or [""])[-1]
        if not version.startswith("4."):
            print(f"godot_check: need Godot 4, {godot} says {version or 'nothing'!r}", file=sys.stderr)
            return 2
        findings = check(godot, project, args.frames, args.timeout)
    except (OSError, UnicodeDecodeError) as error:
        print(f"godot_check: {error}", file=sys.stderr)
        return 2
    failed = [item for item in findings if _fails(item, args.strict)]
    if args.json:
        print(json.dumps({"godot": version, "ok": not failed, "findings": findings}, indent=2))
    else:
        for item in findings:
            place = f"{item['file']}:{item['line']}" if item["line"] else item["file"] or item["source"]
            print(f"{place}: {item['kind']}: {item['message']} [{item['step']}]")
        print(f"{len(failed)} error(s), {len(findings) - len(failed)} other message(s), Godot {version}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
