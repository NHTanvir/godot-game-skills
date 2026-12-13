"""Rules for gd4_lint.py: Godot 3 habits and their Godot 4 form.

Renames follow the rename table of Godot's own project upgrade tool
(editor/project_upgrade/renames_map_3_to_4.cpp, Godot 4.7.2) and the upgrade guide. Names that still mean
something in Godot 4 (Texture, Viewport, Light2D, Tween) are left out on purpose.
"""

import re
from dataclasses import dataclass

GUIDE = "https://docs.godotengine.org/en/stable/tutorials/migrating/upgrading_to_godot_4.html"


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: str
    message: str
    fix: str
    requires: str = ""  # only report when this pattern is also in the file
    name: str = ""  # skip when the project declares this name itself

    @property
    def regex(self) -> re.Pattern:
        return re.compile(self.pattern, re.M)


# Classes that were renamed or replaced. Same name plus "3D" when the value is "3D".
CLASSES = {
    "KinematicBody2D": "CharacterBody2D",
    "KinematicBody": "CharacterBody3D",
    "KinematicCollision": "3D",
    "Spatial": "Node3D",
    "SpatialMaterial": "StandardMaterial3D",
    "Sprite": "Sprite2D",
    "AnimatedSprite": "AnimatedSprite2D",
    "Position2D": "Marker2D",
    "Position3D": "Marker3D",
    "Area": "3D",
    "Camera": "3D",
    "RigidBody": "3D",
    "StaticBody": "3D",
    "PhysicsBody": "3D",
    "VehicleBody": "3D",
    "CollisionShape": "3D",
    "CollisionPolygon": "3D",
    "CollisionObject": "3D",
    "BoxShape": "3D",
    "SphereShape": "3D",
    "CapsuleShape": "3D",
    "RayCast": "3D",
    "MeshInstance": "3D",
    "MultiMeshInstance": "3D",
    "CubeMesh": "BoxMesh",
    "DirectionalLight": "3D",
    "OmniLight": "3D",
    "SpotLight": "3D",
    "Skeleton": "3D",
    "Path": "3D",
    "PathFollow": "3D",
    "SpringArm": "3D",
    "Particles": "GPUParticles3D",
    "Particles2D": "GPUParticles2D",
    "CPUParticles": "3D",
    "ParticlesMaterial": "ParticleProcessMaterial",
    "VisibilityNotifier2D": "VisibleOnScreenNotifier2D",
    "VisibilityNotifier": "VisibleOnScreenNotifier3D",
    "VisibilityEnabler2D": "VisibleOnScreenEnabler2D",
    "VideoPlayer": "VideoStreamPlayer",
    "ViewportContainer": "SubViewportContainer",
    "TextureProgress": "TextureProgressBar",
    "ToolButton": "Button with flat = true",
    "WindowDialog": "Window",
    "PopupDialog": "Popup",
    "DynamicFont": "FontFile",
    "BitmapFont": "FontFile",
    "OpenSimplexNoise": "FastNoiseLite",
    "AudioStreamSample": "AudioStreamWAV",
    "AudioStreamRandomPitch": "AudioStreamRandomizer",
    "StreamTexture": "CompressedTexture2D",
    "GIProbe": "VoxelGI",
    "YSort": "Node2D with y_sort_enabled = true",
    "Navigation2DServer": "NavigationServer2D",
    "Physics2DServer": "PhysicsServer2D",
    "VisualServer": "RenderingServer",
    "ARVRServer": "XRServer",
    "NetworkedMultiplayerENet": "ENetMultiplayerPeer",
    "StreamPeerSSL": "StreamPeerTLS",
    "TCP_Server": "TCPServer",
    "Reference": "RefCounted",
    "Directory": "DirAccess",
    "File": "FileAccess",
    "Quat": "Quaternion",
    "Transform": "3D",
    "PoolByteArray": "PackedByteArray",
    "PoolIntArray": "PackedInt32Array",
    "PoolRealArray": "PackedFloat32Array",
    "PoolStringArray": "PackedStringArray",
    "PoolVector2Array": "PackedVector2Array",
    "PoolVector3Array": "PackedVector3Array",
    "PoolColorArray": "PackedColorArray",
}

# Global functions.
FUNCTIONS = {
    "deg2rad": "deg_to_rad()",
    "rad2deg": "rad_to_deg()",
    "rand_range": "randf_range() or randi_range()",
    "stepify": "snapped()",
    "range_lerp": "remap()",
    "dectime": "move_toward()",
    "str2var": "str_to_var()",
    "var2str": "var_to_str()",
    "bytes2var": "bytes_to_var()",
    "var2bytes": "var_to_bytes()",
    "parse_json": "JSON.parse_string()",
    "to_json": "JSON.stringify()",
    "funcref": "a Callable: just write the method name without brackets",
    "move_and_slide_with_snap": "floor_snap_length and move_and_slide()",
}

# Methods and properties, reported on any object.
MEMBERS = {
    "linear_interpolate": "lerp",
    "get_slide_count": "get_slide_collision_count",
    "find_node": "find_child",
    "is_a_parent_of": "is_ancestor_of",
    "set_as_toplevel": "set_as_top_level",
    "get_collision_layer_bit": "get_collision_layer_value",
    "set_collision_layer_bit": "set_collision_layer_value",
    "world_to_map": "local_to_map",
    "add_color_override": "add_theme_color_override",
    "add_font_override": "add_theme_font_override",
    "add_stylebox_override": "add_theme_stylebox_override",
    "set_shader_param": "set_shader_parameter",
    "is_network_master": "is_multiplayer_authority",
    "set_network_master": "set_multiplayer_authority",
    "get_network_unique_id": "multiplayer.get_unique_id",
    "pause_mode": "process_mode",
    "hint_tooltip": "tooltip_text",
    "rect_position": "position",
    "rect_global_position": "global_position",
    "rect_size": "size",
    "rect_min_size": "custom_minimum_size",
    "rect_scale": "scale",
    "scancode": "keycode",
    "idle_frame": "process_frame",
}

SYNTAX = [
    Rule("onready", r"(?<![@\w.])onready\s+var\b", "onready is an annotation now", "@onready var"),
    Rule(
        "export",
        r"(?<![@\w.])export\s*(\([^)]*\))?\s*(?:onready\s+)?var\b",
        "export is an annotation now and the type goes behind the name",
        "@export var speed: float = 200.0 (or @export_range, @export_enum, @export_file)",
    ),
    Rule("tool", r"^tool[ \t]*$", "tool is an annotation now", "@tool on the first line"),
    Rule(
        "setget",
        r"\bsetget\b",
        "setget was removed",
        "a property block: var hp := 3: set(value): hp = value",
    ),
    Rule("yield", r"(?<![.\w])yield\s*\(", "yield was removed", "await object.signal_name"),
    Rule(
        "rpc-keyword",
        r"^[ \t]*(?:remote|remotesync|master|mastersync|puppet|puppetsync|sync)[ \t]+(?:func|var)\b",
        "network keywords were replaced by one annotation",
        '@rpc("any_peer", "call_local", "reliable") func ...',
    ),
    Rule(
        "connect-strings",
        r'\bconnect\s*\(\s*"[^"]*"\s*,\s*[^,()]+(?:\([^()]*\))?\s*,\s*"',
        "connect() no longer takes a target object and a method name",
        "button.pressed.connect(_on_pressed)",
    ),
    Rule(
        "move-and-slide-args",
        r"\bmove_and_slide\s*\(\s*[^)\s]",
        "move_and_slide() takes no arguments",
        "set the velocity property, then call move_and_slide()",
    ),
    Rule(
        "super-init",
        r"\bfunc\s+_init\s*\([^)]*\)\s*\.\s*\(",
        "the parent constructor is called inside the body",
        "func _init(a): then super(a) on the first line",
    ),
    Rule("instance", r"\.instance\s*\(", "PackedScene.instance() was renamed", ".instantiate()"),
    Rule("empty", r"\.empty\s*\(\s*\)", "empty() was renamed", ".is_empty()"),
    Rule("json-print", r"\bJSON\.print\s*\(", "JSON.print() was renamed", "JSON.stringify()"),
    Rule("change-scene", r"\.change_scene\s*\(", "change_scene() was renamed", ".change_scene_to_file()"),
    Rule(
        "tween-node",
        r"\bTween\.new\s*\(|\.interpolate_(?:property|method|callback)\s*\(",
        "the Tween node was removed",
        'create_tween().tween_property(node, "position", target, 0.5)',
    ),
    Rule(
        "os-window",
        r"\bOS\.(?:window_\w+|(?:get|set)_window_\w+|is_window_\w+|get_screen_size|vsync_enabled)",
        "window functions left OS",
        "get_window() or DisplayServer",
    ),
    Rule("os-time", r"\bOS\.get_ticks_(?:msec|usec)\b", "clock functions left OS", "Time.get_ticks_msec()"),
    Rule("editor-hint", r"\bEngine\.editor_hint\b", "editor_hint is a method now", "Engine.is_editor_hint()"),
    Rule(
        "mouse-button",
        r"(?<![.\w])BUTTON_(?:LEFT|RIGHT|MIDDLE|WHEEL_UP|WHEEL_DOWN)\b",
        "mouse constants were renamed",
        "MOUSE_BUTTON_LEFT and so on",
    ),
    Rule("key-control", r"\bKEY_CONTROL\b", "KEY_CONTROL was renamed", "KEY_CTRL"),
    Rule("type-real", r"\bTYPE_REAL\b", "TYPE_REAL was renamed", "TYPE_FLOAT"),
    Rule(
        "color-constant",
        r"(?<![.\w])Color\.[a-z]+\b(?!\s*\()(?<!Color\.r)(?<!Color\.g)(?<!Color\.b)(?<!Color\.a)",
        "colour constants are upper case",
        "Color.RED, Color.DARK_BLUE",
    ),
    Rule(
        "draw-update",
        r"(?<![.\w])(?:self\.)?update\s*\(\s*\)",
        "CanvasItem.update() was renamed",
        "queue_redraw()",
        requires=r"\bfunc\s+_draw\s*\(",
        name="update",
    ),
]


def _class_rule(old: str, new: str) -> Rule:
    new = old + "3D" if new == "3D" else new
    return Rule(f"class-{old}", rf"(?<![.\w]){old}\b", f"{old} does not exist in Godot 4", new, name=old)


RULES = (
    SYNTAX
    + [_class_rule(old, new) for old, new in CLASSES.items()]
    + [
        Rule(f"function-{old}", rf"(?<![.\w]){old}\s*\(", f"{old}() was removed or renamed", new, name=old)
        for old, new in FUNCTIONS.items()
    ]
    + [
        Rule(f"member-{old}", rf"\b{old}\b", f"{old} was renamed", new, name=old)
        for old, new in MEMBERS.items()
    ]
)
