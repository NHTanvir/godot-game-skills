# godot-game-skills — Godot AI agent skills that make GDScript 4 games compile and run

[![CI](https://github.com/NHTanvir/godot-game-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/NHTanvir/godot-game-skills/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Four skills for AI coding agents that work on Godot 4 games in GDScript. Each one comes with a small Python script that checks the agent's work: Godot 3 leftovers, broken scene files, and errors from the real engine.

| Skill | What it does | Script |
|---|---|---|
| [godot-gdscript](skills/godot-gdscript/SKILL.md) | GDScript 4 rules and traps | `gd4_lint.py` finds Godot 3 code, no Godot needed |
| [godot-scenes](skills/godot-scenes/SKILL.md) | Edit `.tscn` and `.tres` as text | `tscn_check.py` checks paths, ids, parents and signals, no Godot needed |
| [godot-run](skills/godot-run/SKILL.md) | Check with the real engine | `godot_check.py` imports, parses and runs headless |
| [godot-assets](skills/godot-assets/SKILL.md) | Placeholder art and sound | `make_placeholder.py` draws PNG, `sfx.py` makes WAV |

## Install

```
npx skills add NHTanvir/godot-game-skills
```

Or copy the folders in `skills/` into `.claude/skills/`. The scripts need Python 3.11 or newer and nothing else. Only `godot_check.py` needs [Godot 4](https://godotengine.org/download).

To make an agent use them, put this in your `AGENTS.md` or `CLAUDE.md`:

```
This is a Godot 4 project. Load the godot-gdscript skill before writing any .gd file.
After each change run gd4_lint.py, tscn_check.py and godot_check.py, and fix every error.
Use make_placeholder.py and sfx.py for assets unless the user supplies art and audio.
```

## Use

Find Godot 3 code:

```
$ python skills/godot-gdscript/scripts/gd4_lint.py my-game
my-game/player.gd:2:9: KinematicBody2D does not exist in Godot 4 [class-KinematicBody2D]
    use: CharacterBody2D
my-game/player.gd:14:2: yield was removed [yield]
    use: await object.signal_name
...
8 finding(s) in 1 file(s)
```

Comments, strings and node paths such as `$Sprite` are ignored, and so are names that your project declares itself. `--rules` lists all rules.

Check scenes:

```
$ python skills/godot-scenes/scripts/tscn_check.py my-game
my-game/scenes/coin.tscn:4: res://art/coin.png does not exist [missing-file]
my-game/scenes/main.tscn:51: node "ScoreLabel": parent "HUD" is not above this line [unknown-parent]
2 finding(s) in 4 file(s)
```

Run the real engine. This runs the code of the project, so only use it on projects you trust:

```
python skills/godot-run/scripts/godot_check.py my-game --godot /path/to/godot
```

Make a sprite and a sound:

```
$ python skills/godot-assets/scripts/make_placeholder.py sprite my-game/art/player.png --size 32x48 --label P1
$ python skills/godot-assets/scripts/sfx.py jump my-game/audio/jump.wav
```

### Options

| Script | Options |
|---|---|
| `gd4_lint.py PATH...` | `--json`, `--all` (also `addons/`), `--rules` |
| `tscn_check.py PATH...` | `--json`, `--project DIR` |
| `godot_check.py [DIR]` | `--godot FILE`, `--frames N` (60), `--timeout SECONDS` (120, per step), `--strict`, `--json` |
| `make_placeholder.py sprite\|tile\|ui FILE` | `--size 32x48`, `--color #rrggbb`, `--label TEXT`, `--force` |
| `sfx.py PRESET FILE` | `--seed N`, `--volume 0.5`, `--force` |

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Nothing found, or the file was written |
| 1 | Findings |
| 2 | Wrong use, a file that can't be read, or no Godot 4 |

## Templates

[templates/2d-platformer](templates/2d-platformer) has a player, coins and a score autoload. [templates/top-down](templates/top-down) has a player, an enemy that follows, and health. Copy a folder and open it in Godot 4. Both use the built-in `ui_*` input actions, so the arrow keys work at once. All art and sound in them comes from the two scripts above.

CI downloads the official Godot 4.7.2 build, checks its SHA-512 and runs `godot_check.py` on both templates.

## When to use something else

Use `godot-game-skills` when you build in Godot 4 and want agent-written code that compiles, scenes that load and free placeholder assets. Use [godogen](https://github.com/htdt/godogen) when you want to choose among Godot, Bevy, Babylon.js or three.js, or generate real art, 3D models and voice through paid APIs or a local GPU.

## Questions

**Why does my AI write Godot 3 code in a Godot 4 project?**
Godot 4 renamed many classes and methods, and a lot of older example code still uses the old names. A model that learned from both mixes them. A linter that names the line and the new form lets the agent repair it by itself.

**KinematicBody2D not found in Godot 4: what replaces it?**
`CharacterBody2D`. Set its `velocity` property and call `move_and_slide()` without arguments. In 3D, `KinematicBody` became `CharacterBody3D`.

**How do I run Godot headless to check scripts in CI?**
Run `godot --headless --path DIR --import` first, then `--check-only --script res://file.gd` for each script. Read the output too, because the exit code does not show every script error. `godot_check.py` does all of this, and the [workflow of this repo](.github/workflows/ci.yml) is an example.

## Limits

- GDScript only, no C#. Shaders and `.gdextension` files are not checked.
- The linter matches names and patterns. It does not know types, so a method of your own with an old Godot name can be flagged when it is declared in a different file.
- `tscn_check.py` does not judge nodes inside an instanced scene, and it can't check references that only have a `uid://`.
- `godot_check.py` runs the main scene only. Scenes that are never loaded are parsed by nobody except `tscn_check.py`.
- The CI run proves that the templates load and compile on Linux. Nobody has tested how they play. The scripts are tested on Linux, not on Windows or macOS.

## Contributing

```
pip install --group dev
ruff check . && pytest
```

`pip install --group` needs pip 25.1 or newer. A new lint rule goes into [gd4_rules.py](skills/godot-gdscript/scripts/gd4_rules.py) with a test for a hit and, if the name is a common word, one for a false alarm.

## License

[MIT](LICENSE)
