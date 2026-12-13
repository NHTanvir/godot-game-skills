---
name: godot-gdscript
description: Write GDScript for Godot 4 and find leftover Godot 3 code with a linter. Use before writing or changing any .gd file in a Godot 4 project, when porting from Godot 3, or when errors mention KinematicBody2D, yield, onready, export or connect.
---

# GDScript for Godot 4

1. Open `project.godot`. `config_version=5` means Godot 4. Stop and ask if it is older.
2. Write the code with the rules below.
3. Run the linter from the folder of this skill and fix every finding:

   ```
   python scripts/gd4_lint.py PROJECT_FOLDER
   ```

   Exit code 0: clean. 1: findings, each with the Godot 4 form. 2: wrong path. Add `--json` for JSON and `--rules` to list all rules. `addons/` is skipped unless you pass `--all`.
4. Then use the `godot-scenes` and `godot-run` skills. The linter only knows old names, not types.

## Write it this way

| Job | Godot 4 |
|---|---|
| Inspector value | `@export var speed: float = 200.0`, `@export_range(0, 10) var lives := 3` |
| Node reference | `@onready var label: Label = $Hud/Label` |
| Connect | `button.pressed.connect(_on_pressed)`, with data: `.connect(_on_pressed.bind(3))` |
| Emit | `signal hit(damage: int)` and `hit.emit(5)` |
| Wait | `await get_tree().create_timer(0.5).timeout` |
| Move a body | set `velocity`, then call `move_and_slide()` without arguments |
| Setter | `var hp: int = 3:` and on the next lines `set(value):` with the body |
| Tween | `create_tween().tween_property(node, "position", target, 0.3)` |
| New scene | `add_child(scene.instantiate())` |
| Change scene | `get_tree().change_scene_to_file("res://scenes/menu.tscn")` |
| Parent method | `super()` in the same method, `super.other()` for another one |
| Read a file | `FileAccess.open(path, FileAccess.READ)`, returns null on failure |
| JSON | `JSON.parse_string(text)`, `JSON.stringify(data)` |

## Traps that give no error

- `velocity` is in pixels per second. Don't multiply it by `delta` before `move_and_slide()`. Gravity is an acceleration, so that one does need `delta`.
- `Array.slice(a, b)` leaves `b` out. In Godot 3 it was included.
- `Camera2D.zoom` is the other way round: higher numbers zoom in.
- `@onready` values are null until `_ready()`. Don't use them in `_init()` or in a setter that runs earlier.
- A setter also runs when the script itself assigns the property, but not inside the setter.
- Put physics and movement in `_physics_process()`, not in `_process()`.
- Use `call_deferred` to add or remove bodies, or to change the scene, inside a physics callback.

The official list of changes: [Upgrading from Godot 3 to Godot 4](https://docs.godotengine.org/en/stable/tutorials/migrating/upgrading_to_godot_4.html).
