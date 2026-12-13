"""These tests use a small stand-in for Godot. CI runs the real one in a job of its own."""

import json
import sys
from pathlib import Path

import godot_check
import pytest

ROOT = Path(__file__).parent.parent
PLATFORMER = ROOT / "templates/2d-platformer"

OUTPUT = """\
Godot Engine v4.7.2.stable.official - https://godotengine.org

\x1b[1;31mSCRIPT ERROR:\x1b[0;91m Parse Error: Expected ":" after "if" condition.
\x1b[0;90m   at: GDScript::reload (res://player.gd:12)\x1b[0m
ERROR: Failed to load script "res://player.gd" with error "Parse error".
   at: load (modules/gdscript/gdscript_resource_format.cpp:46)
SCRIPT ERROR: Invalid call. Nonexistent function 'foo' in base 'Nil'.
   at: _ready (res://main.gd:7)
   GDScript backtrace (most recent call first):
       [0] _ready (res://main.gd:7)
WARNING: 3 resources still in use at exit.
   at: clear (core/io/resource.cpp:800)
"""


def test_output_becomes_findings_with_file_and_line():
    items = godot_check.parse_output(OUTPUT)
    assert [(i["kind"], i["file"], i["line"], i["source"]) for i in items] == [
        ("script error", "res://player.gd", 12, "project"),
        ("error", "res://player.gd", None, "project"),
        ("script error", "res://main.gd", 7, "project"),
        ("warning", None, None, "engine"),
    ]
    assert items[0]["message"] == 'Parse Error: Expected ":" after "if" condition.'


def test_autoload_names_are_read_and_excused():
    assert godot_check.autoloads(PLATFORMER) == {"Score"}
    text = (
        'SCRIPT ERROR: Parse Error: Identifier "{}" not declared in the current scope.\n'
        "   at: GDScript::reload (res://coin.gd:10)\n"
        'ERROR: Failed to load script "res://coin.gd" with error "Parse error".\n'
        "   at: load (modules/gdscript/x.cpp:1)\n"
    )
    score, typo = (godot_check.parse_output(text.format(name)) for name in ("Score", "Scroe"))
    assert godot_check.drop_autoload_noise(score, {"Score"}) == []
    assert len(godot_check.drop_autoload_noise(typo, {"Score"})) == 2


@pytest.fixture
def fake_godot(tmp_path):
    """A program that answers --version, writes down its arguments and prints what it is told to."""

    def make(version="4.7.2.stable", parse="", run="", code=0):
        path = tmp_path / "godot-stand-in"
        path.write_text(
            f"#!{sys.executable}\nimport sys\nargs = sys.argv[1:]\n"
            f"if args == ['--version']:\n    print({version!r}); sys.exit()\n"
            f"open({str(tmp_path / 'calls')!r}, 'a').write(' '.join(args) + '\\n')\n"
            f"if '--check-only' in args:\n    print({parse!r})\n"
            f"if '--quit-after' in args:\n    print({run!r}); sys.exit({code})\n",
            "utf-8",
        )
        path.chmod(0o755)
        return str(path)

    return make


def test_clean_project_runs_import_parse_and_main_scene(fake_godot, tmp_path, capsys):
    assert godot_check.main([str(PLATFORMER), "--godot", fake_godot(), "--frames", "5"]) == 0
    calls = (tmp_path / "calls").read_text().splitlines()
    assert calls[0].endswith("--import") and calls[-1].endswith("--quit-after 5")
    assert sum("--check-only --script res://scripts/" in call for call in calls) == 4
    assert "0 error(s)" in capsys.readouterr().out


def test_errors_set_the_exit_code_even_when_godot_says_zero(fake_godot, capsys):
    error = "SCRIPT ERROR: Boom\n   at: _ready (res://scripts/main.gd:9)"
    assert godot_check.main([str(PLATFORMER), "--godot", fake_godot(run=error), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["ok"]
    assert [(f["step"], f["file"], f["line"]) for f in report["findings"]] == [
        ("run", "res://scripts/main.gd", 9)
    ]


def test_crash_without_a_message_is_an_error(fake_godot, capsys):
    assert godot_check.main([str(PLATFORMER), "--godot", fake_godot(code=3)]) == 1
    assert "exit code 3" in capsys.readouterr().out


def test_warnings_fail_only_with_strict(fake_godot):
    godot = fake_godot(run="WARNING: slow\n   at: f (core/x.cpp:1)")
    assert godot_check.main([str(PLATFORMER), "--godot", godot]) == 0
    assert godot_check.main([str(PLATFORMER), "--godot", godot, "--strict"]) == 1


def test_wrong_use(fake_godot, tmp_path, monkeypatch, capsys):
    assert godot_check.main([str(tmp_path)]) == 2
    assert godot_check.main([str(PLATFORMER), "--godot", fake_godot(version="3.6.stable")]) == 2
    assert "need Godot 4" in capsys.readouterr().err
    monkeypatch.setenv("GODOT", str(tmp_path / "missing"))
    assert godot_check.main([str(PLATFORMER)]) == 2


def test_timeout_is_reported(tmp_path):
    code, _ = godot_check.run([sys.executable, "-c", "import time; time.sleep(9)"], 0.3)
    assert code is None
