import json
from pathlib import Path

import gd4_lint
import pytest
from gd4_rules import RULES

ROOT = Path(__file__).parent.parent
FIXTURE = ROOT / "tests/fixtures/godot3_player.gd"


def rules(source):
    return [item["rule"] for item in gd4_lint.lint(source)]


def test_fixture_reports_each_habit_on_its_line():
    found = {(item["line"], item["rule"]) for item in gd4_lint.lint(FIXTURE.read_text("utf-8"))}
    assert found == {
        (1, "tool"),
        (2, "class-KinematicBody2D"),
        (4, "export"),
        (5, "onready"),
        (9, "connect-strings"),
        (13, "move-and-slide-args"),
        (14, "yield"),
        (15, "function-deg2rad"),
    }


@pytest.mark.parametrize(
    "source",
    [
        "# yield(x)\n",
        'var a = "KinematicBody2D"\n',
        "var a = 'it\\'s a Spatial' # File\n",
        '"""\nonready var x\nyield(a)\n"""\n',
        'var a = r"\\d Spatial"\n',
        "var a = $Sprite\nvar b = $Area/Camera.position\nvar c = %Sprite\n",
        '@onready var a: Node = $"Spatial"\n',
        "@export var speed := 3.0\n@export_range(0, 1) var x := 0.5\n",
        "button.pressed.connect(_on_pressed)\nmove_and_slide()\n",
        'foo.connect("pressed", _on_pressed)\n',
        "enum Kind { Area, Path }\nvar k = Area\n",
        "class_name Reference\nextends Node\nvar x: Reference\n",
        "func update():\n\tpass\nfunc _draw():\n\tupdate()\n",
        "var t = create_tween()\\\n\t.set_loops()\n",
        "var t = (create_tween()\n\t.set_loops())\n",
        "var c = Color.RED\nvar d = Color.html(x)\n",
        "var x = my.File\n",
    ],
)
def test_valid_godot4_code_is_clean(source):
    assert rules(source) == []


@pytest.mark.parametrize(
    "source, rule",
    [
        ("var x = 5 %Sprite\n", "class-Sprite"),
        ("var s = $Sprite.rect_size\n", "member-rect_size"),
        ("func a():\n\t._ready()\n", "parent-call"),
        ("func _init(a).(a):\n\tpass\n", "super-init"),
        ("var hp = 1 setget set_hp\n", "setget"),
        ("remote func hit():\n", "rpc-keyword"),
        ("func _draw():\n\tpass\nfunc x():\n\tupdate()\n", "draw-update"),
        ("var c = Color.red\n", "color-constant"),
        ("var e = scene.instance()\n", "instance"),
        ('var a = "unterminated\nvar b: Spatial\n', "class-Spatial"),
        ('connect(\n\t"hit",\n\tself,\n\t"_on_hit")\n', "connect-strings"),
    ],
)
def test_godot3_code_is_found(source, rule):
    assert rules(source) == [rule]


def test_mask_keeps_length_and_lines():
    source = FIXTURE.read_text("utf-8")
    masked = gd4_lint.mask(source)
    assert len(masked) == len(source) and masked.count("\n") == source.count("\n")


def test_rule_ids_are_unique_and_there_are_many():
    assert len({rule.id for rule in RULES}) == len(RULES) > 100


def test_cli_json_exit_codes_and_project_class_names(tmp_path, capsys):
    (tmp_path / "a.gd").write_text("class_name Path\n", "utf-8")
    (tmp_path / "b.gd").write_text("var p: Path\nvar s: Spatial\n", "utf-8")
    (tmp_path / "addons").mkdir()
    (tmp_path / "addons/c.gd").write_text("yield(a)\n", "utf-8")
    assert gd4_lint.main([str(tmp_path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert [(f["line"], f["rule"], f["fix"]) for f in report["findings"]] == [(2, "class-Spatial", "Node3D")]
    assert gd4_lint.main([str(tmp_path / "a.gd")]) == 0
    assert gd4_lint.main([str(tmp_path / "missing.gd")]) == 2


def test_templates_are_clean():
    assert gd4_lint.main([str(ROOT / "templates")]) == 0
