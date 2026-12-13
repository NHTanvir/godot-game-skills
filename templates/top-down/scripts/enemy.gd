extends CharacterBody2D

@export var speed: float = 90.0
@export var target: Player

@onready var _cooldown: Timer = $Cooldown


func _physics_process(_delta: float) -> void:
	if target == null:
		return
	velocity = global_position.direction_to(target.global_position) * speed
	move_and_slide()
	for index in get_slide_collision_count():
		if get_slide_collision(index).get_collider() == target and _cooldown.is_stopped():
			target.take_hit()
			_cooldown.start()
