tool
extends KinematicBody2D

export(int) var speed = 200
onready var sprite = $Sprite

# KinematicBody2D in a comment is fine
func _ready():
	$Button.connect("pressed", self, "_on_pressed")
	print("yield( and KinematicBody2D in a string")

func _physics_process(delta):
	move_and_slide(Vector2.RIGHT * speed)
	yield(get_tree(), "idle_frame")
	rotation = deg2rad(90)
