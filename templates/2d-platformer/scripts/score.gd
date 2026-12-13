extends Node
## Autoload. Keeps the score, so that scenes don't need to know each other.

signal changed(value: int)

var value: int = 0:
	set(new_value):
		value = new_value
		changed.emit(value)
