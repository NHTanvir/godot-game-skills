class_name Player
extends CharacterBody2D

signal health_changed(value: int)

@export var speed: float = 220.0
@export_range(1, 10) var max_health: int = 3

var health: int = 0


func _ready() -> void:
	health = max_health


func _physics_process(_delta: float) -> void:
	velocity = Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down") * speed
	move_and_slide()


func take_hit() -> void:
	health = maxi(health - 1, 0)
	health_changed.emit(health)
