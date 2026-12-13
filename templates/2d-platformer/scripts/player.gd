class_name Player
extends CharacterBody2D

@export var speed: float = 260.0
@export var jump_velocity: float = -460.0

var _gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")

@onready var _jump_sound: AudioStreamPlayer = $JumpSound


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y += _gravity * delta
	elif Input.is_action_just_pressed("ui_accept"):
		velocity.y = jump_velocity
		_jump_sound.play()
	velocity.x = Input.get_axis("ui_left", "ui_right") * speed
	move_and_slide()
