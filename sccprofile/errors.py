# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Exceptions raised by the library.

Clean-room: written from the specifications in `docs/`, with no reference to
the implementation in `scc_cc`.
"""


class SCCProfileError(Exception):
	"""Base class for everything this library raises."""


class ParseError(SCCProfileError):
	"""An action expression could not be read.

	Carries the position in the expression where reading stopped, so an
	editor can point at it.
	"""

	def __init__(self, message: str, text: str = "", position: int = 0) -> None:
		super().__init__(message)
		self.message = message
		self.text = text
		self.position = position

	def __str__(self) -> str:
		if self.text:
			return f"{self.message} (at character {self.position} of {self.text!r})"
		return self.message


class LexError(ParseError):
	"""A character or token in an action expression could not be read."""


class SerializationError(SCCProfileError):
	"""A tree cannot be written as an action expression.

	The expression language has no parentheses for grouping, so not every
	tree that can be built has a written form, and text that could not be read
	cannot safely be put inside another action -- see
	`sccprofile.writer.to_string`.
	"""


class ProfileError(SCCProfileError):
	"""A profile or menu file is not shaped the way the specification says."""
