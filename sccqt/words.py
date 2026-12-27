# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What an action does, in words. Needs no Qt.

Clean-room: written from `docs/actions.md` and `docs/profile-file.md`, with no
reference to the implementation in `scc_cc`.
"""

from collections.abc import Iterable

from sccprofile import CONTROLLER_BUTTONS, INPUT_NAMES, KEYWORDS, TOUCH_SENSORS, TRIGGERS, input_name_for_code
from sccprofile import AtLeast, Binding, Call, Constant, Macro, MultiAction, Node, Number, Opaque, String, match_call

NOTHING = "Not set"

_KEYS = {
	"KEY_ESC": "Escape", "KEY_GRAVE": "Grave", "KEY_MINUS": "-", "KEY_EQUAL": "=", "KEY_LEFTBRACE": "[",
	"KEY_RIGHTBRACE": "]", "KEY_CAPSLOCK": "Caps Lock", "KEY_SEMICOLON": ";", "KEY_APOSTROPHE": "'",
	"KEY_BACKSLASH": "\\", "KEY_102ND": "Extra key beside left Shift", "KEY_COMMA": ",", "KEY_DOT": ".",
	"KEY_SLASH": "/", "KEY_COMPOSE": "Menu key", "KEY_LEFTSHIFT": "Left Shift", "KEY_RIGHTSHIFT": "Right Shift",
	"KEY_LEFTCTRL": "Left Ctrl", "KEY_RIGHTCTRL": "Right Ctrl", "KEY_LEFTALT": "Left Alt",
	"KEY_RIGHTALT": "Right Alt", "KEY_LEFTMETA": "Left Meta", "KEY_RIGHTMETA": "Right Meta",
	"KEY_SYSRQ": "Print Screen", "KEY_SCROLLLOCK": "Scroll Lock", "KEY_PAGEUP": "Page Up",
	"KEY_PAGEDOWN": "Page Down", "KEY_UP": "Up arrow", "KEY_DOWN": "Down arrow", "KEY_LEFT": "Left arrow",
	"KEY_RIGHT": "Right arrow", "KEY_NUMLOCK": "Num Lock", "KEY_KPSLASH": "Keypad /", "KEY_KPASTERISK": "Keypad *",
	"KEY_KPMINUS": "Keypad -", "KEY_KPPLUS": "Keypad +", "KEY_KPENTER": "Keypad Enter", "KEY_KPDOT": "Keypad .",
	"KEY_CONFIG": "Media player", "KEY_PLAYPAUSE": "Play or pause", "KEY_STOP": "Stop", "KEY_VOLUMEDOWN": "Volume down",
	"KEY_VOLUMEUP": "Volume up", "KEY_HOMEPAGE": "Browser home", "KEY_PREVIOUSSONG": "Previous track",
	"KEY_NEXTSONG": "Next track", "KEY_BACK": "Browser back", "KEY_FORWARD": "Browser forward",
	"BTN_LEFT": "Left mouse button", "BTN_RIGHT": "Right mouse button", "BTN_MIDDLE": "Middle mouse button",
	"BTN_SIDE": "Mouse button 8", "BTN_EXTRA": "Mouse button 9", "BTN_TL": "Gamepad left bumper",
	"BTN_TR": "Gamepad right bumper", "BTN_SELECT": "Gamepad Select", "BTN_START": "Gamepad Start",
	"BTN_MODE": "Gamepad Guide", "BTN_THUMBL": "Gamepad left stick press", "BTN_THUMBR": "Gamepad right stick press",
	"BTN_A": "Gamepad A", "BTN_B": "Gamepad B", "BTN_X": "Gamepad X", "BTN_Y": "Gamepad Y",
}  # fmt: skip
_AXES = {
	"ABS_X": "Gamepad left stick, sideways", "ABS_Y": "Gamepad left stick, up and down",
	"ABS_RX": "Gamepad right stick, sideways", "ABS_RY": "Gamepad right stick, up and down",
	"ABS_Z": "Gamepad left trigger", "ABS_RZ": "Gamepad right trigger",
	"ABS_HAT0X": "Gamepad d-pad, sideways", "ABS_HAT0Y": "Gamepad d-pad, up and down",
	"REL_X": "Mouse, sideways", "REL_Y": "Mouse, up and down",
	"REL_WHEEL": "Scroll wheel", "REL_HWHEEL": "Sideways scroll wheel",
}  # fmt: skip
#: Pairs of axes that have a name of their own.
_PAIRS = {
	("ABS_X", "ABS_Y"): "Gamepad left stick", ("ABS_RX", "ABS_RY"): "Gamepad right stick",
	("ABS_HAT0X", "ABS_HAT0Y"): "Gamepad d-pad", ("REL_X", "REL_Y"): "Mouse",
	("REL_HWHEEL", "REL_WHEEL"): "Scroll wheel",
}  # fmt: skip
_HATS = {
	("hatup", "ABS_HAT0Y"): "Gamepad d-pad up", ("hatdown", "ABS_HAT0Y"): "Gamepad d-pad down",
	("hatleft", "ABS_HAT0X"): "Gamepad d-pad left", ("hatright", "ABS_HAT0X"): "Gamepad d-pad right",
}  # fmt: skip
_FOURS = {
	("Up arrow", "Down arrow", "Left arrow", "Right arrow"): "Arrow keys",
	("W", "S", "A", "D"): "W, A, S, D",
	("Gamepad d-pad up", "Gamepad d-pad down", "Gamepad d-pad left", "Gamepad d-pad right"): "Gamepad d-pad",
}
#: Wrappers that only fine-tune the action inside them.
_TUNING = frozenset({
	"sens", "rotate", "feedback", "feedbacktone", "feedbacksweep", "feedbackscript", "smooth", "deadzone", "position",
	"osd",
})  # fmt: skip
#: Wrappers that change when or how the action inside them happens.
_CHANGING = {
	"ball": "{}, as a trackball",
	"click": "{}, while pushed in",
	"pressed": "Tap {} when pressed",
	"released": "Tap {} when released",
	"inverted": "{}, while not pressed",
	"touched": "Tap {} when touched",
	"untouched": "Tap {} when no longer touched",
	"repeat": "Repeat {}",
	"circular": "{}, by circling",
	"circularabs": "{}, by angle",
}
_MENUS = frozenset({"menu", "hmenu", "gridmenu", "radialmenu", "quickmenu"})


def name_of_input(node: Node) -> str:
	"""What to call a key, button or axis that an action sends."""
	if isinstance(node, Number) and isinstance(node.value, int):
		known = input_name_for_code("Keys", node.value)
		name = known.name if known else node.render()
	elif isinstance(node, Constant):
		name = node.name
		known = INPUT_NAMES.get(name)
		if known:  # some keys have several names
			name = input_name_for_code(known.namespace, known.code).name
	else:
		return node.render()
	if name in _KEYS or name in _AXES:
		return _KEYS.get(name) or _AXES[name]
	if name.startswith("KEY_KP"):
		return "Keypad " + name.removeprefix("KEY_KP").capitalize()
	return name.removeprefix("KEY_").replace("_", " ").capitalize()


def describe(action: Node | None) -> str:
	"""What an action does, on one line."""
	if action is None or (isinstance(action, Constant) and action.name == "None"):
		return NOTHING
	match action:
		case Opaque():
			return action.text.strip()
		case MultiAction():
			if all(isinstance(a, Call) and a.keyword == "button" for a in action.actions):
				return " + ".join(map(describe, action.actions))
			return " and ".join(map(describe, action.actions))
		case Macro():
			return ", then ".join(map(describe, action.actions))
		case Constant() if action.name in KEYWORDS:
			return describe(Call(keyword=action.name))
		case Call():
			return _describe_call(action)
	return action.render()


def _describe_call(call: Call) -> str:
	match = match_call(call)
	if match is None or match.problems and any(p.level.value == "invalid" for p in match.problems):
		return call.render()  # not something to put into words
	args = {}
	for param, arg in zip(match.params, call.args, strict=True):
		args.setdefault(param.name, arg)
	inner = [a for a in call.args if isinstance(a, Call | MultiAction | Macro | Opaque)]
	word = call.keyword
	names = [a.name for a in call.args if isinstance(a, Constant)]

	if word == "button":
		return " or ".join(map(name_of_input, call.args))
	if word in ("press", "release", "tap"):
		times = f", {call.args[1].render()} times" if len(call.args) > 1 else ""
		return f"{word.capitalize()} {name_of_input(call.args[0])}{times}"
	if (word, *names) in _HATS:
		return _HATS[(word, *names)]
	if word in ("axis", "raxis"):
		text = name_of_input(call.args[0])
		if word == "raxis":
			return f"{text}, reversed"
		one_way = len(call.args) == 3 and isinstance(call.args[2], Number) and call.args[1].render() == "0"
		return f"{text}, {'−' if call.args[2].value < 0 else '+'}" if one_way else text
	if word in ("mouse", "trackpad"):
		return name_of_input(call.args[0]) if names and names[0].startswith("REL_") else "Mouse"
	if word == "trackball":
		return "Mouse, as a trackball"
	if word in ("XY", "relXY"):
		return _both_axes(call.args)
	if word in ("dpad", "dpad8"):
		return _directions([a for a in call.args if not isinstance(a, Number)])
	if word == "name" and isinstance(call.args[0], String):
		return call.args[0].value
	if word == "osd" and isinstance(call.args[-1], String):
		return f"Show “{call.args[-1].value}”"
	if word in _TUNING and inner:
		return describe(call.args[-1])
	if word in _CHANGING and inner:
		return _CHANGING[word].format(describe(call.args[-1]))
	if word == "trigger" and inner:
		return describe(call.args[-1])
	if word == "hold" or word == "doubleclick":
		return _timed("Hold" if word == "hold" else "Double-click", call.args[0], call.args[1:2])
	if word == "mode":
		return _modes(call.args)
	if word in _MENUS and isinstance(call.args[0], String):
		return f"Menu “{call.args[0].value.removesuffix('.menu')}”"
	if word == "profile" and isinstance(call.args[0], String):
		return f"Switch to profile “{call.args[0].value}”"
	if word == "type" and isinstance(call.args[0], String):
		return f"Type “{call.args[0].value}”"
	if word == "shell" and isinstance(call.args[0], String):
		return f"Run “{call.args[0].value}”"
	if word == "sleep":
		return f"wait {call.args[0].render()} s"
	if word == "cycle":
		return "Each press the next of: " + ", ".join(map(describe, call.args))
	return KEYWORDS[word].summary


def _both_axes(args: Iterable[Node]) -> str:
	args = list(args)
	names = []
	for arg in args:
		first = arg.args[0] if isinstance(arg, Call) and arg.args else None
		if isinstance(arg, Call) and arg.keyword in ("axis", "raxis", "mouse") and isinstance(first, Constant):
			names.append(first.name)
	return _PAIRS.get(tuple(names)) or _directions(args)


def _directions(args: list[Node]) -> str:
	words = tuple(map(describe, args))
	return _FOURS.get(words) or " / ".join("–" if w == NOTHING else w for w in words)


def _timed(how: str, action: Node, other: Iterable[Node]) -> str:
	normal = next(iter(other), None)
	text = f"{how}: {describe(action)}"
	parts = [words for words in (describe(normal), text) if words != NOTHING]
	return " · ".join(parts) if describe(action) != NOTHING else describe(normal)


def _condition(node: Node) -> str:
	if isinstance(node, AtLeast):
		return f"{TRIGGERS.get(node.input.name, node.input.name)} at {round(node.value.value * 100)}%"
	name = node.render()
	return CONTROLLER_BUTTONS.get(name) or TOUCH_SENSORS.get(name) or TRIGGERS.get(name) or name


def _modes(args: tuple[Node, ...]) -> str:
	pairs = list(zip(args[::2], args[1::2], strict=False))
	parts = [describe(args[-1])] if len(args) % 2 and describe(args[-1]) != NOTHING else []
	return " · ".join(parts + [f"With {_condition(c)}: {describe(a)}" for c, a in pairs])


def describe_binding(binding: Binding | None) -> str:
	"""What a binding does, on one line, not counting its name."""
	if binding is None:
		return NOTHING
	parts = []
	if binding.x or binding.y:
		actions = [(b.action if b else None) or Constant(name="None") for b in (binding.x, binding.y)]
		parts.append(_both_axes(actions))
	elif binding.dpad:
		parts.append(
			_directions([
				(b.action if isinstance(b, Binding) else None) or Constant(name="None") for b in binding.dpad
			])
		)
	elif binding.action is not None and describe(binding.action) != NOTHING:
		parts.append(describe(binding.action))
	if binding.ball is not None and parts:
		parts[0] = _CHANGING["ball"].format(parts[0])
	if binding.click and parts:
		parts[0] = _CHANGING["click"].format(parts[0])
	for how, other in (("Hold", binding.hold), ("Double-click", binding.doubleclick)):
		if other:
			parts.append(f"{how}: {describe_binding(other)}")
	for button, other in (binding.modes or {}).items():
		if isinstance(other, Binding):
			parts.append(f"With {_condition(Constant(name=button))}: {describe_binding(other)}")
	if binding.ring:
		parts.append(KEYWORDS["ring"].summary)
	if binding.tilt:
		parts.append(KEYWORDS["tilt"].summary)
	if binding.gestures:
		parts.append(KEYWORDS["gestures"].summary)
	return " · ".join(parts) or NOTHING
