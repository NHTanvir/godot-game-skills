extends Node2D

@onready var _health_label: Label = $Hud/HealthLabel
@onready var _hit_sound: AudioStreamPlayer = $HitSound


func _on_player_health_changed(value: int) -> void:
	_health_label.text = "Health: %d" % value
	_hit_sound.play()
	if value == 0:
		get_tree().reload_current_scene.call_deferred()
