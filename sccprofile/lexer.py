# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Tokeniser for the action expression language.

The lexical elements are the ones `docs/action-grammar.md` tabulates:
identifiers, dotted constants, integers, floats, quoted strings and the comma
separator, plus the operators `and` and `;`. A newline is a token because it
is an operator; every other whitespace character is insignificant, tabs
included.

Clean-room: written from the grammar document and the profile corpus, with no
reference to the implementation in `scc_cc`.
"""

import math
from dataclasses import dataclass
from enum import Enum

from .errors import LexError
from .strings import decode_escapes


class TokenKind(Enum):
	"""What a token is."""

	IDENT = "identifier"
	NUMBER = "number"
	STRING = "string"
	LPAREN = "("
	RPAREN = ")"
	COMMA = ","
	DOT = "."
	AND = "and"
	SEMICOLON = ";"
	AT_LEAST = ">="
	NEWLINE = "newline"
	EOF = "end of expression"

	def __str__(self) -> str:
		return self.value


@dataclass(frozen=True)
class Token:
	"""One token, with the slice of source it came from."""

	kind: TokenKind
	text: str
	position: int
	value: str | int | float | None = None

	def __str__(self) -> str:
		return self.text or str(self.kind)


#: Whitespace that carries no meaning. A newline is deliberately absent: it is
#: an operator, and gets a token of its own. Nothing outside this set counts as
#: whitespace -- a non-breaking space looks like one and is not one, and the
#: grammar document names only spaces and tabs.
INSIGNIFICANT = " \t\r\f\v"

_IDENT_START = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_"
_DIGITS = "0123456789"
_IDENT_REST = _IDENT_START + _DIGITS

_PUNCTUATION = {
	"(": TokenKind.LPAREN,
	")": TokenKind.RPAREN,
	",": TokenKind.COMMA,
	".": TokenKind.DOT,
	";": TokenKind.SEMICOLON,
}


def tokenize(text: str) -> list[Token]:
	"""Split `text` into tokens, ending with one EOF token.

	Raises `LexError` on a character that begins no token and on an
	unterminated string.
	"""
	tokens: list[Token] = []
	i = 0
	n = len(text)
	while i < n:
		c = text[i]
		if c in INSIGNIFICANT:
			i += 1
			continue
		if c == "\n":
			tokens.append(Token(TokenKind.NEWLINE, c, i))
			i += 1
			continue
		if text.startswith(">=", i):
			tokens.append(Token(TokenKind.AT_LEAST, ">=", i))
			i += 2
			continue
		if c in _PUNCTUATION:
			tokens.append(Token(_PUNCTUATION[c], c, i))
			i += 1
			continue
		if c in _IDENT_START:
			j = i + 1
			while j < n and text[j] in _IDENT_REST:
				j += 1
			word = text[i:j]
			kind = TokenKind.AND if word == "and" else TokenKind.IDENT
			tokens.append(Token(kind, word, i, word))
			i = j
			continue
		if c in _DIGITS or (c == "-" and i + 1 < n and text[i + 1] in _DIGITS):
			j, value = _read_number(text, i)
			tokens.append(Token(TokenKind.NUMBER, text[i:j], i, value))
			i = j
			continue
		if c in "'\"":
			j, value = _read_string(text, i)
			tokens.append(Token(TokenKind.STRING, text[i:j], i, value))
			i = j
			continue
		raise LexError(f"unexpected character {c!r}", text, i)
	tokens.append(Token(TokenKind.EOF, "", n))
	return tokens


def _read_number(text: str, start: int) -> tuple[int, int | float]:
	"""Read the number at `start`, returning where it ends and its value.

	An integer is an optional `-` then digits; a float is an optional `-`,
	digits, `.`, digits. A dot with no digit after it is not part of the
	number -- it is the dot of a dotted constant, which never follows a
	number, so leaving it for the parser turns `1.` into a syntax error
	rather than a silent 1.0.
	"""
	i = start
	if text[i] == "-":
		i += 1
	while i < len(text) and text[i] in _DIGITS:
		i += 1
	if (
		i + 1 < len(text)
		and text[i] == "."
		and text[i + 1] in _DIGITS
	):
		i += 1
		while i < len(text) and text[i] in _DIGITS:
			i += 1
		value = float(text[start:i])
		if math.isinf(value):
			raise LexError("number too large", text, start)
		return i, value
	try:
		return i, int(text[start:i])
	except ValueError as exc:
		# Python refuses to convert integers of several thousand digits.
		raise LexError("number too large", text, start) from exc


def _read_string(text: str, start: int) -> tuple[int, str]:
	"""Read the quoted string at `start`, returning where it ends and its value."""
	quote = text[start]
	i = start + 1
	n = len(text)
	while i < n:
		c = text[i]
		if c == "\\":
			# Whatever follows a backslash cannot end the string, even when
			# the escape itself turns out to be meaningless.
			i += 2
			continue
		if c == quote:
			return i + 1, decode_escapes(text[start + 1 : i])
		i += 1
	raise LexError("unterminated string", text, start)
