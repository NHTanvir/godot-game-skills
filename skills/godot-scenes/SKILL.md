---
name: godot-scenes
description: Edit Godot 4 .tscn and .tres files by hand without breaking them, and check paths, ids, node parents and signal connections with a script. Use when creating or changing scenes as text, when a scene does not open, or when a resource is missing.
---

# Godot 4 scenes as text

1. Close the scene in the editor first, or the editor may write its own version over yours.
2. Edit the file with the rules below.
3. Run the checker from the folder of this skill and fix every finding:

   ```
   python scripts/tscn_check.py PROJECT_FOLDER
   ```

   Exit code 0: clean. 1: findings with line numbers. 2: wrong path. Add `--json` for JSON. Given a folder, it also checks the main scene and the autoloads in `project.godot`.
4. Load the scene in the real engine with the `godot-run` skill.

## Shape of a scene

```
[gd_scene format=3]

[ext_resource type="Script" path="res://scripts/door.gd" id="1_script"]

[sub_resource type="RectangleShape2D" id="Shape_door"]
size = Vector2(32, 64)

[node name="Door" type="Area2D"]
script = ExtResource("1_script")

[node name="Shape" type="CollisionShape2D" parent="."]
shape = SubResource("Shape_door")

[connection signal="body_entered" from="." to="." method="_on_body_entered"]
```

## Rules

- Keep this order: header, `ext_resource`, `sub_resource`, `node`, `connection`.
- The first node is the root and has no `parent`. Its children have `parent="."`. Deeper nodes have the path without the root name: `parent="Arm/Hand"`.
- A parent stands above its children.
- Ids are text in quotes. An id is used once per kind. `ExtResource("1_script")` must match an `id` in the file.
- Another scene: `[node name="Coin" parent="." instance=ExtResource("2_coin")]`, with a `PackedScene` ext_resource and no `type`.
- Leave out `uid="uid://..."` for new files. Godot adds it. Never invent one, and never change one that is there.
- Paths are case sensitive in exported games, also when your computer forgives it.
- A collision object without a `CollisionShape2D` child with a `shape` collides with nothing and gives no error.
- Connect a signal in the scene or in the script, not in both.
