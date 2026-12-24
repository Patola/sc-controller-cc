# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Writing an action expression back out.

Two modes, because an editor wants both.

**Canonical** (`prefer_source=False`) builds the text from the tree alone:
one space after each comma, `" and "` between simultaneous actions, `"; "`
between the steps of a macro, single quotes unless the value contains one.
This is what an action that has been edited, or built from nothing, should
look like.

**Source-preferring** (`prefer_source=True`, the default when saving a
profile) writes back the exact text a node was read from, wherever a node
still remembers it, and falls back to canonical for the parts that were
edited. An action the user has not touched is then written back
byte-identically, so saving a profile does not churn the spelling of
everything in it.

An `Opaque` node is its text, so both modes write that text exactly. Inside
another action most such text has no safe written form, and both modes refuse
it; see `sccprofile.nodes.Opaque.can_be_nested`.

Clean-room: written from `docs/action-grammar.md` and the profile corpus,
with no reference to the implementation in `scc_cc`.
"""

from .nodes import Node, Opaque


def to_string(node: Node, prefer_source: bool = False) -> str:
	"""Write `node` as an action expression.

	Raises `SerializationError` for a tree the language cannot express: a macro
	inside an `and`, or unreadable text inside another action. See
	`sccprofile.nodes.MultiAction.render` and `Opaque.can_be_nested` there.
	"""
	if not prefer_source:
		return node.render()

	def write(n: Node) -> str:
		# An opaque node is checked by its text, so its text is what is written.
		if n.source is not None and not isinstance(n, Opaque):
			return n.source
		return n.render(write)

	return write(node)
