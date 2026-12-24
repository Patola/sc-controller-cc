# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The action keywords this library knows by name.

The parser needs only the names. A call to anything else is presumed to come
from a newer version of the program and is kept as an `Opaque` node, exactly as
written.

The categories and one-line summaries are for an editor, to fill a palette or
label a form. They are not a schema: nothing here states what arguments a
keyword takes, and nothing in this library enforces any. `docs/actions.md` is
the reference for that.

Clean-room: the set of names comes from `docs/actions.md`; the summaries were
written for this module. No reference was made to the implementation in
`scc_cc`.
"""

from dataclasses import dataclass
from enum import Enum


class Category(Enum):
	"""The broad kind of thing a keyword is."""

	ACTION = "action"
	MODIFIER = "modifier"
	SHORTCUT = "shortcut"
	MACRO = "macro"


@dataclass(frozen=True)
class Keyword:
	"""One keyword, with a short label for a user interface."""

	name: str
	category: Category
	summary: str


_SUMMARIES: dict[Category, dict[str, str]] = {
	Category.ACTION: {
		"button": "Keyboard key, mouse button or gamepad button",
		"mouse": "Mouse pointer or scroll wheel",
		"mouseabs": "Mouse pointer steered by distance from centre",
		"trackpad": "Older name for mouse",
		"axis": "Gamepad axis",
		"dpad": "Four directions, one binding each",
		"dpad8": "Eight directions, one binding each",
		"ring": "Separate bindings near the centre and near the edge",
		"area": "Pointer confined to a screen rectangle (pixels)",
		"winarea": "Pointer confined to a window rectangle (pixels)",
		"relarea": "Pointer confined to a screen rectangle (proportional)",
		"relwinarea": "Pointer confined to a window rectangle (proportional)",
		"trigger": "Binding for part of a trigger's travel",
		"hipfire": "Light pull and full pull, told apart by timing",
		"gyro": "Gyroscope, by how fast the controller turns",
		"gyroabs": "Gyroscope, by how the controller is held",
		"resetgyro": "Recentre the gyroscope",
		"cemuhook": "Send motion data to emulators",
		"tilt": "Four bindings, chosen by leaning the controller",
		"trackball": "Mouse pointer that coasts",
		"XY": "Separate horizontal and vertical bindings",
		"relXY": "Separate horizontal and vertical bindings, centred on first touch",
		"press": "Push a button down without letting go",
		"release": "Let go of a button that was left down",
		"tap": "Quick press, once or several times",
		"profile": "Switch profile",
		"shell": "Run a shell command",
		"turnoff": "Power off the controller",
		"restart": "Restart the daemon",
		"led": "Controller light level",
		"osd": "On-screen message, or an on-screen label for a binding",
		"clearosd": "Close everything shown on screen",
		"menu": "On-screen menu, as a list",
		"hmenu": "On-screen menu, as a row",
		"gridmenu": "On-screen menu, as a grid",
		"radialmenu": "On-screen menu, as a wheel",
		"quickmenu": "On-screen menu with a button for every entry",
		"dialog": "On-screen question with several answers",
		"keyboard": "On-screen keyboard",
	},
	Category.MODIFIER: {
		"click": "Only while pushed in",
		"pressed": "One pulse on the way down",
		"released": "One pulse on the way up",
		"inverted": "On when up, off when down",
		"touched": "One pulse when a finger lands",
		"untouched": "One pulse when a finger lifts",
		"mode": "Different bindings while other inputs are held",
		"gestures": "Bindings for drawn shapes",
		"doubleclick": "Different binding for two quick presses",
		"hold": "Different binding for a long press",
		"sens": "Sensitivity",
		"rotate": "Turn the input's axes",
		"feedback": "Haptic clicks",
		"feedbacktone": "Haptic tone at one pitch",
		"feedbacksweep": "Haptic tone that slides in pitch",
		"feedbackscript": "Haptic effect built into the controller",
		"ball": "Coasting after the finger lifts",
		"circular": "Circling the pad, counted as movement",
		"circularabs": "Circling the pad, read as an angle",
		"deadzone": "Range of input to ignore or reshape",
		"smooth": "Steadier movement",
		"position": "Where a menu appears",
		"name": "Label for a binding",
	},
	Category.SHORTCUT: {
		"raxis": "Gamepad axis, reversed",
		"hatup": "Hat, up",
		"hatdown": "Hat, down",
		"hatleft": "Hat, left",
		"hatright": "Hat, right",
	},
	Category.MACRO: {
		"type": "Type some text",
		"sleep": "Wait between steps",
		"repeat": "Keep going while held",
		"cycle": "Next binding in a list on every press",
	},
}

#: Every known keyword, by name.
KEYWORDS: dict[str, Keyword] = {
	name: Keyword(name, category, summary)
	for category, summaries in _SUMMARIES.items()
	for name, summary in summaries.items()
}

#: Names the documents mention without describing. Deliberately unknown, so a
#: call to one is kept as an `Opaque` node.
UNDOCUMENTED = frozenset({"pad", "key", "None"})


def is_known_keyword(name: str) -> bool:
	"""Whether `name` is a keyword this library knows."""
	return name in KEYWORDS


def keywords_by_category(category: Category) -> list[Keyword]:
	"""Every known keyword in `category`, in display order."""
	return [k for k in KEYWORDS.values() if k.category is category]


# Four section headings in `docs/actions.md` show some other action's name.
# `touched`, `untouched`, `tilt` and `circularabs` are named here after their
# sections' link anchors instead; profiles in use confirm it for `tilt`.
