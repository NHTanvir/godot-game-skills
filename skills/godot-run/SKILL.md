---
name: godot-run
description: Check a Godot 4 project with the real engine, headless - import the assets, parse every script, run the main scene and list the errors with file and line. Use after each change to a Godot project, in CI, or when the user reports an error on start.
---

# Run Godot headless

This runs the code of the project. Only do it in projects the user trusts.

1. Run the check from the folder of this skill:

   ```
   python scripts/godot_check.py PROJECT_FOLDER
   ```

   It needs a Godot 4 editor build: `--godot PATH`, or the `GODOT` variable, or `godot` on PATH. If there is none, ask the user where Godot is. Don't download it without asking.
2. Exit code 0: no errors. 1: errors. 2: no Godot, wrong version or wrong folder. Add `--json` for JSON.
3. Fix the first error, then run it again. Later errors often come from the first one.
4. Say what you checked. A clean run shows that scripts compile and that the main scene runs for some frames. It does not show that the game plays well, and scenes that the main scene never loads are not run.

Options: `--frames 300` runs the main scene longer, `--frames 0` only imports and parses, `--timeout 300` gives large projects more time, `--strict` fails on warnings too.

## The commands behind it

```
godot --headless --path DIR --import
godot --headless --path DIR --check-only --script res://scripts/player.gd
godot --headless --path DIR --quit-after 60
```

- Run `--import` first in a fresh clone. Without the `.godot` folder, textures, sounds and `class_name` types are unknown.
- `--check-only` does not load autoloads and then says that their names are not declared. The script leaves those messages out.
- Godot can end with exit code 0 although a script failed, so read the output and not only the exit code.

## Look at the picture

Headless mode draws nothing. To get frames, run this where a display exists:

```
godot --path DIR --write-movie FRAMES_FOLDER/frame.png --fixed-fps 10 --quit-after 20
```

Then look at some of the PNG files.

More: [command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html).
