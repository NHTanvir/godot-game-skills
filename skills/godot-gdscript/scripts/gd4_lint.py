#!/usr/bin/env python3
"""Find Godot 3 code in .gd files of a Godot 4 project. Needs only Python 3.11+, no Godot.

Exit codes: 0 nothing found, 1 findings, 2 wrong use or a file that can't be read.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gd4_rules import GUIDE, RULES, Rule  # noqa: E402

SKIP_DIRS = {".godot", ".git", ".import", "addons", "node_modules"}
OPERAND_END = re.compile(r"[\w)\]\"'}]\s*$")
DECLARED = re.compile(r"\b(?:class_name|class|func|var|const|signal|enum)\s+(\w+)")
PARENT_CALL = re.compile(r"[ \t]*\.([a-zA-Z_]\w*)\s*\(")


def mask(source: str) -> str:
    """Blank out comments, strings and node paths. Length and line breaks stay the same."""
    out = list(source)

    def blank(start: int, end: int) -> None:
        for k in range(start, min(end, len(out))):
            if out[k] != "\n":
                out[k] = " "

    i, size = 0, len(source)
    while i < size:
        char = source[i]
        if char == "#":
            end = source.find("\n", i)
            end = size if end < 0 else end
            blank(i, end)
            i = end
        elif char in "\"'":
            i = _skip_string(source, i, blank)
        elif char == "$" or (char == "%" and not OPERAND_END.search(source[max(0, i - 40) : i])):
            # $Player/Sprite and %Sprite are node names, which may be anything.
            path = re.compile(r"[$%][\w/%.]*[\w/]").match(source, i)
            if path:
                # Stop at a dot that starts a member: $Sprite.position
                text = path[0]
                dot = re.search(r"(?<![/.])\.(?![./])", text)
                end = i + (dot.start() if dot else len(text))
                blank(i + 1, end)
                out[i] = "_"  # still an operand, so that ".x" behind it is a member
                i = end
            else:
                i += 1
        else:
            i += 1
    return "".join(out)


def _skip_string(source: str, i: int, blank) -> int:
    quote = source[i]
    raw = i > 0 and source[i - 1] == "r" and not (i > 1 and (source[i - 2].isalnum() or source[i - 2] == "_"))
    triple = source.startswith(quote * 3, i)
    width = 3 if triple else 1
    j = i + width
    while j < len(source):
        if source[j] == "\\":
            # Raw strings keep the backslash, but \" still does not close them.
            j += 2 if not raw or source[j + 1 : j + 2] in (quote, "\\") else 1
            continue
        if source.startswith(quote * width, j):
            break
        if source[j] == "\n" and not triple:
            break  # unterminated: don't swallow the rest of the file
        j += 1
    blank(i + width, j)
    return min(len(source), j + width) if source.startswith(quote * width, j) else j


def declared_names(masked: str) -> set[str]:
    names = set(DECLARED.findall(masked))
    for body in re.findall(r"\benum\b[^{\n]*\{([^}]*)\}", masked):
        names.update(re.findall(r"(?:^|,)\s*(\w+)", body))
    return names


def _parent_calls(masked: str):
    """Yield offsets of Godot 3 parent calls: a line that starts with .method()."""
    depth, offset, continued = 0, 0, False
    for line in masked.splitlines(keepends=True):
        match = PARENT_CALL.match(line)
        if match and depth == 0 and not continued:
            yield offset + match.start(1) - 1, match[1]
        depth = max(0, depth + sum(line.count(c) for c in "([{") - sum(line.count(c) for c in ")]}"))
        continued = line.rstrip().endswith("\\")
        offset += len(line)


def lint(source: str, project_names: frozenset[str] = frozenset()) -> list[dict]:
    masked = mask(source)
    known = declared_names(masked) | project_names
    found: dict[tuple[int, str], dict] = {}

    def add(offset: int, rule_id: str, message: str, fix: str) -> None:
        line = masked.count("\n", 0, offset) + 1
        column = offset - (masked.rfind("\n", 0, offset) + 1) + 1
        found.setdefault(
            (offset, rule_id),
            {"line": line, "column": column, "rule": rule_id, "message": message, "fix": fix},
        )

    for rule in RULES:
        if (rule.name and rule.name in known) or (rule.requires and not re.search(rule.requires, masked)):
            continue
        for match in rule.regex.finditer(masked):
            start = match.start() + len(match[0]) - len(match[0].lstrip())
            add(start, rule.id, rule.message, rule.fix)
    for offset, method in _parent_calls(masked):
        add(
            offset,
            "parent-call",
            f".{method}() no longer calls the parent class",
            f"super.{method}() or super()",
        )
    return [found[key] for key in sorted(found)]


def collect(paths: list[str], all_dirs: bool = False) -> list[Path]:
    files: list[Path] = []
    for name in paths:
        path = Path(name)
        if path.is_dir():
            for folder, dirs, names in os.walk(path):
                dirs[:] = sorted(d for d in dirs if all_dirs or d not in SKIP_DIRS)
                files += [Path(folder, n) for n in sorted(names) if n.endswith(".gd")]
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"{name}: no such file or folder")
    return list(dict.fromkeys(files))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gd4_lint.py", description="Find Godot 3 code in a Godot 4 project."
    )
    parser.add_argument("paths", nargs="*", help=".gd files or folders")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--all", action="store_true", help="also look in addons/ and hidden Godot folders")
    parser.add_argument("--rules", action="store_true", help="list every rule and stop")
    args = parser.parse_args(argv)
    if args.rules:
        rules = [*RULES, Rule("parent-call", "", "a line that starts with .method()", "super.method()")]
        for rule in rules:
            print(f"{rule.id:34} {rule.message} -> {rule.fix}")
        return 0
    if not args.paths:
        parser.error("give at least one .gd file or folder")
    try:
        sources = {path: path.read_text("utf-8-sig") for path in collect(args.paths, args.all)}
    except (OSError, UnicodeDecodeError) as error:
        print(f"gd4_lint: {error}", file=sys.stderr)
        return 2
    if not sources:
        print("gd4_lint: no .gd files found", file=sys.stderr)
        return 2
    classes = frozenset(
        name for text in sources.values() for name in re.findall(r"^\s*class_name\s+(\w+)", mask(text), re.M)
    )
    findings = [
        {"file": path.as_posix(), **item} for path, text in sources.items() for item in lint(text, classes)
    ]
    if args.json:
        print(json.dumps({"files": len(sources), "findings": findings, "guide": GUIDE}, indent=2))
    else:
        for item in findings:
            print(f"{item['file']}:{item['line']}:{item['column']}: {item['message']} [{item['rule']}]")
            print(f"    use: {item['fix']}")
        print(f"{len(findings)} finding(s) in {len(sources)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
