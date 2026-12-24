"""The keywords `docs/actions.md` documents.

The parser uses the names, and only the names: a call to a keyword that is not
here becomes an `Opaque` node, kept exactly as written, which is what
`docs/action-grammar.md` requires for actions newer than the program reading
them. The rest is for an editor that wants to lay out a form or group the
keywords in a palette.

`signature` follows the heading of that keyword's section, with unbalanced
brackets corrected. It is
documentation, not a schema: several keywords take an optional *leading*
argument that shifts the meaning of everything after it, which is why no
arity is enforced anywhere in this library.

Four entries take their name from the HTML anchor of their section rather
than from the heading text beside it, because in those four the heading is
wrong -- see the note at the end of this module.

Clean-room: written from `docs/actions.md` and `docs/action-grammar.md`, with
no reference to the implementation in `scc_cc`.
"""

from dataclasses import dataclass
from enum import Enum


class Category(Enum):
	"""Which section of `docs/actions.md` a keyword is listed under."""

	ACTION = "action"
	MODIFIER = "modifier"
	SHORTCUT = "shortcut"
	MACRO = "macro"


@dataclass(frozen=True)
class Keyword:
	"""One documented keyword."""

	name: str
	category: Category
	signature: str
	summary: str


def _k(name: str, category: Category, signature: str, summary: str) -> tuple[str, Keyword]:
	return name, Keyword(name=name, category=category, signature=signature, summary=summary)


_A = Category.ACTION
_M = Category.MODIFIER
_S = Category.SHORTCUT
_X = Category.MACRO

#: Every keyword in `docs/actions.md`, by name.
KEYWORDS: dict[str, Keyword] = dict(
	[
		_k("button", _A, "button(button1 [, button2 = None ])", "Map a real button, stick, pad or trigger to an emulated button"),
		_k("mouse", _A, "mouse(axis)", "Control the mouse cursor or wheel"),
		_k("mouseabs", _A, "mouseabs(axis)", "Control the mouse from absolute position rather than movement"),
		_k("trackpad", _A, "trackpad(axis)", "Merged with mouse; does the same thing"),
		_k("axis", _A, "axis(id [, min = -32767, max = 32767 ])", "Map to an emulated axis"),
		_k("dpad", _A, "dpad([diagonal_range,] up, down, left, right)", "Divide a pad or stick into four parts, each with its own action"),
		_k("dpad8", _A, "dpad8([diagonal_range,] up, down, left, right, upleft, upright, downleft, downright)", "As dpad, with eight directions"),
		_k("ring", _A, "ring([radius=0.5], inner, outer)", "One action inside a radius from the centre of the pad, another outside it"),
		_k("area", _A, "area(x1, y1, x2, y2)", "Map finger position to an area of the screen, in pixels"),
		_k("winarea", _A, "winarea(x1, y1, x2, y2)", "As area, relative to the current window"),
		_k("relarea", _A, "relarea(x1, y1, x2, y2)", "As area, with coordinates as fractions of the screen"),
		_k("relwinarea", _A, "relwinarea(x1, y1, x2, y2)", "As relarea, relative to the current window"),
		_k("trigger", _A, "trigger(press_level, [release_level, ] action)", "Run an action when the trigger is pressed past a level"),
		_k("hipfire", _A, "hipfire([partialpress_level, ][fullpress_level, ] partialpress_action, fullpress_action [, mode][, delay])", "Two actions on one trigger, chosen by how fast it is pressed"),
		_k("gyro", _A, "gyro(axis1 [, axis2 [, axis3]])", "Map changes in gyroscope pitch, yaw and roll to stick movement"),
		_k("gyroabs", _A, "gyroabs(axis1 [, axis2 [, axis3]])", "Map absolute gyroscope orientation to mouse or stick movement"),
		_k("resetgyro", _A, "resetgyro()", "Treat the current orientation as neutral"),
		_k("cemuhook", _A, "cemuhook()", "Output gyroscope data over the CemuHookUDP motion protocol"),
		_k("tilt", _A, "tilt(front_down, front_up, tilt_left, tilt_right)", "Run an action when the controller is tilted to one side"),
		_k("trackball", _A, "trackball()", "Alias for ball(mouse())"),
		_k("XY", _A, "XY(x [, y])", "A different action for each axis of a pad or stick"),
		_k("relXY", _A, "relXY(xaction, yaction)", "As XY, treating the point first touched as the centre of the pad"),
		_k("press", _A, "press(button)", "Press a button and leave it pressed"),
		_k("release", _A, "release(button)", "Release a pressed button"),
		_k("tap", _A, "tap(button, number=1)", "Press a button briefly, 'number' times"),
		_k("profile", _A, "profile(name)", "Load another profile"),
		_k("shell", _A, "shell(command)", "Run a command in the background"),
		_k("turnoff", _A, "turnoff()", "Turn the controller off"),
		_k("restart", _A, "restart()", "Restart scc-daemon"),
		_k("led", _A, "led(brightness)", "Set the brightness of the controller LED, 0 to 100"),
		_k("osd", _A, "osd([timeout=5, [size=3]], text)", "Show a message on screen; as a modifier, show a description of an action"),
		_k("clearosd", _A, "clearosd()", "Clear every window from the OSD layer"),
		_k("menu", _A, "menu(menu [, confirm_button=A [, cancel_button=B [, show_with_release=False]]])", "Show an OSD menu"),
		_k("hmenu", _A, "hmenu(menu [, confirm_button=A [, cancel_button=B [, show_with_release=False]]])", "As menu, packed into one row"),
		_k("gridmenu", _A, "gridmenu(menu [, confirm_button=A [, cancel_button=B [, show_with_release=False]]])", "As menu, laid out in a grid"),
		_k("radialmenu", _A, "radialmenu(menu [, confirm_button=A [, cancel_button=B [, show_with_release=False]]])", "As menu, laid out in a circle"),
		_k("quickmenu", _A, "quickmenu(menu)", "A menu of at most six items, each selected by its own button"),
		_k("dialog", _A, "dialog([ confirm_button=A [, cancel_button=B ], ] text, action1, [action2... actionN])", "Show an OSD dialog: a message above a list of options"),
		_k("keyboard", _A, "keyboard()", "Show the on-screen keyboard"),
		_k("click", _M, "click(action)", "Run the action only while the pad or stick is pressed"),
		_k("pressed", _M, "pressed(action)", "Run the action for a moment when the button is pressed"),
		_k("released", _M, "released(action)", "Run the action for a moment when the button is released"),
		_k("inverted", _M, "inverted(action)", "Hold the action while the button is NOT pressed"),
		_k("touched", _M, "touched(action)", "Run the action for a moment when a finger touches the pad"),
		_k("untouched", _M, "untouched(action)", "Run the action for a moment when the pad is released"),
		_k("mode", _M, "mode(button1, action1, [button2, action2... buttonN, actionN] [, default] )", "Mode shifting: a different action while each named button is held"),
		_k("gestures", _M, "gestures([precision=0,] gesture1, action1, [gesture2, action2... gestureN, actionN] )", "Recognise strokes drawn on a pad"),
		_k("doubleclick", _M, "doubleclick(doubleclick_action [, normal_action [, timeout ]])", "A separate action for a double click"),
		_k("hold", _M, "hold(hold_action [, normal_action [, timeout ]])", "A separate action for holding the button"),
		_k("sens", _M, "sens(x_axis [, y_axis [, z_axis]], action)", "Change the sensitivity of a stick or pad"),
		_k("rotate", _M, "rotate(angle, action)", "Rotate pad or stick input by an angle"),
		_k("feedback", _M, "feedback(side, [amplitude=256 [, frequency=4 [, period=100 [, count=1 ]]]], action)", "Haptic feedback: a click"),
		_k("feedbacktone", _M, "feedbacktone(side, [amplitude=512 [, tone_frequency=160 [, duration=200 [, lfo_frequency=0 [, lfo_depth=0 ]]]]], action)", "Haptic feedback: a sine tone"),
		_k("feedbacksweep", _M, "feedbacksweep(side, [amplitude=512 [, tone_frequency=160 [, end_frequency=40 [, duration=200 ]]]], action)", "Haptic feedback: a logarithmic sweep between two frequencies"),
		_k("feedbackscript", _M, "feedbackscript(side, [amplitude=512 [, script_id=0 ]], action)", "Haptic feedback: an effect stored in the controller's own firmware"),
		_k("ball", _M, "ball([friction=10.0, [mass=80.0, ]] action)", "Trackball mode: keep repeating the action as a virtual ball spins down"),
		_k("circular", _M, "circular(action)", "Drive an axis by moving a finger around the pad"),
		_k("circularabs", _M, "circularabs(action)", "As circular, from the exact position rather than from movement"),
		_k("deadzone", _M, "deadzone([mode,] lower, [upper, ] action)", "Apply a deadzone; mode is CUT, ROUND, LINEAR or MINIMUM"),
		_k("smooth", _M, "smooth([buffer=8, [multiplier=0.7, [filter=2, ]]] action)", "Average the last few input positions"),
		_k("position", _M, "position(x, y, action)", "Place a menu on screen"),
		_k("name", _M, "name(name, action)", "Give an action a name, inline"),
		_k("raxis", _S, "raxis(id)", "axis(id, 32767, -32767): an inverted axis"),
		_k("hatup", _S, "hatup(id)", "axis(id, 0, 32767)"),
		_k("hatdown", _S, "hatdown(id)", "axis(id, 0, -32767)"),
		_k("hatleft", _S, "hatleft(id)", "As hatup on the horizontal axis"),
		_k("hatright", _S, "hatright(id)", "As hatdown on the horizontal axis"),
		_k("type", _X, "type('text')", "Type a string, as a macro of button presses"),
		_k("sleep", _X, "sleep(x)", "Pause for x seconds inside a macro"),
		_k("repeat", _X, "repeat(action)", "Repeat the action until the physical button is released"),
		_k("cycle", _X, "cycle(action1, action2...)", "A different action on each press"),
	],
)

#: Keywords that are mentioned in `docs/actions.md` only in the worked
#: examples at the end of it, in a form that nothing else documents and that
#: appears nowhere in a corpus of 346 profiles, plus `None`, which the grammar
#: document calls registered and undocumented. Not in `KEYWORDS`, so a call to
#: one is kept as an `Opaque` node.
UNDOCUMENTED = frozenset({"pad", "key", "None"})


def is_known_keyword(name: str) -> bool:
	"""Whether `name` is a keyword documented in `docs/actions.md`."""
	return name in KEYWORDS


def keywords_by_category(category: Category) -> list[Keyword]:
	"""Every documented keyword in `category`, in documentation order."""
	return [k for k in KEYWORDS.values() if k.category is category]


# Headings in `docs/actions.md` that disagree with their own anchor. In each
# of these the anchor is right and the heading is a copy-paste of the section
# above it, so the name here comes from the anchor:
#
#     <a name="touched"></a> pressed(action)
#     <a name="untouched"></a> released(action)
#     <a name="tilt"></a> gyro(front_down, front_up, tilt_left, tilt_right)
#     <a name="circularabs"></a> circular(action)
#
# `tilt` is the one that matters in practice: it is used twice in the corpus,
# so the heading cannot be read as the real name of that action.
