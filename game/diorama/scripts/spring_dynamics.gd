extends RefCounted
## Second-order spring-damper on the floor plane (world XZ as a Vector2).
##   f     natural frequency in Hz
##   zeta  damping: below 1 it overshoots, 1 is critical
##   r     initial response: 0 eases in, above 0 reacts at once

var y := Vector2.ZERO           ## position
var yd := Vector2.ZERO          ## velocity

var _k1 := 0.0
var _k2 := 0.0
var _k3 := 0.0
var _prev := Vector2.ZERO


func _init(f: float, zeta: float, r: float) -> void:
	_k1 = zeta / (PI * f)
	_k2 = 1.0 / (TAU * f * TAU * f)
	_k3 = r * zeta / (TAU * f)


func reset(value := Vector2.ZERO) -> void:
	y = value
	yd = Vector2.ZERO
	_prev = value


func step(dt: float, target: Vector2) -> Vector2:
	if dt <= 0.0:
		return y
	var target_vel := (target - _prev) / dt
	_prev = target
	# Clamping k2 keeps semi-implicit Euler stable however long the tick is.
	var k2 := maxf(_k2, maxf(dt * dt * 0.5 + dt * _k1 * 0.5, dt * _k1))
	y += yd * dt
	yd += (target + target_vel * _k3 - y - yd * _k1) * (dt / k2)
	return y
