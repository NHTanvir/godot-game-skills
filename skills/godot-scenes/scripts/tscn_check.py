#!/usr/bin/env python3
"""Check Godot 4 .tscn and .tres files: paths, ids, node parents, signals. No Godot needed.

Exit codes: 0 nothing found, 1 findings, 2 wrong use or a file that can't be read.
"""

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SKIP_DIRS = {".godot", ".git", ".import", "addons", "node_modules"}
# Node types that only exist in Godot 3. gd4_lint.py has the long list for scripts.
GODOT3_TYPES = {
    "KinematicBody2D": "CharacterBody2D",
    "KinematicBody": "CharacterBody3D",
    "Spatial": "Node3D",
    "Sprite": "Sprite2D",
    "AnimatedSprite": "AnimatedSprite2D",
    "Position2D": "Marker2D",
    "Particles2D": "GPUParticles2D",
    "Area": "Area3D",
    "Camera": "Camera3D",
    "RigidBody": "RigidBody3D",
    "StaticBody": "StaticBody3D",
    "CollisionShape": "CollisionShape3D",
    "MeshInstance": "MeshInstance3D",
    "DirectionalLight": "DirectionalLight3D",
    "YSort": "Node2D with y_sort_enabled",
    "Tween": "create_tween() in a script",
}
ATTRIBUTE = re.compile(r'(\w+)\s*=\s*("(?:\\.|[^"\\])*"|\w+\(\s*"?[^")]*"?\s*\)|\[[^\]]*\]|[^\s\]]+)', re.S)
REFERENCE = re.compile(r'\b(ExtResource|SubResource)\(\s*(?:"([^"]*)"|(\w+))\s*\)')


@dataclass
class Section:
    kind: str
    line: int
    attrs: dict[str, str]
    body: str = ""
    body_line: int = 0


@dataclass
class Report:
    findings: list[dict] = field(default_factory=list)

    def add(self, line: int, rule: str, message: str) -> None:
        self.findings.append({"line": line, "rule": rule, "message": message})


def parse(text: str) -> list[Section]:
    """Split a scene or resource file into sections. Brackets inside values don't start one."""
    sections: list[Section] = []
    i, line, size = 0, 1, len(text)
    depth, body_start = 0, 0
    at_line_start = True

    def skip_string(j: int) -> int:
        j += 1
        while j < size and text[j] != '"':
            j += 2 if text[j] == "\\" else 1
        if j >= size:
            raise ValueError(f"line {line}: a string is never closed")
        return j + 1

    while i < size:
        char = text[i]
        if char == '"':
            end = skip_string(i)
            line += text.count("\n", i, end)
            i, at_line_start = end, False
        elif char == ";" and at_line_start:
            i = text.find("\n", i)
            if i < 0:
                break
        elif char == "[" and at_line_start and depth == 0:
            j, inner = i + 1, 0
            while j < size and (text[j] != "]" or inner):
                if text[j] == '"':
                    j = skip_string(j)
                    continue
                inner += (text[j] == "[") - (text[j] == "]")
                j += 1
            if j >= size:
                raise ValueError(f"line {line}: a section header is never closed")
            if sections:
                sections[-1].body = text[body_start:i]
            head = text[i + 1 : j]
            kind = re.match(r"\s*(\w+)", head)
            if not kind:
                raise ValueError(f"line {line}: empty section header")
            attrs = {k: _unquote(v) for k, v in ATTRIBUTE.findall(head[kind.end() :])}
            start = line
            line += head.count("\n")
            sections.append(Section(kind[1], start, attrs, body_line=line))
            i = body_start = j + 1
            at_line_start = False
        else:
            if char == "\n":
                line += 1
                at_line_start = True
            elif not char.isspace():
                at_line_start = False
            depth = max(0, depth + (char in "([{") - (char in ")]}"))
            i += 1
    if sections:
        sections[-1].body = text[body_start:]
    return sections


def _unquote(value: str) -> str:
    if value.startswith('"') and value.endswith('"'):
        return re.sub(r"\\(.)", r"\1", value[1:-1])
    return value


def find_project(start: Path) -> Path | None:
    start = start.resolve()
    for folder in [start, *start.parents] if start.is_dir() else start.parents:
        if (folder / "project.godot").is_file():
            return folder
    return None


def resolve(path: str, project: Path | None, scene: Path) -> tuple[Path | None, str]:
    """Return (file, problem). Both are empty when the path can't be judged."""
    if path.startswith(("uid://", "user://")):
        return None, ""
    if path.startswith("res://"):
        if project is None:
            return None, ""
        base, relative = project, path.removeprefix("res://").split("::")[0]
    else:
        base, relative = scene.parent, path
    target = Path(os.path.normpath(base / relative))
    if Path(relative).is_absolute() or (project and not target.is_relative_to(project)):
        return None, "points outside the project"
    if not target.exists():
        return None, "does not exist"
    # Windows and macOS forgive wrong case; exported games and Linux don't.
    folder = base
    for part in target.relative_to(base).parts if target.is_relative_to(base) else ():
        if part not in os.listdir(folder):
            return None, "exists, but with other upper and lower case letters"
        folder /= part
    return target, ""


def _references(section: Section):
    head = " ".join(v for v in section.attrs.values() if "Resource(" in v)
    for match in REFERENCE.finditer(head):
        yield section.line, match[1], match[2] or match[3]
    # Text inside strings is data, not a reference.
    body = re.sub(
        r'(?<!\()"(?:\\.|[^"\\])*"', lambda m: re.sub(r"[^\n]", " ", m[0]), section.body, flags=re.S
    )
    for match in REFERENCE.finditer(body):
        yield section.body_line + body.count("\n", 0, match.start()), match[1], match[2] or match[3]


def check_text(text: str, scene: Path, project: Path | None) -> list[dict]:
    report = Report()
    try:
        sections = parse(text)
    except ValueError as error:
        line = int(re.match(r"line (\d+)", str(error))[1])
        report.add(line, "syntax", str(error).split(": ", 1)[1])
        return report.findings
    if not sections or sections[0].kind not in ("gd_scene", "gd_resource"):
        report.add(1, "header", "the file must start with [gd_scene ...] or [gd_resource ...]")
        return report.findings
    version = sections[0].attrs.get("format", "")
    if version == "2":
        report.add(1, "format", "format=2 is a Godot 3 file: open and save it in Godot 4 (format=3 or newer)")
    elif not version.isdigit():
        report.add(1, "format", "the header has no format number")

    ids: dict[str, dict[str, Path | None]] = {"ExtResource": {}, "SubResource": {}}
    for section in sections:
        kind = {"ext_resource": "ExtResource", "sub_resource": "SubResource"}.get(section.kind)
        if not kind:
            continue
        name = section.attrs.get("id")
        if not name:
            report.add(section.line, "missing-id", f"[{section.kind}] has no id")
            continue
        if name in ids[kind]:
            report.add(section.line, "duplicate-id", f'{section.kind} id "{name}" is used twice')
        target = None
        if kind == "ExtResource":
            path = section.attrs.get("path", "")
            if not path and "uid" not in section.attrs:
                report.add(section.line, "missing-path", f'ext_resource "{name}" has no path')
            elif path:
                target, problem = resolve(path, project, scene)
                if problem:
                    report.add(section.line, "missing-file", f"{path} {problem}")
        ids[kind][name] = target
        # A sub_resource can only use what stands above it, so check in file order.
        _check_references(section, ids, report)
    for section in sections:
        if section.kind in ("node", "resource"):
            _check_references(section, ids, report)
    if sections[0].kind == "gd_scene":
        _check_nodes(sections, ids["ExtResource"], report)
    return sorted(report.findings, key=lambda item: item["line"])


def _check_references(section: Section, ids: dict, report: Report) -> None:
    for line, kind, name in _references(section):
        if name not in ids[kind]:
            report.add(line, "unknown-id", f'{kind}("{name}") is not declared above this line')


def _check_nodes(sections: list[Section], files: dict[str, Path | None], report: Report) -> None:
    nodes = [s for s in sections if s.kind == "node"]
    if not nodes:
        report.add(1, "no-root", "the scene has no [node]")
        return
    root = nodes[0]
    if "parent" in root.attrs:
        report.add(root.line, "no-root", "the first node is the root and must not have parent=")
    paths: dict[str, Section] = {".": root}
    # Nodes that come from another scene are not listed here, so paths below them can't be judged.
    open_ended = {"."} if "instance" in root.attrs else set()

    def known(path: str) -> bool:
        if path in paths:
            return True
        parts = path.split("/")
        above = ["."] + ["/".join(parts[:n]) for n in range(1, len(parts))]
        return any(p in open_ended for p in above) or path.startswith(("..", "/", "%"))

    for node in nodes:
        name, kind = node.attrs.get("name", ""), node.attrs.get("type", "")
        if not name:
            report.add(node.line, "node-name", "a node has no name")
        elif re.search(r'[.:@/"%]', name):
            report.add(node.line, "node-name", f'node name "{name}" contains one of . : @ / " %')
        if kind in GODOT3_TYPES:
            report.add(
                node.line, "godot3-type", f"{kind} does not exist in Godot 4, use {GODOT3_TYPES[kind]}"
            )
        if node is root:
            continue
        parent = node.attrs.get("parent")
        if parent is None:
            report.add(
                node.line, "no-parent", f'node "{name}" has no parent=, but the scene already has a root'
            )
            continue
        if not known(parent):
            report.add(
                node.line, "unknown-parent", f'node "{name}": parent "{parent}" is not above this line'
            )
        path = name if parent == "." else f"{parent}/{name}"
        if path in paths:
            report.add(node.line, "duplicate-node", f'node "{path}" is there twice')
        paths[path] = node
        if "instance" in node.attrs or "instance_placeholder" in node.attrs:
            open_ended.add(path)

    for link in (s for s in sections if s.kind == "connection"):
        missing = [key for key in ("signal", "from", "to", "method") if not link.attrs.get(key)]
        if missing:
            report.add(link.line, "connection", f"[connection] has no {', '.join(missing)}")
            continue
        for key in ("from", "to"):
            if not known(link.attrs[key]):
                report.add(link.line, "connection", f'{key}="{link.attrs[key]}" is not a node in this scene')
        target = paths.get(link.attrs["to"])
        if target is not None and link.attrs["to"] not in open_ended:
            _check_method(link, target, files, report)


def _check_method(link: Section, node: Section, files: dict[str, Path | None], report: Report) -> None:
    method = link.attrs["method"]
    attached = re.search(r"^\s*script\s*=\s*(.+)$", node.body, re.M)
    if not attached:
        return  # it may be a built-in method such as queue_free
    reference = REFERENCE.match(attached[1])
    script = files.get(reference[2] or reference[3]) if reference and reference[1] == "ExtResource" else None
    if script is None or script.suffix != ".gd":
        return
    try:
        code = script.read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return
    if re.search(rf"^\s*(?:static\s+)?func\s+{re.escape(method)}\s*\(", code, re.M):
        return
    base = re.search(r"^\s*(?:class_name\s+\w+\s+)?extends\s+(.+?)\s*(?:#.*)?$", code, re.M)
    if method.startswith("_on_") and not (base and base[1] != node.attrs.get("type")):
        report.add(link.line, "missing-method", f"{script.name} has no func {method}()")


def check_project(project: Path) -> list[dict]:
    """Check the main scene and the autoloads named in project.godot."""
    report = Report()
    path = project / "project.godot"
    section = ""
    for number, line in enumerate(path.read_text("utf-8-sig").splitlines(), 1):
        if header := re.match(r"\[(\w+)\]\s*$", line):
            section = header[1]
        match = re.match(r'([\w/]+)="\*?((?:res|uid)://[^"]*)"', line)
        if match and (section == "autoload" or match[1] == "run/main_scene"):
            _, problem = resolve(match[2], project, path)
            if problem:
                report.add(number, "missing-file", f"{match[1]}: {match[2]} {problem}")
    return report.findings


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for name in paths:
        path = Path(name)
        if path.is_dir():
            for folder, dirs, names in os.walk(path):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                files += [
                    Path(folder, n)
                    for n in sorted(names)
                    if n.endswith((".tscn", ".tres")) or n == "project.godot"
                ]
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"{name}: no such file or folder")
    return list(dict.fromkeys(files))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tscn_check.py", description="Check Godot 4 scene and resource files."
    )
    parser.add_argument("paths", nargs="+", help=".tscn or .tres files, or a project folder")
    parser.add_argument("--project", help="folder with project.godot (default: look upwards from each file)")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    findings, unresolved = [], 0
    try:
        if args.project and not Path(args.project, "project.godot").is_file():
            raise FileNotFoundError(f"{args.project}: no project.godot there")
        files = collect(args.paths)
        for path in files:
            project = Path(args.project).resolve() if args.project else find_project(path)
            if path.name == "project.godot":
                items = check_project(path.resolve().parent)
            else:
                unresolved += project is None
                items = check_text(path.read_text("utf-8-sig"), path.resolve(), project)
            findings += [{"file": path.as_posix(), **item} for item in items]
    except (OSError, UnicodeDecodeError) as error:
        print(f"tscn_check: {error}", file=sys.stderr)
        return 2
    if not files:
        print("tscn_check: no .tscn or .tres files found", file=sys.stderr)
        return 2
    if unresolved:
        print(
            f"tscn_check: no project.godot above {unresolved} file(s), res:// paths not checked",
            file=sys.stderr,
        )
    if args.json:
        print(json.dumps({"files": len(files), "findings": findings}, indent=2))
    else:
        for item in findings:
            print(f"{item['file']}:{item['line']}: {item['message']} [{item['rule']}]")
        print(f"{len(findings)} finding(s) in {len(files)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
