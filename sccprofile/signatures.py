# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What arguments each keyword takes.

A `Signature` is a sequence of parameters. Some sit in an `OptionalGroup`,
which is given or left out as a whole, and some in a `RepeatedGroup`, which can
be given many times. Groups nest: in `sens(x_axis [, y_axis [, z_axis]],
action)` the third number is possible only with the second.

A keyword has more than one signature when it has unrelated forms. Only `osd`
does: it shows a message, or wraps an action.

Everything here is documented, or was explained by the project's maintainer,
except what is marked *observed*: a parameter, type or name that real profiles
use and neither describes. It is recorded so
that an editor can open those profiles, and marked so that nobody mistakes it
for a promise. `sccprofile.check` reports every use of one.

Clean-room: written from `docs/actions.md`, `docs/action-grammar.md`,
`docs/profile-file.md`, the profile corpus and the maintainer's answers about
`mouse`, `dpad` and the touch sensors, with no reference to the implementation
in `scc_cc`.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum

from .names import CONTROLLER_BUTTONS, OFFERED_INPUTS, TOUCH_SENSORS, TRIGGERS

#: The modes the `deadzone` key and modifier accept.
DEADZONE_MODES = ("CUT", "ROUND", "LINEAR", "MINIMUM")

#: The sides haptic feedback can be played on.
FEEDBACK_SIDES = ("LEFT", "RIGHT", "BOTH")

#: The modes of `hipfire`.
HIPFIRE_MODES = ("NORMAL", "EXCLUSIVE", "SENSIBLE")


class ParamType(Enum):
	"""What kind of value a parameter holds, and so what an editor should show."""

	#: Another action, or `None` for no action.
	ACTION = "action"
	#: Another action, which has to be a `button(...)`.
	BUTTON_ACTION = "button action"
	NUMBER = "number"
	WHOLE_NUMBER = "whole number"
	#: `True` or `False`.
	BOOLEAN = "boolean"
	TEXT = "text"
	#: Text naming a profile.
	PROFILE = "profile name"
	#: Text naming a menu in the profile, or a menu file.
	MENU = "menu name"
	#: Text describing a drawn shape, such as `'UD'`.
	GESTURE = "gesture"
	#: A key, or a mouse or gamepad button: `Keys.KEY_*` and `Keys.BTN_*`.
	KEY = "key or button"
	#: A gamepad axis: `Axes.ABS_*`.
	ABS_AXIS = "gamepad axis"
	#: A mouse axis or wheel: `Rels.REL_*`.
	REL_AXIS = "mouse axis"
	#: A button on the controller itself, such as `LGRIP`.
	CONTROLLER_BUTTON = "controller button"
	#: A touch sensor on the controller itself, such as `LPADTOUCH`.
	TOUCH_SENSOR = "touch sensor"
	#: A trigger pulled at least so far, such as `RT >= 0.7`.
	THRESHOLD = "trigger threshold"
	#: One of the parameter's own `names`, and nothing else.
	CHOICE = "choice"


_OFFERED = {
	ParamType.KEY: ("Keyboard", "Mouse buttons", "Gamepad buttons"),
	ParamType.ABS_AXIS: ("Gamepad axes",),
	ParamType.REL_AXIS: ("Mouse axes",),
}


@dataclass(frozen=True)
class Param:
	"""One parameter."""

	name: str
	#: The kinds of value accepted. Usually one.
	types: tuple[ParamType, ...]
	#: A short label for a user interface.
	summary: str
	#: What leaving it out means, as it would be written; None if not documented.
	default: str | None = None
	minimum: float | None = None
	maximum: float | None = None
	#: The unit of a number, where there is one.
	unit: str = ""
	#: Constants accepted besides what `types` allows, such as `SAME`.
	names: tuple[str, ...] = ()
	#: True if the whole parameter is observed and not documented.
	observed: bool = False
	#: Further kinds of value that are observed and not documented.
	observed_types: tuple[ParamType, ...] = ()
	#: Further constants that are observed and not documented.
	observed_names: tuple[str, ...] = ()

	def choices(self) -> list[str]:
		"""The names to offer for this in a menu, as profiles write them.

		Empty if the parameter does not take a name. Other names may be valid
		too: see `OFFERED_INPUTS`. Observed names are never included.
		"""
		out = list(self.names)
		for kind in self.types:
			out += [n.text for group in _OFFERED.get(kind, ()) for n in OFFERED_INPUTS[group]]
			if kind is ParamType.CONTROLLER_BUTTON:
				out += CONTROLLER_BUTTONS
			elif kind is ParamType.TOUCH_SENSOR:
				out += TOUCH_SENSORS
			elif kind is ParamType.BOOLEAN:
				out += ("True", "False")
		return out


@dataclass(frozen=True)
class OptionalGroup:
	"""Parameters that are given together or not at all."""

	items: "tuple[Param | OptionalGroup | RepeatedGroup, ...]"


@dataclass(frozen=True)
class RepeatedGroup:
	"""Parameters given together, `minimum` times or more."""

	items: "tuple[Param | OptionalGroup | RepeatedGroup, ...]"
	minimum: int = 1


Item = Param | OptionalGroup | RepeatedGroup


@dataclass(frozen=True)
class Signature:
	"""One form of a keyword's argument list."""

	items: tuple[Item, ...] = ()

	@property
	def params(self) -> tuple[Param, ...]:
		"""Every parameter in written order, groups flattened."""
		return tuple(_flatten(self.items))

	@property
	def required(self) -> tuple[Param, ...]:
		"""The parameters that cannot be left out."""
		return tuple(_required(self.items))

	def layouts(self, count: int) -> Iterator[tuple[Param, ...]]:
		"""Yield each way `count` arguments can line up with the parameters.

		There can be several: the number in `osd(5, x)` can only be a timeout,
		but one number before the actions of `hipfire` could be either level.
		The first is the one that fills the leftmost optional parameters.
		"""
		yield from _layouts(self.items, count)

	def __str__(self) -> str:
		return "(" + _usage(self.items) + ")"


def _flatten(items: tuple[Item, ...]) -> Iterator[Param]:
	for item in items:
		if isinstance(item, Param):
			yield item
		else:
			yield from _flatten(item.items)


def _required(items: tuple[Item, ...]) -> Iterator[Param]:
	for item in items:
		if isinstance(item, Param):
			yield item
		elif isinstance(item, RepeatedGroup) and item.minimum:
			yield from _required(item.items)


def _layouts(items: tuple[Item, ...], count: int) -> Iterator[tuple[Param, ...]]:
	if not items:
		if count == 0:
			yield ()
		return
	first, rest = items[0], items[1:]
	if isinstance(first, Param):
		if count:
			for layout in _layouts(rest, count - 1):
				yield (first, *layout)
	elif isinstance(first, OptionalGroup):
		if count:
			yield from _layouts(first.items + rest, count)
		yield from _layouts(rest, count)
	else:
		if count:
			again = RepeatedGroup(first.items, max(first.minimum - 1, 0))
			yield from _layouts((*first.items, again, *rest), count)
		if not first.minimum:
			yield from _layouts(rest, count)


def _usage(items: tuple[Item, ...]) -> str:
	out = ""
	for index, item in enumerate(items):
		comma = ", " if out and not out.endswith("] ") else ""
		if isinstance(item, Param):
			out += comma + item.name
		elif isinstance(item, OptionalGroup):
			# Written "[a,] b" at the start of a list and "a [, b]" after it.
			leads = (not out or out.endswith("] ")) and index + 1 < len(items)
			inner = _usage(item.items)
			out += f"[{inner},] " if leads else f" [, {inner}]" if out else f"[{inner}]"
		else:
			inner = _usage(item.items)
			out += f"{comma}{inner}, ..." if item.minimum else f" [, {inner}, ...]"
	return out


# --- The table -------------------------------------------------------------

_T = ParamType


def _opt(*items: Item) -> OptionalGroup:
	return OptionalGroup(items)


def _sig(*items: Item) -> tuple[Signature, ...]:
	return (Signature(items),)


def _action(name: str = "action", summary: str = "Action", default: str | None = None) -> Param:
	return Param(name, (_T.ACTION,), summary, default)


def _number(
	name: str, summary: str, default: str | None = None, minimum: float | None = None,
	maximum: float | None = None, unit: str = "",
) -> Param:
	return Param(name, (_T.NUMBER,), summary, default, minimum, maximum, unit)


def _whole(
	name: str, summary: str, default: str | None = None, minimum: float | None = None, maximum: float | None = None,
) -> Param:
	return Param(name, (_T.WHOLE_NUMBER,), summary, default, minimum, maximum)


def _directions(*names: str) -> tuple[Param, ...]:
	return tuple(_action(n, n.capitalize()) for n in names)


_ACTION = _action()
_DIAGONAL = _opt(_number("diagonal_range", "Size of the diagonal parts", "45", minimum=1, maximum=89, unit="°"))
_ABS_ID = Param("id", (_T.ABS_AXIS,), "Axis")
_DELAY = "Time limit"

_MOUSE = _sig(_opt(
	# Written without arguments throughout the documents, as in `ball(mouse())`,
	# though the heading shows the axis as required.
	Param("axis", (_T.REL_AXIS,), "Axis, or gyroscope axis for left and right",
		names=("YAW", "ROLL"), observed_names=("None",)),
	_opt(_number("speed", "Speed (negative: other way)", "1")),
))

_GYRO_AXES = tuple(
	Param(f"axis{n}", (_T.ABS_AXIS,), f"Axis for {turn}", observed_types=(_T.REL_AXIS,), observed_names=("None",))
	for n, turn in ((1, "pitch"), (2, "yaw"), (3, "roll"))
)
_GYROABS_AXES = tuple(
	Param(p.name, (_T.ABS_AXIS, _T.REL_AXIS), p.summary, observed_names=("None",)) for p in _GYRO_AXES
)

_PRESSED_BUTTON = Param("button", (_T.KEY,), "Key or button", observed_types=(_T.BUTTON_ACTION,))


def _rectangle(unit: str) -> tuple[Signature, ...]:
	return _sig(
		_number("x1", "Left", unit=unit), _number("y1", "Top", unit=unit),
		_number("x2", "Right", unit=unit), _number("y2", "Bottom", unit=unit),
	)


def _axes(first: Param, second: Param, third: Param) -> tuple[Signature, ...]:
	return _sig(first, _opt(second, _opt(third)))


_MENU = _sig(
	Param("menu", (_T.MENU,), "Menu"),
	_opt(
		Param("confirm_button", (_T.CONTROLLER_BUTTON,), "Button that selects", "A",
			names=("SAME",), observed_names=("DEFAULT",)),
		_opt(
			Param("cancel_button", (_T.CONTROLLER_BUTTON,), "Button that cancels", "B", observed_names=("SAME",)),
			_opt(Param("show_with_release", (_T.BOOLEAN,), "Wait for the button to be released", "False")),
		),
	),
)

_SIDE = Param("side", (_T.CHOICE,), "Side", names=FEEDBACK_SIDES)


def _amplitude(default: str) -> Param:
	return _number("amplitude", "Strength", default, 1, 32767)


_TONE = _number("tone_frequency", "Pitch", "160", unit="Hz")
_DURATION = _number("duration", "Duration", "200", unit="ms")


def _second_press(first: str, summary: str) -> tuple[Signature, ...]:
	return _sig(
		_action(first, summary),
		_opt(_action("normal_action", "Ordinary press"), _opt(_number("timeout", _DELAY, unit="s"))),
	)


#: The forms of each keyword's argument list.
SIGNATURES: dict[str, tuple[Signature, ...]] = {
	"button": _sig(
		Param("button1", (_T.KEY,), "Key or button"),
		_opt(Param("button2", (_T.KEY,), "Key or button for the other way, or a light pull", "None", names=("None",))),
	),
	"mouse": _MOUSE,
	"mouseabs": _sig(Param("axis", (_T.REL_AXIS,), "Axis")),
	"trackpad": _MOUSE,
	"axis": _sig(_ABS_ID, _opt(
		_number("min", "Value at rest", "-32767"), _number("max", "Value when pressed", "32767"),
	)),
	# The heading shows all four directions as required. Those left out at the
	# end do nothing.
	"dpad": _sig(
		_DIAGONAL, _action("up", "Up"), _opt(_action("down", "Down", "None"), _opt(
			_action("left", "Left", "None"), _opt(_action("right", "Right", "None")),
		)),
	),
	"dpad8": _sig(
		_DIAGONAL, *_directions("up", "down", "left", "right", "upleft", "upright", "downleft", "downright"),
	),
	"ring": _sig(
		_opt(_number("radius", "Size of the inner part", "0.5")),
		_action("inner", "Near the centre"), _action("outer", "Near the edge"),
	),
	"area": _rectangle("px"),
	"winarea": _rectangle("px"),
	"relarea": _rectangle(""),
	"relwinarea": _rectangle(""),
	"trigger": _sig(
		_number("press_level", "Press at", minimum=0, maximum=255),
		_opt(_number("release_level", "Release at", minimum=0, maximum=255)),
		_ACTION,
	),
	"hipfire": _sig(
		_opt(_number("partialpress_level", "Light pull starts at", "50", 0, 255)),
		_opt(_number("fullpress_level", "Full pull starts at", "254", 0, 255)),
		_action("partialpress_action", "Light pull"), _action("fullpress_action", "Full pull"),
		_opt(Param("mode", (_T.CHOICE,), "Mode", "NORMAL", names=HIPFIRE_MODES)),
		_opt(_number("delay", _DELAY, unit="s")),
	),
	"gyro": _axes(*_GYRO_AXES),
	"gyroabs": _axes(*_GYROABS_AXES),
	"resetgyro": _sig(),
	"cemuhook": _sig(),
	"tilt": _sig(
		_action("front_down", "Front down"), _action("front_up", "Front up"),
		_action("tilt_left", "Leaning left"), _action("tilt_right", "Leaning right"),
	),
	"trackball": _sig(),
	"XY": _sig(_action("x", "Horizontal"), _opt(_action("y", "Vertical"))),
	"relXY": _sig(_action("xaction", "Horizontal"), _action("yaction", "Vertical")),
	"press": _sig(_PRESSED_BUTTON),
	"release": _sig(_PRESSED_BUTTON),
	"tap": _sig(Param("button", (_T.KEY,), "Key or button"), _opt(_whole("number", "How many times", "1"))),
	"profile": _sig(Param("name", (_T.PROFILE,), "Profile")),
	"shell": _sig(Param("command", (_T.TEXT,), "Command")),
	"turnoff": _sig(),
	"restart": _sig(),
	"led": _sig(_number("brightness", "Brightness", minimum=0, maximum=100, unit="%")),
	"osd": (
		Signature((
			_opt(
				_number("timeout", "Shown for (0: until cleared)", "5", minimum=0, unit="s"),
				_opt(_whole("size", "Text size", "3", 1, 3)),
			),
			Param("text", (_T.TEXT,), "Message"),
		)),
		Signature((_opt(_number("timeout", "Shown for", "5", unit="s")), _ACTION)),
	),
	"clearosd": _sig(),
	"menu": _MENU,
	"hmenu": _MENU,
	"gridmenu": _MENU,
	"radialmenu": _MENU,
	"quickmenu": _sig(Param("menu", (_T.MENU,), "Menu")),
	"dialog": _sig(
		_opt(
			Param("confirm_button", (_T.CONTROLLER_BUTTON,), "Button that selects", "A"),
			_opt(Param("cancel_button", (_T.CONTROLLER_BUTTON,), "Button that cancels", "B")),
		),
		Param("text", (_T.TEXT,), "Question"),
		RepeatedGroup((_action("action", "Answer"),)),
	),
	"keyboard": _sig(),
	"click": _sig(_ACTION),
	"pressed": _sig(_ACTION),
	"released": _sig(_ACTION),
	"inverted": _sig(_ACTION),
	"touched": _sig(_ACTION),
	"untouched": _sig(_ACTION),
	"mode": _sig(
		RepeatedGroup((
			Param("button", (_T.CONTROLLER_BUTTON, _T.TOUCH_SENSOR, _T.THRESHOLD), "While held",
				observed_names=tuple(TRIGGERS)),
			_action("action", "Do this"),
		)),
		_opt(_action("default", "Otherwise")),
	),
	"gestures": _sig(
		_opt(_number("precision", "How closely to match", "0", 0, 1)),
		RepeatedGroup((Param("gesture", (_T.GESTURE,), "Shape"), _action("action", "Do this"))),
	),
	"doubleclick": _second_press("doubleclick_action", "Two quick presses"),
	"hold": _second_press("hold_action", "Long press"),
	"sens": _sig(
		_number("x_axis", "Horizontal"),
		_opt(_number("y_axis", "Vertical"), _opt(_number("z_axis", "Third axis"))),
		_ACTION,
	),
	"rotate": _sig(_number("angle", "Angle", unit="°"), _ACTION),
	"feedback": _sig(_SIDE, _opt(_amplitude("256"), _opt(
		_number("frequency", "Distance between clicks", "4", 1, 32767, "px"), _opt(
			_number("period", "Period", "100", 1, 32767), _opt(
				_whole("count", "How many times", "1", 1, 32767),
	)))), _ACTION),
	"feedbacktone": _sig(_SIDE, _opt(_amplitude("512"), _opt(_TONE, _opt(_DURATION, _opt(
		_number("lfo_frequency", "Wobble speed (0: steady)", "0", unit="Hz"), _opt(
			_number("lfo_depth", "Wobble depth", "0", 0, 255),
	))))), _ACTION),
	"feedbacksweep": _sig(_SIDE, _opt(_amplitude("512"), _opt(_TONE, _opt(
		_number("end_frequency", "Final pitch", "40", unit="Hz"), _opt(_DURATION),
	))), _ACTION),
	"feedbackscript": _sig(
		_SIDE, _opt(_amplitude("512"), _opt(_whole("script_id", "Number of the effect", "0"))), _ACTION,
	),
	"ball": _sig(_opt(_number("friction", "Friction", "10.0"), _opt(_number("mass", "Mass", "80.0"))), _ACTION),
	"circular": _sig(_ACTION),
	"circularabs": _sig(_ACTION),
	"deadzone": _sig(
		_opt(Param("mode", (_T.CHOICE,), "Mode", "CUT", names=DEADZONE_MODES)),
		_number("lower", "From"), _opt(_number("upper", "To", "32767")), _ACTION,
	),
	"smooth": _sig(_opt(_whole("buffer", "Positions to average", "8"), _opt(
		_number("multiplier", "Weight of older positions", "0.7"), _opt(
			_number("filter", "Smallest movement to notice", "2"),
	))), _ACTION),
	"position": _sig(
		_number("x", "From the left (negative: right)"), _number("y", "From the top (negative: bottom)"), _ACTION,
	),
	"name": _sig(Param("name", (_T.TEXT,), "Label"), _ACTION),
	"raxis": _sig(_ABS_ID),
	"hatup": _sig(_ABS_ID),
	"hatdown": _sig(_ABS_ID),
	"hatleft": _sig(_ABS_ID),
	"hatright": _sig(_ABS_ID),
	"type": _sig(Param("text", (_T.TEXT,), "Text")),
	"sleep": _sig(_number("x", "Seconds", unit="s")),
	"repeat": _sig(_ACTION),
	"cycle": _sig(RepeatedGroup((_ACTION,))),
}
