---
name: godot-assets
description: Make free placeholder sprites, tiles, UI boxes and retro sound effects for a game prototype, offline and without API keys. Use when a Godot project needs art or sound and the user has not supplied any.
---

# Placeholder art and sound

Ask first if the user has their own files. If not, run these from the folder of this skill:

```
python scripts/make_placeholder.py sprite PROJECT/art/player.png --size 32x48 --color "#3a86ff" --label P1
python scripts/make_placeholder.py tile PROJECT/art/floor.png --size 64 --color "#8d99ae"
python scripts/make_placeholder.py ui PROJECT/art/panel.png --size 96x48 --color "#2b2d42" --label START
python scripts/sfx.py jump PROJECT/audio/jump.wav
python scripts/sfx.py coin PROJECT/audio/coin.wav --seed 4
```

- Sounds: `jump`, `coin`, `hit`, `laser`, `explosion`, `select`. Seed 0 is the plain sound, every other seed is a variation that stays the same.
- Files are never replaced without `--force`. Exit code 2 means wrong use.
- Use the final size in pixels, so that real art can take the same file name later.
- Run `godot --headless --path PROJECT --import` afterwards, or use the `godot-run` skill. Godot can't load a new PNG or WAV before it is imported.
- For pixel art, set `textures/canvas_textures/default_texture_filter=0` in the `[rendering]` section of `project.godot`.
- Tell the user which files are placeholders.
- For art or sound from the internet, check the licence of each file and write it down in a `CREDITS.md`. Don't assume that free to download means free to ship.
