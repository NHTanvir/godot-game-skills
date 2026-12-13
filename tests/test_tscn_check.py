import shutil
from pathlib import Path

import pytest
import tscn_check

ROOT = Path(__file__).parent.parent
HEAD = "[gd_scene format=3]\n"
ROOT_NODE = '[node name="Root" type="Node2D"]\n'


@pytest.fixture
def project(tmp_path):
    (tmp_path / "project.godot").write_text("config_version=5\n", "utf-8")
    return tmp_path


def check(project, text):
    return [(f["line"], f["rule"]) for f in tscn_check.check_text(text, project / "main.tscn", project)]


def test_broken_scene_reports_every_mistake(project):
    (project / "player.gd").write_text("extends Node2D\n", "utf-8")
    text = (ROOT / "tests/fixtures/broken.tscn").read_text("utf-8")
    assert sorted(check(project, text)) == [
        (3, "missing-file"),
        (4, "duplicate-id"),
        (4, "missing-file"),  # Player.gd, but the file is player.gd
        (7, "unknown-id"),
        (9, "godot3-type"),
        (11, "unknown-parent"),
        (12, "unknown-id"),
        (14, "connection"),
    ]


def test_strings_and_multi_line_values_do_not_confuse_the_parser(project):
    text = (
        HEAD + ROOT_NODE + 'text = "line one\n[node name=\\"x\\"]\nExtResource(\\"7\\")"\n'
        'data = {\n"a": [1,\n[2, 3]]\n}\n\n[node name="Child" type="Node" parent="Nope"]\n'
    )
    assert check(project, text) == [(11, "unknown-parent")]


def test_unclosed_string_is_reported_with_its_line(project):
    assert check(project, HEAD + ROOT_NODE + 'text = "never\n') == [(3, "syntax")]


def test_path_outside_the_project_is_refused(project):
    text = HEAD + '[ext_resource type="Script" path="res://../../etc/passwd" id="1"]\n' + ROOT_NODE
    assert check(project, text) == [(2, "missing-file")]


def test_nodes_inside_an_instanced_scene_are_not_judged(project):
    (project / "enemy.tscn").write_text(HEAD + ROOT_NODE, "utf-8")
    text = (
        HEAD
        + '[ext_resource type="PackedScene" path="res://enemy.tscn" id="1"]\n'
        + ROOT_NODE
        + '[node name="Enemy" parent="." instance=ExtResource("1")]\n'
        + '[node name="Extra" type="Node" parent="Enemy/Arm"]\n'
    )
    assert check(project, text) == []


def test_signal_method_must_exist_in_the_script(project):
    script = project / "main.gd"
    text = (
        HEAD
        + '[ext_resource type="Script" path="res://main.gd" id="1"]\n'
        + ROOT_NODE
        + 'script = ExtResource("1")\n\n[node name="B" type="Button" parent="."]\n\n'
        + '[connection signal="pressed" from="B" to="." method="_on_b_pressed"]\n'
    )
    script.write_text("extends Node2D\n\nfunc _on_c_pressed():\n\tpass\n", "utf-8")
    assert check(project, text) == [(8, "missing-method")]
    script.write_text("extends Node2D\n\nfunc _on_b_pressed() -> void:\n\tpass\n", "utf-8")
    assert check(project, text) == []


def test_godot3_format_root_and_duplicate_nodes(project):
    text = (
        "[gd_scene load_steps=2 format=2]\n"
        + ROOT_NODE
        + '[node name="A" type="Node" parent="."]\n[node name="A" type="Node" parent="."]\n[node name="B" type="Node"]\n'
    )
    assert check(project, text) == [(1, "format"), (4, "duplicate-node"), (5, "no-parent")]
    assert check(project, "hello\n") == [(1, "header")]


def test_templates_are_clean_and_a_deleted_file_is_noticed(tmp_path, capsys):
    assert tscn_check.main([str(ROOT / "templates")]) == 0
    copy = tmp_path / "game"
    shutil.copytree(ROOT / "templates/2d-platformer", copy)
    (copy / "art/coin.png").unlink()
    (copy / "scripts/score.gd").unlink()
    capsys.readouterr()
    assert tscn_check.main([str(copy)]) == 1
    out = capsys.readouterr().out
    assert "res://art/coin.png does not exist" in out
    assert "autoload" not in out and "Score: res://scripts/score.gd does not exist" in out
    assert tscn_check.main([str(tmp_path / "nothing")]) == 2
