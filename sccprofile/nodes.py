# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The tree an action expression parses into.

Plain data, nothing executable: the daemon runs actions, this library only
reads, represents, edits and writes them.

Every node is a frozen dataclass, so a tree can be compared, hashed and used
as a dictionary key, and so editing cannot leave a node holding text it no
longer matches. Edit by building new nodes -- `node.replace(...)` does that
and drops the stale source text for you.

Each node keeps the slice of the original expression it was read from, in
`source`. It takes no part in comparison: two trees are equal when they mean
the same thing, however they were spelled. `sccprofile.writer.to_string` can
write either form, canonical or original -- see that module for why both are
wanted.

Clean-room: written from `docs/action-grammar.md`, `docs/actions.md` and the
profile corpus, with no reference to the implementation in `scc_cc`.
"""

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, fields, replace
from decimal import Decimal
from typing import Any

from .errors import ParseError, SerializationError
from .strings import encode_string


@dataclass(frozen=True)
class Node:
	"""Base class for everything in an action expression tree."""

	#: The text this node was read from, or None when it was built rather
	#: than parsed. Never compared; see the module docstring.
	source: str | None = field(default=None, compare=False, repr=False, kw_only=True)

	@property
	def children(self) -> tuple["Node", ...]:
		"""The nodes directly below this one, in written order."""
		return ()

	def walk(self) -> Iterator["Node"]:
		"""Yield this node and every node below it, parents first."""
		yield self
		for child in self.children:
			yield from child.walk()

	def replace(self, **changes: Any) -> "Node":
		"""Return a copy with `changes` applied and the source text dropped.

		`dataclasses.replace` would carry the old source text over, and the
		node would then write back as the text of the node it replaced. This
		is the editing primitive; use it rather than that one.
		"""
		changes.setdefault("source", None)
		return replace(self, **changes)

	def without_source(self) -> "Node":
		"""Return this tree with every remembered source text dropped."""
		changes: dict[str, Any] = {"source": None}
		for f in fields(self):
			if f.name == "source":
				continue
			value = getattr(self, f.name)
			if isinstance(value, Node):
				changes[f.name] = value.without_source()
			elif isinstance(value, tuple) and all(isinstance(v, Node) for v in value):
				changes[f.name] = tuple(v.without_source() for v in value)
		return replace(self, **changes)

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		"""Write this node as an action expression, ignoring the source text.

		`write` renders a child node, and defaults to rendering it the same
		way. `sccprofile.writer.to_string` passes one that prefers a child's
		remembered source text, so that both modes share this one walk and
		cannot drift apart.
		"""
		raise NotImplementedError

	def __str__(self) -> str:
		return self.render()


@dataclass(frozen=True)
class Opaque(Node):
	"""An expression this library could not read.

	It may be a typing mistake, or something a later version of the program
	understands. Losing it on save would damage a profile without anyone
	noticing, so the text is held here untouched.

	Either a whole expression whose syntax could not be read, or a single call
	to an undocumented keyword inside an expression that otherwise could: in
	`mode(LGRIP, futureaction( 42 ), button(A))` only the middle argument is
	opaque, and the rest stays editable.

	An editor should offer it as a text field rather than as a form.

	Only the second kind can be put inside another action; see `can_be_nested`.
	"""

	text: str = ""
	#: Why it could not be read, for an editor to show. Not compared.
	reason: str = field(default="", compare=False, repr=False)

	@property
	def can_be_nested(self) -> bool:
		"""Whether this text can be written inside another action.

		As a whole action any text can be written. Among other text it has to
		stay one unit: `OSK.close(); OSK.move()` followed by `and` would have
		only its second half joined, and `OSK.move(), 1` would become two
		arguments. So the text must read, by itself, as this same node, which
		is true of a single call to an undocumented keyword and nothing else.
		"""
		from .parser import parse_action_strict

		try:
			return parse_action_strict(self.text) == self
		except (ParseError, RecursionError):
			return False

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		return self.text


@dataclass(frozen=True)
class Constant(Node):
	"""A bare or dotted name, such as `LEFT` or `Keys.KEY_ENTER`."""

	name: str = ""
	namespace: str | None = None

	@property
	def full_name(self) -> str:
		"""The name as written, namespace and all."""
		return f"{self.namespace}.{self.name}" if self.namespace else self.name

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		return self.full_name


@dataclass(frozen=True)
class Number(Node):
	"""An integer or a float.

	The distinction is kept: `1` and `1.0` mean the same thing to the daemon
	but are not the same text, and an editor that turns one into the other on
	every save makes noise in the user's files.
	"""

	value: int | float = 0

	def __eq__(self, other: object) -> bool:
		if not isinstance(other, Number):
			return NotImplemented
		# Python calls 1 and 1.0 equal. Here that would hide a changed spelling.
		return type(self.value) is type(other.value) and self.value == other.value

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		if isinstance(self.value, float):
			if not math.isfinite(self.value):
				raise SerializationError(f"{self.value} has no written form")
			# repr() gives 1e-05 for small and large values, and the grammar
			# has no exponents, so that would not read back.
			text = format(Decimal(repr(self.value)), "f")
			return text if "." in text else text + ".0"
		return repr(self.value)


@dataclass(frozen=True)
class String(Node):
	"""A quoted string."""

	value: str = ""

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		return encode_string(self.value)


@dataclass(frozen=True)
class AtLeast(Node):
	"""An analog input pressed at least so far, such as `RT >= 0.7`.

	Used in place of a button in `mode`: `mode(RT >= 0.7, gyroabs(...), None)`
	runs the gyro while the right trigger is 70% pressed or more. `value` is a
	fraction of the full range.

	The form comes from the profile corpus and the meaning from the project's
	maintainer. `>=` is the only comparison documented, so it is the only one
	read; any other is kept as `Opaque` text.
	"""

	input: Constant = field(default_factory=Constant)
	value: Number = field(default_factory=Number)

	@property
	def children(self) -> tuple[Node, ...]:
		return (self.input, self.value)

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		for side in (self.input, self.value):
			if isinstance(side, Opaque):
				raise SerializationError(f"text that could not be read cannot be compared: {side.text!r}")
		w = write or _render_child
		return f"{w(self.input)} >= {w(self.value)}"


@dataclass(frozen=True)
class Call(Node):
	"""A keyword applied to an argument list, such as `button(Keys.KEY_A)`.

	The argument list may be empty. No arity or type checking happens here:
	the grammar constrains neither, and some keywords take an optional first
	argument that changes what the rest mean.
	"""

	keyword: str = ""
	args: tuple[Node, ...] = ()

	@property
	def children(self) -> tuple[Node, ...]:
		return self.args

	@property
	def is_known(self) -> bool:
		"""Whether this keyword appears in `docs/actions.md`."""
		from .registry import is_known_keyword

		return is_known_keyword(self.keyword)

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		return f"{self.keyword}({', '.join(_render_nested(a, write) for a in self.args)})"


@dataclass(frozen=True)
class MultiAction(Node):
	"""Actions run at the same time: the `and` operator, or a newline.

	However many there are, they are siblings here, never nested.
	"""

	actions: tuple[Node, ...] = ()

	@property
	def children(self) -> tuple[Node, ...]:
		return self.actions

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		parts = []
		for a in self.actions:
			if isinstance(a, Macro):
				raise SerializationError(
					"a macro cannot be written inside an 'and': the expression "
					"language has no brackets for grouping, and ';' binds looser "
					"than 'and', so 'a and (b ; c)' has no written form. Put the "
					"macro in an argument, as in name('x', b ; c), instead.",
				)
			parts.append(_render_nested(a, write))
		return " and ".join(parts)


@dataclass(frozen=True)
class Macro(Node):
	"""Actions run one after another: the `;` operator.

	`;` binds looser than `and`, so `a and b ; c` is a macro of two steps, the
	first of which does two things at once.
	"""

	actions: tuple[Node, ...] = ()

	@property
	def children(self) -> tuple[Node, ...]:
		return self.actions

	def render(self, write: "Callable[[Node], str] | None" = None) -> str:
		return "; ".join(_render_nested(a, write) for a in self.actions)


def _render_child(node: Node) -> str:
	"""Render a child node canonically. The default `write` for `Node.render`."""
	return node.render()


def _render_nested(node: Node, write: "Callable[[Node], str] | None") -> str:
	"""Render a step, a simultaneous action or an argument of another node.

	Raises `SerializationError` for `Opaque` text that would not stay one unit
	there.
	"""
	if isinstance(node, Opaque) and not node.can_be_nested:
		raise SerializationError(
			f"text that could not be read cannot be written inside another "
			f"action, where it might mean something else: {node.text!r}",
		)
	return (write or _render_child)(node)


def multi(*actions: Node) -> Node:
	"""Build a `MultiAction`, flattening nested ones and dropping single-item ones."""
	return _combine(MultiAction, actions)


def macro(*actions: Node) -> Node:
	"""Build a `Macro`, flattening nested ones and dropping single-item ones."""
	return _combine(Macro, actions)


def _combine(cls: type[Node], actions: tuple[Node, ...]) -> Node:
	flat: list[Node] = []
	for a in actions:
		if type(a) is cls:
			flat.extend(a.children)  # type: ignore[arg-type]
		else:
			flat.append(a)
	if not flat:
		msg = f"{cls.__name__} needs at least one action"
		raise ValueError(msg)
	if len(flat) == 1:
		return flat[0]
	return cls(actions=tuple(flat))  # type: ignore[call-arg]
