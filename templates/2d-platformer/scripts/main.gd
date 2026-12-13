extends Node2D

@onready var _score_label: Label = $Hud/ScoreLabel
@onready var _coin_sound: AudioStreamPlayer = $CoinSound


func _ready() -> void:
	Score.changed.connect(_on_score_changed)


func _on_score_changed(value: int) -> void:
	_score_label.text = "Coins: %d" % value
	_coin_sound.play()
