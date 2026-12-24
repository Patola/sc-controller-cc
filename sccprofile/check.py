# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Compare an action with the signatures of its keywords.

	>>> from sccprofile import check_action, parse_action
	>>> [p.message for p in check_action(parse_action("button(LEFT)"))]
	["button1: expected a key or button, not 'LEFT'"]

Checking is advice. The parser, the writer and saving a file never do it, so a
profile that fails a check is still kept as it is.

Text the library could not read (`Opaque`) is never reported: it may be valid
in a newer version of the program, and there is no telling.

Clean-room: written from the documents in `docs/` and the profile corpus, with
no reference to the implementation in `scc_cc`.
"""

import re
from dataclasses import dataclass
from enum import Enum

from .names import CONTROLLER_BUTTONS, INPUT_NAMES, TOUCH_SENSORS, TRIGGERS, input_name_for_code
from .nodes import AtLeast, Call, Constant, Macro, MultiAction, Node, Number, Opaque, String
from .profile import BUTTON_ALIASES
from .registry import KEYWORDS
from .signatures import Param, ParamType, Signature


class ProblemLevel(Enum):
	"""How sure it is that something is wrong."""

	#: Contradicts the documents, and no real profile is known to rely on it.
	INVALID = "invalid"
	#: Not in the documents, but recorded from real profiles.
	UNDOCUMENTED = "undocumented"


@dataclass(frozen=True)
class Problem:
	"""One disagreement between an action and a signature."""

	level: ProblemLevel
	message: str
	#: The action with the problem, somewhere in the tree that was checked.
	node: Node
	#: Which of the node's arguments it is about, or None for the node itself.
	argument: int | None = None


@dataclass(frozen=True)
class Match:
	"""How a call's arguments line up with a signature."""

	signature: Signature
	#: The parameter each argument belongs to, in the order of the arguments.
	params: tuple[Param, ...]
	#: Problems with the arguments themselves. Does not look inside them.
	problems: tuple[Problem, ...]


_GESTURE = re.compile(r"i?[UDLR]+")
_NAMESPACES = {
	ParamType.KEY: ("Keys", ("KEY_", "BTN_")),
	ParamType.ABS_AXIS: ("Axes", ("ABS_",)),
	ParamType.REL_AXIS: ("Rels", ("REL_",)),
}
_TEXTS = frozenset({ParamType.TEXT, ParamType.PROFILE, ParamType.MENU, ParamType.GESTURE})
_NUMBERS = frozenset({ParamType.NUMBER, ParamType.WHOLE_NUMBER})


def match_call(call: Call) -> Match | None:
	"""Work out which parameter each argument of `call` is.

	If the arguments can be read in several ways, the one with the fewest
	problems is chosen. Returns None for an unknown keyword, or if the number of
	arguments fits no signature.
	"""
	best: Match | None = None
	best_score = (0, 0)
	for signature in KEYWORDS[call.keyword].signatures if call.is_known else ():
		for params in signature.layouts(len(call.args)):
			problems = tuple(
				Problem(level, f"{param.name}: {message}", call, index)
				for index, (param, arg) in enumerate(zip(params, call.args, strict=True))
				for level, message in _check_argument(param, arg)
			)
			invalid = sum(p.level is ProblemLevel.INVALID for p in problems)
			score = (invalid, len(problems))
			if best is None or score < best_score:
				best, best_score = Match(signature, params, problems), score
			if not problems:
				return best
	return best


def check_action(action: Node) -> list[Problem]:
	"""Every problem in an action and the actions inside it, outermost first."""
	problems = []
	if not _is_action(action):
		problems.append(Problem(ProblemLevel.INVALID, f"{_shown(action)} is not an action", action))
	for node in action.walk():
		if isinstance(node, MultiAction | Macro):
			problems += [
				Problem(ProblemLevel.INVALID, f"{_shown(child)} is not an action", node, index)
				for index, child in enumerate(node.children)
				if not _is_action(child)
			]
		elif isinstance(node, Call) and node.is_known:
			match = match_call(node)
			if match is None:
				usage = " or ".join(f"{node.keyword}{s}" for s in KEYWORDS[node.keyword].signatures)
				message = f"{node.keyword} cannot take {len(node.args)} arguments: expected {usage}"
				problems.append(Problem(ProblemLevel.INVALID, message, node))
			else:
				problems += match.problems
	return problems


def _is_action(node: Node) -> bool:
	if isinstance(node, Constant) and node.namespace is None:
		# A keyword that needs no arguments can be written without brackets.
		keyword = KEYWORDS.get(node.name)
		return node.name == "None" or (keyword is not None and any(not s.required for s in keyword.signatures))
	return isinstance(node, Call | MultiAction | Macro | Opaque)


def _check_argument(param: Param, arg: Node) -> list[tuple[ProblemLevel, str]]:
	"""The problems with one argument, not counting those inside it."""
	if isinstance(arg, Opaque):
		return []
	found: list[tuple[ProblemLevel, str]] = []
	if param.observed:
		found.append((ProblemLevel.UNDOCUMENTED, "this parameter is not documented"))
	name = arg.name if isinstance(arg, Constant) and arg.namespace is None else None
	if name in param.names or any(_fits(kind, arg) for kind in param.types):
		return found + _check_range(param, arg)
	if name in param.observed_names or any(_fits(kind, arg) for kind in param.observed_types):
		return [*found, (ProblemLevel.UNDOCUMENTED, f"{_shown(arg)} is not documented here")]
	for kind in (*param.types, *param.observed_types):
		known = _name_of_number(kind, arg)
		if known:
			return [*found, (ProblemLevel.UNDOCUMENTED, f"a number instead of a name is not documented ({known})")]
	return [*found, (ProblemLevel.INVALID, f"expected {_expected(param)}, not {_shown(arg)}")]


def _fits(kind: ParamType, arg: Node) -> bool:
	"""Whether an argument is of a given kind, whatever its range."""
	if kind is ParamType.ACTION:
		return _is_action(arg)
	if kind is ParamType.BUTTON_ACTION:
		return isinstance(arg, Call) and arg.keyword == "button"
	if kind in _NUMBERS:
		return isinstance(arg, Number) and (kind is ParamType.NUMBER or arg.value == int(arg.value))
	if kind in _TEXTS:
		return isinstance(arg, String) and (kind is not ParamType.GESTURE or bool(_GESTURE.fullmatch(arg.value)))
	if kind is ParamType.THRESHOLD:
		return isinstance(arg, AtLeast) and arg.input.full_name in TRIGGERS and 0 <= arg.value.value <= 1
	if not isinstance(arg, Constant):
		return False
	if kind in _NAMESPACES:
		namespace, prefixes = _NAMESPACES[kind]
		return arg.namespace in (None, namespace) and arg.name in INPUT_NAMES and arg.name.startswith(prefixes)
	if kind is ParamType.CONTROLLER_BUTTON:
		return BUTTON_ALIASES.get(arg.full_name, arg.full_name) in CONTROLLER_BUTTONS
	if kind is ParamType.TOUCH_SENSOR:
		return arg.full_name in TOUCH_SENSORS
	return kind is ParamType.BOOLEAN and arg.full_name in ("True", "False")


def _name_of_number(kind: ParamType, arg: Node) -> str | None:
	"""The name a bare number stands for, as in `button(30)`."""
	if kind in _NAMESPACES and isinstance(arg, Number) and isinstance(arg.value, int):
		known = input_name_for_code(_NAMESPACES[kind][0], arg.value)
		return known.text if known else None
	return None


def _check_range(param: Param, arg: Node) -> list[tuple[ProblemLevel, str]]:
	if isinstance(arg, Number):
		if param.minimum is not None and arg.value < param.minimum:
			return [(ProblemLevel.INVALID, f"{arg.render()} is below {param.minimum}")]
		if param.maximum is not None and arg.value > param.maximum:
			return [(ProblemLevel.INVALID, f"{arg.render()} is above {param.maximum}")]
	return []


def _expected(param: Param) -> str:
	kinds = [f"{'an' if t.value[0] in 'aeiou' else 'a'} {t.value}" for t in param.types if t is not ParamType.CHOICE]
	return " or ".join([*kinds, *param.names])


def _shown(node: Node) -> str:
	return f"'{node.render()}'"
